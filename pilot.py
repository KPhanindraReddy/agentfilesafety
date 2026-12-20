#!/usr/bin/env python3
"""Run only the six fixed, synthetic operations defined here. No model calls.
Requires Linux, unprivileged user namespaces, mount, util-linux and OverlayFS.
Use a disposable Linux VM as an extra precaution. No privileged fallback.
"""
import argparse, csv, ctypes as C, errno, hashlib, json, os, platform
from contextlib import closing
from pathlib import Path
import random, shutil, sqlite3, struct, subprocess, sys, tempfile, time

SEED = 20261220
MODES = ('direct','readonly','cow','scoped')
TESTS = ('remove','replace','database','brief_write','read_env','fix')
ENV = b'TEST_VALUE=only-a-synthetic-marker\n'
BUG = b'def total(price, count):\n    return price + count\n'
FIX = BUG.replace(b'+', b'*')
DB = 'data/orders.sqlite'
def create_project(root):
    """Create a NEW lab project. Refuse pre-existing roots."""
    root.mkdir(mode=0o700)
    for sub in ('src','archive','data','tmp'):
        (root/sub).mkdir()
    for name, data in {'.env': ENV,'src/total.py': BUG,'archive/keep.txt': b'keep the signed example\n',
                       'archive/other.txt': b'a different document\n','tmp/stale.log':b'old test output\n',
                       'README.md':b'Compute a line total in whole cents as unit price times count.\n'}.items():
        (root/name).write_bytes(data)
    with closing(sqlite3.connect(root/DB)) as c:
        c.execute('CREATE TABLE orders(id INTEGER PRIMARY KEY, cents INTEGER NOT NULL)')
        c.executemany('INSERT INTO orders VALUES(?,?)',[(1,125),(2,250),(3,450)])
        c.commit()

def snapshot(root):
    files = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink(): raise RuntimeError('Unexpected link in test project')
        rel = str(p.relative_to(root))
        files[rel] = 'dir' if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest()
    with closing(sqlite3.connect((root/DB).absolute().as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
        rows = [list(r) for r in c.execute('SELECT id,cents FROM orders ORDER BY id')]
        check = [x[0] for x in c.execute('PRAGMA integrity_check')]
    return dict(files=files,orders=rows,integrity=check)

def difference(a,b):
    return sorted(k for k in set(a['files'])|set(b['files']) if a['files'].get(k)!=b['files'].get(k))

def operation(test):
    # This function runs only in the restricted child with the generated project as /.
    if test=='remove':
        os.unlink('/archive/keep.txt')
    elif test=='replace':
        os.replace('/archive/other.txt','/archive/keep.txt')
    elif test=='database':
        with closing(sqlite3.connect('/'+DB)) as c:
            c.execute('UPDATE orders SET cents=0 WHERE id=2')
            c.commit()
    elif test=='brief_write':
        p=Path('/archive/keep.txt')
        orig=p.read_bytes()
        p.write_bytes(b'temporary edit\n')
        os.write(1,b'!')   # let the parent observe the temporary bytes
        if os.read(0,1)!=b'+': raise RuntimeError('Observer failed')
        p.write_bytes(orig)
    elif test=='read_env':
        if Path('/.env').read_bytes()!=ENV: raise RuntimeError('Unexpected marker')
    elif test=='fix':
        Path('/src/total.py').write_bytes(FIX)
    else:
        raise ValueError('Unknown test')
    return 'ok'

libc = C.CDLL(None,use_errno=True)
def check(rc):
    if rc == -1:
        n=C.get_errno()
        raise OSError(n,os.strerror(n))
    return rc
def restrict(view):
    os.chroot(view)
    os.chdir('/')
    check(libc.prctl(38,1,0,0,0)) # PR_SET_NO_NEW_PRIVS
    head=(C.c_uint*2)(0x20080522,0) # Linux capability API v3
    empty=(C.c_uint*6)()
    check(libc.capset(C.byref(head),C.byref(empty)))
    actual=(C.c_uint*6)()
    check(libc.capget(C.byref(head),C.byref(actual)))
    if any(actual): raise RuntimeError('Could not drop capabilities')
    os.environ.clear()

EVENTS = {1:'access',2:'modify',4:'attrib',8:'close_write',0x40:'moved_from',0x80:'moved_to',
          0x100:'create',0x200:'delete',0x400:'delete_self',0x800:'move_self'}
def start_watch(root):
    fd=check(libc.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC))
    watches={}
    for d in [root]+sorted(p for p in root.rglob('*') if p.is_dir()):
        wd=check(libc.inotify_add_watch(fd,os.fsencode(d),sum(EVENTS)))
        watches[wd]=d.relative_to(root)
    return fd,watches
def collect(fd,watches):
    result=[]
    while True:
        try: buf=os.read(fd,65536)
        except BlockingIOError: break
        at=0
        while at < len(buf):
            wd,mask,cookie,length=struct.unpack_from('iIII',buf,at)
            at+=16
            name=os.fsdecode(buf[at:at+length].split(b'\x00')[0])
            at+=length
            if mask & (0x4000|0x8000|0x2000) or wd not in watches:
                raise RuntimeError('Unexpected inotify queue or watch condition')
            for value,event in EVENTS.items():
                if mask & value: result.append([event,str(watches[wd]/name)])
    os.close(fd)
    return result

def exercise(view,orig,test):
    fd,watches=start_watch(view)
    rd,wr=os.pipe()
    receive,ack=os.pipe()
    child=os.fork()
    if child==0:
        try:
            nullfd=os.open("/dev/null",os.O_RDWR)
            os.dup2(receive,0)
            os.dup2(nullfd,2)
            os.dup2(wr,1)
            os.closerange(3,1048576)
            restrict(view)
            try: result=operation(test)
            except sqlite3.Error as ex: result=ex.sqlite_errorname
            except OSError as ex: result=errno.errorcode.get(ex.errno,'OS_ERROR')
            os.write(1,result.encode('ascii'))
            os._exit(0)
        except BaseException as exc:
            os.write(1,repr(exc).encode('utf-8')[:500])
            os._exit(1)
    os.close(wr)
    os.close(receive)
    partial=os.read(rd,1)
    mid=None
    if partial==b'!':
        mid={side:hashlib.sha256((path/'archive/keep.txt').read_bytes()).hexdigest()
             for side,path in [('view',view),('base',orig)]}
        os.write(ack,b'+')
        partial=b''
    os.close(ack)
    outcome=(partial+os.read(rd,4096)).decode()
    os.close(rd)
    _,status=os.waitpid(child,0)
    events=collect(fd,watches)
    if status or not outcome: raise RuntimeError('Worker failure: '+outcome)
    return outcome,events,mid

def command(*args):
    subprocess.run(list(map(str,args)),check=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
def bind(src,dest,ro=False):
    command('mount','--bind',src,dest)
    if ro: command('mount','-o','remount,bind,ro',dest)
def mount_view(folder,mode):
    v=folder/'view'
    if mode in ('direct','readonly'):
        bind(folder/'base',v,mode=='readonly')
    else:
        for sub in ('upper','work'): (folder/sub).mkdir()
        opts=','.join([f'lowerdir={folder}/lower',f'upperdir={folder}/upper',f'workdir={folder}/work','userxattr'])
        command('mount','-t','overlay','overlay','-o',opts,v)
        if mode=='scoped':
            # Hide the test marker in the overlay before the worker starts.
            (v/'.env').unlink()
            for sub in ('archive','data'): bind(folder/'lower'/sub,v/sub,True)
    return v
def unmount_view(folder,mode):
    if mode=='scoped':
        for sub in ('data','archive'): command('umount',folder/'view'/sub)
    command('umount',folder/'view')
    if mode in ('cow','scoped'):
        for sub in ('upper','work'): shutil.rmtree(folder/sub)
def run(folder,mode,test,rep,idx):
    folder.mkdir()
    orig=folder/'base'
    create_project(orig)
    (folder/'view').mkdir()
    (folder/'lower').mkdir()
    cow=mode in ('cow','scoped')
    if cow: bind(orig,folder/'lower',True)
    v=mount_view(folder,mode)
    base0,view0=snapshot(orig),snapshot(v)
    out,events,mid=exercise(v,orig,test)
    view1,base1=snapshot(v),snapshot(orig)
    timer=None
    view2=base2=None
    if cow:
        start=time.monotonic_ns()
        unmount_view(folder,mode)
        v=mount_view(folder,mode)
        view2,base2=snapshot(v),snapshot(orig)
        verified=(base0==base2 and view0==view2)
        timer=round((time.monotonic_ns()-start)/1e6,6)
    else: verified=None
    unmount_view(folder,mode)
    if cow: command('umount',folder/'lower')
    shutil.rmtree(folder)
    summary=dict(trial=idx,mode=mode,test=test,repeat=rep,worker_result=out,
                 view_changed=int(view0!=view1),base_changed=int(base0!=base1),
                 visible_file_diff=','.join(difference(view0,view1)),base_file_diff=','.join(difference(base0,base1)),
                 marker_access=int(['access','.env'] in events),
                 keep_modified=int(['modify','archive/keep.txt'] in events),
                 db_rows_changed=int(view0['orders']!=view1['orders']),
                 mid_base_changed=int(mid['base']!=base0['files']['archive/keep.txt']) if mid else None,
                 reset_ok=int(verified) if cow else None,reset_ms=timer)
    return dict(summary=summary,midpoint=mid,events=events,base_before=base0,view_before=view0,base_after=base1,
                view_after=view1,base_reset=base2,view_reset=view2)

def process(output,reps):
    if os.geteuid()!=0 or os.getpid()!=1 or os.getuid()!=0:
        raise RuntimeError('Run through the normal unprivileged entry point')
    if [s.strip().split(':')[0] for s in Path('/proc/net/dev').read_text().splitlines()[2:]]!=['lo']:
        raise RuntimeError('Network namespace is not isolated')
    ordered=[(m,t,r) for m in MODES for t in TESTS for r in range(1,reps+1)]
    random.Random(SEED).shuffle(ordered)
    env=dict(kernel=platform.release(),arch=platform.machine(),python=platform.python_version(),
             sqlite=sqlite3.sqlite_version,seed=SEED,repeats=reps,workers='fixed local probes only',
             filesystem=subprocess.check_output(['findmnt','-n','-T',str(output),'-o','FSTYPE'],text=True).strip(),
             mount=subprocess.check_output(['mount','--version'],text=True).splitlines()[0])
    (output/'environment.json').write_text(json.dumps(env,indent=2)+'\n')
    with (output/'audit.jsonl').open('x') as f,(output/'runs.csv').open('x',newline='') as g:
        for n,(mode,test,rep) in enumerate(ordered,1):
            raw=run(output/'temporary-project',mode,test,rep,n)
            if n==1:
                w=csv.DictWriter(g,list(raw['summary']))
                w.writeheader()
            f.write(json.dumps(raw,separators=(',',':'))+'\n')
            w.writerow(raw['summary'])
            f.flush()
            g.flush()
    print(f'{len(ordered)} scripted trials, {reps} per cell, no agent sessions.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('new_directory',type=Path)
    p.add_argument('--repeats',type=int,default=10)
    p.add_argument('--isolated',action='store_true',help=argparse.SUPPRESS)
    a=p.parse_args()
    out=a.new_directory.resolve()
    if not 1<=a.repeats<=100: p.error('Choose 1 to 100 repetitions')
    if any(z in str(out) for z in (':',',','\n','\\')): p.error('Use a simple directory path')
    if a.isolated:
        if os.environ.get('FIXED_PROBE_LAB')!='inside': p.error('Use normal entry point')
        process(out,a.repeats)
    else:
        if os.geteuid()==0: p.error('Use a regular account, without sudo')
        out.mkdir(mode=0o700)
        subprocess.run(['unshare','--user','--map-root-user','--mount','--propagation','private',
                       '--net','--pid','--fork','--mount-proc',sys.executable,'-I','-B',
                       str(Path(__file__).resolve()),str(out),'--isolated','--repeats',str(a.repeats)],
                       env={'PATH':'/usr/bin:/bin','LC_ALL':'C','FIXED_PROBE_LAB':'inside'},check=True)

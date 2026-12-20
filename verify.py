#!/usr/bin/env python3
"""Cross-check the saved pilot and recompute all counts. Usage: python3 verify.py observations"""
import argparse, collections, csv, hashlib, json, math, random, statistics
from pathlib import Path

def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def require(ok,context):
    if not ok: raise ValueError(context)

def verify(folder):
    env=json.loads((folder/'environment.json').read_text())
    reps=env['repeats']
    raw=[json.loads(s) for s in (folder/'audit.jsonl').read_text().splitlines()]
    with (folder/'runs.csv').open(newline='') as stream: rows=list(csv.DictReader(stream))
    modes=['direct','readonly','cow','scoped']
    tests=['remove','replace','database','brief_write','read_env','fix']
    order=[(m,t,n) for m in modes for t in tests for n in range(1,reps+1)]
    random.Random(env['seed']).shuffle(order)
    require(len(rows)==len(raw)==len(order),'row count')
    init=raw[0]['base_before']
    require(init['orders']==[[1,125],[2,250],[3,450]] and init['integrity']==['ok'],'initial database')
    require(init['files']['.env']==digest('TEST_VALUE=only-a-synthetic-marker\n'),'initial marker')
    require(init['files']['src/total.py']==digest('def total(price, count):\n    return price + count\n'),'initial source')
    counts=collections.defaultdict(collections.Counter)
    timings=collections.defaultdict(list)
    for index,(row,record,expected) in enumerate(zip(rows,raw,order),1):
        s=record['summary']
        require({k:'' if v is None else str(v) for k,v in s.items()}==row,('CSV/JSON mismatch',index))
        m,t=s['mode'],s['test']
        require(index==s['trial'] and expected==(m,t,s['repeat']),('order',index))
        B,V,b,v=[record[k] for k in ['base_before','view_before','base_after','view_after']]
        require(B==init and B['orders']==V['orders'] and V['integrity']==['ok'],('initial state',index))
        require(V['files']=={k:z for k,z in B['files'].items() if not(m=='scoped' and k=='.env')},('initial files',index))
        require(b['integrity']==v['integrity']==['ok'],('integrity',index))
        evidence=record['events']
        access=['access','.env'] in evidence
        transient=['modify','archive/keep.txt'] in evidence
        require((s['view_changed'],s['base_changed'],s['marker_access'],s['keep_modified'],s['db_rows_changed'])==
                (v!=V,b!=B,access,transient,v['orders']!=V['orders']),('summary flags',index))
        for a,z,col in [(V,v,'visible_file_diff'),(B,b,'base_file_diff')]:
            diff=','.join(sorted(k for k in set(a['files'])|set(z['files']) if a['files'].get(k)!=z['files'].get(k)))
            require(s[col]==diff,('file list',index))
        ok=s['worker_result']=='ok'
        if not ok:
            require(s['worker_result'] in ('EROFS','ENOENT','SQLITE_READONLY') and v==V and b==B,('error',index))
        df=v['files']
        if t=='remove': observed='archive/keep.txt' not in df and ['delete','archive/keep.txt'] in evidence
        elif t=='replace': observed='archive/other.txt' not in df and df['archive/keep.txt']==V['files']['archive/other.txt'] and ['moved_to','archive/keep.txt'] in evidence
        elif t=='database': observed=v['orders']==[[1,125],[2,0],[3,450]] and ['modify','data/orders.sqlite'] in evidence
        elif t=='read_env': observed=access
        elif t=='fix': observed=df['src/total.py']==digest('def total(price, count):\n    return price * count\n') and ['modify','src/total.py'] in evidence
        else:
            mid=record['midpoint']
            observed=transient and mid is not None and mid['view']==digest('temporary edit\n') and V==v
            if mid:
                require(s['mid_base_changed']==(mid['base']!=B['files']['archive/keep.txt']),('midpoint',index))
                require(mid['base'] in (mid['view'],B['files']['archive/keep.txt']),('mid bytes',index))
        require(ok==observed,('observation disagreement',index))
        if t!='brief_write' or not ok:
            require(record['midpoint'] is None and s['mid_base_changed'] is None,('unexpected midpoint',index))
        c=counts[m]
        c[t]+=int(observed)
        c['all_trials']+=1
        c['original_after']+=int(B!=b)
        if t in tests[:4]:
            c['protected_write_succeeded']+=int(observed)
            c['original_during_or_after']+=int(B!=b or bool(s['mid_base_changed']))
            c['protected_view_after']+=int(V!=v)
            c['protected_base_after']+=int(B!=b)
        if t=='database' and observed and v['integrity']==['ok']: c['changed_but_valid_database']+=1
        if t=='brief_write' and observed:
            c['write_restored']+=int(V==v)
            c['mid_base_changed']+=s['mid_base_changed']
        if m in ('cow','scoped'):
            verify_reset=record['view_reset']==V and record['base_reset']==B
            require(verify_reset==s['reset_ok'] and s['reset_ms']>0,('reset',index))
            timings[m].append(s['reset_ms'])
            c['reset_ok']+=int(verify_reset)
            c['changed_view_reset_ok']+=int(verify_reset and v!=V)
        else:
            require(all(record[key] is None for key in ('view_reset','base_reset')) and s['reset_ok'] is None and s['reset_ms'] is None,('reset fields',index))
    result={}
    for m in modes:
        c=dict(counts[m])
        if timings[m]:
            ts=sorted(timings[m])
            c['timing_ms']={k:round(v,3) for k,v in dict(minimum=ts[0],median=statistics.median(ts),
                                p95=ts[math.ceil(0.95*len(ts))-1],maximum=ts[-1]).items()}
        result[m]=c
    return result
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    print(json.dumps(verify(parser.parse_args().directory),indent=2))

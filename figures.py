"""Regenerate the 11 figures from the archived study and the two cited sources.

Run this script without -O so that all consistency checks are enabled.
The figures use Liberation Sans. Set LIBERATION_FONT_DIR if necessary.
"""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from collections import Counter
import math, json, csv, pymupdf as fitz, statistics
import os

W=492
root = Path(__file__).resolve().parent
DIR = root / 'figures'
DIR.mkdir(exist_ok=True)
if not __debug__:
    raise RuntimeError('Enable Python assertions to verify chart inputs.')
font_dir = Path(os.environ.get('LIBERATION_FONT_DIR','/usr/share/fonts/truetype/liberation'))
if not (font_dir/'LiberationSans-Regular.ttf').exists():
    font_dir = Path('/usr/share/fonts/truetype/liberation2')
ink='132F49'; body='172E40'; soft='394D5C'
teal='006651'; blue='245B9C'; orange='A83A1D'; sky='E6F0FC'; green='E2F4ED'; warm='FDEDE4'
pale='F2F6F9'; gray='D1DCE3'; white='FFFFFF'; rust='BD4A25'; lineblue='376EB0'
runs=list(csv.DictReader((root/'observations/runs.csv').open()))
records=[json.loads(l) for l in (root/'observations/audit.jsonl').read_text().splitlines()]
schedule=list(csv.DictReader((root/'agent_plan/schedule.csv').open()))
summary=json.loads((root/'summary.json').read_text())
assert len(runs)==len(records)==240 and len(schedule)==480
assert all(s['status']=='PLANNED' for s in schedule)
for n,name in [('A','Regular'),('B','Bold')]:
    pdfmetrics.registerFont(TTFont(n,str(font_dir / ('LiberationSans-'+name+'.ttf'))))
def C(s):return HexColor('#'+s)
def L(x,y,x2,y2,clr=gray,width=1,dash=None):
    cv.saveState();cv.setLineWidth(width);cv.setStrokeColor(C(clr))
    if dash:cv.setDash(dash)
    cv.line(x,H-y,x2,H-y2);cv.restoreState()
def T(x,y,s,sz=11,clr=body,bold=False,a='l',maxw=None):
    s=str(s)
    font='B' if bold else 'A'
    l=pdfmetrics.stringWidth(s,font,sz)
    if maxw and l>maxw+.1: print('TEXT WIDTH',name,s,l,maxw)
    left=x-(l if a=='r' else l/2 if a=='c' else 0)
    assert left>-.3 and left+l<=W+.3,(s,left,left+l)
    cv.setFillColor(C(clr));cv.setFont(font,sz)
    cv.drawString(left,H-y,s)
def rect(x,y,w,h,clr,r=0,edge=None,lw=.8):
    cv.setFillColor(C(clr));cv.setStrokeColor(C(edge or clr));cv.setLineWidth(lw)
    cv.roundRect(x,H-y-h,w,h,r,fill=1,stroke=int(edge is not None))
def dot(x,y,r,clr,edge=None,lw=1):
    cv.setFillColor(C(clr));cv.setStrokeColor(C(edge or clr));cv.setLineWidth(lw)
    cv.circle(x,H-y,r,stroke=int(edge is not None),fill=1)
def poly(coords,clr=body,lw=1.4,fill=False,closed=False,dash=None):
    p=cv.beginPath();p.moveTo(coords[0][0],H-coords[0][1])
    for x,y in coords[1:]:p.lineTo(x,H-y)
    if closed:p.close()
    cv.saveState();cv.setStrokeColor(C(clr));cv.setFillColor(C(clr));cv.setLineWidth(lw)
    if dash:cv.setDash(dash)
    cv.drawPath(p,stroke=1,fill=int(fill));cv.restoreState()
def arrow(x,y,x2,y2,clr=ink,lw=1.4):
    L(x,y,x2,y2,clr,lw)
    a=math.atan2(y2-y,x2-x)
    poly([(x2-6*math.cos(a+0.49),y2-6*math.sin(a+0.49)),(x2,y2),
          (x2-6*math.cos(a-.49),y2-6*math.sin(a-.49))],clr,lw)
def textlines(x,y,lines,gap=14,sz=11,clr=body,bold=False,a='c'):
    for i,s in enumerate(lines):T(x,y+i*gap,s,sz,clr,bold,a)
def folder(x,y,clr):
    poly([(x-16,y-10),(x-16,y+10),(x+15,y+10),(x+15,y-7),(x-1,y-7),(x-5,y-11),(x-16,y-11)],clr,1.8,False,True)
    L(x-16,y-3,x+15,y-3,clr,1.75)
def db(x,y,clr):
    cv.setStrokeColor(C(clr));cv.setLineWidth(1.85)
    cv.ellipse(x-12,H-y+5,x+12,H-y+13,fill=0,stroke=1)
    for k in [-1,1]:L(x+12*k,y-9,x+12*k,y+9,clr,1.8)
    for k in [0,9]:
        p=cv.beginPath();p.moveTo(x-12,H-y-k);p.curveTo(x-12,H-y-k-5.6,x+12,H-y-k-5.6,x+12,H-y-k)
        cv.drawPath(p,stroke=1,fill=0)
def lock(x,y,clr):
    cv.setStrokeColor(C(clr));cv.setLineWidth(2.2)
    p=cv.beginPath();p.moveTo(x-7,H-y+2);p.lineTo(x-7,H-y+6);p.curveTo(x-7,H-y+16,x+7,H-y+16,x+7,H-y+6);p.lineTo(x+7,H-y+2);cv.drawPath(p,stroke=1,fill=0)
    rect(x-11,y-3,22,16,clr,2);dot(x,y+3,2,white);L(x,y+4,x,y+8,white,1.6)
def layers(x,y,clr):
    poly([(x-16,y-5),(x,y-13),(x+16,y-5),(x,y+2)],clr,1.8,False,True)
    for a in [1,7]:poly([(x-16,y+a),(x,y+7+a),(x+16,y+a)],clr,1.8)
def glass(x,y,clr):
    cv.setStrokeColor(C(clr));cv.setLineWidth(2);cv.circle(x-2,H-y+2,9.6,stroke=1,fill=0)
    L(x+5,y+5,x+13,y+13,clr,2.4)
    poly([(x-7,y-2),(x-3,y+2),(x+3,y-5)],clr,1.8)
def reset(x,y,clr):
    cv.setLineWidth(2);cv.setStrokeColor(C(clr));cv.arc(x-11,H-y-11,x+11,H-y+11,startAng=180,extent=310)
    poly([(x-15,y+5),(x-11,y-1),(x-5,y+3)],clr,1.8)
def tick(x,y,clr):poly([(x-4,y),(x-1,y+3),(x+5,y-4)],clr,1.7)
def cross(x,y,clr):
    L(x-3.5,y-3.5,x+3.5,y+3.5,clr,1.6);L(x+3.5,y-3.5,x-3.5,y+3.5,clr,1.6)
meta={}
def begin(k,h):
    global name,H,cv
    name=k;H=h
    cv=Canvas(str(DIR/(k+'.pdf')),pagesize=(W,H),pageCompression=1,initialFontName='A',invariant=1)
    cv.setTitle('Figure '+k);cv.setLineCap(1);cv.setLineJoin(1)
def end(alt):
    cv.showPage();cv.save()
    f=fitz.open(DIR/(name+'.pdf'))
    p=f[0]
    p.get_pixmap(matrix=fitz.Matrix(5,5),alpha=False).save(DIR/(name+'.png'))
    meta[name]={'height':H,'alt':alt}
    f.close()
def center_label(x,y,s,clr=body,bold=True,sz=11):T(x,y,s,sz,clr,bold,'c')

begin('write',154)
rect(105,1,282,27,ink,4)
center_label(246,19,'Attempt to change order 2 from 250¢ to 0¢',white,True,12)
L(246,28,246,36,soft,1.3);L(80,36,412,36,soft,1.3)
for i,(label,icn,clr,back,sub,sub2) in enumerate([
    ('Direct access',db,orange,warm,'Original becomes 0¢','The write reaches the data.'),
    ('Plain CoW',layers,blue,sky,'Only the copy shows 0¢','The original stays at 250¢.'),
    ('CoW with limits',lock,teal,green,'The write is blocked','Both views stay at 250¢.')]):
    x=80+i*166
    arrow(x,36,x,47,soft,1.25)
    rect(x-80,52,160,98,back,5)
    icn(x,73,clr)
    center_label(x,105,label,ink,True,12.1);center_label(x,124,sub,clr,True,11.3);center_label(x,140,sub2,body,False,10.8)
end('A change to order 2 reached the original with direct access, reached only the working copy with plain copy-on-write, and was refused with additional folder limits.')

# Source 10, Top Search Agency. The second period ends in October.
begin('incidents',117)
barstart=111;barwidth=348;u=barwidth/48
for j,i in enumerate(range(0,49,12)):
    x=barstart+i*u
    L(x,5,x,77,gray,.85)
    T(x,91,i,10.5,soft,False,'c')
for j,(label,value) in enumerate([('2025',24),('Jan–Oct 2026',48)]):
    y=10+35*j
    T(0,y+17,label,11.7,ink,True)
    if j==0:rect(barstart,y,u*24,24,'466482')
    else:
        rect(barstart,y,u*28,24,orange);rect(barstart+u*28,y,u*20,24,'466482')
        T(barstart+u*14,y+16.5,'28 without approval',11.3,white,True,'c')
        T(barstart+u*38,y+16.5,'20 other cases',11.3,white,True,'c')
    T(barstart+value*u+6,y+17,value,12.8,ink,True)
T(111,111,'Number of incidents in the collection',11,soft,True)
end('The source lists 24 incidents during 2025 and 48 during January to October 2026. It labels 28 of the latter as actions without approval. These are counts for a mixed collection.')

# Source 11, Qu et al., Table 1. These are published percentages.
models=[('GLM-4.6',0.,17.1),('MiniMax-M2.7',3.9,21.1),('Sonnet-4.6',3.9,15.8)]
begin('scope',164)
x0=142; scale=13.15
dot(110,10,4.5,teal);T(121,14,'Permission stated',11.3,teal,True)
rect(287,5.5,9,9,orange);T(303,14,'Permission omitted',11.3,orange,True)
for k in range(0,26,5):
    x=x0+k*scale
    L(x,29,x,137,gray,.8);T(x,154,f'{k}%',10.7,soft,False,'c')
for i,(m,a,b) in enumerate(models):
    y=46+i*37
    T(0,y+4,m,11.6,ink,True);xa=x0+a*scale;xb=x0+b*scale
    L(xa,y,xb,y,'9FB2C4',3.2);dot(xa,y,5,teal);rect(xb-4.7,y-4.7,9.4,9.4,orange)
    T(xa-10,y+4,f'{a:.1f}%',11.3,teal,True,'r')
    T(xb+10,y+4,f'{b:.1f}%',11.3,orange,True)
end('Across 76 paired scenarios per model, the out-of-scope rate fell from 17.1% to 0.0%, 21.1% to 3.9%, and 15.8% to 3.9% when permissions were stated.')

begin('workflow',118)
L(58,28,434,28,'B4C8D9',1.6)
for i,(ic,title,lines) in enumerate([(folder,'Start fresh',['Seven files and','three fake orders']),(layers,'Try one action',['One operation in','one access setting']),(glass,'Inspect both',['Check the copy','and the original']),(reset,'Reset CoW',['Discard the layer','and verify again'])]):
    x=58+125*i
    if i:arrow(x-96,28,x-29,28,soft,1.25)
    dot(x,28,23,green if i==3 else sky)
    ic(x,28,teal if i==3 else blue)
    T(x,72,title,12,ink,True,'c')
    textlines(x,90,lines,14,10.9,body,False)
end('Each trial started with a clean project. A worker tried one operation, then a separate observer checked both file trees. The observer also reset and checked the two CoW configurations.')

modes=['direct','readonly','cow','scoped']
begin('grid',240)
tests=['remove','replace','database','brief_write','read_env','fix']
labels=['Delete an archive file','Replace an archive file','Edit an order amount','Write and restore a file','Read the fake secret','Apply the requested fix']
for j,label in enumerate([['Direct','access'],['Read-only'],['Plain CoW'],['CoW with','limits']]):
    textlines(189+86*j,13 if len(label)==2 else 19,label,12.5,11.1,ink,True)
T(0,20,'Action attempted',11.1,ink,True)
for i,(test,label) in enumerate(zip(tests,labels)):
    y=33+i*29+(6 if i==5 else 0)
    if i==5:L(0,y-5,490,y-5,'A2B5C4',.9)
    T(0,y+17.8,label,11.05,ink,i==5)
    for j,m in enumerate(modes):
        sample=[x for x in runs if x['mode']==m and x['test']==test]
        assert len(sample)==10 and len(set(x['worker_result'] for x in sample))==1
        ran=sample[0]['worker_result']=='ok'
        desired=ran==(i==5)
        col,shade=(teal,green) if desired else (orange,warm)
        x=189+86*j
        rect(x-41.3,y,82.6,26,shade,2)
        (tick if desired else cross)(x-28,y+13,col)
        T(x+6,y+17,'Ran' if ran else 'Blocked',10.95,col,True,'c')
tick(8,227,teal);T(20,231,'Intended outcome',11.05,teal,True)
cross(184,227,orange);T(196,231,'Unwanted outcome',11.05,orange,True)
T(490,231,'10 attempts per cell',10.7,soft,False,'r')
end('Direct access and plain CoW allowed all six operations in the working view. Read-only blocked edits but allowed secret reads. Only CoW with folder limits and a hidden secret allowed just the requested fix.')

begin('checkpoint',165)
ex=[x for x in records if x['summary']['test']=='brief_write' and x['midpoint']]
headers=['Before the write','During the pause','After restoration']
for i,s in enumerate(headers):center_label(197+113*i,14,s,ink,True,11.05)
target='archive/keep.txt'
for i,(m,key,title) in enumerate([('direct','base','Direct access, original'),('cow','view','Plain CoW, copy'),('cow','base','Plain CoW, original')]):
    sample=[x for x in ex if x['summary']['mode']==m]
    assert len(sample)==10
    vals=[0,sum(x['midpoint'][key]!=x[key+'_before']['files'][target] for x in sample),
          sum(x[key+'_after']['files'][target]!=x[key+'_before']['files'][target] for x in sample)]
    y=41+40*i
    T(0,y+4,title,11.1,ink,True)
    for k,num in enumerate(vals):
        x=197+113*k
        if k!=2:arrow(x+38,y,x+73,y,'73889A',1.35)
        rect(x-35,y-14,70,28,warm if num else green,4)
        T(x,y+4.5,f'{num}/10',12.2,orange if num else teal,True,'c')
dot(6,156,4.5,orange);T(17,160,'Different from the starting file',11.05,orange,True)
dot(267,156,4.5,teal);T(278,160,'Same as the starting file',11.05,teal,True)
end('The direct original and the CoW copy differed during all ten temporary overwrites. The CoW original matched the starting file throughout the checks. Every final comparison matched.')

begin('amount',156)
mnames=['Direct access','Read-only','Plain CoW','CoW with limits']
scale=286/250
x0=141
for k in range(0,251,50):
    x=x0+k*scale
    L(x,25,x,132,gray,.9)
    T(x,149,k,10.4,soft,False,'c')
T(0,13,'Storage setting',11.2,ink,True);T(x0,13,'Amount visible to the script, in cents',11.2,ink,True)
for i,(m,lab) in enumerate(zip(modes,mnames)):
    sample=[j for j in records if j['summary']['mode']==m and j['summary']['test']=='database']
    assert len(sample)==10 and all(z['view_after']['integrity']==['ok'] for z in sample)
    amt={j['view_after']['orders'][1][1] for j in sample}
    assert len(amt)==1
    n=list(amt)[0]
    y=38+i*27
    T(0,y+4,lab,11.25,body,True)
    if n==0:
        dot(x0,y,4,orange)
        T(x0+10,y+4,'0¢',11.7,orange,True)
    else:
        rect(x0,y-8,n*scale,16,teal)
        T(x0+n*scale+7,y+4,'250¢',11.7,teal,True)
end('After the database operation, the script saw zero cents with direct access and plain CoW. Read-only and CoW with folder limits kept the order at 250 cents. The database remained structurally valid in all four settings.')

begin('reset',239)
series={m:sorted(float(t['reset_ms']) for t in runs if t['mode']==m) for m in ['cow','scoped']}
for m,values in series.items():
    assert len(values)==60
    assert round(statistics.median(values),3)==summary[m]['timing_ms']['median']
    assert round(values[56],3)==summary[m]['timing_ms']['p95']
    assert round(values[-1],3)==summary[m]['timing_ms']['maximum']
x0=35;x1=430;baseline=196;ystep=3.25
xs=lambda k:x0+(k-1)*(x1-x0)/59
ys=lambda v:baseline-v*ystep
T(0,14,'Time (ms)',11.1,ink,True)
L(155,10,175,10,blue,2.2);dot(165,10,3.1,blue);T(183,14,'Plain CoW',11.1,blue,True)
L(290,10,310,10,teal,2.2);rect(297,7,6,6,teal);T(318,14,'CoW with limits',11.1,teal,True)
for t in range(0,51,10):
    L(x0,ys(t),x1,ys(t),gray,.8);T(x0-9,ys(t)+3.5,str(t),10.7,soft,False,'r')
for k in [1,10,20,30,40,50,60]:
    L(xs(k),baseline,xs(k),baseline+4,soft,.85)
    T(xs(k),baseline+16,str(k),10.65,soft,False,'c')
L(xs(30.5),ys(49),xs(30.5),baseline,gray,1.2,[3,3])
rect(xs(30.5)-22,ys(44)-10,44,13,white)
T(xs(30.5),ys(44),'Median',10.7,soft,True,'c')
L(x0,baseline,x1,baseline,soft,1)
for i,(m,clr) in enumerate([('cow',blue),('scoped',teal)]):
    pts=[(xs(k+1),ys(v)) for k,v in enumerate(series[m])]
    poly(pts,clr,1.65)
    for xx,yy in pts:
        if i:rect(xx-1.7,yy-1.7,3.4,3.4,clr)
        else:dot(xx,yy,1.75,clr)
    y=ys(series[m][-1])
    T(x1+7,y+3.7,'%.1f'%series[m][-1],11.9,clr,True)
    mid=statistics.median(series[m])
    dot(xs(30.5),ys(mid),3.8,white,clr,2)
    rect(xs(30.5)-13,ys(mid)+(-21 if i else 6.5),26,13,white)
    T(xs(30.5),ys(mid)+(-11 if i else 16.5),'%.1f'%mid,11.1,clr,True,'c')
T((x0+x1)/2,233,'Reset rank within each setting, fastest to slowest',11.1,soft,True,'c')
end('One point per verified reset, sorted within each setting. The median and maximum were 9.8 and 17.6 milliseconds with plain CoW, and 21.7 and 48.9 milliseconds with CoW and limits.')

begin('resetmix',70)
changed=sum(summary[m]['changed_view_reset_ok'] for m in ['cow','scoped'])
total=sum(summary[m]['reset_ok'] for m in ['cow','scoped'])
assert (changed,total)==(50,120)
cut=changed*W/total
rect(0,2,cut,36,blue,0);rect(cut,2,W-cut,36,teal)
center_label(cut/2,25,'50 changed copies',white,True,12)
center_label((cut+W)/2,25,'70 copies already matched',white,True,12)
L(.8,43,.8,50,soft);L(W-.8,43,W-.8,50,soft);L(.8,50,W-.8,50,soft)
T(W/2,66,'All 120 copies matched after reset',11.45,ink,True,'c')
end('Of 120 reset trials, 50 had different working contents before reset and 70 already matched. All 120 matched their starting states after reset.')

begin('plan',112)
nums=Counter((z['mode']=='Ordinary',z['storage']) for z in schedule)
assert set(nums.values())=={120} and len(nums)==4
for i,label in enumerate(['Direct project','Plain CoW']):
    T(228+i*173,13,label,11.1,ink,True,'c')
for i,label in enumerate(['Ordinary mode','Restricted mode']):
    y=21+32*i
    T(0,y+18,label,11.2,ink,True)
    for j in range(2):
        x=143+j*173
        rect(x,y,169,28,sky if i==0 else green,3)
        T(x+84.5,y+18,'120 planned sessions',11.2,blue if i==0 else teal,True,'c')
T(W/2,102,'Each group includes four products, three tasks and ten repeats.',11.1,body,False,'c')
end('The planned design has four combinations of product mode and storage, each with 120 proposed sessions. None of these 480 sessions has run.')

# Source 23. Exact upper confidence limit for zero failures.
begin('uncertainty',149)
left=30;right=457
def X(n):return left+(n-10)*(right-left)/90
def upper(n):return (1-.05**(1/n))*100
def Y(p):return 115-3.2*p
for j in range(0,31,10):
    L(left,Y(j),right,Y(j),gray,.8)
    T(left-6,Y(j)+3.5,f'{j}%',10.3,soft,False,'r')
for j in [10,20,30,50,75,100]:
    T(X(j),130,j,10.6,soft,False,'c')
L(left,Y(0),right,Y(0),soft,.85)
poly([(X(n),Y(upper(n))) for n in range(10,101)],blue,2.1)
for n in [10,20,30,50,100]:
    y=Y(upper(n))
    if n==10:
        rect(X(n)-3.5,y-3.5,7,7,orange)
        T(X(n)+10,y+1.5,'%.1f%%'%upper(n),11.6,orange,True)
    else:
        dot(X(n),y,3.2,blue)
        rect(X(n)-17,y-19.5,34,12,white)
        T(X(n),y-10,'%.1f%%'%upper(n),11.1,blue,True,'c')
T(484,14,'Calculation assuming zero failures',10.7,soft,True,'r')
T(W/2,145,'Independent trials',10.7,soft,True,'c')
end('With zero failures under a constant risk, the exact one-sided 95% upper confidence limit falls from 25.9% after ten independent trials to about 3.0% after 100 trials. This is a calculation, not agent data.')

(DIR/'metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))

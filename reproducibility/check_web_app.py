"""Independent rational and finite-oracle checks against the actual v2 web core.
Run from any directory with Python 3.10+ and Node.js installed:
    python3 reproducibility/check_web_app.py
No third-party telemetry or Python dependencies are used. These are synthetic
verification checks, not a new experimental validation on PV plants.
"""
from fractions import Fraction as F
from itertools import product, permutations, combinations
from pathlib import Path
import json, subprocess, random, statistics
ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / 'docs' / 'certification.js'
A,R=F(1,10),F(95,100)
S=10**6
rng=random.Random(20261206)
cases=[]
def add(kind,args,expected): cases.append((kind,args,expected))
def qstr(q): return None if q is None else str(int(q*2*S))
def read(v): return None if v is None else F(v,S)
def median(a): return statistics.median(a)
def decision(x,q):
    if q is None:return 2
    return 0 if q<A else (1 if x>=R*q else 2)
def cert(x,p):
    if x is None:return {'label':-2,'L':None,'U':None,'possible':[],'lo':None,'hi':None}
    lo=median([F(0) if v is None else v for v in p]); highsorted=sorted(p,key=lambda v:(v is None,v or 0))
    n=len(p);m=n//2
    hi=highsorted[m] if n%2 else (None if None in highsorted[m-1:m+1] else (highsorted[m-1]+highsorted[m])/2)
    # Independent partition of the attainable median interval by the two rule boundaries.
    upper=hi if hi is not None else max(lo,A,x/R)+1
    pts=sorted({lo,upper,*[q for q in [A,x/R] if lo<=q<=upper]})
    samples=pts+[(a+b)/2 for a,b in zip(pts,pts[1:])]
    labels=sorted({decision(x,q) for q in samples})
    return {'label':labels[0] if len(labels)==1 else -1,'L':qstr(lo),'U':qstr(hi),'possible':labels,'lo':decision(x,lo),'hi':decision(x,hi)}
cert_count=0
for x in [0,94999,95000,500000,950000,2000000,None]:
    for n in range(1,5):
        for p in product([0,100000,1000000,None],repeat=n):
            c=cert(read(x),list(map(read,p)))
            add('cert',[x,list(p)],c);cert_count+=1
# exact edge cases and arbitrary decimal values, including large interface values
for _ in range(1500):
    n=rng.randint(1,64);x=rng.choice([None,0,95000,rng.randint(0,10**12)]);p=[rng.choice([None,0,100000,rng.randint(0,10**12)]) for i in range(n)]
    add('cert',[x,p],cert(read(x),list(map(read,p))));cert_count+=1
# Directly evaluate the emitted finite counterexamples for each unresolved case in Node.
# Guard: independent literal scan and exhaustive subset search for the offline event optimum.
def event_runs(t):
    if None in t:return None
    starts=[i for i,v in enumerate(t) if v==1 and (i==0 or t[i-1]==0)];out=[]
    for i in starts:
        j=i
        while j+1<len(t) and t[j+1]==1:j+=1
        out.append(list(range(i,j+1)))
    return out
for _ in range(1600):
    n=rng.randint(1,10);b=[rng.choice([-1,0,1]) for _ in range(n)];m=[rng.randrange(2) for _ in b];h=[rng.randrange(2) for _ in b];cap=rng.randrange(n+1);t=[rng.choice([0,1,None] if _%3==0 else [0,1]) for i in b]
    eligible=[i for i in range(n) if (b[i],m[i],h[i])==(0,1,1)];a=b.copy()
    for i in eligible[:cap]:a[i]=1
    ev=event_runs(t);opt=None
    if ev is not None:
        miss=[r for r in ev if not any(b[i]==1 for i in r)]
        opt=max((sum(any(i in subset for i in r) for r in miss) for k in range(min(cap,len(eligible))+1) for subset in combinations(eligible,k)),default=0)
    add('guard',[b,m,h,cap,t],{'a':a,'count':min(cap,len(eligible)),'maxGain':opt})
# Read frontier: independently enumerate every feasible subset for each matched budget.
for _ in range(500):
    n=rng.randint(2,7);m=rng.randint(1,min(4,n-1));missing=sorted(rng.sample(range(n),m));a=[None if i in missing else rng.choice([0,100000,500000,1000000]) for i in range(n)];v=[rng.choice([None,0,100000,500000,1000000,2000000]) for i in missing];cap=rng.randint(0,m);initial=[i for i,x in enumerate(a) if x is not None]
    def low(subset):
        p=a.copy()
        for k in subset:
            if v[k] is not None:p[missing[k]]=v[k]
        return sum(cert(read(p[i]),[read(p[j]) for j in range(n) if j!=i])['label']==2 for i in initial)
    expected=[max(low(subset) for subset in combinations(range(m),k)) for k in range(cap+1)]
    add('frontier',[a,v,cap],expected)
# Receiver: exact inclusive/strict times, state, and identity check.
for o in product([-1,0,1,2],repeat=2):
    for n in product([-1,0,1,2],repeat=2):
        for t,inc,ret in product([9999999,10000000,10000001],[False,True],[False,True]):
            d=10000000;losses=[i for i in range(2) if o[i]!=-1 and n[i]!=o[i]];ontime=t<=d if inc else t<d
            add('admit',[list(o),list(n),t,d,inc,ret],{'accepted':ret and ontime and not losses,'losses':losses,'ontime':ontime,'slack':str(d-t)})
bridge=r'''
const fs=require('fs'),P=require(process.argv[1]),input=JSON.parse(fs.readFileSync(0,'utf8'));
const v=x=>x===null?null:BigInt(x);const out=[];
for(const [kind,a,w] of input){let r;
 if(kind==='cert'){r=P.certificate(v(a[0]),a[1].map(v));const wit=P.witnesses(v(a[0]),a[1].map(v));if(r.label===-1&&(!wit||wit.lowClass===wit.highClass||wit.lowClass!==r.lo||wit.highClass!==r.hi||wit.low.some(x=>x===null)||wit.high.some(x=>x===null)))throw Error('finite witness failed');}
 else if(kind==='guard'){const g=P.guard(...a);r={a:g.a,count:g.count,maxGain:g.events===null?null:g.events.maxGain};if(g.base.issued!==g.final.issued||g.final.fp-g.base.fp>g.count||g.final.fn>g.base.fn)throw Error('guard invariant');if(g.events&&g.events.allocationLoss<0)throw Error('offline gap');}
 else if(kind==='frontier'){const f=P.frontier(a[0].map(v),a[1].map(v),a[2]);r=f.sortedRows.map(x=>x.low);}
 else if(kind==='admit'){const z=P.admit(a[0],a[1],v(a[2]),v(a[3]),a[4],a[5]);r={accepted:z.accepted,losses:z.losses,ontime:z.ontime,slack:z.slack};}
 out.push(r);
}
process.stdout.write(JSON.stringify(out,(_,v)=>typeof v==='bigint'?String(v):v));
'''
res=subprocess.run(['node','-e',bridge,str(CORE)],input=json.dumps(cases),capture_output=True,text=True)
if res.returncode: raise RuntimeError(res.stderr)
actual=json.loads(res.stdout)
assert len(actual)==len(cases)
counts={}
for (kind,args,want),got in zip(cases,actual):
    assert got==want,(kind,args,want,got)
    counts[kind]=counts.get(kind,0)+1
print(json.dumps({'status':'PASS','counts':counts,'total':sum(counts.values()),'scope':'Independent synthetic reference and finite subset oracle; not physical validation'},indent=2))

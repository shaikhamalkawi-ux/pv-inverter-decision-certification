from pathlib import Path
import argparse, hashlib, itertools, json, platform, sys, warnings
import numpy as np, pandas as pd
from replay import certificate, direct, label, leave_one_median
import shared
warnings.filterwarnings('ignore', category=RuntimeWarning)
ROOT=Path(__file__).resolve().parents[1]; STEP=300_000_000_000
LOCK='407052094efc8925b39f379e6bb6fd091f6052b555231d3a4b74766133ee9189'
MANIFEST='36828497c8bf124bcc589f9cf17ac363aeed996e7581b623089844f76dd725f2'
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
def h(s):return hashlib.sha256(s.encode('utf-8')).digest()

def load(data,out):
    assert sha(ROOT/'PROTOCOL.md')==LOCK
    mf=ROOT/'provenance/TARGETED_ACQUISITION_MANIFEST.json';assert sha(mf)==MANIFEST
    m=json.loads(mf.read_text());a=m['objects'][0];cols=a['projection']['source_header_fields'];assert len(cols)==41
    frames=[]; receipts=[]
    for r in a['projection']['parts']:
        p=data/r['name'];p=p if p.exists() else data/(r['name']+'.csv')
        assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256']
        assert list(pd.read_csv(p,compression='gzip',nrows=0))==cols
        d=pd.read_csv(p,compression='gzip',usecols=cols[:21],float_precision='round_trip');assert len(d)==r['rows']
        frames.append(d);receipts.append(dict(name=r['name'],bytes=r['bytes'],sha256=r['sha256'],rows=len(d),drive_id=r['drive_receipt']['drive']['id']))
    v=pd.concat(frames,ignore_index=True);assert len(v)==768948
    t=pd.DatetimeIndex(pd.to_datetime(v.pop('measured_on'))).as_unit('ns');assert t.is_unique and t.is_monotonic_increasing and (t.asi8%STEP==0).all()
    r=next(x for x in m['lock']['reused_receipts'] if x['name']=='9069_system_metadata.json');p=data/r['name'];assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'];md=json.loads(p.read_text());receipts.append(dict(name=p.name,bytes=r['bytes'],sha256=r['sha256'],rows=None,drive_id=r['drive_id']))
    x=v.to_numpy(float);train=(t.year>=2020)&(t.year<=2021);trainx=x[train];valid=np.isfinite(trainx)&(trainx>=0);sc=np.nanquantile(np.where(valid,trainx,np.nan),.99,axis=0,method='linear');assert (sc>0).all()
    entries=[]
    for j,c in enumerate(cols[1:21]):
        z=md['Metrics'][c];inv=md['Inverters'][f'Inverter {j}'];assert z['units']=='kW' and z['calc_scale']==1 and z['calc_offset']==0 and z['source_id'] is None and inv['num_strings']==272 and inv['modules_per_string']==19
        entries.append(dict(channel=c,source_ordinal=j+1,metric_id=z['metric_id'],source_id=z['source_id'],inventory_ordinal=j+1,strings=inv['num_strings'],modules_per_string=inv['modules_per_string'],declared_ac_kw=inv.get('AC capacity(kW)'),train_valid=int(valid[:,j].sum()),q99_kw=sc[j]))
    assert len(set(z['metric_id'] for z in entries))==20
    pd.DataFrame(entries).to_csv(out/'channel_scales.csv',index=False);pd.DataFrame(receipts).to_csv(out/'source_receipts.csv',index=False)
    idx=t.asi8//STEP;sel=(idx%12==0)&((t.year==2022)|((t.year==2023)&(t.month<=10)))
    return idx[sel],t.year.to_numpy()[sel],x[sel]/sc,dict(source_files=len(receipts),records=len(v),training_rows=int(train.sum()),scale_min=float(sc.min()),scale_max=float(sc.max()),whole_hours_2022=int((sel&(t.year==2022)).sum()),whole_hours_2023=int((sel&(t.year==2023)).sum()),first_timestamp=str(t[0]),last_timestamp=str(t[-1]))

def mask_plan(clocks,layout,seed,G,n):
    days,ix=np.unique(clocks//288,return_inverse=True);m=(n-1+1)//2;k=n-1-m
    targets=np.empty((len(days),G),int);vis=np.empty((len(days),G,m),int);req=np.empty((len(days),G,k),int);bad=np.empty((len(days),G),int);records=[]
    for d,day in enumerate(days):
        for g in range(G):
            t=min(range(n),key=lambda c:h(f'R27V1|target|{seed}|{layout}|{day}|{g}|{c}'));peers=[c for c in range(n) if c!=t];v=peers[:m];r=peers[m:];f=min(r,key=lambda c:h(f'R27V1|failure|{seed}|{layout}|{day}|{g}|{c}'));targets[d,g]=t;vis[d,g]=v;req[d,g]=r;bad[d,g]=r.index(f)
            records.append(dict(seed=seed,layout=layout,day=int(day),group=g,target=t,visible=';'.join(map(str,v)),requestable=';'.join(map(str,r)),stress_failed_channel=f))
    return targets[ix],vis[ix],req[ix],bad[ix],records

def schedule_t0(K,allc,optim,clock,B,m):
    N,G,Z=allc.shape;r=np.arange(N)[:,None];g=np.arange(G)[None,:];st=np.zeros_like(K);cap=np.minimum(B,K.sum(1));rot=(g-(clock[:,None]//12)%G)%G
    for j in range(B):
        live=(st<K)&(j<cap[:,None]);u=m-allc[r,g,st];mx=np.where(live,u,-1).max(1,keepdims=True);eligible=live&(u==mx);score=optim[r,g,st,1:min(B-j,Z-1)+1].max(-1);score=np.where(eligible,score,-np.inf);best=eligible&(score==score.max(1,keepdims=True));few=np.where(best,st,999).min(1,keepdims=True);best &= st==few;pick=np.argmin(np.where(best,rot,999),axis=1);a=np.flatnonzero(live.any(1));st[a,pick[a]]+=1
    assert np.array_equal(st.sum(1),cap) and (st<=K).all();return st

def scalar_schedule(i,K,allc,optim,clocks,B,m,policy):
    G=K.shape[1];s=[0]*G
    for j in range(min(B,int(K[i].sum()))):
        elig=[g for g in range(G) if s[g]<K[i,g]]
        def u(g):return m-int(allc[i,g,s[g]])
        if policy=='T0':best=max(map(u,elig));elig=[g for g in elig if u(g)==best]
        def score(g):
            if policy=='RR':return 0
            if policy=='U':return u(g)
            return float(optim[i,g,s[g],1:min(B-j,allc.shape[2]-1)+1].max())
        g=min(elig,key=lambda g:(-score(g),s[g],(g-(int(clocks[i])//12)%G)%G));s[g]+=1
    return s

def run_layout(clocks,years,x,seed,G,n,qa):
    layout=f'{G}x{n}';m=(n-1+1)//2;k=n-1-m;z=k+1
    tar,vis,req,failidx,maskrows=mask_plan(clocks,layout,seed,G,n)
    a=x.reshape(len(x),G,n);v=np.take_along_axis(a,vis,axis=2);valid=np.isfinite(a)&(a>=0);gate=(np.isfinite(v)&(v>=0)).all(2)&(np.median(v,axis=2)>=.1);take=gate.sum(1)>=2
    clocks=clocks[take];years=years[take];a=a[take];valid=valid[take];gate=gate[take];tar=tar[take];vis=vis[take];req=req[take];failidx=failidx[take];N=len(clocks)
    K=gate.astype(int)*k;complete=valid.all(2)&gate;knownn=complete.sum(1)*m;truthlow=np.zeros(N,int);preps=[];rall=np.arange(N);gg=np.arange(G)[None,:]
    for g in range(G):
        ids=np.flatnonzero(gate[:,g]);vals=a[ids,g,:];ok=valid[ids,g,:];rr=np.arange(len(ids));vt=tar[ids,g];vl=vis[ids,g];vr=req[ids,g];cm=complete[ids,g];mask=np.zeros(vals.shape,bool);mask[rr[:,None],vl]=True;base=np.where(mask,vals,np.nan);truth=np.full(vals.shape,-3,np.int8);truth[cm]=direct(vals[cm]);truthlow[ids]+=((truth==2)&mask).sum(1);assert (vl!=vt[:,None]).all() and (vr!=vt[:,None]).all();preps.append((g,ids,vals,ok,vt,vl,vr,cm,mask,base,truth,failidx[ids,g]))
    cohorts=[dict(seed=seed,layout=layout,year=y,clocks=int((years==y).sum()),eligible_groups=int(gate[years==y].sum()),initial_peers=int(gate[years==y].sum())*m,known_reference=int(knownn[years==y].sum()),true_low=int(truthlow[years==y].sum())) for y in (2022,2023)]
    led=[]
    for f in (0,1):
        shape=(N,G,z);allc=np.zeros(shape,int);low=np.zeros(shape,int);known=np.zeros(shape,int);klow=np.zeros(shape,int);failed=np.zeros(shape,int);optim=np.zeros(shape+(z,),float)
        for g,ids,vals,ok,vt,vl,vr,cm,mask,base,truth,fi in preps:
            rr=np.arange(len(ids));success=ok[rr[:,None],vr].copy()
            if f:success[rr,fi]=False
            vv=base.copy();prev=None;bad=None;fa=np.zeros(len(ids),int)
            for j in range(z):
                c=certificate(vv);assert np.array_equal(c,direct(vv));qa['direct_cells']+=c.size
                assert np.isnan(vv[rr,vt]).all();qa['permanent_target_checks']+=len(ids)
                cert=(c>=0)&mask;lc=(c==2)&mask;kc=cert&cm[:,None];lk=lc&cm[:,None];assert np.array_equal(c[kc],truth[kc]);qa['known_reference_agreements']+=int(kc.sum())
                if prev is not None:
                    pm=(prev>=0)&mask;assert np.array_equal(c[pm],prev[pm]);qa['monotonic_checks']+=int(pm.sum());assert np.array_equal(c[bad],prev[bad]);qa['failed_unchanged_cells']+=int(bad.sum())*n
                allc[ids,g,j]=cert.sum(1);low[ids,g,j]=lc.sum(1);known[ids,g,j]=kc.sum(1);klow[ids,g,j]=lk.sum(1);failed[ids,g,j]=fa
                hyp=np.where(np.isfinite(vv),vv,0.)
                for hh in range(1,k-j+1):
                    hyp[rr,vr[:,j+hh-1]]=np.inf;cp=(label(np.where(mask,vals,0.),leave_one_median(hyp))==2)&mask;gain=cp.sum(1)-lc.sum(1);assert (gain>=0).all();optim[ids,g,j,hh]=gain/hh
                prev=c.copy()
                if j<k:
                    bad=~success[:,j];col=vr[:,j];vv[rr[~bad],col[~bad]]=vals[rr[~bad],col[~bad]];fa+=bad
        shared.unresolved_n=gate.astype(int)*m
        dp=shared.dp_frontier(klow,K,6)
        for B in (3,6):
            cap=np.minimum(K.sum(1),B);bound=dp[rall,cap];en=np.full(N,-1,int)
            for ks in itertools.product(range(k+1),repeat=G):
                s=sum(ks)
                if s>B:continue
                eligible=(cap==s)&(K>=np.array(ks)[None,:]).all(1);vals=klow[:,np.arange(G),np.array(ks)].sum(1);en[eligible]=np.maximum(en[eligible],vals[eligible]);qa['exhaustive_allocations']+=int(eligible.sum())
            assert np.array_equal(en,bound);qa['frontier_checks']+=N
            for pol,orig in [('RR','round_robin'),('U','unresolved_first'),('O','optimistic_low'),('T0',None)]:
                st=shared.schedule(K,allc,low,optim,clocks,B,orig) if orig else schedule_t0(K,allc,optim,clocks,B,m)
                for i in range(0,N,31):assert np.array_equal(st[i],scalar_schedule(i,K,allc,optim,clocks,B,m,pol));qa['scalar_schedule_checks']+=1
                r=rall[:,None];lo=klow[r,gg,st].sum(1);al=known[r,gg,st].sum(1);ul=low[r,gg,st].sum(1)-lo;ua=allc[r,gg,st].sum(1)-al;fa=failed[r,gg,st].sum(1)
                assert np.array_equal(st.sum(1),cap);assert ((0<=lo)&(lo<=bound)&(bound<=truthlow)&(lo<=al)&(al<=knownn)&(ul<=ua)&(fa<=cap)).all();qa['budget_checks']+=N;qa['endpoint_checks']+=N
                led.append(pd.DataFrame(dict(seed=seed,layout=layout,clock=clocks,year=years,failure=f,cap=B,policy=pol,eligible_groups=gate.sum(1),known_reference=knownn,true_low=truthlow,attempts=cap,low=lo,all=al,unknown=ua,unknown_low=ul,failed=fa,bound=bound)))
    return pd.concat(led,ignore_index=True),cohorts,maskrows

QAK=['direct_cells','permanent_target_checks','known_reference_agreements','monotonic_checks','failed_unchanged_cells','exhaustive_allocations','frontier_checks','scalar_schedule_checks','budget_checks','endpoint_checks']
def main(data,out,seeds):
    out.mkdir(parents=True,exist_ok=True);clock,y,x,src=load(data,out);(out/'source_qa.json').write_text(json.dumps(src,indent=2)+'\n')
    for seed in seeds:
        qa={k:0 for k in QAK};co=[];masks=[];led=[]
        for G,n in [(4,5),(2,10)]:
            d,c,m=run_layout(clock,y,x,seed,G,n,qa);led.append(d);co+=c;masks+=m;print('completed',seed,G,n,len(d),flush=True)
        df=pd.concat(led,ignore_index=True);df.to_csv(out/f'seed{seed}_ledger.csv.gz',index=False,compression={'method':'gzip','compresslevel':1,'mtime':0});pd.DataFrame(co).to_csv(out/f'seed{seed}_cohort.csv',index=False);pd.DataFrame(masks).to_csv(out/f'seed{seed}_masks.csv',index=False);(out/f'seed{seed}_QA.json').write_text(json.dumps(qa,indent=2)+'\n')
    (out/'environment.json').write_text(json.dumps(dict(python=sys.version,numpy=np.__version__,pandas=pd.__version__,platform=platform.platform()),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--out',type=Path,default=ROOT/'results');p.add_argument('--seeds',nargs='+',type=int,default=list(range(8)));a=p.parse_args();main(a.data,a.out,a.seeds)

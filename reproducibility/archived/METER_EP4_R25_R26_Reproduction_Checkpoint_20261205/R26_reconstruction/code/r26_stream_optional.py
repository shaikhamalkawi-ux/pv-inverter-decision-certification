from pathlib import Path
import argparse,hashlib,json,zipfile,itertools,warnings
import numpy as np,pandas as pd
from source import source,ROOT,STEP,sha
from joint import read_np,lookup,EXPECTED,H
from replay import certificate,direct,leave_one_median,label
warnings.filterwarnings('ignore',category=RuntimeWarning)
BUDGETS=[0,3,6,12,18,'all']
POLICIES=['round_robin','unresolved_first','optimistic_low','oracle_source','oracle_high']+[f'tol_{t}' for t in range(11)]

def hashkey(s): return hashlib.sha256(s.encode()).digest()

def selected_windows(t,gs):
    # All scheduled whole-hour slots: choose window without any visibility/label access.
    maps={int(g):{} for g in gs}
    for j,(g,tid,start) in enumerate(zip(t['group'],t['target'],t['starts'])):
        key=hashkey(f'R25|{g}|{tid}|{start}'); m=maps[int(g)]
        for slot in range((-int(start))%12,H,12):
            clock=int(start)+slot
            if clock not in m or key<m[clock][0]:m[clock]=(key,j,slot)
    clocks=np.array(sorted(set().union(*(m.keys() for m in maps.values())))); w=np.full((len(clocks),len(gs)),-1,int); s=w.copy()
    for i,g in enumerate(gs):
        for clock,(_,j,slot) in maps[int(g)].items():
            ix=np.searchsorted(clocks,clock);w[ix,i]=j;s[ix,i]=slot
    return clocks,w,s

def dp_frontier(v,K,B):
    # v[N,G,stage], K[N,G]. exact attempts; negative sentinel for impossible.
    N,G,S=v.shape; dp=np.full((N,B+1),-10**8,dtype=int);dp[:,0]=0
    for g in range(G):
        nxt=np.full_like(dp,-10**8)
        for k in range(min(B,S-1)+1):
            val=np.where(K[:,g]>=k,v[:,g,k],-10**8)
            nxt[:,k:]=np.maximum(nxt[:,k:],dp[:,:B+1-k]+val[:,None])
        dp=nxt
    return dp

# Independent reconstruction of the tolerance policy from EP4 Supplement S16.
# Uses the verified R25 prefix-state calculations; not recovered original R26 code.
def schedule_tol(K,allc,optim,clocks,B,tolerance,initial_count):
    N,G,S=allc.shape
    st=np.zeros((N,G),int); row=np.arange(N); group=np.arange(G)[None,:]
    cap=np.minimum(K.sum(1),B); rotate=(group-(clocks[:,None]//12)%G)%G
    for j in range(B):
        eligible=(st<K)&(j<cap[:,None])
        live=eligible.any(1)
        if not live.any(): break
        unresolved=initial_count-allc[row[:,None],group,st]
        max_unresolved=np.where(eligible,unresolved,-999).max(1,keepdims=True)
        allowed=eligible & (unresolved>=max_unresolved-tolerance)
        remaining=min(B-j,S-1)
        opt=optim[row[:,None],group,st,1:remaining+1].max(-1)
        best=allowed & (opt==np.where(allowed,opt,-np.inf).max(1,keepdims=True))
        fewest=np.where(best,st,999).min(1,keepdims=True)
        best &= st==fewest
        pick=np.argmin(np.where(best,rotate,999),axis=1)
        assert allowed[row[live],pick[live]].all()
        st[row[live],pick[live]]+=1
    assert np.array_equal(st.sum(1),cap) and (st<=K).all()
    return st

def schedule(K,allc,low,optim,clocks,B,policy):
    # allc and low include unknown-reference certificates; no evaluator flags.
    N,G,S=allc.shape; st=np.zeros((N,G),int); row=np.arange(N); group=np.arange(G)[None,:]; cap=np.minimum(K.sum(1),B)
    # rotate order every recorded hour; deterministic tie-break independent of measurements
    rotate=(group-(clocks[:,None]//12)%G)%G
    for j in range(B):
        eligible=(st<K)&(j<cap[:,None]);
        if not eligible.any():break
        if policy=='round_robin': score=np.zeros_like(st,float)
        elif policy=='unresolved_first': score=allc[:,:,0]*0 # replaced below by fixed initial peer count minus current certificates
        else:
            # optimistic[N,G,stage,future] stores average hypothetical low gain
            remaining=min(B-j,S-1);score=optim[row[:,None],group,st,1:remaining+1].max(-1)
        if policy=='unresolved_first':score=unresolved_n-allc[row[:,None],group,st]
        # exact lexicographic priorities: max score, then min attempts, then clock rotation.
        score=np.where(eligible,score,-np.inf); best=eligible&(score==score.max(1,keepdims=True)); few=np.where(best,st,999);best &= st==few.min(1,keepdims=True); pick=np.argmin(np.where(best,rotate,999),axis=1); live=eligible.any(1);st[row[live],pick[live]]+=1
    assert np.array_equal(st.sum(1),cap) and (st<=K).all();return st

def main(data,parent):
    global unresolved_n
    assert not (ROOT/'results/stream_ledger.csv').exists(), 'Use a fresh work directory'
    assert sha(parent)==EXPECTED
    idx,p,_,groups,gs,_=source(data,None)
    with zipfile.ZipFile(parent) as z:t=read_np(z,'portable_sc2/r15a/work/7333_half_trace.npz')
    clocks,W,S=selected_windows(t,gs); rr,found=lookup(idx,clocks); safe=np.maximum(W,0); validw=W>=0; gate=validw&t['active'][safe,np.maximum(S,0)]
    # selected group activity is verified below before restricting competing clocks.
    qa=dict(source_hashes=50,selected_gate_checks=0,selected_truth_checks=0,certificate_agreements=0,direct_checks=0,monotonic_checks=0,failed_unchanged=0,oracle_dominance_checks=0,allocation_exhaustive_checks=0,budget_checks=0,permanent_target_checks=0)
    take=(gate.sum(1)>=2); cohort=pd.DataFrame({'clock':clocks,'scheduled_groups':validw.sum(1),'eligible_groups':gate.sum(1),'admitted':take});cohort['period']=pd.to_datetime(clocks*STEP).year;cohort.to_csv(ROOT/'results/clock_cohort.csv',index=False)
    clocks=clocks[take];W=W[take];S=S[take];rr=rr[take];found=found[take];gate=gate[take]; N,G=W.shape
    years=pd.to_datetime(clocks*STEP).year.to_numpy(); assert set(years)=={2022,2023}; assert (pd.to_datetime(clocks[years==2023]*STEP).month<=10).all()
    sizes=[int((groups==g).sum()) for g in gs]; maxk=max((n-1)//2 for n in sizes); Z=maxk+1
    K=np.zeros((N,G),int); unresolved_n=np.zeros_like(K); truthlow=np.zeros_like(K); knownn=np.zeros_like(K)
    results=[]; ledger=[]; alloc=[]; cohortrows=[]; prep=[]
    # Prepare independent group states at one physical clock. W is one distinct window per group.
    for gi,g in enumerate(gs):
        ids=np.flatnonzero(gate[:,gi]); cc=np.flatnonzero(groups==g); n=len(cc);w=W[ids,gi]; tid=t['target'][w];it=np.searchsorted(cc,tid);allidx=np.broadcast_to(np.arange(n),(len(ids),n)); peers=allidx[allidx!=it[:,None]].reshape(len(ids),n-1); m=(n-1+1)//2; il=peers[:,:m];ih=peers[:,m:];k=ih.shape[1]; row=np.arange(len(ids));a=p[np.ix_(rr[ids],cc)];valid=np.isfinite(a)&(a>=0);v=a[row[:,None],il];activity=found[ids]&np.isfinite(v).all(1)&(v>=0).all(1)&(np.median(v,axis=1)>=.1);assert activity.all(); qa['selected_gate_checks']+=len(ids)
        full=a[row[:,None],peers];q=np.median(full,axis=1);tar=a[row,it]; truth=found[ids]&np.isfinite(full).all(1)&(full>=0).all(1)&np.isfinite(tar)&(tar>=0)&(q>=.1); yy=np.where(truth,tar<.95*q,-1);assert np.array_equal(yy,t['y'][w,S[ids,gi]]);qa['selected_truth_checks']+=len(ids)
        complete=valid.all(1);actual=np.full(a.shape,-3,np.int8);actual[complete]=direct(a[complete]);mask=np.zeros(a.shape,bool);mask[row[:,None],il]=True;base=np.where(mask,a,np.nan);K[ids,gi]=k;unresolved_n[ids,gi]=m;knownn[ids,gi]=complete*m;truthlow[ids,gi]=((actual==2)&mask).sum(1)
        fails=np.array([min(range(k),key=lambda j:hashkey(f'R23|7333_half|{ti}|{st}|{cc[h[j]]}')) for ti,st,h in zip(tid,t['starts'][w],ih)])
        for y in (2022,2023):
            yy=years[ids]==y; cohortrows.append(dict(year=y,group=int(g),size=n,eligible_hours=int(yy.sum()),initial_peers=int(yy.sum())*m,known_reference=int(knownn[ids[yy],gi].sum()),true_low=int(truthlow[ids[yy],gi].sum()),requestable=int(yy.sum())*k))
        prep.append((gi,ids,a,valid,complete,actual,mask,base,it,ih,k,fails))
    pd.DataFrame(cohortrows).to_csv(ROOT/'results/group_cohort.csv',index=False)
    for nf in (0,1):
        shape=(N,G,Z); allc=np.zeros(shape,int);low=np.zeros(shape,int);known=np.zeros(shape,int);klow=np.zeros(shape,int);fail=np.zeros(shape,int);oh=np.zeros(shape,int);optim=np.zeros((N,G,Z,Z),float)
        for gi,ids,a,valid,complete,actual,mask,base,it,ih,k,fails in prep:
            r=np.arange(len(ids));success=valid[r[:,None],ih].copy()
            if nf:success[r,fails]=False
            for isoracle in (False,True):
                order=np.argsort(-np.where(success,a[r[:,None],ih],0),axis=1,kind='stable') if isoracle else np.broadcast_to(np.arange(k),(len(ids),k));v=base.copy();prev=None;bad=None;f=np.zeros(len(ids),int)
                for j in range(k+1):
                    c=certificate(v);cert=(c>=0)&mask;lc=(c==2)&mask;kc=cert&complete[:,None];lc_known=lc&complete[:,None];assert np.array_equal(c[kc],actual[kc]);qa['certificate_agreements']+=int(kc.sum());assert np.isnan(v[r,it]).all();qa['permanent_target_checks']+=len(ids)
                    sample=np.arange(0,len(ids),31);assert np.array_equal(c[sample],direct(v[sample]));qa['direct_checks']+=len(sample)*v.shape[1]
                    if prev is not None:
                        pm=(prev>=0)&mask;assert np.array_equal(c[pm],prev[pm]);qa['monotonic_checks']+=int(pm.sum());assert np.array_equal(c[bad],prev[bad]);qa['failed_unchanged']+=int(bad.sum())*v.shape[1]
                    if isoracle:
                        oh[ids,gi,j]=lc_known.sum(1);assert (oh[ids,gi,j]>=klow[ids,gi,j]).all();qa['oracle_dominance_checks']+=len(ids)
                    else:
                        allc[ids,gi,j]=cert.sum(1);low[ids,gi,j]=lc.sum(1);known[ids,gi,j]=kc.sum(1);klow[ids,gi,j]=lc_known.sum(1);fail[ids,gi,j]=f
                        # Hypothetical successful, arbitrarily large further replies, not actual values.
                        # Lower endpoint alone suffices to certify active-low; target never revealed.
                        hyp=np.where(np.isfinite(v),v,0.)
                        for h in range(1,k-j+1):
                            hyp[r,ih[:,j+h-1]]=np.inf; cp=(label(np.where(mask,a,0.),leave_one_median(hyp))==2)&mask
                            gain=cp.sum(1)-lc.sum(1);assert (gain>=0).all();optim[ids,gi,j,h]=gain/h
                    prev=c
                    if j<k:
                        q=order[:,j]; bad=~success[r,q]; col=ih[r,q];v[r[~bad],col[~bad]]=a[r[~bad],col[~bad]];f+=bad
                if isoracle:assert np.array_equal(oh[ids,gi,k],klow[ids,gi,k]);
        total=K.sum(1);Bmax=int(total.max());dp1=dp_frontier(klow,K,Bmax);dp2=dp_frontier(oh,K,Bmax);R=np.arange(N);assert (dp2[R,total]==klow[R[:,None],np.arange(G)[None,:],K].sum(1)).all()
        # Exhaustive oracle verification was executed in the exact R25 reproduction.
        for b in BUDGETS:
            B=Bmax if b=='all' else int(b);cap=np.minimum(total,B);oracle=dp2[R,cap];oracle_source=dp1[R,cap];assert (oracle>=oracle_source).all()
            for pol in POLICIES:
                if pol.startswith('oracle'):
                    v=oracle if pol=='oracle_high' else oracle_source; allv=np.full(N,-1);unknown=np.full(N,-1);unklow=np.full(N,-1);fa=np.full(N,-1); st=None
                else:
                    st=schedule_tol(K,allc,optim,clocks,B,int(pol.split('_')[1]),unresolved_n) if pol.startswith('tol_') else schedule(K,allc,low,optim,clocks,B,pol);g=np.arange(G)[None,:];r=R[:,None];v=klow[r,g,st].sum(1);allv=known[r,g,st].sum(1);unknown=allc[r,g,st].sum(1)-allv;unklow=low[r,g,st].sum(1)-v;fa=fail[r,g,st].sum(1);assert (v<=oracle_source).all();qa['budget_checks']+=N;qa['oracle_dominance_checks']+=N
                    if b=='all':assert np.array_equal(v,oracle)
                for y in (2022,2023):
                    sel=years==y; item=dict(year=y,failure=nf,cap=str(b),policy=pol,clocks=int(sel.sum()),groups=int(gate[sel].sum()),initial_peers=int(unresolved_n[sel].sum()),known_reference=int(knownn[sel].sum()),true_low=int(truthlow[sel].sum()),attempts=int(cap[sel].sum()),certified_low=int(v[sel].sum()),certified_known=int(allv[sel].sum()) if st is not None else -1,unknown_certified=int(unknown[sel].sum()) if st is not None else -1,unknown_low=int(unklow[sel].sum()) if st is not None else -1,failed_attempts=int(fa[sel].sum()) if st is not None else -1);results.append(item)
                if st is not None:
                    for gi,g in enumerate(gs):
                        for y in (2022,2023):
                            sel=years==y;alloc.append(dict(year=y,failure=nf,cap=str(b),policy=pol,group=int(g),attempts=int(st[sel,gi].sum()),certified_low=int(klow[R[sel],gi,st[sel,gi]].sum())))
                # per-clock endpoint ledger; oracle columns unavailable intentionally -1.
                ledger.append(pd.DataFrame(dict(clock=clocks,year=years,failure=nf,cap=str(b),policy=pol,eligible_groups=gate.sum(1),known_reference=knownn.sum(1),true_low=truthlow.sum(1),attempts=cap,low=v,all=allv,unknown=unknown,unknown_low=unklow,failed=fa)))
                block=ledger.pop(); block.to_csv(ROOT/'results/stream_ledger.csv',mode='a',header=not (ROOT/'results/stream_ledger.csv').exists(),index=False)
        print('failure',nf,'complete',flush=True)
    df=pd.DataFrame(results);df['low_coverage']=df.certified_low/df.true_low;df['all_coverage']=np.where(df.certified_known>=0,df.certified_known/df.known_reference,np.nan);df.to_csv(ROOT/'results/shared_summary.csv',index=False);pd.DataFrame(alloc).to_csv(ROOT/'results/allocation_by_group.csv',index=False);(ROOT/'results/QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(df[(df.year==2023)&(df.cap.isin(['3','6','12','18']))][['failure','cap','policy','attempts','certified_low','low_coverage','all_coverage']].to_string(index=False));print(qa,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);a=p.parse_args();main(a.data,a.parent)

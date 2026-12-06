from pathlib import Path
import hashlib, json, argparse
import numpy as np, pandas as pd
from source import source, ROOT, STEP
A=.1; R=.95

def label(x,q):
    return np.where(q<A,0,np.where(x<R*q,2,1)).astype(np.int8)

def leave_one_median(v):
    order=np.argsort(v,axis=1,kind='stable'); s=np.take_along_axis(v,order,axis=1)
    rank=np.argsort(order,axis=1); n=v.shape[1]; k=(n-2)//2; l=(n-1)//2
    lo=np.take_along_axis(s,k+(rank<=k),axis=1); hi=np.take_along_axis(s,l+(rank<=l),axis=1)
    return (lo+hi)/2 if k!=l else lo

def certificate(v):
    obs=np.isfinite(v); x=np.where(obs,v,0)
    l=label(x,leave_one_median(np.where(obs,v,0)))
    u=label(x,leave_one_median(np.where(obs,v,np.inf)))
    assert (l<=u).all()
    return np.where(obs,np.where(l==u,l,-1),-2).astype(np.int8)

def direct(v):
    out=[]
    for i in range(v.shape[1]):
        w=v[:,np.arange(v.shape[1])!=i]; obs=np.isfinite(v[:,i]); x=np.where(obs,v[:,i],0)
        lo=label(x,np.median(np.where(np.isfinite(w),w,0),axis=1));hi=label(x,np.median(np.where(np.isfinite(w),w,np.inf),axis=1))
        out.append(np.where(obs,np.where(lo==hi,lo,-1),-2))
    return np.column_stack(out)

def day_orders(days,g,n,pattern):
    unique,ix=np.unique(days,return_inverse=True)
    orders=[]
    for day in unique:
        digest=lambda j:hashlib.sha256(f'R21|{int(day)}|{int(g)}|{j}'.encode()).digest()
        if pattern=='clustered':
            rot=int.from_bytes(digest('rotation')[:8],'big')%n; order=(np.arange(n)+rot)%n
        else: order=sorted(range(n),key=lambda j:digest(j))
        orders.append(order)
    return np.array(orders,dtype=int)[ix]

def main(data):
    idx,p,_,groups,gs,med=source(data,None); gi=np.searchsorted(gs,groups)
    valid=np.isfinite(p)&(p>=0); active=np.isfinite(med)&(med>=A);other=active.sum(1)[:,None]-active
    ts=pd.DatetimeIndex(pd.to_datetime(idx*STEP));period=np.where(ts.year==2022,1,np.where((ts.year==2023)&(ts.month<=10),2,0)); names={1:'2022',2:'2023_Jan_Oct'}
    rows=[]; caprows=[]; cohorts=[]; qa={'source_parts':50,'direct_rank_cells':0,'known_truth_checks':0,'nested_certificate_checks':0,'fully_revealed_cells':0,'group_stop_checks':0,'cohort_group_snapshots':0}
    for g in range(len(gs)):
        cc=np.flatnonzero(gi==g);n=len(cc)
        rr=np.flatnonzero((period>0)&(other[:,g]>=3)&valid[:,cc].all(1)&(idx%12==0)); a=p[np.ix_(rr,cc)]; truth=label(a,leave_one_median(a)); assert np.array_equal(truth,direct(a));days=idx[rr]//288; qa['cohort_group_snapshots']+=len(rr)
        for y in names: cohorts.append(dict(period=names[y],group=g,size=n,group_snapshots=int((period[rr]==y).sum())))
        for pattern in ['clustered','dispersed']:
            order=day_orders(days,g,n,pattern)
            for k in [1,2,5,n//2]:
                hidden=np.sort(order[:,:k],axis=1); orig=np.ones(a.shape,bool); orig[np.arange(len(a))[:,None],hidden]=False
                for mode in ['forward','reverse']:
                    h=hidden if mode=='forward' else hidden[:,::-1]; v=np.where(orig,a,np.nan); n_orig=n-k; prior=np.zeros_like(orig); stop=np.full(len(a),-1,int); counts=[]; lows=[]; errors=[]
                    for j in range(k+1):
                        c=certificate(v);known=(c>=0)&orig
                        assert not (prior&~known).any();qa['nested_certificate_checks']+=int(orig.sum()) if j else 0
                        assert np.array_equal(c[known],truth[known]);qa['known_truth_checks']+=int(known.sum())
                        sample=np.arange(0,len(v),97); assert np.array_equal(c[sample],direct(v[sample])); qa['direct_rank_cells']+=len(sample)*n
                        allcert=known.sum(1)==n_orig;new=(stop<0)&allcert;stop[new]=j
                        counts.append(known.sum(1));lows.append(((c==2)&orig).sum(1));errors.append(((c!=truth)&known).sum(1));prior=known
                        if j<k: v[np.arange(len(a)),h[:,j]]=a[np.arange(len(a)),h[:,j]]
                    assert (stop>=0).all() and (stop<=k).all();assert np.array_equal(c,truth);qa['fully_revealed_cells']+=a.size;qa['group_stop_checks']+=len(a)
                    count=np.stack(counts,axis=1);low=np.stack(lows,axis=1);error=np.stack(errors,axis=1)
                    assert np.array_equal(stop,np.argmax(count==n_orig,axis=1))
                    scenario='half' if k==n//2 else str(k)
                    for y in names:
                        sel=period[rr]==y; N=int(sel.sum()); ss=stop[sel]; row=dict(period=names[y],group=g,group_size=n,mask=pattern,scenario=scenario,missing=k,order=mode,group_snapshots=N,measured_targets=N*n_orig,full_requests=N*k,requests=int(ss.sum()),groups_zero_requests=int((ss==0).sum()),groups_full_requests=int((ss==k).sum()),initial_certified=int(count[sel,0].sum()),initial_low_certified=int(low[sel,0].sum()),true_low=int(((truth[sel]==2)&orig[sel]).sum()),certificate_disagreements=int(error[sel].sum()))
                        for j in range(12):row[f'stop_{j}']=int((ss==j).sum())
                        rows.append(row)
                        for cap in [0,1,2,3]:
                            b=min(cap,k); caprows.append(dict(period=names[y],group=g,mask=pattern,scenario=scenario,order=mode,cap=cap,group_snapshots=N,measured_targets=N*n_orig,certified=int(count[sel,b].sum()),certified_low=int(low[sel,b].sum()),true_low=row['true_low'],resolved_groups=int((ss<=b).sum()),requests=int(np.minimum(ss,b).sum()),full_requests=N*k,disagreements=int(error[sel,b].sum())))
        print('group',g,'n',n,'rows',len(rr),flush=True)
    df=pd.DataFrame(rows); cap=pd.DataFrame(caprows); co=pd.DataFrame(cohorts);co.to_csv(ROOT/'results/cohorts.csv',index=False)
    assert co.groupby('period').group_snapshots.sum().to_dict()=={'2022':15558,'2023_Jan_Oct':10698}
    df.to_csv(ROOT/'results/by_group.csv',index=False);cap.to_csv(ROOT/'results/caps_by_group.csv',index=False)
    s=df.drop(columns=['group','group_size','missing']).groupby(['period','mask','scenario','order'],as_index=False).sum(numeric_only=True);s['saved_requests']=s.full_requests-s.requests;s['saving_fraction']=s.saved_requests/s.full_requests;s['initial_coverage']=s.initial_certified/s.measured_targets;s['groups_zero_fraction']=s.groups_zero_requests/s.group_snapshots;s['groups_full_fraction']=s.groups_full_requests/s.group_snapshots
    for q in [.5,.9]:s[f'p{int(100*q)}_requests']=np.argmax(s[[f'stop_{j}' for j in range(12)]].to_numpy().cumsum(1)>=q*s.group_snapshots.to_numpy()[:,None],axis=1)
    s.to_csv(ROOT/'results/summary.csv',index=False);c=cap.drop(columns='group').groupby(['period','mask','scenario','order','cap'],as_index=False).sum(numeric_only=True);c['coverage']=c.certified/c.measured_targets;c['low_coverage']=c.certified_low/c.true_low;c['group_resolution']=c.resolved_groups/c.group_snapshots;c.to_csv(ROOT/'results/caps_summary.csv',index=False)
    (ROOT/'results/QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(s[(s.period=='2023_Jan_Oct')&(s.order=='forward')][['mask','scenario','full_requests','requests','saving_fraction','initial_coverage','groups_zero_fraction','groups_full_fraction','p50_requests','p90_requests']].to_string(index=False));print(qa)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);main(p.parse_args().data)

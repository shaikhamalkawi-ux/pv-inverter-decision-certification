from pathlib import Path
import argparse,hashlib,json,warnings
import numpy as np,pandas as pd
from source import source,ROOT,STEP,sha
from replay import label,certificate,direct,leave_one_median,day_orders
warnings.filterwarnings('ignore',category=RuntimeWarning)

def load9069(data):
    mpath=ROOT/'provenance/TARGETED_ACQUISITION_MANIFEST.json'
    assert sha(mpath)=='36828497c8bf124bcc589f9cf17ac363aeed996e7581b623089844f76dd725f2'
    m=json.loads(mpath.read_text());a=m['objects'][0];cols=a['projection']['source_header_fields'][:6];frames=[];audit=[]
    for r in a['projection']['parts']:
        f=data/r['name'];f=f if f.exists() else data/(r['name']+'.csv')
        assert f.stat().st_size==r['bytes'] and sha(f)==r['sha256']
        v=pd.read_csv(f,compression='gzip',usecols=cols,float_precision='round_trip');assert len(v)==r['rows'];frames.append(v)
        audit.append(dict(name=r['name'],sha256=r['sha256'],rows=len(v),drive_id=r['drive_receipt']['drive']['id']))
    v=pd.concat(frames,ignore_index=True);assert len(v)==768948 and list(v)==cols
    meta=next(x for x in m['lock']['reused_receipts'] if x['name']=='9069_system_metadata.json');f=data/meta['name'];assert f.stat().st_size==meta['bytes'] and sha(f)==meta['sha256'];md=json.loads(f.read_text());audit.append(dict(name=f.name,sha256=meta['sha256'],rows=None,drive_id=meta['drive_id']))
    for i,c in enumerate(cols[1:]):
        r=md['Metrics'][c];assert md['Inverters'][f'Inverter {i}']['AC capacity(kW)']==825 and r['units']=='kW' and r['calc_scale']==1 and r['calc_offset']==0
    ts=pd.DatetimeIndex(pd.to_datetime(v.pop('measured_on'))).as_unit('ns');assert ts.is_unique and ts.is_monotonic_increasing and (ts.asi8%STEP==0).all()
    pd.DataFrame(audit).to_csv(ROOT/'results/9069_source_parts.csv',index=False)
    return ts.asi8//STEP,v.to_numpy(float)/825.

def simulate(site,g,a,idx,period,strata,rows,qa):
    n=a.shape[1]; N=len(a);days=idx//288
    truth=label(a,leave_one_median(a));assert np.array_equal(truth,direct(a));qa['reference_cells']+=a.size
    for pattern in ['clustered','dispersed']:
        order=day_orders(days,g,n,pattern)
        for k in sorted(set([1,n//2])):
            hidden=np.sort(order[:,:k],axis=1);orig=np.ones(a.shape,bool);orig[np.arange(N)[:,None],hidden]=False
            unique,ix=np.unique(days,return_inverse=True);fo=np.array([sorted(range(n),key=lambda j:hashlib.sha256(f'R22|{site}|{g}|{d}|{j}'.encode()).digest()) for d in unique]);ranks=np.argsort(fo,axis=1)[ix];failorder=np.argsort(np.take_along_axis(ranks,hidden,axis=1),axis=1)
            for nf in range(min(2,k)+1):
                failed=np.zeros((N,k),bool);failed[np.arange(N)[:,None],failorder[:,:nf]]=True
                v=np.where(orig,a,np.nan);prev=None;stop=np.full(N,k,int);counts=[];lows=[];fails=[];codes=[];nr=n-k
                for j in range(k+1):
                    c=certificate(v);known=(c>=0)&orig
                    assert np.array_equal(c[known],truth[known]);qa['reference_agreements']+=int(known.sum())
                    si=np.arange(N) if site=='9069' else np.arange(0,N,53)
                    assert np.array_equal(c[si],direct(v[si]));qa['independent_direct_cells']+=len(si)*n
                    if j:
                        assert np.array_equal(c[(prev>=0)&orig],prev[(prev>=0)&orig]);qa['monotonic_cells']+=int(orig.sum())
                        assert np.array_equal(c[failed[:,j-1]],prev[failed[:,j-1]]);qa['failed_state_cells']+=int(failed[:,j-1].sum())*n
                    # First resolution, or all attempts. If never resolved, stop remains k.
                    stop=np.where((known.sum(1)==nr)&(stop==k),j,stop)
                    counts.append(known.sum(1));lows.append(((c==2)&orig).sum(1));fails.append(failed[:,:j].sum(1));codes.append(c.copy());prev=c
                    if j<k:
                        ok=~failed[:,j];v[np.flatnonzero(ok),hidden[ok,j]]=a[np.flatnonzero(ok),hidden[ok,j]]
                count=np.stack(counts,1);low=np.stack(lows,1);fc=np.stack(fails,1)
                got=np.stack(codes,1)[np.arange(N),stop];assert np.array_equal(got[orig],c[orig]);qa['stop_endpoint_cells']+=int(orig.sum())
                assert np.array_equal(stop,np.where((count==nr).any(1),np.argmax(count==nr,axis=1),k));qa['stop_checks']+=N
                for period_name in np.unique(period):
                    for stratum,sm in strata.items():
                        sel=(period==period_name)&sm;ids=np.flatnonzero(sel);nn=len(ids)
                        if not nn:continue
                        true_low=int(((truth[ids]==2)&orig[ids]).sum())
                        for cap in [0,1,2,3,'all']:
                            b=k if cap=='all' else min(k,cap);jj=np.minimum(stop[ids],b);attempt=int(jj.sum());failure=int(fc[ids,jj].sum());success=attempt-failure
                            assert 0<=success<=attempt<=nn*b
                            cc=count[ids,jj];ll=low[ids,jj]
                            rows.append(dict(site=site,period=period_name,stratum=stratum,group=g,n=n,mask=pattern,missing='one' if k==1 else 'half',hidden=k,failed_channels=nf,cap=str(cap),group_hours=nn,targets=nn*nr,true_low=true_low,attempts=attempt,failed_attempts=failure,successful_reads=success,full_attempts=nn*b,certified=int(cc.sum()),certified_low=int(ll.sum()),resolved_groups=int((cc==nr).sum()),disagreements=0))
    print(site,g,N,'complete',flush=True)

def main(data):
    rows=[];qa={k:0 for k in ['reference_cells','reference_agreements','independent_direct_cells','monotonic_cells','failed_state_cells','stop_endpoint_cells','stop_checks']}
    idx,p,_,groups,gs,med=source(data,None);gi=np.searchsorted(gs,groups);valid=np.isfinite(p)&(p>=0);active=np.isfinite(med)&(med>=.1);other=active.sum(1)[:,None]-active;ts=pd.DatetimeIndex(pd.to_datetime(idx*STEP));per=np.where(ts.year==2022,'2022',np.where((ts.year==2023)&(ts.month<=10),'2023_Jan_Oct','excluded'))
    for g in range(len(gs)):
        cc=np.flatnonzero(gi==g);rr=np.flatnonzero((per!='excluded')&(other[:,g]>=3)&valid[:,cc].all(1)&(idx%12==0));simulate('7333',g,p[np.ix_(rr,cc)],idx[rr],per[rr],{'eligible':np.ones(len(rr),bool)},rows,qa)
    idx,p=load9069(data);ts=pd.DatetimeIndex(pd.to_datetime(idx*STEP));per=np.where(ts.year==2022,'2022',np.where(ts.year==2023,'2023','excluded'));rr=np.flatnonzero((per!='excluded')&np.isfinite(p).all(1)&(p>=0).all(1)&(idx%12==0));a=p[rr];simulate('9069',0,a,idx[rr],per[rr],{'all':np.ones(len(rr),bool),'active':np.median(a,axis=1)>=.1},rows,qa)
    df=pd.DataFrame(rows);df.to_csv(ROOT/'results/by_group.csv',index=False);s=df.drop(columns=['group','n','hidden']).groupby(['site','period','stratum','mask','missing','failed_channels','cap'],as_index=False).sum(numeric_only=True);s['coverage']=s.certified/s.targets;s['low_coverage']=s.certified_low/s.true_low.replace(0,np.nan);s['group_resolution']=s.resolved_groups/s.group_hours;s['savings']=1-s.attempts/s.full_attempts.replace(0,np.nan);s.to_csv(ROOT/'results/summary.csv',index=False);(ROOT/'results/QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(qa)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);main(p.parse_args().data)

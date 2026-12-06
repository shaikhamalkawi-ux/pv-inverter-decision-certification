from pathlib import Path
import argparse, hashlib, io, json, zipfile, warnings
import numpy as np, pandas as pd
from source import source, ROOT, STEP, sha
from cross_system import load9069
from replay import label, certificate, direct, leave_one_median
warnings.filterwarnings('ignore',category=RuntimeWarning)
EXPECTED='c1b72d353f3697889629110a44aec6b7c163d5b7baf51617036386eca8315dea'
H=288

def read_np(z,n):
    with np.load(io.BytesIO(z.read(n)),allow_pickle=False) as f: return {k:f[k] for k in f.files}

def lookup(idx,q):
    r=np.minimum(np.searchsorted(idx,q),len(idx)-1);return r,idx[r]==q

def eval_episodes(y,a):
    out={}
    for duration in [1,12]:
        ns=hits=0
        for i in range(len(y)):
            low=y[i]==1
            d=np.diff(np.r_[False,low,False].astype(np.int8))
            for s,e in zip(np.flatnonzero(d==1),np.flatnonzero(d==-1)):
                if e-s>=duration:ns+=1;hits+=int((a[i,s:e]==1).any())
        out.update({f'events_ge{duration*5}':ns,f'detected_ge{duration*5}':hits})
    return out

def main(data,parent):
    assert sha(parent)==EXPECTED
    idx,p,_,groups,gs,med=source(data,None)
    idx9,p9=load9069(data); groups9=np.zeros(p9.shape[1],int)
    rows=[]; ar=[]; qa=dict(source_hashes=61,truth_parity_cells=0,active_parity_cells=0,alert_preservation_slots=0,reference_alert_protection_slots=0,certificate_agreements=0,direct_cells=0,monotonic_cells=0,stop_endpoint_cells=0,failed_unchanged_cells=0)
    with zipfile.ZipFile(parent) as z:
      for tag,ix,powr,grp in [('7333_full',idx,p,groups),('7333_half',idx,p,groups),('9069_full',idx9,p9,groups9)]:
        pre='portable_sc2/r15a/work/' if tag.startswith('7333') else 'inputs/'
        t=read_np(z,pre+tag+'_trace.npz');e=read_np(z,pre+tag+'_event_actions.npz');a=dict(zip(e['names'],e['actions'])); ref=a['event_reference'];guard=a['event_guard_peer_1']; extra=(guard==1)&(ref!=1)
        assert not ((ref==1)&(guard!=1)).any() and (extra.sum(1)<=1).all();qa['reference_alert_protection_slots']+=int((ref==1).sum())
        for per in (1,3):
          s=t['period']==per; y=t['y'][s]; g=guard[s]; rr=ref[s]; add=extra[s]; ar.append(dict(scenario=tag,period=per,windows=int(s.sum()),slots=y.size,reference_alerts=int((rr==1).sum()),guard_alerts=int((g==1).sum()),extra=int(add.sum()),extra_true=int((add&(y==1)).sum()),extra_false=int((add&(y==0)).sum()),extra_unknown=int((add&(y<0)).sum()),**eval_episodes(y,g)));qa['alert_preservation_slots']+=y.size
        for tid in np.unique(t['target']):
          w=np.flatnonzero(t['target']==tid); gg=grp[tid]; assert (t['group'][w]==gg).all(); peers=np.flatnonzero((grp==gg)&(np.arange(len(grp))!=tid));vis=peers if tag.endswith('full') else peers[:(len(peers)+1)//2]; hid=np.setdiff1d(peers,vis); cc=np.sort(np.r_[tid,peers]); il=np.searchsorted(cc,vis); ih=np.searchsorted(cc,hid); it=np.searchsorted(cc,tid)
          clocks=t['starts'][w,None]+np.arange(H); r,found=lookup(ix,clocks); v=powr[r[...,None],vis]; q=np.median(v,axis=-1); active=found&np.isfinite(v).all(-1)&(v>=0).all(-1)&(q>=.1)
          allp=powr[r[...,None],peers]; fq=np.median(allp,axis=-1); tar=powr[r,tid]; truth=found&np.isfinite(allp).all(-1)&(allp>=0).all(-1)&np.isfinite(tar)&(tar>=0)&(fq>=.1);Y=np.where(truth,tar<.95*fq,-1).astype(np.int8)
          assert np.array_equal(active,t['active'][w]),(tag,tid,'activity')
          assert np.array_equal(Y,t['y'][w]),(tag,tid,'truth',int((Y!=t['y'][w]).sum()))
          qa['truth_parity_cells']+=Y.size;qa['active_parity_cells']+=Y.size
          wi,si=np.nonzero(active&(clocks%12==0)); N=len(wi)
          if N==0:continue
          original=powr[r[wi,si,None],cc]; valid=np.isfinite(original)&(original>=0); complete=valid.all(1); cleaned=np.where(valid,original,np.nan); truth_peer=direct(cleaned[complete]); actual=np.full(original.shape,-3,np.int8);actual[complete]=truth_peer
          base=np.full(original.shape,np.nan);base[:,il]=original[:,il];mask=np.zeros(original.shape,bool);mask[:,il]=True;assert np.isfinite(base[:,il]).all() and np.isnan(base[:,it]).all(); sel_period=t['period'][w[wi]]; at=guard[w[wi],si];tar_y=Y[wi,si]
          for nf in range(min(1,len(hid))+1):
            chosen=np.full(N,-1,int)
            if nf:
                for j,wi0 in enumerate(wi): chosen[j]=min(range(len(hid)),key=lambda h:hashlib.sha256(f'R23|{tag}|{tid}|{t["starts"][w[wi0]]}|{hid[h]}'.encode()).digest())
            v=base.copy(); k=len(hid); stop=np.full(N,k,int); prev=None; certs=[]; failure=[]; fail=np.zeros(N,int)
            for stage in range(k+1):
              c=certificate(v);known=(c>=0)&mask; assert not known[:,it].any(); assert np.isnan(v[:,it]).all(); assert np.array_equal(c[known&complete[:,None]],actual[known&complete[:,None]]);qa['certificate_agreements']+=int((known&complete[:,None]).sum())
              test=np.arange(N) if tag=='9069_full' else np.arange(0,N,53);assert np.array_equal(c[test],direct(v[test]));qa['direct_cells']+=len(test)*len(cc)
              if prev is not None:
                  m=(prev>=0)&mask;assert np.array_equal(c[m],prev[m]);qa['monotonic_cells']+=int(m.sum());assert np.array_equal(c[bad],prev[bad]);qa['failed_unchanged_cells']+=int(bad.sum())*len(cc)
              stop=np.where((known.sum(1)==len(il))&(stop==k),stage,stop);certs.append(c.copy());failure.append(fail.copy());prev=c
              if stage<k:
                  bad=(chosen==stage)|~valid[:,ih[stage]];fail+=bad;v[~bad,ih[stage]]=original[~bad,ih[stage]]
            C=np.stack(certs,1);F=np.stack(failure,1)
            for cap in [0,1,3,'all']:
              b=k if cap=='all' else min(k,cap); st=np.minimum(stop,b); c=C[np.arange(N),st]; full=C[:,b]; assert np.array_equal(c[:,il],full[:,il]);qa['stop_endpoint_cells']+=N*len(il); known=(c>=0)&mask; failures=F[np.arange(N),st]; l=(actual==2)&mask
              for per in (1,3):
                s=sel_period==per; n=int(s.sum()); km=known[s]&complete[s,None]; low=(c[s]==2)&mask[s]; ll=l[s];co=complete[s]; ss=st[s];aa=at[s]; rows.append(dict(scenario=tag,period=per,group=int(gg),target=int(tid),failure_stress=nf,cap=str(cap),hours=n,initial_peers=n*len(il),known_reference_peers=int(co.sum())*len(il),certified=int(known[s].sum()),certified_known=int(km.sum()),certified_unknown=int((known[s]&~co[:,None]).sum()),true_low=int(ll.sum()),certified_low_known=int((low&co[:,None]).sum()),attempts=int(ss.sum()),failed_attempts=int(failures[s].sum()),full_attempts=n*b,full_failed_attempts=int(F[s,b].sum()),resolved_groups=int((known[s].sum(1)==len(il)).sum()),target_alert_hours=int((aa==1).sum()),target_alert_and_certified_peer=int(((aa==1)&known[s].any(1)).sum()),target_alert_and_certified_low_peer=int(((aa==1)&low.any(1)).sum()),target_low_alert_hours=int(((aa==1)&(tar_y[s]==1)).sum()),disagreements=0))
        print(tag,'done',flush=True)
    d=pd.DataFrame(rows);d.to_csv(ROOT/'results/by_target.csv',index=False);s=d.drop(columns=['group','target']).groupby(['scenario','period','failure_stress','cap'],as_index=False).sum(numeric_only=True);s['coverage_known']=s.certified_known/s.known_reference_peers;s['low_coverage']=s.certified_low_known/s.true_low.replace(0,np.nan);s['request_savings']=1-s.attempts/s.full_attempts.replace(0,np.nan);s['coverage_all']=s.certified/s.initial_peers;s.to_csv(ROOT/'results/joint_summary.csv',index=False);pd.DataFrame(ar).to_csv(ROOT/'results/alert_summary.csv',index=False);(ROOT/'results/QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(s.to_string(index=False));print(qa)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);a=p.parse_args();main(a.data,a.parent)

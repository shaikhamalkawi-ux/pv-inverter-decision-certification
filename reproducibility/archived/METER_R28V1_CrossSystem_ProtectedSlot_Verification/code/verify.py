"""Independent readback checks: no calls to policy, median or simulation routines."""
from pathlib import Path
import json,re
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'results'
s=pd.read_csv(out/'summary_all.csv');assert len(s)==72 and not s.duplicated(['layout','year','B','regime']).any()
qa=dict(ledger_files=0,aggregate_comparisons=0,aggregate_fields=0,all_identity_cells=0,baseline_certificates=0,known_reference_label_checks=0,slot_cases=0,reserved_request_checks=0,blocked_status_checks=0,permanent_target_checks=0,virtual_slot_checks=0,initial_identity_checks=0,monotonic_identity_checks=0)
for f in sorted(out.glob('*_B*_R*.npz')):
    tag,b,reg=re.fullmatch(r'(.+)_B(\d+)_R(\d+)\.npz',f.name).groups();b,reg=int(b),int(reg)
    with np.load(f,allow_pickle=False) as q:d={k:q[k] for k in q.files}
    N=len(d['clock']);m=d['mask'];t=d['truth'];r=d['ref_label'];h=d['shadow_label'];a=d['actual_label'];rg=d['ref_group'];rc=d['ref_channel'];rs=d['ref_status'];ag=d['actual_group'];ac=d['actual_channel'];ast=d['actual_status'];rel=d['released'];bon=d['bonus'];sizes=d['group_sizes'];gate=d['gate'];cap=d['cap'];tar=d['target'];day=d['clock']//288
    assert r.shape==a.shape==h.shape==(N,b+1,int(sizes.sum())) and rg.shape==ag.shape==(N,b)
    assert np.all(np.diff(d['clock'])>0) and np.all(d['clock']%12==0) and np.all(gate.sum(1)>=2)
    assert np.array_equal(r,h) and np.array_equal(r[r>=0],a[r>=0]);assert np.array_equal(r[:,0],a[:,0]);assert np.all(r[~np.broadcast_to(m[:,None,:],r.shape)]==-2) and np.all(a[~np.broadcast_to(m[:,None,:],a.shape)]==-2)
    qa['all_identity_cells']+=r.size;qa['baseline_certificates']+=int((r>=0).sum());qa['initial_identity_checks']+=int(m.sum())
    for z in (r,a):
        known=(t[:,None,:]>=0)&(z>=0);assert (z[known]==np.broadcast_to(t[:,None,:],z.shape)[known]).all();qa['known_reference_label_checks']+=int(known.sum());old=z[:,:-1];new=z[:,1:];assert np.array_equal(old[old>=0],new[old>=0]);qa['monotonic_identity_checks']+=int((old>=0).sum())
    reserved=(rg>=0)&~rel;assert np.array_equal(rg[reserved],ag[reserved]) and np.array_equal(rc[reserved],ac[reserved]) and np.array_equal(rs[reserved],ast[reserved]);qa['reserved_request_checks']+=int(reserved.sum())
    assert (bon==(rel&(ag>=0))).all() and not (rel&(rg<0)).any() and not ((ag>=0)&(rg<0)).any();assert (rg>=0).sum(1).tolist()==cap.tolist();assert ((ag>=0).sum(1)<=cap).all();assert (np.arange(b)[None,:]<cap[:,None]).tolist()==(rg>=0).tolist();qa['slot_cases']+=int(cap.sum());qa['virtual_slot_checks']+=N
    offset=np.r_[0,np.cumsum(sizes)]
    for j in range(b):
        for g,n in enumerate(sizes):
            for gp,cp,st in [(rg,rc,rs),(ag,ac,ast)]:
                ix=np.flatnonzero(gp[:,j]==g);c=cp[ix,j].astype(np.int64);v=st[ix,j];assert (gate[ix,g]).all() and ((c>=0)&(c<n)).all();assert (c!=tar[ix,g]).all() and not m[ix,offset[g]+c].any();qa['permanent_target_checks']+=len(ix)
                gb=(j+g+day[ix])%4<2;cb=(7*c+3*j+day[ix]+g)%5==0;expected=np.where((reg>=1)&gb,1,np.where((reg>=2)&cb,2,3));assert np.array_equal(v[v!=0],expected[v!=0]);qa['blocked_status_checks']+=len(ix)
        assert ((rs[:,j]==-1)==(rg[:,j]==-1)).all() and ((ast[:,j]==-1)==(ag[:,j]==-1)).all()
    for y in np.unique(d['year']):
        k=d['year']==y;rr=r[k,-1];aa=a[k,-1];tt=t[k];kn=tt>=0;RA=int(cap[k].sum());AA=int((ag[k]>=0).sum());rl=int(((rr==2)&kn).sum());al=int(((aa==2)&kn).sum());ra=int(((rr>=0)&kn).sum());ab=int(((aa>=0)&kn).sum());lost=(rr>=0)&(rr!=aa)
        calc=dict(clocks=int(k.sum()),initial_peers=int(m[k].sum()),known_reference=int(kn.sum()),true_low=int((tt==2).sum()),ref_low=rl,actual_low=al,ref_all=ra,actual_all=ab,low_gain=al-rl,all_gain=ab-ra,ref_unknown=int(((rr>=0)&~kn).sum()),actual_unknown=int(((aa>=0)&~kn).sum()),ref_attempts=RA,actual_attempts=AA,released=int(rel[k].sum()),bonus=int(bon[k].sum()),idle=RA-AA,avoid_pct=100*(RA-AA)/RA if RA else 0,omission_only_attempts=RA-int(rel[k].sum()),ref_native_invalid=int((rs[k]==0).sum()),ref_group_block=int((rs[k]==1).sum()),ref_channel_block=int((rs[k]==2).sum()),actual_native_invalid=int((ast[k]==0).sum()),actual_group_block=int((ast[k]==1).sum()),actual_channel_block=int((ast[k]==2).sum()),lost_all=int(lost.sum()),lost_low=int((lost&(rr==2)).sum()))
        rec=s[(s.layout==tag)&(s.year==y)&(s.B==b)&(s.regime==reg)];assert len(rec)==1;rec=rec.iloc[0]
        for key,val in calc.items():assert np.isclose(val,rec[key],rtol=0,atol=1e-10),(f,y,key,val,rec[key]);qa['aggregate_fields']+=1
        assert calc['lost_all']==0 and al>=rl and ab>=ra;qa['aggregate_comparisons']+=1
    qa['ledger_files']+=1
assert qa['ledger_files']==42 and qa['aggregate_comparisons']==72
(out/'VERIFIED_QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(json.dumps(qa,indent=2))

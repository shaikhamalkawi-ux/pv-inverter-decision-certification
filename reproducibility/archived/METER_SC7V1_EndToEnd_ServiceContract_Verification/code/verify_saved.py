"""Independent saved-ledger verifier, no call to FIFO simulation or source preparation."""
import argparse,json,re,hashlib,itertools
from pathlib import Path
from collections import Counter
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1]

def verify(r28):
    Q=Counter();rows=[];refmatch=[];witnesses=[];files=sorted((ROOT/'results').glob('*_U*.npz'));assert len(files)==44
    def eq(a,b):return np.array_equal(a,b)
    for p in files:
        tag,B,profile,upper=re.fullmatch(r'(.*)_B(\d+)_(free|steady|burst)_U(\d+)\.npz',p.name).groups();B=int(B);upper=int(upper)
        with np.load(p) as nz:z={k:nz[k] for k in nz.files}
        N=len(z['clock']);clock=z['clock'];year=z['year'];cap=z['cap'];sizes=z['group_sizes'];r=z['ref_label'];kn=z['truth']>=0;G=len(sizes);mask=z['mask'];off=np.r_[0,sizes.cumsum()];D=int(off[-1]);assert r.shape==(N,B+1,D);assert len(set(clock))==N;assert (np.diff(clock)>0).all();assert eq(r,z['shadow_label']);Q['shadow_label_cells']+=r.size
        S=np.arange(B)[None,:];virtual=S<cap[:,None];assert eq(z['ref_group']>=0,virtual);Q['clock_cases']+=N;Q['virtual_slots']+=int(virtual.sum());
        d=clock[:,None]//288;h=clock[:,None]//12
        c={'free':8,'steady':5,'burst':4}[profile]; bg=np.zeros((N,B),int) if profile=='free' else np.ones((N,B),int) if profile=='steady' else np.where((S+h+d)%4<2,3,0)
        bg=np.where(virtual,bg,0);assert eq(z['ref_background'],bg);assert (z['ref_service']==c).all();Q['exogenous_map_cells']+=N*B
        for pol in ['ref','omit','unguarded','guarded']:
            a=z[pol+'_label'];g=z[pol+'_group'].astype('int64');k=z[pol+'_channel'].astype('int64');w=z[pol+'_work'].astype('int64');s=z[pol+'_status'];q=z[pol+'_queue'].astype('int64');t=z[pol+'_timely'];prev=np.concatenate([np.zeros((N,1),int),q[:,:-1]],1);request=g>=0
            assert eq(request,k>=0) and not (request&~virtual).any();expected=np.where(request,1+np.remainder(3*k+2*g+S+d+np.remainder(h,7),6)+upper,0);assert eq(expected,w);Q['work_formula_cells']+=N*B
            assert eq(q,np.maximum(0,prev+bg+w-c));assert eq(t,request&(prev+bg+w<=c));Q['queue_and_timing_cells']+=N*B
            assert eq(s==-1,~request) and eq(s==1,request&~t) and eq(np.isin(s,[0,3]),t);Q['status_cells']+=N*B
            assert ((g>=-1)&(g<G)).all();safe=np.maximum(g,0);ri=np.arange(N)[:,None];assert (k[request]<sizes[safe][request]).all() and (k[request]!=z['target'][ri,safe][request]).all() and z['gate'][ri,safe][request].all();assert not mask[ri,off[safe]+np.maximum(k,0)][request].any();Q['authorized_missing_request_checks']+=int(request.sum())
            # In any step with no successful response, no certificate changes.
            assert eq(a[:,1:][s!=3],a[:,:-1][s!=3]);Q['no_information_no_label_change']+=int((s!=3).sum())
            old=a[:,:-1];new=a[:,1:];assert eq(old[old>=0],new[old>=0]);Q['own_monotonic_label_occurrences']+=int((old>=0).sum());assert (a[:,0]==r[:,0]).all()
            assert eq(a>=-1,np.broadcast_to(mask[:,None,:],a.shape));valid=(a>=0)&kn[:,None,:];truth=np.broadcast_to(z['truth'][:,None,:],a.shape);assert eq(a[valid],truth[valid]);Q['known_label_occurrences']+=int(valid.sum())
            # Reserved requests identical. If reference was timely, protected arms must be timely and agree on native validity.
            if pol=='ref':continue
            reserve=virtual&~z['ref_released'];assert eq(g[reserve],z['ref_group'][reserve]) and eq(k[reserve],z['ref_channel'][reserve]);Q['reserved_identity_cells']+=int(reserve.sum())
            common=reserve&t&z['ref_timely'];assert eq(s[common],z['ref_status'][common]);Q['common_native_status_cells']+=int(common.sum())
            if pol=='omit':assert not request[z['ref_released']].any()
            elif pol=='guarded':
                cg=z['guarded_candidate_group'].astype('int64');ck=z['guarded_candidate_channel'].astype('int64');cw=z['guarded_candidate_work'].astype('int64');cand=cg>=0;assert eq(cw,np.where(cand,1+np.remainder(3*ck+2*cg+S+d+np.remainder(h,7),6)+upper,0));expected_rej=cand&(prev+bg+cw>c+z['ref_queue']);assert eq(expected_rej,z['guarded_gate_rejected']);Q['candidate_gate_cells']+=int(cand.sum());Q['guard_rejections']+=int(expected_rej.sum());sel=cand&~expected_rej;assert eq(g[sel],cg[sel]) and eq(k[sel],ck[sel]);assert not request[expected_rej].any()
            if pol in ('omit','guarded'):
                assert (q<=z['ref_queue']).all();assert t[reserve&z['ref_timely']].all();assert eq(a[r>=0],r[r>=0]);Q[pol+'_identity_occurrences']+=int((r>=0).sum());Q[pol+'_backlog_cells']+=N*B
            for y in sorted(set(year)):
                iy=year==y;rl=r[iy];al=a[iy];kt=kn[iy];rf=rl[:,-1];af=al[:,-1];loss=(rl>=0)&(rl!=al);final=loss[:,-1];ra=int(virtual[iy].sum());aa=int(request[iy].sum());row=dict(layout=tag,year=int(y),B=B,profile=profile,upper=upper,policy=pol,clock_cases=int(iy.sum()),reference_attempts=ra,attempts=aa,avoid_pct=100*(ra-aa)/ra,ref_all=int(((rf>=0)&kt).sum()),actual_all=int(((af>=0)&kt).sum()),ref_low=int(((rf==2)&kt).sum()),actual_low=int(((af==2)&kt).sum()),lost_all=int(final.sum()),lost_low=int((final&(rf==2)).sum()),clock_any_loss=int(loss.any((1,2)).sum()),clock_any_backlog=int((q[iy]>z['ref_queue'][iy]).any(1).sum()),gate_rejected=int(z[pol+'_gate_rejected'][iy].sum()),ref_timely=int(z['ref_timely'][iy].sum()),actual_timely=int(t[iy].sum()),ref_unknown=int(((rf>=0)&~kt).sum()),actual_unknown=int(((af>=0)&~kt).sum()));rows.append(row)
                if pol=='unguarded' and final.any() and len(witnesses)<12:
                    j0,l0=np.argwhere(final)[0];i=np.flatnonzero(iy)[j0];witnesses.append(dict(layout=tag,year=int(y),B=B,profile=profile,upper=upper,clock=int(clock[i]),identity=int(l0),reference_labels=rl[j0,:,l0].tolist(),unguarded_labels=al[j0,:,l0].tolist(),reference_queue=z['ref_queue'][i].tolist(),unguarded_queue=q[i].tolist(),reference_requests=list(zip(z['ref_group'][i].tolist(),z['ref_channel'][i].tolist())),unguarded_requests=list(zip(g[i].tolist(),k[i].tolist())),reference_status=z['ref_status'][i].tolist(),unguarded_status=s[i].tolist(),guarded_labels=z['guarded_label'][i,:,l0].tolist(),guarded_queue=z['guarded_queue'][i].tolist()))
        if profile=='free' and upper==0:
            with np.load(r28/f'{tag}_B{B}_R0.npz') as old:
                for key in ('clock','year','cap','group_sizes','gate','truth','mask','target','ref_group','ref_channel','ref_status','ref_label','shadow_label'):
                    assert eq(z[key],old[key]),(p.name,key);Q['free_reference_field_parity']+=1
                for pol in ('unguarded','guarded'):
                    for akey,bkey in [('group','actual_group'),('channel','actual_channel'),('status','actual_status'),('label','actual_label')]:assert eq(z[f'{pol}_{akey}'],old[bkey]),(p.name,pol,akey);Q['free_policy_field_parity']+=1
                assert eq(z['ref_released'],old['released']);Q['free_reference_field_parity']+=1
            refmatch.append(p.name)
    summary=pd.DataFrame(rows).sort_values(['upper','layout','year','B','profile','policy']).reset_index(drop=True); assert len(summary)==228;assert len(summary[summary.upper==0])==216;assert len(refmatch)==14
    # Compare saved run summaries where available (resumed runs saved only new cells).
    checked=0
    for f in sorted((ROOT/'results').glob('fifo_summary_*.csv')):
        old=pd.read_csv(f,dtype={'layout':str});merged=old.merge(summary,on=['layout','year','B','profile','upper','policy'],suffixes=('_old','_verified'),validate='one_to_one');assert len(merged)==len(old)
        for key in old.columns[6:]:
            assert np.allclose(merged[key+'_old'],merged[key+'_verified'],rtol=0,atol=1e-12),(f,key);checked+=len(merged)
    Q['saved_summary_field_checks']=checked
    summary.to_csv(ROOT/'results/VERIFIED_FIFO_SUMMARY.csv',index=False);Q['ledgers']=len(files);Q['summary_rows']=len(summary)
    (ROOT/'results/LOSS_WITNESSES.json').write_text(json.dumps(witnesses,indent=2)+'\n');(ROOT/'results/VERIFIED_FIFO_QA.json').write_text(json.dumps(dict(Q),indent=2)+'\n');print(json.dumps(dict(Q),indent=2)); print(summary[summary.upper==0].groupby('policy')[['clock_cases','reference_attempts','attempts','ref_all','actual_all','ref_low','actual_low','lost_all','lost_low','clock_any_loss','clock_any_backlog','gate_rejected']].sum().to_string());print(summary[(summary.layout=='7333')&(summary.year==2023)&(summary.B==12)&(summary.policy=='guarded')].to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--r28-results',type=Path,required=True);verify(p.parse_args().r28_results)

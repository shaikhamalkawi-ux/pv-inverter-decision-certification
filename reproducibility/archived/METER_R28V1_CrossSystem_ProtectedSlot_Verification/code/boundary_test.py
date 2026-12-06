"""Independent finite-grid checks and S19 time-compression counterexample."""
from pathlib import Path
import itertools,json
import numpy as np
from replay import direct
from run import potential
ROOT=Path(__file__).resolve().parents[1]
base=np.array([[.5,.5,np.nan,np.nan,np.nan],[.1,1.,np.nan,np.nan,np.nan]])
mask=np.isfinite(base);full=np.array([[.5,.5,1.,1.,1.],[.1,1.,1.,1.,1.]])
ref=base.copy();st=[0,0];events=[]
for j in range(4):
    c=direct(ref);eligible=[g for g in range(2) if st[g]<2];g=min(eligible,key=lambda g:(-int((mask[g]&(c[g]==-1)).sum()),st[g],g));ch=2+st[g];ok=g==1 and ch==3 and j==3;st[g]+=1
    if ok:ref[g,ch]=full[g,ch]
    events.append(dict(slot=j,group=g,channel=ch,success=ok))
assert [(v['group'],v['channel']) for v in events]==[(0,2),(1,2),(0,3),(1,3)]
cand=np.array([[False,False,False,True,False]]);a,l=potential(base[:1],mask[:1],cand,np.array([1]));assert a[0]==0
compressed=base.copy();protected=base.copy();protected[1,3]=1.;assert np.array_equal(direct(protected),direct(ref));assert direct(ref)[1,0]==2 and direct(compressed)[1,0]==-1
# Enumerate all finite-grid candidate responses for a family of small information states.
# None of these finite checks are substituted for the proof or for real field evidence.
vals=[0.,.1,.5,1.,2.]; responses=[np.nan]+vals;qa=dict(screen_states=0,zero_gain_states=0,enumerated_completions=0,zero_screen_violations=0,positive_screen_states=0,positive_without_grid_gain=0)
for n in (5,6,7):
    m=n//2;k=n-1-m
    for vis in itertools.product(vals,repeat=m):
        v=np.full((1,n),np.nan);v[0,:m]=vis;mask=np.isfinite(v);old=direct(v);before=(old>=0)&mask
        for h in range(1,k+1):
            ca=np.zeros_like(mask);ca[0,m:m+h]=True;p,_=potential(v,mask,ca,np.array([h]));qa['screen_states']+=1;qa['zero_gain_states']+=int(p[0]==0);qa['positive_screen_states']+=int(p[0]>0);gain=False
            q=np.array(list(itertools.product(responses,repeat=h)));vv=np.repeat(v,len(q),axis=0);vv[:,m:m+h]=q;cc=direct(vv);assert np.array_equal(np.repeat(old,len(q),axis=0)[:,before[0]],cc[:,before[0]]);gain=bool(((cc>=0)&mask&~before).any());qa['enumerated_completions']+=len(q)
            if p[0]==0:assert not gain
            qa['positive_without_grid_gain']+=int(p[0]>0 and not gain)
res=dict(counterexample=dict(reference_schedule=events,reference_B0=int(direct(ref)[1,0]),protected_B0=int(direct(protected)[1,0]),compressed_B0=int(direct(compressed)[1,0]),released_A_slot=2),finite_grid=qa,limitations='Finite-grid conformance only; not a proof of completeness or a measured network test.')
(ROOT/'results/BOUNDARY_QA.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))

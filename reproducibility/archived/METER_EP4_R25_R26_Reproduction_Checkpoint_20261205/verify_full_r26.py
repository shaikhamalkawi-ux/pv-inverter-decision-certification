"""Reconstructed R26 ledger verification; no simulation imports. Run from audit bundle root."""
from pathlib import Path
import pandas as pd, numpy as np, json
import argparse
p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--r25',type=Path,required=True);p.add_argument('--tables',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();R=a.results;a.out.mkdir(parents=True,exist_ok=True)
l=pd.read_csv(R/'by_clock.csv.gz',dtype={'cap':str});s=pd.read_csv(R/'shared_summary.csv',dtype={'cap':str});g=pd.read_csv(R/'group_cohort.csv');alloc=pd.read_csv(R/'allocation_by_group.csv',dtype={'cap':str});orig=pd.read_csv(a.r25/'by_clock.csv.gz',dtype={'cap':str});old=pd.read_csv(a.r25/'shared_summary.csv',dtype={'cap':str})
keys=['year','failure','cap','policy']; clockkey=['clock','failure','cap','policy']
assert len(l)==1248384 and len(s)==384 and not l.duplicated(clockkey).any() and not s.duplicated(keys).any()
assert l.groupby(['failure','cap','policy']).size().eq(6502).all()
pd.testing.assert_frame_equal(l[l.policy.isin(old.policy.unique())].reset_index(drop=True),orig,check_exact=True)
pd.testing.assert_frame_equal(s[s.policy.isin(old.policy.unique())].reset_index(drop=True),old,check_exact=True)
agg=l.groupby(keys).agg(clocks=('clock','size'),groups=('eligible_groups','sum'),known_reference=('known_reference','sum'),true_low=('true_low','sum'),attempts=('attempts','sum'),certified_low=('low','sum'),certified_known=('all','sum'),unknown_certified=('unknown','sum'),unknown_low=('unknown_low','sum'),failed_attempts=('failed','sum')).reset_index();agg['initial_peers']=agg.year.map(g.groupby('year').initial_peers.sum());orc=agg.policy.str.startswith('oracle'); agg.loc[orc,['certified_known','unknown_certified','unknown_low','failed_attempts']]=-1
f=s.merge(agg,on=keys,validate='one_to_one',suffixes=('_ref','_calc'));fields=[c for c in agg if c not in keys]; assert len(f)==384
for c in fields: assert f[c+'_ref'].eq(f[c+'_calc']).all(),c
assert np.allclose(s.low_coverage,s.certified_low/s.true_low,rtol=0,atol=1e-14)
mask=~s.policy.str.startswith('oracle');assert np.allclose(s.loc[mask,'all_coverage'],(s.certified_known/s.known_reference)[mask],rtol=0,atol=1e-14)
assert s.loc[~mask,'all_coverage'].isna().all()
al=alloc.groupby(keys).agg(attempts=('attempts','sum'),certified_low=('certified_low','sum'),groups=('group','nunique')).reset_index();a2=s[mask].merge(al,on=keys,validate='one_to_one',suffixes=('_ref','_calc'));assert len(a2)==mask.sum() and a2.groups_calc.eq(6).all();assert a2.attempts_ref.eq(a2.attempts_calc).all() and a2.certified_low_ref.eq(a2.certified_low_calc).all()
endpoint=0;budget=0;exhaust=0
for (failure,cap),x in l.groupby(['failure','cap']):
 p=x.pivot(index='clock',columns='policy',values=['low','attempts','true_low','known_reference']); at=p.attempts;lo=p.low
 for k in ['attempts','true_low','known_reference']: assert p[k].eq(p[k].iloc[:,0],axis=0).all().all()
 budget+=at.size; assert ((lo>=0)&(lo<=p.true_low)).all().all();endpoint+=2*lo.size
 assert (lo.oracle_high>=lo.oracle_source).all();endpoint+=len(lo)
 for pol in lo.columns:
  if pol.startswith('oracle'):
   assert x.loc[x.policy==pol,['all','unknown','unknown_low','failed']].eq(-1).all().all();continue
  assert (lo.oracle_source>=lo[pol]).all();endpoint+=len(lo)
  v=x[x.policy==pol];assert ((v.low<=v['all'])&(v['all']<=v.known_reference)&(v.unknown_low<=v.unknown)&(v.failed<=v.attempts)&(v.failed>=0)&(v.unknown_low>=0)).all();endpoint+=6*len(v)
 if cap=='all': assert lo.eq(lo.iloc[:,0],axis=0).all().all();exhaust+=lo.size
 else: assert (at<=int(cap)).all().all();endpoint+=at.size
sel=s.set_index(keys);gate=[];chosen={}
for cap in ['3','6','12','18']:
 for t in range(11):
  d=[]
  for f0 in [0,1]:
   b=sel.loc[(2022,f0,cap,'unresolved_first')]; v=sel.loc[(2022,f0,cap,f'tol_{t}')]; d.append((int(v.certified_low-b.certified_low),int(v.certified_known-b.certified_known)))
  gate.append(dict(cap=cap,tol=t,low_gain_f0=d[0][0],all_gain_f0=d[0][1],low_gain_f1=d[1][0],all_gain_f1=d[1][1],admit=all(h>0 and k>=0 for h,k in d),min_low=min(h for h,k in d),sum_low=sum(h for h,k in d)))
 feasible=[v for v in gate if v['cap']==cap and v['admit']];chosen[cap]=f"tol_{max(feasible,key=lambda v:(v['min_low'],v['sum_low'],-v['tol']))['tol']}" if feasible else 'unresolved_first'
assert sum(v['admit'] for v in gate)==3 and chosen=={'3':'unresolved_first','6':'tol_0','12':'tol_0','18':'tol_0'}
pd.DataFrame(gate).to_csv(a.out/'calibration_gate.csv',index=False)
rows=[]
for y in [2022,2023]:
 for cap,pol in chosen.items():
  for f0 in [0,1]:
   b=sel.loc[(y,f0,cap,'unresolved_first')]; v=sel.loc[(y,f0,cap,pol)];x=l[(l.year==y)&(l.failure==f0)&(l.cap==cap)]; rr=x[x.policy=='unresolved_first'].set_index('clock'); vv=x[x.policy==pol].set_index('clock');pd.testing.assert_index_equal(rr.index,vv.index)
   for k in ['attempts','true_low','known_reference','eligible_groups']:pd.testing.assert_series_equal(rr[k],vv[k],check_exact=True)
   rows.append(dict(year=y,cap=int(cap),failure=f0,policy='U' if pol=='unresolved_first' else 'T0',gain_low=int(v.certified_low-b.certified_low),gain_all=int(v.certified_known-b.certified_known),pp_low=100*(v.certified_low-b.certified_low)/v.true_low,pp_all=100*(v.certified_known-b.certified_known)/v.known_reference,attempts=int(v.attempts),baseline_low=int(b.certified_low),selected_low=int(v.certified_low),baseline_all_pct=100*b.certified_known/b.known_reference,selected_all_pct=100*v.certified_known/v.known_reference,worse_low=int((vv.low<rr.low).sum()),worse_all=int((vv['all']<rr['all']).sum())))
d=pd.DataFrame(rows)
ls=[line.split('\\\\')[0].split(' & ') for line in (a.tables/'coverage_gate_supp.tex').read_text().splitlines() if ' & ' in line];assert len(ls)==len(d)==16
for r,v in zip(d.itertuples(),ls):
 assert (r.year,r.cap,r.failure,r.policy,r.gain_low,r.gain_all,r.worse_low,r.worse_all)==(int(v[0]),int(v[1]),int(v[2]),v[3],int(v[4]),int(v[5]),int(v[8]),int(v[9])),(r,v)
 assert abs(r.pp_low-float(v[6]))<=.0005000001 and abs(r.pp_all-float(v[7]))<=.0005000001
ls=[line.split('\\\\')[0].split(' & ') for line in (a.tables/'coverage_gate_main.tex').read_text().splitlines() if ' & ' in line];assert len(ls)==8
for r,v in zip(d[d.year==2023].itertuples(),ls):
 assert (r.cap,r.failure,r.attempts,r.baseline_low,r.selected_low,r.worse_all)==tuple(int(v[i].replace(',','')) for i in [0,1,2,3,4,7]);assert abs(r.baseline_all_pct-float(v[5]))<=.005000001 and abs(r.selected_all_pct-float(v[6]))<=.005000001
qa={'status':'PASS_RECONSTRUCTED_R26_NOT_RECOVERED_ORIGINAL','ledger_rows':len(l),'summary_rows':len(s),'summary_field_matches':len(s)*len(fields)+len(s)+int(mask.sum()),'allocation_field_matches':int(mask.sum())*2,'R25_ledger_rows_exact':len(orig),'R25_summary_rows_exact':len(old),'matched_budget_cells':budget,'endpoint_inequalities':endpoint,'exhaustion_checks':exhaust,'calibration_candidates':len(gate),'accepted_candidates':3,'published_supplement_rows_match':16,'published_main_rows_match':8,'scope':'Independent implementation of published R26 tolerance selection on original R25 code and frozen input projections; no recovered original R26 executable or historical full-ledger SHA.'}
d.to_csv(a.out/'selected_policy_verified.csv',index=False);(a.out/'R26_FULL_QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(json.dumps(qa,indent=2))

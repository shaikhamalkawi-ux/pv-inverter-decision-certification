"""Independent endpoint-ledger verification; no import of simulation or optimizer."""
from pathlib import Path
import json, hashlib
import pandas as pd
import numpy as np
R=Path(__file__).resolve().parents[1]/'results'
a=pd.read_csv(R/'by_clock.csv.gz',dtype={'cap':str}); s=pd.read_csv(R/'shared_summary.csv',dtype={'cap':str});g=pd.read_csv(R/'group_cohort.csv');alloc=pd.read_csv(R/'allocation_by_group.csv',dtype={'cap':str});c=pd.read_csv(R/'clock_cohort.csv');
assert not a.duplicated(['clock','failure','cap','policy']).any();assert len(a)==6502*2*6*5
qa={'ledger_rows':len(a),'summary_field_matches':0,'endpoint_inequalities':0,'matched_budget_checks':0,'exhaustion_checks':0,'allocation_matches':0,'clock_cohort_checks':0,'source_manifest_matches':0}
for y in (2022,2023):
 cc=c[(c.period==y)&c.admitted];b=a[(a.year==y)&(a.failure==0)&(a.cap=='0')&(a.policy=='round_robin')];assert set(cc.clock)==set(b.clock);assert cc.eligible_groups.sum()==b.eligible_groups.sum()==g[g.year==y].eligible_hours.sum();qa['clock_cohort_checks']+=len(cc)+2
for _,r in s.iterrows():
 x=a[(a.year==r.year)&(a.failure==r.failure)&(a.cap==r.cap)&(a.policy==r.policy)];G=g[g.year==r.year]
 pairs={'clocks':len(x),'groups':x.eligible_groups.sum(),'initial_peers':G.initial_peers.sum(),'known_reference':x.known_reference.sum(),'true_low':x.true_low.sum(),'attempts':x.attempts.sum(),'certified_low':x.low.sum()}
 if not r.policy.startswith('oracle'):
  pairs.update(certified_known=x['all'].sum(),unknown_certified=x.unknown.sum(),unknown_low=x.unknown_low.sum(),failed_attempts=x.failed.sum()); A=alloc[(alloc.year==r.year)&(alloc.failure==r.failure)&(alloc.cap==r.cap)&(alloc.policy==r.policy)];assert len(A)==6 and A.attempts.sum()==r.attempts and A.certified_low.sum()==r.certified_low;qa['allocation_matches']+=2
 else:
  for k in ('all','unknown','unknown_low','failed'): assert (x[k]==-1).all()
  pairs.update(certified_known=-1,unknown_certified=-1,unknown_low=-1,failed_attempts=-1)
 for k,v in pairs.items():assert r[k]==v,(k,r[k],v);qa['summary_field_matches']+=1
 assert np.isclose(r.low_coverage,r.certified_low/r.true_low,rtol=0,atol=1e-14);qa['summary_field_matches']+=1
 if r.certified_known>=0:assert np.isclose(r.all_coverage,r.certified_known/r.known_reference,rtol=0,atol=1e-14);qa['summary_field_matches']+=1
for (nf,b),t in a.groupby(['failure','cap']):
 P=t.pivot(index='clock',columns='policy',values=['low','attempts','true_low','known_reference']);at=P.attempts;assert (at.eq(at.iloc[:,0],axis=0)).all().all();qa['matched_budget_checks']+=at.size
 lo=P.low;assert ((lo>=0)&(lo<=P.true_low)).all().all();qa['endpoint_inequalities']+=2*lo.size
 assert (lo.oracle_high>=lo.oracle_source).all();qa['endpoint_inequalities']+=len(lo)
 for p in ('round_robin','unresolved_first','optimistic_low'):
  assert (lo.oracle_source>=lo[p]).all();qa['endpoint_inequalities']+=len(lo)
  v=t[t.policy==p];assert ((v.low<=v['all'])&(v['all']<=v.known_reference)&(v.unknown_low<=v.unknown)&(v.failed<=v.attempts)&(v.failed>=0)).all();qa['endpoint_inequalities']+=5*len(v)
 if b=='all':assert (lo.eq(lo.iloc[:,0],axis=0)).all().all();qa['exhaustion_checks']+=lo.size
 if b!='all':assert (at<=int(b)).all().all();qa['endpoint_inequalities']+=at.size
p=pd.read_csv(R/'source_parts.csv');old=pd.read_csv(R.parent/'provenance/r24_source_parts.csv');assert p.equals(old);qa['source_manifest_matches']=len(p)
(R/'AGGREGATE_QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(qa)

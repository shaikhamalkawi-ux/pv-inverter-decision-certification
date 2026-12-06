from pathlib import Path
import argparse, json, collections, csv, gzip, hashlib, itertools
import pandas as pd,numpy as np
ROOT=Path(__file__).resolve().parents[1]
KEY=['seed','layout','year','failure','cap','policy']; IDX=KEY[:-1]+['clock']; SUM=['known_reference','true_low','attempts','low','all','unknown','unknown_low','failed','bound']
def main(out):
    dfs=[]; totals=collections.Counter(); co=[];ms=[]
    for seed in range(8):
        p=out/f'seed{seed}_ledger.csv.gz';d=pd.read_csv(p);assert set(d.seed)=={seed};assert set(d.layout)=={'4x5','2x10'};assert set(d.year)=={2022,2023};assert set(d.cap)=={3,6};assert set(d.failure)=={0,1};assert set(d.policy)=={'RR','U','O','T0'};assert not d.duplicated(KEY+['clock']).any();dfs.append(d);totals.update(json.loads((out/f'seed{seed}_QA.json').read_text()));co.append(pd.read_csv(out/f'seed{seed}_cohort.csv'));ms.append(pd.read_csv(out/f'seed{seed}_masks.csv'))
    df=pd.concat(dfs,ignore_index=True);assert not df.duplicated(KEY+['clock']).any();assert (df.attempts==np.minimum(df.cap,df.eligible_groups*np.where(df.layout=='4x5',2,4))).all();assert ((df.low>=0)&(df.low<=df['all'])&(df.low<=df.bound)&(df.bound<=df.true_low)&(df['all']<=df.known_reference)&(df.unknown_low<=df.unknown)&(df.failed<=df.attempts)).all()
    summary=df.groupby(KEY,sort=True)[SUM].sum().join(df.groupby(KEY).size().rename('clocks')).reset_index();assert len(summary)==512
    v=df.pivot(index=IDX,columns='policy',values=['low','all','attempts','known_reference','true_low','bound','eligible_groups']);assert not v.isna().any().any();
    for metric in ('attempts','known_reference','true_low','bound','eligible_groups'):assert (v[metric].max(axis=1)==v[metric].min(axis=1)).all()
    delta=pd.DataFrame({'low':v['low']['T0']-v['low']['U'],'all':v['all']['T0']-v['all']['U']});delta['worse_low']=(delta.low<0).astype(int);delta['worse_all']=(delta['all']<0).astype(int);delta['better_low']=(delta.low>0).astype(int);delta['better_all']=(delta['all']>0).astype(int);paired=delta.groupby(KEY[:-1],sort=True).sum().reset_index();assert len(paired)==128
    # independent row-wise aggregation, using Python integer arithmetic and csv module, not pandas groupby.
    ag=collections.defaultdict(lambda:[0]*10)
    for seed in range(8):
        with gzip.open(out/f'seed{seed}_ledger.csv.gz','rt',newline='') as f:
            for r in csv.DictReader(f):
                key=(int(r['seed']),r['layout'],int(r['year']),int(r['failure']),int(r['cap']),r['policy']);a=ag[key]
                for j,n in enumerate(SUM):a[j]+=int(r[n])
                a[9]+=1
    for r in summary.itertuples(index=False,name=None):
        assert list(r[6:])==ag[r[:6]],r
    assert len(ag)==len(summary)
    # Compare physical clock cohort against same policy at all response and caps; no cross-layout pooling.
    cohort=pd.concat(co,ignore_index=True);assert len(cohort)==32
    for r in cohort.itertuples(index=False):
        s=summary[(summary.seed==r.seed)&(summary.layout==r.layout)&(summary.year==r.year)];assert len(s)==16;assert (s.clocks==r.clocks).all() and (s.known_reference==r.known_reference).all() and (s.true_low==r.true_low).all()
    masks=pd.concat(ms,ignore_index=True);assert not masks.duplicated(['seed','layout','day','group']).any()
    for r in masks.itertuples(index=False):
        G,n=map(int,r.layout.split('x'));g=r.group;assert 0<=g<G;target=min(range(n),key=lambda c:hashlib.sha256(f'R27V1|target|{r.seed}|{r.layout}|{r.day}|{g}|{c}'.encode()).digest());rem=[c for c in range(n) if c!=target];m=n//2;vis=list(map(int,r.visible.split(';')));req=list(map(int,r.requestable.split(';')));assert r.target==target and vis==rem[:m] and req==rem[m:];fail=min(req,key=lambda c:hashlib.sha256(f'R27V1|failure|{r.seed}|{r.layout}|{r.day}|{g}|{c}'.encode()).digest());assert fail==r.stress_failed_channel
    primary=paired[(paired.year==2023)&(paired.cap==6)].copy();primary['pass_cell']=(primary.low>0)&(primary['all']>=0);gate=primary.groupby('seed',as_index=False).agg(cells=('pass_cell','size'),passing_cells=('pass_cell','sum'));gate['dual_gate_pass']=gate.passing_cells==4;assert len(gate)==8 and (gate.cells==4).all()
    summary.to_csv(out/'summary.csv',index=False);paired.to_csv(out/'paired.csv',index=False);cohort.to_csv(out/'cohort.csv',index=False);primary.to_csv(out/'primary_2023_cap6.csv',index=False);gate.to_csv(out/'gate.csv',index=False)
    qa=dict(totals);qa.update(json.loads((out/'source_qa.json').read_text()));qa.update(ledger_rows=len(df),summary_rows=len(summary),summary_field_checks=len(summary)*10,paired_rows=len(paired),matched_policy_clock_cells=len(v),mask_register_rows=len(masks),cohort_rows=len(cohort),seeds=8,primary_pass_cells=int(primary.pass_cell.sum()),dual_gate_pass_seeds=int(gate.dual_gate_pass.sum()),all_assertions_passed=True)
    (out/'VERIFIED_QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(json.dumps(qa,indent=2));print(primary.to_string(index=False));print(gate.to_string(index=False));print(primary.groupby(['layout','failure']).agg(low_min=('low','min'),low_max=('low','max'),all_min=('all','min'),all_max=('all','max'),worse_all_min=('worse_all','min'),worse_all_max=('worse_all','max'),pass_count=('pass_cell','sum')).to_string())
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'results');main(p.parse_args().out)

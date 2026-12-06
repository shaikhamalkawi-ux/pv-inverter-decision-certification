"""Verify released aggregate evidence and archive identities; not raw-data replay."""
import csv, json, hashlib, collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(name):
    with (ROOT/'results'/name).open(newline='') as f:return list(csv.DictReader(f))
def run():
    code=list(csv.DictReader((ROOT/'reproducibility/ARCHIVED_CODE_INDEX.csv').open()))
    for r in code:assert hashlib.sha256((ROOT/r['path']).read_bytes()).hexdigest()==r['sha256']
    receipts=list(csv.DictReader((ROOT/'data/PVDAQ_projection_receipts.csv').open()));assert len(receipts)==86
    r27=[r for r in read('r27_paired.csv') if r['year']=='2023' and r['cap']=='6'];assert len(r27)==32 and all(int(r['low'])>0 for r in r27)
    bad=[int(r['all']) for r in r27 if r['layout']=='4x5' and r['failure']=='0'];assert len(bad)==8 and (min(bad),max(bad))==(-62,-42)
    r28=read('r28_summary.csv');assert len(r28)==72
    assert all(int(r['lost_all'])==int(r['lost_low'])==0 and int(r['actual_attempts'])<=int(r['ref_attempts']) for r in r28)
    assert sum(int(r['clocks']) for r in r28)==201606 and sum(int(r['ref_attempts']) for r in r28)==1073835
    c=collections.Counter((int(r['low_gain'])>0,int(r['all_gain'])>0) for r in r28);assert c=={(True,True):61,(False,True):1,(False,False):10}
    v=[float(r['avoid_pct']) for r in r28 if r['layout'].startswith('2107') and r['B']=='6' and r['regime']=='0'];assert sorted(round(x,2) for x in v)==[28.58,50.90]
    fifo=[r for r in read('fifo_summary.csv') if r['upper']=='0'];assert len(fifo)==216
    totals={k:tuple(sum(int(r[t]) for r in fifo if r['policy']==k) for t in ('lost_all','lost_low')) for k in ('unguarded','guarded','omit')};assert totals=={'unguarded':(198,65),'guarded':(0,0),'omit':(0,0)}
    for fname,lost in [('tcp_first.json',7),('tcp_repeat.json',9)]:
        d=json.loads((ROOT/'results'/fname).read_text());assert d['status']=='PASS' and d['cross_run']['lost']==lost and sum(x['runs'] for x in d['totals'].values())==576
        assert d['totals']['deferred']['own_added_all']==4 and d['totals']['deferred']['own_added_low']==0
    ci=read('intervals.csv');assert len(ci)==663 and all(float(r['lo'])<=float(r['hi']) and int(r['valid_draws'])<=5000 for r in ci)
    for r in ci:assert abs(float(r['point'])-100*int(r['num'])/int(r['den']))<1e-8 if int(r['den']) else True
    print(json.dumps({'status':'PASS','archive_source_hashes':len(code),'source_receipts':len(receipts),'r27_focal_rows':len(r27),'r28_rows':len(r28),'r28_clocks':201606,'r28_slots':1073835,'fifo_rows':len(fifo),'fifo_losses':totals,'tcp_cross_run_losses':[7,9],'interval_rows':len(ci),'scope':'saved aggregate checks only'},indent=2))
if __name__=='__main__':run()

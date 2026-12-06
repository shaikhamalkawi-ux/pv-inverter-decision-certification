from pathlib import Path
import argparse, io, zipfile, hashlib, json,re
import numpy as np,pandas as pd
p=argparse.ArgumentParser();p.add_argument('r28v1_zip',type=Path);p.add_argument('--output',type=Path);args=p.parse_args()
ROOT=Path(__file__).resolve().parents[1];out=args.output or ROOT/'results';out.mkdir(exist_ok=True,parents=True)
assert hashlib.sha256(args.r28v1_zip.read_bytes()).hexdigest()=='7c3cc3cf60271a29037cfbc5636fef01692014e0b3c932a36376d5cc82663be4'
all_day=[]; checks=0; nc=0; total_clocks=0
with zipfile.ZipFile(args.r28v1_zip) as z:
    assert z.testzip() is None
    s=pd.read_csv(io.BytesIO(z.read('results/summary_all.csv')))
    assert len(s)==72 and not s.duplicated(['layout','year','B','regime']).any()
    for name in sorted(z.namelist()):
        m=re.fullmatch(r'results/(.+)_B(\d+)_R(\d+)\.npz',name)
        if not m: continue
        tag,B,R=m.group(1),int(m.group(2)),int(m.group(3))
        with np.load(io.BytesIO(z.read(name)),allow_pickle=False) as d:
            t=d['truth']; ref=d['ref_label'][:,-1]; act=d['actual_label'][:,-1]; kn=t>=0
            dates=pd.to_datetime(d['clock']*5,unit='m').normalize()
            assert np.array_equal(dates.year,d['year']) and np.all(np.diff(d['clock'])>0)
            assert np.array_equal(ref[ref>=0],act[ref>=0]); assert np.array_equal(ref[(ref>=0)&kn],t[(ref>=0)&kn]);assert np.array_equal(act[(act>=0)&kn],t[(act>=0)&kn])
            v=pd.DataFrame(dict(date=dates,year=d['year'],clocks=1,ref_attempts=d['cap'],actual_attempts=(d['actual_group']>=0).sum(1),known_reference=kn.sum(1),true_low=(t==2).sum(1),ref_low=((ref==2)&kn).sum(1),actual_low=((act==2)&kn).sum(1),ref_all=((ref>=0)&kn).sum(1),actual_all=((act>=0)&kn).sum(1)))
        for y, q in v.groupby('year',sort=True):
            rec=s[(s.layout==tag)&(s.year==y)&(s.B==B)&(s.regime==R)]; assert len(rec)==1
            for col in v.columns[2:]: assert int(q[col].sum())==int(rec.iloc[0][col]),(tag,y,B,R,col); checks+=1
            nc+=1;total_clocks+=len(q)
            day=q.groupby('date')[list(v.columns[2:])].sum().reset_index(); day.insert(0,'regime',R);day.insert(0,'B',B);day.insert(0,'year',y);day.insert(0,'scope',tag);all_day.append(day)
assert nc==72 and total_clocks==201606
read=pd.concat(all_day,ignore_index=True);read.to_csv(out/'R28V1_DAILY_TOTALS.csv',index=False)
ev=pd.read_csv(ROOT/'inputs/S21_EVENT_DAY_TOTALS.csv'); ev['date']=pd.to_datetime(ev.outage_start_day)
evp=pd.read_csv(ROOT/'inputs/S21_EVENT_POINT_RECOUNT.csv')
for (scope,y),q in ev.groupby(['scope','year']):
    r=evp[(evp.scope==scope)&(evp.year==y)];assert len(r)==1
    for c in ['segments','reference_detected','guard_detected','gain']: assert int(q[c].sum())==int(r.iloc[0][c]);checks+=1
metrics=[]
for (scope,y),q in ev.groupby(['scope','year']):
    metrics.append(('EVENT',scope,y,0,-1,'long_segment_gain_pp',q.date,q.gain,q.segments))
for (scope,y,B,R),q in read.groupby(['scope','year','B','regime']):
    metrics += [('R28V1',scope,y,B,R,'attempt_avoid_pct',q.date,q.ref_attempts-q.actual_attempts,q.ref_attempts),('R28V1',scope,y,B,R,'low_gain_pp',q.date,q.actual_low-q.ref_low,q.true_low),('R28V1',scope,y,B,R,'all_gain_pp',q.date,q.actual_all-q.ref_all,q.known_reference)]
assert len(metrics)==221
rows=[];blocks=[];months=[]
for source,scope,y,B,R,metric,dates,num,den in metrics:
    base=dict(evidence=source,scope=scope,year=int(y),B=int(B),regime=int(R),metric=metric)
    dates=pd.DatetimeIndex(dates);num=np.asarray(num,dtype='int64');den=np.asarray(den,dtype='int64'); assert len(dates)==len(num)==len(den) and (den>=0).all()
    dateidx=(dates-pd.Timestamp(f'{y}-01-01')).days.to_numpy();assert (dateidx>=0).all() and (dateidx<366).all()
    for month in range(dates.month.min(),dates.month.max()+1):
        k=dates.month==month;n=int(num[k].sum());d=int(den[k].sum());months.append(dict(**base,month=month,num=n,den=d,point=100*n/d if d else np.nan))
    for L in (7,14,28):
        bid=dateidx//L;bs=np.arange(bid.min(),bid.max()+1);n=len(bs)
        bn=np.array([num[bid==i].sum() for i in bs],dtype='int64');bd=np.array([den[bid==i].sum() for i in bs],dtype='int64');assert bn.sum()==num.sum() and bd.sum()==den.sum()
        for i,x,v in zip(bs,bn,bd): blocks.append(dict(**base,length=L,block=int(i),start=(pd.Timestamp(f'{y}-01-01')+pd.Timedelta(days=int(i)*L)).date().isoformat(),num=int(x),den=int(v)))
        rng=np.random.Generator(np.random.PCG64(2804)); ix=rng.integers(0,n,size=(5000,n));sn=bn[ix].sum(1);sd=bd[ix].sum(1);valid=sd>0;vals=100*sn[valid]/sd[valid];ld=bd.sum()-bd;ln=bn.sum()-bn;loo=100*ln[ld>0]/ld[ld>0]
        rows.append(dict(**base,length=L,blocks=n,num=int(bn.sum()),den=int(bd.sum()),point=100*bn.sum()/bd.sum() if bd.sum() else np.nan,valid_draws=int(valid.sum()),lo=np.percentile(vals,2.5,method='linear') if len(vals) else np.nan,hi=np.percentile(vals,97.5,method='linear') if len(vals) else np.nan,loo_lo=loo.min() if len(loo) else np.nan,loo_hi=loo.max() if len(loo) else np.nan))
a=pd.DataFrame(rows);b=pd.DataFrame(blocks);c=pd.DataFrame(months);assert len(a)==663
for data,file in [(a,'RECONSTRUCTED_INTERVALS.csv'),(b,'BLOCK_TOTALS.csv'),(c,'MONTHLY_TOTALS.csv')]: data.to_csv(out/file,index=False,float_format='%.12g')
# compare historical printed rows only after calculating all new intervals
hist=[]
for line in (ROOT/'inputs/EP4_block_event.tex').read_text().splitlines():
    m=re.match(r'(\d+) (full|half) & (\d+) & (\d+) & (\d+) & ([\d.]+) & \[([\d.]+), ([\d.]+)\]',line)
    if not m: continue
    site,layout,y,d,n,pt,lo,hi=m.groups();hist.append(('S35',site+'_'+layout,int(y),0,-1,14,float(pt),float(lo),float(hi),int(n),int(d),None))
for line in (ROOT/'inputs/EP4_block_read.tex').read_text().splitlines():
    m=re.match(r'(7333|2107 / (?:6|12)) & (\d+) & (\d+) & (\d+) & (\d+) & ([\d.]+) & \[([\d.]+), ([\d.]+)\]',line)
    if not m: continue
    site,y,B,L,nb,pt,lo,hi=m.groups();scope={'7333':'7333','2107 / 6':'2107_4x6','2107 / 12':'2107_2x12'}[site];hist.append(('S36',scope,int(y),int(B),0,int(L),float(pt),float(lo),float(hi),None,None,int(nb)))
assert len(hist)==14
comp=[]
for table,scope,y,B,R,L,pt,lo,hi,hn,hd,hb in hist:
    r=a[(a.scope==scope)&(a.year==y)&(a.B==B)&(a.regime==R)&(a.length==L)&(a.metric==('long_segment_gain_pp' if table=='S35' else 'attempt_avoid_pct'))]; assert len(r)==1;r=r.iloc[0]
    comp.append(dict(table=table,scope=scope,year=y,B=B,days=L,historical_point=pt,historical_lo=lo,historical_hi=hi,historical_blocks=hb,reconstructed_blocks=int(r.blocks),reconstructed_num=int(r.num),reconstructed_den=int(r.den),reconstructed_point=r.point,reconstructed_lo=r.lo,reconstructed_hi=r.hi,point_match=round(r.point,2)==pt,lo_match=round(r.lo,2)==lo,hi_match=round(r.hi,2)==hi,counts_match=(int(r.num)==hn and int(r.den)==hd) if hn is not None else '',blocks_match=int(r.blocks)==hb if hb is not None else '',scope_note='same archived event daily totals; historical RNG unspecified' if table=='S35' else ('R28V1 7333 exact printed focal counts; historic clock-ledger identity not proven' if scope=='7333' else 'alternative-mask R28V1; NOT historical exact replay')))
pd.DataFrame(comp).to_csv(out/'PUBLISHED_COMPARISON.csv',index=False,float_format='%.12g')
qa={'summary_fields_checked':checks,'clock_cases':total_clocks,'comparison_cells':nc,'metrics':len(metrics),'interval_rows':len(a),'block_total_rows':len(b),'monthly_rows':len(c),'published_rows':len(comp),'point_matches':int(sum(x['point_match'] for x in comp)),'lower_matches':int(sum(x['lo_match'] for x in comp)),'upper_matches':int(sum(x['hi_match'] for x in comp)),'numpy':np.__version__,'pandas':pd.__version__,'historical_exact_reproduction':False}; (out/'QA.json').write_text(json.dumps(qa,indent=2)+'\n'); print(json.dumps(qa,indent=2))

"""Paired AC measured shading experiment. Frozen before inspecting source values.
Graillet et al. (2023) DOI 10.1016/j.dib.2022.108723; dataset v3 10.5281/zenodo.7828879.
Only aggregates/receipts leave this runner. No physical chronic failure or network claim.
"""
import hashlib,json,urllib.request,urllib.parse,tempfile,datetime,sys,collections,itertools
from pathlib import Path
import numpy as np,pandas as pd
OUT=Path("reunion-evidence-output");OUT.mkdir(exist_ok=True)
R={"status":"HOLD","doi":"10.5281/zenodo.7828879","scope":"independent experimenter-imposed shading labels; control is not intentionally shaded, not certified healthy across all time. Two inverter AC channels, no telemetry transaction logs.","protocol":{"split":"first quarter of common nominal timestamp span, rest evaluation; no test-based reselection","primary":"per-channel q99 of finite nonnegative exact-paired calibration values including zeros; all calibration labels","secondary":"q99 on same calibration rows with published fault code zero (label-assisted retrospective sensitivity)","rating_hypotheses":"companion article line capacities (2040,2090) Wp, table-derived (2100,2040) Wp, both assignments because article and descriptor reverse line names; AC/DC ratio only, not verified AC capacity","decision":"fixed a=.1, r=.95 from L11; target inverter1 low if control active and x<.95q; both targets for consensus. Compare all and common-active denominators; no masking beyond exact-pair requirement","labels":"published Fault code 0,1,2.1,2.2,2.3,3.1,3.2,4; no imputation. Native duplicates excluded entirely, nonfinite/negative values excluded. Observed runs split at any code change or interval not exactly 5s; no bridging gaps.","environment":"no weather matching or native clock correction; use nominal timestamp equality only"},"receipts":{}}
PINS={"dt2_electrical_production_inverter_1_with_faults.csv":"79f7ca4af39347cf890b47f2b541e5f5","dt3_electrical_production_inverter_2.csv":"5c8f9325643556d1487db20dc6b77cfb"}
def save(name,obj):
    (OUT/name).write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n")
def get(url,timeout=90):
    return urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Academic public evidence audit/1.0","Accept-Encoding":"identity"}),timeout=timeout)
def acquire(name,m,root):
    f=next(x for x in m["files"] if x["key"]==name);n=int(f["size"]);md5=PINS[name]
    assert f["checksum"]=="md5:"+md5 and 1_000_000<n<300_000_000
    p=root/name
    for attempt in range(2):
        h=hashlib.sha256();d=hashlib.md5();size=0
        try:
            if p.exists():
                stream=p.open("rb");out=None
            else:
                stream=get("https://zenodo.org/api/records/7828879/files/"+urllib.parse.quote(name,safe="")+"/content");out=p.open("wb")
            with stream:
                try:
                    for b in iter(lambda:stream.read(1048576),b""):
                        size+=len(b);assert size<=n;h.update(b);d.update(b)
                        if out:out.write(b)
                finally:
                    if out:out.close()
            assert size==n and d.hexdigest()==md5
            break
        except Exception:
            if attempt==1:raise
            p.unlink(missing_ok=True)
    R["receipts"][name]={"bytes":n,"md5":md5,"sha256":h.hexdigest()}
    save("report.json",R)
    return p
def read(p,j):
    # Explicit schema validation; no guess of power quantity.
    hdr=pd.read_csv(p,nrows=0,sep=None,engine="python",encoding="utf-8-sig").columns.tolist()
    def norm(s):return str(s).strip().lower().replace(" ","").replace("_","")
    def choose(names):
        x=[c for c in hdr if norm(c) in names];assert len(x)==1,("schema",j,hdr,names);return x[0]
    t=choose({"timestamp","time","date","datetime","dateandtime","unnamed:0","timeutc+4","timeutc4","datatime","dateheure","time(ret)","time(ret,utc+4)","timeutc+04:00"})
    pw=choose({"pg","pg(w)"})
    fc=choose({"fault"}) if j==1 else None
    cols=[t,pw]+([fc] if fc else [])
    a=pd.read_csv(p,usecols=cols,sep=None,engine="python",encoding="utf-8-sig",dtype=str)
    # No interpretation of timezone shifts, source states local RET UTC+4.
    ts=pd.to_datetime(a[t],errors="coerce",format="mixed")
    if isinstance(ts.dtype,pd.DatetimeTZDtype):ts=ts.dt.tz_localize(None)
    assert pd.api.types.is_datetime64_any_dtype(ts),"mixed timestamp semantics"
    pwr=pd.to_numeric(a[pw],errors="coerce")
    lab=pd.to_numeric(a[fc],errors="coerce") if fc else pd.Series(np.nan,index=a.index)
    b=pd.DataFrame({"t":ts,"p"+str(j):pwr,"fault":lab} if j==1 else {"t":ts,"p"+str(j):pwr})
    good_t=b.t.notna()
    dup=b.loc[good_t].t.duplicated(keep=False)
    d={"rows":len(b),"header":hdr,"timestamp_column":t,"power_column":pw,"fault_column":fc,"invalid_timestamp":int((~good_t).sum()),"duplicate_involved":int(dup.sum()),"finite_power":int(np.isfinite(pwr).sum()),"negative_power":int((np.isfinite(pwr)&(pwr<0)).sum()),"fault_counts":{str(k):int(v) for k,v in lab.value_counts(dropna=False).items()} if j==1 else None}
    b=b.loc[good_t].loc[~dup].sort_values("t")
    d.update(start=b.t.min().isoformat(),end=b.t.max().isoformat(),unique_retained=len(b),spacing_top={str(k):int(v) for k,v in b.t.diff().dt.total_seconds().value_counts().head(10).items()})
    return b,d
def labels(x):
    p=x[:,0];q=x[:,1]
    return np.column_stack([np.where(q<.1,0,np.where(p>=.95*q,1,2)),np.where(p<.1,0,np.where(q>=.95*p,1,2))])
def main(root):
    with get("https://zenodo.org/api/records/7828879",45) as f:m=json.load(f)
    assert str(m["id"])=="7828879" and m["doi"]==R["doi"]
    R["publisher"]={k:m["metadata"].get(k) for k in ["title","version","publication_date","license","access_right"]}
    R["inventory"]=[{"name":f["key"],"bytes":f["size"],"checksum":f["checksum"]} for f in m["files"]]
    save("report.json",R)
    a,ia=read(acquire(list(PINS)[0],m,root),1);R["source_1"]=ia;save("report.json",R)
    b,ib=read(acquire(list(PINS)[1],m,root),2);R["source_2"]=ib;save("report.json",R)
    x=a.merge(b,on="t",how="inner",validate="one_to_one").sort_values("t")
    assert len(x)>0
    start=x.t.min();end=x.t.max();cut=start+(end-start)/4
    v=x[["p1","p2"]].to_numpy(float);fault=x.fault.to_numpy(float)
    complete=np.isfinite(v).all(axis=1)&(v>=0).all(axis=1)
    codes=[0,1,2.1,2.2,2.3,3.1,3.2,4]
    valid=np.isin(fault,codes)
    cal=(x.t<cut).to_numpy()&complete
    test=(x.t>=cut).to_numpy()&complete&valid
    R["support"]={"paired_unique_times":len(x),"unmatched_1":len(a)-len(x),"unmatched_2":len(b)-len(x),"first":start.isoformat(),"last":end.isoformat(),"cutoff":cut.isoformat(),"complete_nonnegative":int(complete.sum()),"unrecognized_fault_paired":int((~valid).sum()),"calibration":int(cal.sum()),"calibration_zero_label":int((cal&(fault==0)).sum()),"calibration_label_counts":{str(k):int((cal&(fault==k)).sum()) for k in codes},"test":int(test.sum())}
    assert cal.any() and test.any()
    scales={"history_all":np.quantile(v[cal],.99,axis=0)}
    if (cal&(fault==0)).any():scales["history_label0"]=np.quantile(v[cal&(fault==0)],.99,axis=0)
    scales.update({"rating_prose_a":np.array([2040,2090]),"rating_prose_b":np.array([2090,2040]),"rating_table_a":np.array([2100,2040]),"rating_table_b":np.array([2040,2100])})
    assert all(np.all(np.isfinite(s)&(s>0)) for s in scales.values())
    R["scales"]={k:s.tolist() for k,s in scales.items()}
    v=v[test];t=x.t[test].reset_index(drop=True);f=fault[test]
    ds={k:labels(v/s) for k,s in scales.items()}
    common_active=np.logical_and.reduce([d[:,0]!=0 for d in ds.values()])
    rr=np.stack([d for k,d in ds.items() if k.startswith("rating_")],axis=0)
    all_d=np.stack(list(ds.values()),axis=0)
    rating_cons=np.all(rr==rr[0:1],axis=0);cons=np.all(all_d==all_d[0:1],axis=0)
    assert np.all(~cons|rating_cons)
    # Direct scalar comparison with independent rank/threshold implementation.
    checks=0
    for i in np.linspace(0,len(v)-1,min(1000,len(v)),dtype=int):
        for k,s in scales.items():
            for j in (0,1):
                z,w=v[i,j]/s[j],v[i,1-j]/s[1-j]
                d=0 if w<.1 else 2 if z<.95*w else 1
                assert d==ds[k][i,j];checks+=1
    R["scalar_checks"]=checks
    R["results"]=[];R["pairwise"]=[];R["consensus"]=[];R["segments"]=[]
    for code in codes:
        group=f==code;active=group&common_active
        for k,d in ds.items():
            R["results"].append({"fault_code":code,"reference":k,"test_rows":int(group.sum()),"control_active":int((group&(d[:,0]!=0)).sum()),"target1_low":int((group&(d[:,0]==2)).sum()),"common_active":int(active.sum()),"common_active_low":int((active&(d[:,0]==2)).sum()),"control_low_common":int((active&(d[:,1]==2)).sum()),"days":int(t[group].dt.date.nunique())})
        for ka,kb in itertools.combinations(ds,2):
            da,db=ds[ka][:,0],ds[kb][:,0]
            R["pairwise"].append({"fault_code":code,"a":ka,"b":kb,"common_active":int(active.sum()),"a_low_b_not":int((active&(da==2)&(db!=2)).sum()),"b_low_a_not":int((active&(db==2)&(da!=2)).sum()),"all_class_disagreement":int((group&(da!=db)).sum())})
        R["consensus"].append({"fault_code":code,"target_times":int(group.sum()),"rating_consensus_target1":int((group&rating_cons[:,0]).sum()),"all_reference_consensus_target1":int((group&cons[:,0]).sum()),"all_ref_consensus_low_target1":int((group&cons[:,0]&(all_d[0,:,0]==2)).sum()),"common_active_all_ref_consensus_low_target1":int((active&cons[:,0]&(all_d[0,:,0]==2)).sum()),"common_active":int(active.sum())})
    # Record-contiguous segments, not counted as independent maintenance interventions.
    df=pd.DataFrame({"t":t,"f":f,"active":common_active})
    seg=(df.f.ne(df.f.shift())|df.t.diff().dt.total_seconds().ne(5)).cumsum()
    for code in codes[1:]:
        for k,d in ds.items():
            v0=pd.DataFrame({"seg":seg,"f":f,"active":common_active,"low":d[:,0]==2})
            z=v0.loc[(v0.f==code)&v0.active].groupby("seg").agg(n=("low","size"),low=("low","sum"))
            R["segments"].append({"fault_code":code,"reference":k,"observed_runs_with_common_active":len(z),"any_low_runs":int((z.low>0).sum()),"all_low_runs":int((z.low==z.n).sum()),"rows":int(z.n.sum())})
    R["status"]="PASS_PAIRED_INDUCED_SHADING_ONLY"
def run(root):
    try:main(root)
    except Exception as e:
        R["status"]="HOLD";R["error_type"]=type(e).__name__;R["error"]=str(e)[:350] if isinstance(e,(AssertionError,KeyError,ValueError)) else "retrieval or parsing failure"
    save("report.json",R)
    save("SHA256.json",{"report.json":hashlib.sha256((OUT/"report.json").read_bytes()).hexdigest()})
    print(R["status"])
if __name__=="__main__":
    import argparse
    a=argparse.ArgumentParser();a.add_argument("--inputs",type=Path);args=a.parse_args()
    if args.inputs:run(args.inputs)
    else:
        with tempfile.TemporaryDirectory() as td:run(Path(td))

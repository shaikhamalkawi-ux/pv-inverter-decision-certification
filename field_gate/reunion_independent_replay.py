"""Independent reader and cross-product replay of pinned Reunion AC data.
Only aggregate outputs leave the runner. Source timestamp equality is nominal,
not a calibrated common physical acquisition time or request/reply latency.
"""
import argparse,csv,datetime,hashlib,itertools,json,tempfile,urllib.request,urllib.parse
from pathlib import Path
import numpy as np
import pyarrow as pa
import pyarrow.csv as pc
import pyarrow.compute as ac
OUT=Path("reunion-independent-output");OUT.mkdir(exist_ok=True)
PINS={
"dt2_electrical_production_inverter_1_with_faults.csv":(202733474,"79f7ca4af39347cf890b47f2b541e5f5","ba2e1f0b4f19663987138f585fce22f74b79b366b39b29e1655c2ee6dbe6a883"),
"dt3_electrical_production_inverter_2.csv":(189397065,"5c8f9325643556d1487db20dc6b77cfb","91e6ac2563e558b37f58b48c1e626c5bd5cfd3aaee02deaaf244eea44fa9ff77")}
EXPECTED={"results":"2b1e1f016a5a12fdf98059ddeea0e47fc8ca099ebe75ab80ca149f81561c53c1","pairwise":"4f52f65558b7a07a4314144014fae9a1a7eac021513aef9b3ddfcf2d612220f8","consensus":"7ceaeceb1a3601fe6cf025076d8e42500b690f6811ea832bcfb2f4264c0788b9"}
REPORT={"status":"HOLD","doi":"10.5281/zenodo.7828879","scope":"Second implementation; compare recorded relative-output labels by experimenter shading codes. No chronic-fault, healthy-state or physical network claim.","receipts":{},"numpy":np.__version__,"arrow":pa.__version__}
def save(n,o):
    (OUT/n).write_text(json.dumps(o,sort_keys=True,indent=2,allow_nan=False)+"\n")
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()
def acquire(root,n):
    size,md5,sha=PINS[n];p=root/n
    if not p.exists():
        for k in range(2):
            try:
                req=urllib.request.Request("https://zenodo.org/api/records/7828879/files/"+urllib.parse.quote(n,safe="")+"/content",headers={"User-Agent":"Academic pinned dataset replay/1.0","Accept-Encoding":"identity"})
                N=0;h=hashlib.sha256();m=hashlib.md5()
                with urllib.request.urlopen(req,timeout=90) as f,p.open("wb") as w:
                    for b in iter(lambda:f.read(1048576),b""):
                        N+=len(b);assert N<=size;h.update(b);m.update(b);w.write(b)
                assert (N,m.hexdigest(),h.hexdigest())==(size,md5,sha)
                break
            except Exception:
                p.unlink(missing_ok=True)
                if k==1:raise
    h=hashlib.sha256();m=hashlib.md5();N=0
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):N+=len(b);h.update(b);m.update(b)
    assert (N,m.hexdigest(),h.hexdigest())==(size,md5,sha)
    REPORT["receipts"][n]={"bytes":N,"md5":m.hexdigest(),"sha256":h.hexdigest()}
    return p
def read(p,first):
    with p.open("r",encoding="utf-8-sig",newline="") as f:
        header=f.readline()
    delim=csv.Sniffer().sniff(header,delimiters=",;\t").delimiter
    cols=["time","Pg"]+(["Fault"] if first else [])
    typ={"time":pa.string(),"Pg":pa.float64()}
    if first:typ["Fault"]=pa.float64()
    tab=pc.read_csv(p,parse_options=pc.ParseOptions(delimiter=delim),convert_options=pc.ConvertOptions(include_columns=cols,column_types=typ,strings_can_be_null=True),read_options=pc.ReadOptions(block_size=4*1024*1024))
    times=tab["time"].combine_chunks()
    assert times.null_count==0
    # Explicitly retain the first 19 ISO local wall-clock characters only if the
    # source has either no suffix or a single consistently documented suffix.
    lengths=ac.utf8_length(times)
    lengths_set=ac.unique(lengths).to_pylist()
    assert min(lengths_set)>=19
    suffixes=ac.unique(ac.utf8_slice_codeunits(times,start=19)).to_pylist()
    assert len(suffixes)==1 and suffixes[0] in ("","Z","+04:00","+0000","+00:00","+0400"),"unexpected time suffix"
    a=ac.utf8_slice_codeunits(times,start=0,stop=19)
    a=ac.replace_substring(a,pattern="T",replacement=" ")
    t=ac.strptime(a,format="%Y-%m-%d %H:%M:%S",unit="ns",error_is_null=False).to_numpy()
    power=tab["Pg"].to_numpy().astype(float)
    f=tab["Fault"].to_numpy().astype(float) if first else None
    order=np.argsort(t,kind="stable");t=t[order];power=power[order]
    if first:f=f[order]
    assert np.all(t[1:]>t[:-1]) and len(t)==2988814
    return t,power,f,{"rows":len(t),"delimiter":delim,"suffix":suffixes[0],"finite_power":int(np.isfinite(power).sum()),"negative_power":int((np.isfinite(power)&(power<0)).sum())}
def main(root):
    p1,p2=[acquire(root,n) for n in PINS]
    t,x,f,a=read(p1,True);u,y,_,b=read(p2,False)
    assert np.array_equal(t,u);assert str(t[0])[:19]=="2021-10-01T14:10:02" and str(t[-1])[:19]=="2023-04-13T17:42:27"
    REPORT["sources"]=[a,b]
    good=np.isfinite(x)&np.isfinite(y)&(x>=0)&(y>=0)
    v=np.column_stack((x,y));codes=[0,1,2.1,2.2,2.3,3.1,3.2,4]
    valid=np.isin(f,codes);cut=t[0]+(t[-1]-t[0])/4
    cal=(t<cut)&good;test=(t>=cut)&good&valid
    assert int(good.sum())==2988804 and int(cal.sum())==529750 and int(test.sum())==2459051 and int((cal&(f==0)).sum())==507697
    s={"history_all":np.quantile(v[cal],.99,axis=0,method="linear"),"history_label0":np.quantile(v[cal&(f==0)],.99,axis=0,method="linear"),"rating_prose_a":np.array([2040,2090]),"rating_prose_b":np.array([2090,2040]),"rating_table_a":np.array([2100,2040]),"rating_table_b":np.array([2040,2100])}
    assert np.array_equal(s["history_all"],[1553.,1627.]) and np.array_equal(s["history_label0"],[1558.,1617.])
    v=v[test];f=f[test];days=t[test].astype("datetime64[D]");keys=list(s)
    # Use exact integer cross-products if all recorded powers and scales are integral;
    # otherwise a distinct cross-multiplication implementation in floating arithmetic.
    is_int=bool(np.equal(v,np.rint(v)).all() and all(np.equal(a,np.rint(a)).all() for a in s.values()))
    REPORT["integer_cross_products"]=is_int
    if is_int:
        assert float(np.max(v))*max(float(np.max(a)) for a in s.values())*20<2**63
        v=v.astype(np.int64);s={k:a.astype(np.int64) for k,a in s.items()}
    ds={}
    for name,sc in s.items():
        d=[]
        for i in (0,1):
            j=1-i
            active=10*v[:,j]>=sc[j]
            low=20*v[:,i]*sc[j]<19*v[:,j]*sc[i]
            a0=np.ones(len(v),dtype=np.int8);a0[low]=2;a0[~active]=0
            d.append(a0)
        ds[name]=np.stack(d,axis=1)
    common=np.logical_and.reduce([d[:,0]!=0 for d in ds.values()])
    st=np.stack([d[:,0] for d in ds.values()])
    rc=(st[2:]==st[2]).all(axis=0);allc=(st==st[0]).all(axis=0)
    results=[];pair=[];cons=[]
    for code in codes:
        sel=f==code;c=sel&common;N=int(sel.sum());C=int(c.sum());D=len(np.unique(days[sel]))
        for name,d in ds.items():
            results.append(dict(fault_code=code,reference=name,test_rows=N,control_active=int((sel&(d[:,0]!=0)).sum()),target1_low=int((sel&(d[:,0]==2)).sum()),common_active=C,common_active_low=int((c&(d[:,0]==2)).sum()),control_low_common=int((c&(d[:,1]==2)).sum()),days=D))
        for a,b in itertools.combinations(keys,2):
            p,q=ds[a][:,0],ds[b][:,0]
            pair.append(dict(fault_code=code,a=a,b=b,common_active=C,a_low_b_not=int((c&(p==2)&(q!=2)).sum()),b_low_a_not=int((c&(q==2)&(p!=2)).sum()),all_class_disagreement=int((sel&(p!=q)).sum())))
        cons.append(dict(fault_code=code,target_times=N,rating_consensus_target1=int((sel&rc).sum()),all_reference_consensus_target1=int((sel&allc).sum()),all_ref_consensus_low_target1=int((sel&allc&(st[0]==2)).sum()),common_active_all_ref_consensus_low_target1=int((c&allc&(st[0]==2)).sum()),common_active=C))
    for name,rows in [("results",results),("pairwise",pair),("consensus",cons)]:
        save(name+".json",rows)
        got=digest(rows);REPORT[name]={"rows":len(rows),"fields":sum(len(r) for r in rows),"expected":EXPECTED[name],"actual":got,"status":"PASS" if got==EXPECTED[name] else "DISCREPANCY_HOLD"}
    REPORT["status"]="PASS_INDEPENDENT_RECORDED_LABELS" if all(REPORT[k]["status"]=="PASS" for k in EXPECTED) else "HOLD_DISCREPANCY"
def run(root):
    try:main(root)
    except Exception as e:
        REPORT.update(status="HOLD",error_type=type(e).__name__,error=str(e)[:250] if isinstance(e,(ValueError,AssertionError,KeyError)) else "source retrieval or parser failure")
    save("report.json",REPORT);save("SHA256.json",{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.name!="SHA256.json"})
    print(REPORT["status"])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--inputs",type=Path);a=p.parse_args()
    if a.inputs:run(a.inputs)
    else:
        with tempfile.TemporaryDirectory() as td:run(Path(td))

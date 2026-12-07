"""Independent raw-byte replay of the L5 Brazil and Cyprus recorded-reference layers.
No raw data in public artifacts. The primary run and this replay share a mathematical
estimand, but use different CSV readers, array assembly and median computations.
Frozen comparison digests were generated from the preceding audit receipts.
"""
import csv, hashlib, io, json, math, urllib.request, urllib.parse, zipfile, datetime, collections, sys, tempfile
from pathlib import Path
import numpy as np
import pyarrow as pa
import pyarrow.csv as pcsv
OUT=Path("independent-replay-output");OUT.mkdir(exist_ok=True)
REPORT={"status":"HOLD","scope":"Publisher-processed reference decisions only; no field fault, communication or physical cap claim","environment":{"python":sys.version,"numpy":np.__version__,"pyarrow":pa.__version__},"receipts":{}}
BRKEYS="member_index cohort devices peer_count missing_peers orientation complete_times opportunities certificates wrong_certificates naive_wrong naive_wrong_on_abstentions ref_0 ref_1 ref_2 cert_0 cert_1 cert_2 endpoint_order_violations".split()
CYKEYS="quantile test_file n certified wrong_cert naive_wrong naive_wrong_when_unresolved ref_0 ref_1 ref_2 cert_0 cert_1 cert_2".split()
EXPECTED={"BR":"fa7324f13b2d9ad22cbd49ba9851fcce4cd878322965f39ec9546854ee6aefca","CY":"71dd04026519b3d8442eb320fa79c5b1b302b3024089670c7c38b4c0ff4dee71"}
PINS={
"BR-PVGen_inverter.zip":(23739670,294085407,"fbdb7cdb328a3e6ffb470f95bc56bcf4","58ec09c4da8e8d61659bda5dd9db5fe27ebaea7bc547117464e910b7aaf902c6"),
"BR-PVGen_metadata.csv":(23739670,3095,"abae1b232035097a55d8534a9ec51ab8","ba45f4dfb557bbfca37c3ee16c8b7d2a5f0aec9fad4e6b6774be760c4852237c"),
"inverters_03.11.2023-09.02.2024.csv":(17775544,12063871,"2f21cad2776a3700d69955fdb2890c5d","eccbb0263cf6eb2df2dceb763af84f7287668a055b97c7730542358fcecd242f"),
"inverters_18.04.2024-04.05.2024.csv":(17775544,2578836,"b93c2f0786d5c3d8b93faa0307cd3c7a","3f2ba51e88a2e1a1f3b18cb70282b8628346ad1fdf6a5ed1f96c86e64309d473"),
"inverters_07.06.2024-25.06.2024.csv":(17775544,3126586,"3c8491b96d0826184dda11d17239f26f","612401d34fb4700db41856d369a768cba799ad23dd0f8d8adbe8a40b1a31c219")}
def canon(rows,keys):
    a=sorted([[r[k] for k in keys] for r in rows])
    return hashlib.sha256(json.dumps(a,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()
def save(name,obj):
    (OUT/name).write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n")
def acquire(name,root):
    rec,size,md5,sha=PINS[name];p=root/name
    if p.exists():
        h=hashlib.sha256();m=hashlib.md5();n=0
        with p.open("rb") as f:
            for b in iter(lambda:f.read(1048576),b""):n+=len(b);h.update(b);m.update(b)
        assert (n,m.hexdigest(),h.hexdigest())==(size,md5,sha),"Existing source differs"
    else:
        for attempt in range(2):
            h=hashlib.sha256();m=hashlib.md5();n=0
            try:
                req=urllib.request.Request(f"https://zenodo.org/api/records/{rec}/files/"+urllib.parse.quote(name,safe="")+"/content",headers={"User-Agent":"Academic pinned recorded reference audit/1.0","Accept-Encoding":"identity"})
                with urllib.request.urlopen(req,timeout=90) as r,p.open("wb") as f:
                    for b in iter(lambda:r.read(1048576),b""):
                        n+=len(b);assert n<=size;h.update(b);m.update(b);f.write(b)
                assert (n,m.hexdigest(),h.hexdigest())==(size,md5,sha),"Publisher object differs"
                break
            except Exception:
                p.unlink(missing_ok=True)
                if attempt==1:raise
    REPORT["receipts"][name]={"bytes":size,"sha256":sha,"md5":md5,"record":rec}
    return p
def labels(x,q):
    # Deliberately distinct from nested where; correct boundary inclusions.
    d=np.full(q.shape,2,dtype=np.int8)
    d[x>=.95*q]=1;d[q<.1]=0
    return d
def median_sorted(a):
    m=a.shape[1];assert m>0
    return a[:,m//2] if m%2 else (a[:,m//2-1]+a[:,m//2])/2
def bounds(v,m,k):
    def low(r):return np.zeros(len(v)) if r<k else v[:,r-k]
    def high(r):return np.full(len(v),np.inf) if r>=v.shape[1] else v[:,r]
    a=m//2
    return (low(a),high(a)) if m%2 else ((low(a-1)+low(a))/2,(high(a-1)+high(a))/2)
def cohort(w,scales,i,n,c):
    if not len(w) or not np.all(np.isfinite(scales)&(scales>0)):return []
    x=w/scales
    assert np.isfinite(x).all() and (x>=0).all()
    m=n-1;out=[]
    for k in sorted({1,m//2,(m+1)//2}):
        for orient in [1,-1]:
            counters=np.zeros(12,dtype=np.int64)
            for j in range(n):
                peer=[(j+orient*h)%n for h in range(1,n)]
                r=labels(x[:,j],median_sorted(np.sort(x[:,peer],axis=1)))
                v=np.sort(x[:,peer[k:]],axis=1)
                lo,hi=bounds(v,m,k);a=labels(x[:,j],lo);b=labels(x[:,j],hi)
                ok=a==b;wrong=ok&(a!=r);err=labels(x[:,j],median_sorted(v))!=r
                counters+=np.array([len(x),ok.sum(),wrong.sum(),err.sum(),(err&~ok).sum(),*[(r==h).sum() for h in range(3)],*[(ok&(r==h)).sum() for h in range(3)],(a>b).sum()])
            out.append(dict(member_index=i,cohort=c,devices=n,peer_count=m,missing_peers=k,orientation=orient,complete_times=len(x),**dict(zip(BRKEYS[7:],map(int,counters)))))
    return out
def brazil(root):
    zp=acquire("BR-PVGen_inverter.zip",root);mp=acquire("BR-PVGen_metadata.csv",root)
    with mp.open(newline="",encoding="utf-8-sig") as f: ids={r["id"].strip() for r in csv.DictReader(f)}
    assert len(ids)==51
    cols=["datetime","inverter_id","ps_id","total_active_power_w","interpolated_keys_total_active_power_w","document_count_total_active_power_w"]
    allrows=[];members=[];seen=set()
    with zipfile.ZipFile(zp) as z:
        cs=sorted([x for x in z.infolist() if not x.is_dir() and x.filename.lower().endswith(".csv")],key=lambda x:x.filename)
        assert len(cs)==51 and len({x.filename for x in cs})==51
        for i,x in enumerate(cs,1):
            # Arrow parser, independent of pandas/pivot used by the primary evaluation.
            with z.open(x) as f:
                t=pcsv.read_csv(f,convert_options=pcsv.ConvertOptions(include_columns=cols,column_types={k:pa.string() for k in cols},strings_can_be_null=True))
            pid=set(t["ps_id"].to_pylist());assert len(pid)==1;pid=pid.pop();assert pid in ids and pid not in seen;seen.add(pid)
            assert Path(x.filename).stem==pid
            ts=t["datetime"].to_numpy();dev=t["inverter_id"].to_numpy()
            assert all(a is not None for a in ts) and all(a is not None for a in dev)
            try:dev=dev.astype(np.int64)
            except (ValueError,TypeError):dev=dev.astype(str)
            uniq,ti=np.unique(ts,return_inverse=True);roster,di=np.unique(dev,return_inverse=True)
            # Every source timestamp has a UTC date-time interpretation; reject unexpected timezone.
            parsed=[]
            for s in uniq:
                a=datetime.datetime.fromisoformat(str(s).replace("Z","+00:00"))
                if a.tzinfo is not None:a=a.astimezone(datetime.timezone.utc).replace(tzinfo=None)
                parsed.append(np.datetime64(a,"ns"))
            times=np.array(parsed,dtype="datetime64[ns]")
            assert np.all(times[1:]>times[:-1]),"Source time order not lexical"
            n=len(roster);nt=len(times);assert n>=4
            key=ti*n+di;assert len(np.unique(key))==len(key)
            def number(col):
                vals=t[col].to_pylist()
                def convert(s):
                    try:return float(s)
                    except (ValueError,TypeError):return np.nan
                return np.fromiter((convert(s) for s in vals),float,count=len(vals))
            p=number(cols[3]);dc=number(cols[5])
            f=np.array([(str(v).strip().lower() if v is not None else "") in ("true","1","1.0") for v in t[cols[4]].to_pylist()])
            good=np.isfinite(p)&(p>=0);s=good&~f&np.isfinite(dc)&(dc>0)&(dc==np.floor(dc))
            a=np.full((nt,n),np.nan);b=np.full_like(a,np.nan)
            a[ti[good],di[good]]=p[good];b[ti[s],di[s]]=p[s]
            cutoff=times[0]+(times[-1]-times[0])/4
            cal=times<cutoff;test=(~cal)&(times==times.astype("datetime64[h]"))
            with np.errstate(invalid="ignore"):
                scale=np.nanquantile(a[cal],.99,axis=0,method="linear");sscale=np.nanquantile(b[cal],.99,axis=0,method="linear")
            w=a[test];u=b[test];w=w[np.isfinite(w).all(axis=1)];u=u[np.isfinite(u).all(axis=1)]
            for c,v,sc in [("all_processed",w,scale),("explicit_true_excluded_positive_doc_same_scale",u,scale),("explicit_true_excluded_positive_doc_recalibrated",u,sscale)]:
                allrows.extend(cohort(v,sc,i,n,c))
            members.append({"member_index":i,"embedded_id":pid,"rows":len(t),"devices":n,"test_times":len(w),"sensitivity_times":len(u),"positive_scale_n":int((np.isfinite(scale)&(scale>0)).sum()),"positive_sensitivity_scale_n":int((np.isfinite(sscale)&(sscale>0)).sum())})
            print("Brazil member",i,"of",len(cs),flush=True)
    assert seen==ids and sum(r["rows"] for r in members)==14400480 and sum(r["devices"] for r in members)==610
    save("brazil_results.json",allrows);save("brazil_members.json",members)
    got=canon(allrows,BRKEYS)
    return {"status":"PASS" if got==EXPECTED["BR"] else "DISCREPANCY_HOLD","expected_sha256":EXPECTED["BR"],"actual_sha256":got,"rows":len(allrows),"fields":len(BRKEYS),"dependent_evaluations":sum(r["opportunities"] for r in allrows),"wrong_certificates":sum(r["wrong_certificates"] for r in allrows),"plants":len({r["member_index"] for r in allrows if r["cohort"]=="all_processed"})}
def cyprus(root):
    names=[k for k in PINS if k.startswith("inverters_")];p=[];clocks=collections.Counter()
    for name in names:
        path=acquire(name,root)
        # Independent vectorized evaluator; preserve original wall-clock convention.
        rows=[]
        with path.open(newline="",encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                try:t=datetime.datetime.fromisoformat(r["date"].strip().replace("Z","+00:00")).replace(tzinfo=None)
                except (TypeError,ValueError):continue
                vv=[]
                for j in range(1,4):
                    try:v=float(r[f"inverter{j}"]);vv.append(v if np.isfinite(v) and v>=0 else np.nan)
                    except (TypeError,ValueError):vv.append(np.nan)
                rows.append((t,vv));clocks[t]+=1
        p.append(rows)
    y=[np.array([v for t,v in rr if clocks[t]==1]) for rr in p];out=[]
    for q in [.95,.99,.995]:
        scales=np.nanquantile(y[0],q,axis=0,method="linear");assert np.all(scales>0)
        for h in [1,2]:
            x=y[h]/scales;x=x[np.isfinite(x).all(axis=1)];ct=np.zeros(11,dtype=np.int64)
            for i in range(3):
                peers=[j for j in range(3) if j!=i];ref=labels(x[:,i],(x[:,peers[0]]+x[:,peers[1]])/2)
                for j in peers:
                    vis=x[:,j];ok=(vis/2>=.1)&(x[:,i]<.95*vis/2);err=labels(x[:,i],vis)!=ref
                    ct+=np.array([len(x),ok.sum(),(ok&(ref!=2)).sum(),err.sum(),(err&~ok).sum(),*[(ref==v).sum() for v in range(3)],*[(ok&(ref==v)).sum() for v in range(3)]])
            out.append(dict(quantile=q,test_file=names[h],**dict(zip(CYKEYS[2:],map(int,ct)))))
    save("cyprus_results.json",out);got=canon(out,CYKEYS)
    return {"status":"PASS" if got==EXPECTED["CY"] else "DISCREPANCY_HOLD","expected_sha256":EXPECTED["CY"],"actual_sha256":got,"rows":len(out),"fields":len(CYKEYS),"dependent_evaluations":sum(r["n"] for r in out),"wrong_certificates":sum(r["wrong_cert"] for r in out)}
def main(root):
    for name,fn in [("cyprus",cyprus),("brazil",brazil)]:
        try:REPORT[name]=fn(root)
        except Exception as e:REPORT[name]={"status":"HOLD","type":type(e).__name__,"reason":str(e)[:200] if isinstance(e,(ValueError,AssertionError,KeyError)) else "Source retrieval or parser failure"}
        save("report.json",REPORT)
    REPORT["status"]="PASS_INDEPENDENT_PUBLISHED_BYTES" if all(REPORT[k]["status"]=="PASS" for k in ("cyprus","brazil")) else "HOLD"
    save("report.json",REPORT)
    save("SHA256.json",{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.name!="SHA256.json"})
    print(REPORT["status"],flush=True)
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--inputs",type=Path);a=p.parse_args()
    if a.inputs:main(a.inputs)
    else:
        with tempfile.TemporaryDirectory() as d:main(Path(d))

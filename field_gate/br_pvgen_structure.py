"""BR-PVGen V2 source intake and recorded support audit.
Author-selected protocol before opening archive: whole archive MD5/size; all CSV members;
per plant/device/time support; no imputation, no physical cap or network claim.
Only metadata, source documentation, and aggregate counts leave runner.
"""
import csv, hashlib, io, json, re, time, urllib.request, urllib.parse, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
OUT=Path("br-pvgen-output"); OUT.mkdir(exist_ok=True)
BASE="https://zenodo.org/api/records/23739670/files/"
PIN={"README.md":(12269,"0ef578e5cf924f8681dd4c6b28ee610a"),"BR-PVGen_metadata.csv":(3095,"abae1b232035097a55d8534a9ec51ab8"),"BR-PVGen_inverter.zip":(294085407,"fbdb7cdb328a3e6ffb470f95bc56bcf4")}
report={"doi":"10.5281/zenodo.23739670","status":"HOLD","receipts":{},"members":[],"scope":"Publisher-processed records, not raw native clocks, not independent physical truth, no aggregate or hard-cap admission."}
def dl(name):
    size,md5=PIN[name];p=Path(name);attempts=[]
    for a in range(2):
        try:
            req=urllib.request.Request(BASE+urllib.parse.quote(name,safe="")+"/content",headers={"User-Agent":"METER public academic evidence audit/1.0","Accept-Encoding":"identity"})
            h=hashlib.md5();s=hashlib.sha256();n=0
            with urllib.request.urlopen(req,timeout=65) as r,open(p,"wb") as f:
                while True:
                    b=r.read(1024*1024)
                    if not b:break
                    n+=len(b)
                    if n>size:raise ValueError("publisher size cap exceeded")
                    h.update(b);s.update(b);f.write(b)
            attempts.append({"attempt":a+1,"bytes":n,"md5":h.hexdigest(),"sha256":s.hexdigest(),"match":n==size and h.hexdigest()==md5})
            if n==size and h.hexdigest()==md5:
                report["receipts"][name]={"status":"MATCH","attempts":attempts,"bytes":n,"md5":md5,"sha256":s.hexdigest()};return p
        except Exception as e:attempts.append({"attempt":a+1,"error_type":type(e).__name__})
    report["receipts"][name]={"status":"HOLD","attempts":attempts}
    raise ValueError("Pinned retrieval failed: "+name)
def pick(cols,candidates):
    norm=lambda c:re.sub(r"[^a-z0-9]","",str(c).lower())
    matched=[c for c in cols if norm(c) in candidates]
    return matched[0] if len(matched)==1 else None
def main():
    rd=dl("README.md")
    # README is public CC BY 4.0 source documentation; preserve exact publisher bytes.
    (OUT/"PUBLISHER_README.md").write_bytes(rd.read_bytes())
    md=dl("BR-PVGen_metadata.csv");meta=pd.read_csv(md)
    report["metadata"]={"rows":len(meta),"columns":list(meta.columns),"unique_plant_id":int(meta["id"].nunique()) if "id" in meta else None}
    zp=dl("BR-PVGen_inverter.zip")
    with zipfile.ZipFile(zp) as z:
        cs=[x for x in z.infolist() if not x.is_dir() and x.filename.lower().endswith(".csv")]
        assert len(cs)>0 and len(cs)<=100
        assert sum(x.file_size for x in cs)<=6_000_000_000
        assert len({x.filename for x in cs})==len(cs)
        report["archive"]={"csv_members":len(cs),"total_entries":len(z.infolist()),"uncompressed_csv_bytes":sum(x.file_size for x in cs)}
        for i,x in enumerate(sorted(cs,key=lambda q:q.filename)):
            print("member",i+1,"of",len(cs),flush=True)
            # Never release source rows; read all member bytes, validating CRC on close.
            with z.open(x) as f:df=pd.read_csv(f,low_memory=False)
            cols=list(df.columns)
            t=pick(cols,{"timestamp","datetime","date","time","datatime","measurementtime","recordedat"})
            d=pick(cols,{"inverterid","inverter","deviceid"})
            p=pick(cols,{"activepower","activepowerkw","activepowerw","activepowermw","acpower","acpowerkw","poweractive","potenciaativa"})
            flags=pick(cols,{"interpolatedkeys","interpolationflags","interpolated","isinterpolated"})
            # Anonymized publisher member names not needed for output; use hash and ordinal.
            r={"member_index":i+1,"member_name_sha256":hashlib.sha256(x.filename.encode()).hexdigest(),"crc32":format(x.CRC,"08x"),"size":x.file_size,"rows":len(df),"columns":cols,"timestamp_column":t,"device_column":d,"power_column_candidate":p,"interpolation_column":flags}
            report["members"].append(r)
            if flags:
                s=df[flags].fillna("").astype(str).str.strip()
                r["interpolation_raw_categories_top20"]={str(k)[:120]:int(v) for k,v in s.value_counts().head(20).items()}
                r["interpolation_nonempty_nontrivial"]=int((~s.str.lower().isin(["","[]","{}","null","none","nan","false","0"])).sum())
            if not t or not d:continue
            tt=pd.to_datetime(df[t],errors="coerce",utc=True)
            dev=df[d]
            valid=tt.notna()&dev.notna()
            key=pd.DataFrame({"t":tt[valid],"d":dev[valid]})
            dup=key.duplicated(["t","d"],keep=False)
            r.update({"invalid_key_rows":int((~valid).sum()),"distinct_devices":int(key.d.nunique()),"distinct_timestamps":int(key.t.nunique()),"duplicate_involved_key_rows":int(dup.sum()),"start":key.t.min().isoformat() if len(key) else None,"end":key.t.max().isoformat() if len(key) else None})
            n=int(key.d.nunique())
            v=key.loc[~dup]
            r["complete_key_times"]=int((v.groupby("t").d.nunique()==n).sum())
            r["observed_device_count_per_time"]={str(k):int(v) for k,v in v.groupby("t").d.nunique().value_counts().sort_index().items()}
            if not p:continue
            power=pd.to_numeric(df[p],errors="coerce").to_numpy(dtype=float)
            finite=np.isfinite(power)
            nonnegative=finite&(power>=0)
            r["power_finite"]=int(finite.sum());r["power_negative"]=int((finite&(power<0)).sum());r["power_zero"]=int((finite&(power==0)).sum())
            good=key.loc[~dup & pd.Series(nonnegative[key.index],index=key.index)]
            r["complete_finite_nonnegative_times"]=int((good.groupby("t").d.nunique()==n).sum())
            del df
    report["status"]="PASS_ARCHIVE_IDENTITY_AND_STRUCTURE"
    report["totals"]={"csv_rows":sum(x["rows"] for x in report["members"]),"members_with_key_schema":sum(bool(x.get("timestamp_column") and x.get("device_column")) for x in report["members"]),"members_with_candidate_power":sum(bool(x.get("power_column_candidate")) for x in report["members"]),"device_count_histogram":{str(k):int(v) for k,v in pd.Series([x.get("distinct_devices") for x in report["members"]]).value_counts().sort_index().items()}}
try:main()
except Exception as e:
    report["error_type"]=type(e).__name__;report["error"]=str(e)[:200] if isinstance(e,(ValueError,AssertionError,KeyError)) else "retrieval/parse failure"
p=OUT/"report.json";p.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
(OUT/"SHA256.json").write_text(json.dumps({f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(OUT.iterdir()) if f.name!="SHA256.json"},indent=2)+"\n")
print(report["status"],flush=True)

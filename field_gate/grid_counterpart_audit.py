"""Pinned publisher counterparts and aggregate-only structural diagnostics.
No raw telemetry, identifiers, location records, signed URLs, or credentials in outputs.
All observational claims remain HOLD for physical/transaction admission.
"""
import collections as C,csv,hashlib,io,json,math,statistics,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from datetime import datetime,timezone
OUT=Path("field-grid-output");OUT.mkdir(exist_ok=True)
report={"scope":"Public source identity and descriptive recorded-field comparisons only; no field readback or metrological admission","utc":datetime.now(timezone.utc).isoformat(),"sources":{}}
def get(url,cap):
    req=urllib.request.Request(url,headers={"User-Agent":"PV academic source identity audit/1.0","Accept":"*/*","Accept-Encoding":"identity"})
    with urllib.request.urlopen(req,timeout=35) as r:
        b=r.read(cap+1)
        if len(b)>cap: raise ValueError("response size limit")
        return b
def inv(ds):
    x=json.loads(get("https://data.mendeley.com/public-api/datasets/"+ds+"/files?folder_id=root&version=2",2_000_000))
    if isinstance(x,dict):x=x["files"]
    return x
def read_pinned(files,name,size,sha):
    matches=[x for x in files if x.get("filename",x.get("name"))==name]
    evidence={"filename":name,"expected_bytes":size,"expected_sha256":sha,"attempts":[]}
    report.setdefault("pinned_attempts",[]).append(evidence)
    if len(matches)!=1:raise ValueError("exact file identity not unique")
    cd=matches[0].get("content_details",{})
    evidence["publisher_metadata_matches"]=(cd.get("sha256_hash")==sha and int(cd.get("size",-1))==size)
    if not evidence["publisher_metadata_matches"]:raise ValueError("publisher metadata not pinned identity")
    u=cd.get("download_url") or matches[0].get("download_url")
    h=urllib.parse.urlparse(u).hostname or ""
    if not(h=="mendeley.com" or h.endswith(".mendeley.com") or h.endswith(".elsevier.com")):raise ValueError("unexpected source host")
    for attempt in range(2):
        try:
            req=urllib.request.Request(u,headers={"User-Agent":"METER-F2 public academic evidence audit/1.0","Accept":"*/*","Accept-Encoding":"identity"})
            with urllib.request.urlopen(req,timeout=35) as res:
                b=res.read(size+1)
                rec={"attempt":attempt+1,"http_status":res.status,"content_type":res.headers.get("Content-Type"),"content_encoding":res.headers.get("Content-Encoding"),"received_bytes_up_to_cap":len(b),"sha256_received":hashlib.sha256(b).hexdigest(),"match":len(b)==size and hashlib.sha256(b).hexdigest()==sha}
                evidence["attempts"].append(rec)
                if rec["match"]:return b,{"filename":name,"bytes":size,"sha256":sha}
        except urllib.error.HTTPError as e:evidence["attempts"].append({"attempt":attempt+1,"http_status":e.code,"error":"HTTPError"})
        except Exception as e:evidence["attempts"].append({"attempt":attempt+1,"error":type(e).__name__})
    raise ValueError("pinned object not acquired: "+name)
def rows(b):
    d=csv.DictReader(io.StringIO(b.decode("utf-8-sig")))
    data=list(d)
    if not d.fieldnames or any(None in r for r in data):raise ValueError("malformed CSV")
    return d.fieldnames,data
def num(x):
    try:
        v=float(x);return v if math.isfinite(v) else None
    except (TypeError,ValueError):return None
def counts(x):return {str(k):v for k,v in sorted(C.Counter(x).items(),key=lambda t:str(t[0]))}
def schema(cols,rr):
    return {"columns":cols,"rows":len(rr),"missing_counts":{c:sum(r[c] is None or r[c].strip().lower() in ("","nan","null","na","none") for r in rr) for c in cols}}
def stat(vals):
    a=sorted(vals)
    return {"n":len(a),"min":a[0],"median":statistics.median(a),"p95_nearest_rank":a[math.ceil(.95*len(a))-1],"max":a[-1]} if a else {"n":0}
try:
    files=inv("9fdvyjrf67")
    g,gr=read_pinned(files,"Grid export data.csv",2481388,"cef567d2225df0f30257ca61006c929b4e52f92d86702ceb18a3417db2d11cfa")
    a,ar=read_pinned(files,"Inverter SCADA.csv",2339384,"29d20c5f06cbdbd95dace90bdca816de80354a6bb5886c1eabcc04a01f227dcc")
    gc,gg=rows(g);ac,aa=rows(a)
    s={"status":"EXACT_PUBLISHER_HASH_MATCH","receipts":[gr,ar],"grid":schema(gc,gg),"inverter":schema(ac,aa)}
    report["sources"]["SCADA_v2"]=s
    if "timestamp" not in gc or not {"timestamp","inverter_id","ac_power_kw"}<=set(ac):raise ValueError("unrecognized timestamp schema")
    gt=C.defaultdict(list);at=C.defaultdict(list)
    for r in gg:gt[r["timestamp"]].append(r)
    for r in aa:at[r["timestamp"]].append(r)
    complete={t:sum(num(r["ac_power_kw"]) for r in q) for t,q in at.items() if len(q)==8 and len({r["inverter_id"] for r in q})==8 and all(num(r["ac_power_kw"]) is not None for r in q)}
    s["timestamp_structure"]={"grid_distinct":len(gt),"inverter_distinct":len(at),"grid_rows_per_timestamp":counts(map(len,gt.values())),"shared_nominal_timestamps":len(gt.keys()&at.keys()),"grid_only":len(gt.keys()-at.keys()),"inverter_only":len(at.keys()-gt.keys()),"complete_inverter_times":len(complete),"complete_with_grid":len(gt.keys()&complete.keys())}
    energy_cols=[c for c in gc if "export" in c.lower() and "kwh" in c.lower()]
    s["grid_explicit_export_kwh_columns"]=energy_cols
    for c in energy_cols:
        # Only unique single-row time bins may be paired; don't sum duplicates.
        uniq={t:num(q[0][c]) for t,q in gt.items() if len(q)==1}
        match=[(complete[t],v) for t,v in uniq.items() if t in complete and v is not None]
        s["recorded_energy_diagnostic"]={"column":c,"unique_time_finite_pairs":len(match),"negative_export":sum(v<0 for p,v in match),"zero_export":sum(v==0 for p,v in match),"positive_inverter_sum_pairs":sum(p>0 for p,v in match),"ratio_2_times_kwh_over_kw":stat([2*v/p for p,v in match if p>0]),"scope":"Nominal timestamps only; 2*kWh is hypothetical 30-min mean; no verified integration window, independence, net-load boundary, or true power balance"}
        s["within_time_energy_value_multiplicity"]=counts(len({r[c] for r in q}) for q in gt.values())
    if "inverter_id" in gc:
        ka=C.Counter((r["timestamp"],r["inverter_id"]) for r in aa);kg=C.Counter((r["timestamp"],r["inverter_id"]) for r in gg)
        s["grid_device_key_structure"]={"shared_unique_keys":sum(ka[k]==kg[k]==1 for k in ka.keys()&kg.keys()),"grid_duplicate_keys":sum(v>1 for v in kg.values()),"grid_distinct_devices":len({r["inverter_id"] for r in gg})}
except Exception as e:report["sources"].setdefault("SCADA_v2",{}).update(status="HOLD",error=type(e).__name__,detail=str(e)[:160] if isinstance(e,ValueError) else "retrieval or schema error")
try:
    files=inv("4zgsckxpdy")
    d,dr=read_pinned(files,"devices.csv",7213,"5ab654e5ecf32e1e34a9b0740cc9cb047c399eb838447c35df88b5ed6ad8362f")
    st,sr=read_pinned(files,"stations.csv",778,"da84df6944208e5b53eab8554e9b5ea2b06945a6fe7918026352004a10483d2b")
    dc,dd=rows(d);sc,ss=rows(st)
    r={"status":"EXACT_PUBLISHER_HASH_MATCH","receipts":[dr,sr],"devices":schema(dc,dd),"stations":schema(sc,ss)}
    report["sources"]["SolarMagix_v2"]=r
    if "max_power" in dc:
        r["max_power_as_recorded"]=stat([x for z in dd if (x:=num(z["max_power"])) is not None])
        r["max_power_nonfinite"]=sum(num(z["max_power"]) is None for z in dd)
        r["max_power_nonpositive"]=sum((num(z["max_power"]) or 0)<=0 for z in dd if num(z["max_power"]) is not None)
    for c in dc:
        if c.lower() in {"station_id","power_station_id","plant_id"}:
            r["device_counts_per_station"]=counts(C.Counter(x[c] for x in dd).values())
    r["scope"]="Published device inventory; capacity provenance may mix API and imputation; no hard-cap admission"
except Exception as e:report["sources"].setdefault("SolarMagix_v2",{}).update(status="HOLD",error=type(e).__name__,detail=str(e)[:160] if isinstance(e,ValueError) else "retrieval or schema error")
try:
    rec=json.loads(get("https://zenodo.org/api/records/23739670",2_000_000))
    if rec.get("metadata",{}).get("doi",rec.get("doi"))!="10.5281/zenodo.23739670":raise ValueError("DOI mismatch")
    fi={x["key"]:x for x in rec["files"]}
    receipts=[];data={}
    for name,md5 in [("BR-PVGen_metadata.csv","abae1b232035097a55d8534a9ec51ab8"),("README.md","0ef578e5cf924f8681dd4c6b28ee610a")]:
        f=fi[name]
        if f["checksum"]!="md5:"+md5:raise ValueError("publisher checksum changed")
        b=get("https://zenodo.org/api/records/23739670/files/"+name+"/content",50000)
        if len(b)!=f["size"] or hashlib.md5(b).hexdigest()!=md5:raise ValueError("publisher MD5 mismatch")
        receipts.append({"filename":name,"bytes":len(b),"md5":md5,"sha256":hashlib.sha256(b).hexdigest()})
        data[name]=b
    cc,rr=rows(data["BR-PVGen_metadata.csv"])
    r={"status":"PINNED_METADATA_MD5_MATCH","receipts":receipts,"metadata":schema(cc,rr),"file_inventory":[{"key":f["key"],"bytes":f["size"],"checksum":f["checksum"]} for f in rec["files"]],"scope":"Metadata only; no inverter telemetry acquired, no independent aggregate established"}
    readme=data["README.md"].decode("utf-8").lower()
    r["README_literal_field_presence"]={key:key in readme for key in ["interpolated_keys","document_count","inverter_id","nominal_power_mw","meter","request","reply"]}
    report["sources"]["BR_PVGen_v2"]=r
except Exception as e:report["sources"].setdefault("BR_PVGen_v2",{}).update(status="HOLD",error=type(e).__name__,detail=str(e)[:160] if isinstance(e,ValueError) else "retrieval or schema error")
report["decision"]="HOLD_PHYSICAL_AND_TRANSACTION_ADMISSION"
(OUT/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
(OUT/"SHA256.json").write_text(json.dumps({"report.json":hashlib.sha256((OUT/"report.json").read_bytes()).hexdigest()},indent=2)+"\n")
print(json.dumps({k:v.get("status") for k,v in report["sources"].items()}))

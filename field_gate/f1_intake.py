"""F1 read-only public source gate. No attacks, no live devices, no credential or packet capture access.
Freeze source versions; only official public HTTP APIs, bounded responses, no remote code execution.
Outputs source metadata and field schema evidence; no physical/communication admission by inference.
"""
import csv, hashlib, io, json, re, urllib.request, urllib.error, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
OUT=Path("field-gate-output"); OUT.mkdir(exist_ok=True)
MAX_META=8*1024*1024
MAX_DATA=12*1024*1024
results={}
def get(url, limit=MAX_META):
    req=urllib.request.Request(url,headers={"User-Agent":"METER-F1 academic public metadata audit/1.0","Accept":"application/json, text/csv, */*"})
    with urllib.request.urlopen(req,timeout=25) as r:
        if r.status!=200: raise ValueError("HTTP "+str(r.status))
        data=r.read(limit+1)
        if len(data)>limit: raise ValueError("Bounded download limit exceeded")
        return data, {"status":r.status,"final_url":r.geturl(),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"md5":hashlib.md5(data).hexdigest(),"content_type":r.headers.get("Content-Type")}
def fetch_json(tag,url):
    try:
        data,rec=get(url)
        obj=json.loads(data)
        (OUT/(tag+".json")).write_bytes(data)
        results[tag]={"receipt":rec,"status":"METADATA_ACQUIRED"}
        return obj
    except Exception as exc:
        results[tag]={"status":"UNAVAILABLE","error":str(exc)[:240],"url":url}
        return None
sources={
 "gsbp":{"doi":"10.5281/zenodo.23198408","zenodo":"23198408"},
 "scada":{"doi":"10.17632/9fdvyjrf67.2","mendeley":"9fdvyjrf67","version":2},
 "solarmagix":{"doi":"10.17632/4zgsckxpdy.2","mendeley":"4zgsckxpdy","version":2}
}
for key,s in sources.items():
    obj=fetch_json(key+"_datacite","https://api.datacite.org/dois/"+s["doi"])
    if obj:
        a=obj.get("data",{}).get("attributes",{})
        results[key+"_datacite"]["identity"]={k:a.get(k) for k in ["doi","titles","publicationYear","version","rightsList","url"]}
    if "zenodo" in s:
        z=fetch_json(key+"_record","https://zenodo.org/api/records/"+s["zenodo"])
        if z:
            meta=z.get("metadata",{})
            results[key+"_record"]["identity"]={"doi":z.get("doi"),"title":meta.get("title"),"version":meta.get("version"),"license":meta.get("license"),"access":meta.get("access_right"),"files":[{"name":f.get("key"),"size":f.get("size"),"checksum":f.get("checksum")} for f in z.get("files",[])]}
    else:
        u="https://data.mendeley.com/public-api/datasets/"+s["mendeley"]+"/files?version="+str(s["version"])
        f=fetch_json(key+"_files",u)
        if f:
            files=f if isinstance(f,list) else f.get("files",[])
            results[key+"_files"]["file_inventory"]=[{k:x.get(k) for k in ["id","filename","name","size","content_details","download_url"] if k in x} for x in files if isinstance(x,dict)]
# For the explicitly public SCADA CSV only, do bounded direct read and audit structure.
# Do not expose per-row identifiers, raw telemetry, IPs or credential values in logs.
# Raw acquisition is made only when the publisher metadata establishes CC BY 4.0.
def is_ccby(obj):
    t=json.dumps(obj).lower()
    return ("creativecommons.org/licenses/by/4.0" in t or "cc-by-4.0" in t or "cc by 4.0" in t)
def read_saved(name):
    p=OUT/(name+".json");return json.loads(p.read_bytes()) if p.exists() else None
try:
    dc=read_saved("scada_datacite")
    f=read_saved("scada_files")
    if not dc or not f or not is_ccby(dc): raise ValueError("Publisher license or inventory not established")
    files=f if isinstance(f,list) else f.get("files",[])
    candidates=[x for x in files if str(x.get("filename",x.get("name",""))).casefold()=="inverter scada.csv"]
    if len(candidates)!=1: raise ValueError("Exact inverter SCADA.csv not uniquely identified")
    x=candidates[0]; detail=x.get("content_details") or {}
    url=x.get("download_url") or detail.get("download_url") or detail.get("downloadUrl")
    if not isinstance(url,str): raise ValueError("No grounded public download URL")
    host=urllib.parse.urlparse(url).hostname or ""
    if not (host.endswith(".mendeley.com") or host=="mendeley.com" or host.endswith(".elsevier.com")): raise ValueError("Unrecognized publisher download host")
    data,receipt=get(url,MAX_DATA)
    if receipt["content_type"] and "text/html" in receipt["content_type"]: raise ValueError("HTML instead of CSV")
    if x.get("size") is not None and isinstance(x.get("size"),int) and x["size"]!=len(data): raise ValueError("Source size mismatch")
    sha=detail.get("sha256") or x.get("sha256")
    if sha and re.fullmatch(r"[a-fA-F0-9]{64}",str(sha)) and sha.lower()!=receipt["sha256"]:raise ValueError("Source hash mismatch")
    decoded=data.decode("utf-8-sig")
    rd=csv.DictReader(io.StringIO(decoded))
    headers=rd.fieldnames or []
    if not headers: raise ValueError("No CSV schema")
    # Only counts/schema; no personal data or device identities printed.
    timestamp_fields=[c for c in headers if re.search(r"(timestamp|date.?time|^date$|^time$)",c,re.I)]
    device_fields=[c for c in headers if re.search(r"(inverter|device.?id)",c,re.I)]
    ac_fields=[c for c in headers if re.search(r"(ac.?power|power.?ac|active.?power)",c,re.I)]
    communication_fields=[c for c in headers if re.search(r"(request|reply|response|latency|round.?trip|retry|timeout|poll|receive|arrival|transaction|packet|ack|snapshot)",c,re.I)]
    miss={c:0 for c in headers}; unique={c:set() for c in device_fields}; n=0; duplicates=0; keys=set()
    for row in rd:
        n+=1
        for c in headers: miss[c]+=int((row.get(c) or "").strip().lower() in {"","nan","na","null","none"})
        for c in device_fields:
            if len(unique[c])<100000:unique[c].add(row.get(c))
        if timestamp_fields and device_fields:
            k=(row.get(timestamp_fields[0]),row.get(device_fields[0]))
            if k in keys:duplicates+=1
            keys.add(k)
    # Preserve verified public source exactly; no imputed rows admitted as original.
    (OUT/"SCADA_original.csv").write_bytes(data)
    results["scada_csv"]={"status":"ACQUIRED_SCHEMA_ONLY","receipt":receipt,"rows":n,"columns":headers,"missing_counts":miss,"timestamp_candidates":timestamp_fields,"device_candidates":device_fields,"distinct_device_counts":{k:len(v) for k,v in unique.items()},"ac_power_candidates":ac_fields,"communication_candidates":communication_fields,"duplicate_timestamp_device":duplicates,"admission":"HOLD; publisher describes interpolation; no actual readback claim"}
except Exception as e:
    results["scada_csv"]={"status":"NOT_ACQUIRED","reason":str(e)[:240]}
# Conservative result: metadata or one processed CSV alone is not field readback evidence.
report={"gate":"F1","utc":datetime.now(timezone.utc).isoformat(),"source_versions":sources,"results":results,"decision":"HOLD_FIELD_READBACK; no operational claims admitted"}
(OUT/"F1_REPORT.json").write_text(json.dumps(report,indent=2))
manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.is_file()}
(OUT/"SHA256.json").write_text(json.dumps(manifest,indent=2))
# Print only compact results, not raw metadata, URLs with tokens or raw measurement values.
print(json.dumps({"gate":report["gate"],"decision":report["decision"],"statuses":{k:v["status"] for k,v in results.items()},"gsbp_file_inventory":results.get("gsbp_record",{}).get("identity",{}).get("files",[]),"scada_csv_summary":{k:v for k,v in results["scada_csv"].items() if k not in {"receipt"}}},indent=2))

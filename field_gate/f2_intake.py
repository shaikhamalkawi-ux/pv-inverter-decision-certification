"""F2 source-format correction and bounded benign telemetry intake.
No live equipment, no attacks, no network packet capture processing.
Do not infer readback from timing fields or combine different sites.
"""
import csv, hashlib, io, json, math, re, statistics, urllib.request, urllib.parse, zipfile
from datetime import datetime, timezone
from pathlib import Path
OUT=Path("field-f2-output");OUT.mkdir(exist_ok=True)
report={"gate":"F2","utc":datetime.now(timezone.utc).isoformat(),"gsbp":{},"mendeley":{},"decision":"HOLD_FIELD_READBACK"}
def fetch(url,cap=8*1024*1024):
    req=urllib.request.Request(url,headers={"User-Agent":"METER-F2 public academic evidence audit/1.0","Accept":"*/*","Accept-Encoding":"identity"})
    with urllib.request.urlopen(req,timeout=35) as r:
        data=r.read(cap+1)
        if len(data)>cap:raise ValueError("Bounded response exceeded")
        return data,{"status":r.status,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"md5":hashlib.md5(data).hexdigest(),"content_type":r.headers.get("Content-Type")}
def save(name,data):
    (OUT/name).write_bytes(data)
def numeric_summary(values):
    a=sorted(values)
    if not a:return {"finite_n":0}
    return {"finite_n":len(a),"min":a[0],"p50":statistics.median(a),"p95_empirical":a[math.ceil(.95*len(a))-1],"max":a[-1],"negative":sum(x<0 for x in a),"zero":sum(x==0 for x in a)}
def schema(data):
    s=data.decode("utf-8-sig")
    d=csv.DictReader(io.StringIO(s))
    cols=d.fieldnames or []
    if len(cols)<2:raise ValueError("Not an admitted comma-separated table")
    if any(re.search(r"(^|[_\s])(password|passwd|credential|secret|token|api.?key|username|user.?id|email|ip.?addr|mac.?addr|src.?ip|dst.?ip|serial.?number)([_\s]|$)",c,re.I) for c in cols):
        raise ValueError("Potential identity/credential columns; no public artifact release")
    lat=[c for c in cols if re.search(r"latenc|round.?trip|rtt|response.?time|duration",c,re.I)]
    clocks=[c for c in cols if re.search(r"timestamp|date.?time|measurement.?time|^time$|^date$",c,re.I)]
    ac=[c for c in cols if re.search(r"ac.?power|power.?ac|active.?power",c,re.I)]
    comm=[c for c in cols if re.search(r"request|reply|response|latenc|round.?trip|retry|timeout|poll|receive|arrival|transaction|packet|ack|snapshot",c,re.I)]
    dev=[c for c in cols if re.search(r"inverter.?id|^inverter$|device.?id",c,re.I)]
    vals={c:[] for c in lat};miss={c:0 for c in cols};n=0;duplicates=0;keys=set();devices={c:set() for c in dev};time_min=None;time_max=None
    for row in d:
        n+=1
        for c in cols:
            v=(row.get(c) or "").strip()
            miss[c]+=int(v.lower() in {"","nan","na","null","none"})
        for c in lat:
            try:
                f=float(row.get(c,""))
                if math.isfinite(f):vals[c].append(f)
            except (ValueError,TypeError): pass
        for c in dev:devices[c].add(row.get(c))
        if clocks:
            v=row.get(clocks[0]) or ""
            if v:
                time_min=v if time_min is None else min(time_min,v)
                time_max=v if time_max is None else max(time_max,v)
        if clocks and dev:
            k=(row.get(clocks[0]),row.get(dev[0]))
            duplicates+=int(k in keys);keys.add(k)
    return {"rows":n,"columns":cols,"missing":miss,"clock_candidates":clocks,"clock_lexical_min":time_min,"clock_lexical_max":time_max,"ac_power_candidates":ac,"communication_candidates":comm,"device_counts":{c:len(v) for c,v in devices.items()},"duplicate_candidate_keys":duplicates if clocks and dev else None,"numeric_timing_summary_raw_source_units":{c:numeric_summary(v) for c,v in vals.items()}}
# GSBP original README: validate exact size and publisher MD5.
try:
    data,r=fetch("https://zenodo.org/api/records/23198408/files/README.md/content",20000)
    if r["bytes"]!=10402 or r["md5"]!="1cc940195c091cbdfa0b3f146ef159ed":raise ValueError("README identity mismatch")
    save("GSBP_original_README.md",data);report["gsbp"]["readme"]={"status":"VERIFIED",**r}
except Exception as e:report["gsbp"]["readme"]={"status":"HOLD","reason":str(e)[:200]}
# Public HTTP Range archive view; never downloads whole mixed archive or captures.
class PublicRange:
    def __init__(self,url,size):
        self.url=url; self.size=size;self.pos=0;self.bytes=0
    def seek(self,off,whence=0):
        self.pos=off if whence==0 else self.pos+off if whence==1 else self.size+off
        if self.pos<0:raise ValueError("Negative seek")
        return self.pos
    def tell(self):return self.pos
    def seekable(self):return True
    def read(self,n=-1):
        n=self.size-self.pos if n<0 else min(n,self.size-self.pos)
        if n<=0:return b""
        if n>20*1024*1024 or self.bytes+n>35*1024*1024:raise ValueError("Range retrieval cap")
        start=self.pos;end=start+n-1
        req=urllib.request.Request(self.url,headers={"User-Agent":"METER-F2 public archive member audit/1.0","Range":f"bytes={start}-{end}","Accept-Encoding":"identity"})
        with urllib.request.urlopen(req,timeout=35) as r:
            if r.status!=206 or r.headers.get("Content-Range")!=f"bytes {start}-{end}/{self.size}":raise ValueError("Server did not honor exact public byte range")
            b=r.read(n+1)
            if len(b)!=n:raise ValueError("Range length mismatch")
        self.pos+=n;self.bytes+=n;return b
    def close(self):pass
try:
    if report["gsbp"].get("readme",{}).get("status")!="VERIFIED":raise ValueError("README gate not passed")
    rr=PublicRange("https://zenodo.org/api/records/23198408/files/GSBP-CP_v1.0.zip/content",120404494)
    with zipfile.ZipFile(rr) as z:
        inv=[{"name":x.filename,"size":x.file_size,"compressed":x.compress_size,"crc32":format(x.CRC,"08x")} for x in z.infolist()]
        save("GSBP_archive_member_inventory.json",json.dumps(inv,indent=2).encode())
        normal=[x for x in z.infolist() if x.filename.lower().endswith(".csv") and re.search(r"normal|benign|baseline|attack.free",x.filename,re.I) and re.search(r"inverter|telemetry|latenc|meter|modbus",x.filename,re.I) and not re.search(r"attack|fused|feature|train|test|pcap|recon|spoof|dos|inject|replay",x.filename.replace("attack_free","").replace("attack-free",""),re.I)]
        out=[]
        for i,x in enumerate(normal):
            if i>=8 or x.file_size>20*1024*1024:continue
            try:
                d=z.read(x) # zipfile verifies member CRC
                sm=schema(d)
                dest=f"GSBP_normal_{i:02d}.csv"
                save(dest,d)
                out.append({"member":x.filename,"saved":dest,"sha256":hashlib.sha256(d).hexdigest(),"bytes":len(d),"crc32":format(x.CRC,"08x"),"schema":sm})
            except Exception as e:out.append({"member":x.filename,"status":"HOLD","reason":str(e)[:200]})
        report["gsbp"]["normal_members"]={"status":"INSPECTED","inventory_n":len(inv),"candidates":[x.filename for x in normal],"members":out,"range_bytes":rr.bytes,"full_archive_md5_verified":False,"boundary":"normal-only member CRC checked; no complete archive MD5 or live readback validation"}
except Exception as e:report["gsbp"]["normal_members"]={"status":"HOLD","reason":str(e)[:240]}
# Correct initial public inventory error (HTTP 200 with application error).
# Query documented public root folder and exact versions, without credentials.
for key,ds in [("scada","9fdvyjrf67"),("solarmagix","4zgsckxpdy")]:
    tries=[]; files=None
    for suffix in ["/files?folder_id=root&version=2","/files?version=2&folder_id=root","/files?folder_id=&version=2"]:
        try:
            data,rc=fetch("https://data.mendeley.com/public-api/datasets/"+ds+suffix)
            obj=json.loads(data); cand=obj if isinstance(obj,list) else obj.get("files")
            if not isinstance(cand,list) or not cand:raise ValueError("No nonempty file array; "+str(obj.get("error","")) if isinstance(obj,dict) else "Empty list")
            files=cand
            # Preserve inventory metadata without expiring download signatures.
            clean=[]
            for x in files:
                cd=x.get("content_details") or {}
                clean.append({"filename":x.get("filename") or x.get("name"),"id":x.get("id"),"size":cd.get("size",x.get("size")),"sha256_hash":cd.get("sha256_hash"),"content_type":cd.get("content_type"),"folder_id":x.get("folder_id")})
            save(key+"_inventory.json",json.dumps(clean,indent=2).encode())
            report["mendeley"][key]={"status":"INVENTORY_VERIFIED","query":suffix,"receipt":rc,"files":clean,"previous_attempts":tries};break
        except Exception as e:tries.append({"query":suffix,"reason":str(e)[:200]})
    if files is None:
        report["mendeley"][key]={"status":"HOLD","attempts":tries};continue
    if key!="scada":continue
    try:
        c=[x for x in files if str(x.get("filename",x.get("name",""))).casefold()=="inverter scada.csv"]
        if len(c)!=1:raise ValueError("No unique exact inverter SCADA.csv")
        x=c[0];cd=x.get("content_details") or {};u=cd.get("download_url") or x.get("download_url")
        if not u:raise ValueError("No publisher-provided link")
        host=urllib.parse.urlparse(u).hostname or ""
        if not (host=="mendeley.com" or host.endswith(".mendeley.com") or host.endswith(".elsevier.com")):raise ValueError("Download host not admitted")
        raw,rc=fetch(u,12*1024*1024)
        if cd.get("size")!=None and int(cd["size"])!=len(raw):raise ValueError("Size mismatch")
        if cd.get("sha256_hash") and cd["sha256_hash"].lower()!=rc["sha256"]:raise ValueError("Publisher SHA mismatch")
        sm=schema(raw);save("SCADA_original.csv",raw)
        report["mendeley"][key]["csv"]={"status":"ACQUIRED_SCHEMA_ONLY","receipt":rc,"publisher_sha256_verified":bool(cd.get("sha256_hash")),"schema":sm,"admission":"HOLD; processed source, no historical missingness/readback claim"}
    except Exception as e:report["mendeley"][key]["csv"]={"status":"HOLD","reason":str(e)[:200]}
save("F2_REPORT.json",json.dumps(report,indent=2).encode())
save("SHA256.json",json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.is_file()},indent=2).encode())
print(json.dumps(report,indent=2))

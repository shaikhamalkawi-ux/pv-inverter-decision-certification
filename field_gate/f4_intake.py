# F3: targeted normal-folder acquisition, following source README; no packet capture or attack execution.
import csv, hashlib, io, json, math, re, statistics, urllib.request, urllib.parse, zipfile
from datetime import datetime, timezone
from pathlib import Path
OUT=Path("field-f4-output");OUT.mkdir(exist_ok=True)
report={"gate":"F4","utc":datetime.now(timezone.utc).isoformat(),"gsbp":{},"mendeley":{},"decision":"HOLD_FIELD_READBACK"}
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
        for c in dev:
            if len(devices[c])<100000: devices[c].add(row.get(c))
        if clocks:
            v=row.get(clocks[0]) or ""
            if v:
                time_min=v if time_min is None else min(time_min,v)
                time_max=v if time_max is None else max(time_max,v)
        if clocks and dev:
            k=(row.get(clocks[0]),row.get(dev[0]))
            duplicates+=int(k in keys);keys.add(k)
    return {"rows":n,"columns":cols,"missing":miss,"clock_candidates":clocks,"clock_lexical_min":time_min,"clock_lexical_max":time_max,"ac_power_candidates":ac,"communication_candidates":comm,"device_counts":{c:len(v) for c,v in devices.items()},"duplicate_candidate_keys":duplicates if clocks and dev else None,"numeric_timing_summary_raw_source_units":{c:numeric_summary(v) for c,v in vals.items()}}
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
        if n>48*1024*1024 or self.bytes+n>72*1024*1024:raise ValueError("Range retrieval cap")
        start=self.pos;end=start+n-1
        req=urllib.request.Request(self.url,headers={"User-Agent":"METER-F2 public archive member audit/1.0","Range":f"bytes={start}-{end}","Accept-Encoding":"identity"})
        with urllib.request.urlopen(req,timeout=35) as r:
            if r.status!=206 or r.headers.get("Content-Range")!=f"bytes {start}-{end}/{self.size}":raise ValueError("Server did not honor exact public byte range")
            b=r.read(n+1)
            if len(b)!=n:raise ValueError("Range length mismatch")
        self.pos+=n;self.bytes+=n;return b
    def close(self):pass

report["prior_status_collision"]="F2 verified README MD5 and size but HTTP status 200 overwrote VERIFIED; F3 separates receipt from decision."
report["f3_correction"]="Exact GSBP-CP member paths exclude __MACOSX AppleDouble sidecars. No change to data or admission criteria.";
report["scope"]="Published S0 folder, not proven attack-free; single inverter and meter; no same-snapshot readback validation."
try:
    data,r=fetch("https://zenodo.org/api/records/23198408/files/README.md/content",20000)
    if r["bytes"]!=10402 or r["md5"]!="1cc940195c091cbdfa0b3f146ef159ed":raise ValueError("README identity mismatch")
    save("GSBP_original_README.md",data);report["gsbp"]["readme"]={"decision":"VERIFIED","receipt":r}
    rr=PublicRange("https://zenodo.org/api/records/23198408/files/GSBP-CP_v1.0.zip/content",120404494)
    with zipfile.ZipFile(rr) as z:
        inv=[{"name":x.filename,"size":x.file_size,"compressed":x.compress_size,"crc32":format(x.CRC,"08x")} for x in z.infolist()]
        save("GSBP_archive_member_inventory.json",json.dumps(inv,indent=2).encode())
        def member(suffix,maxsize):
            xs=[x for x in z.infolist() if x.filename == "GSBP-CP/"+suffix]
            if len(xs)!=1:raise ValueError("Not uniquely identified: "+suffix)
            x=xs[0]
            if x.file_size>maxsize:raise ValueError("Uncompressed member cap exceeded: "+suffix)
            return x,z.read(x)
        mx,mb=member("SHA256SUMS.txt",2*1024*1024)
        save("GSBP_SHA256SUMS.txt",mb)
        hashes={}
        for ln in mb.decode("utf-8-sig").splitlines():
            m=re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$",ln)
            if m:hashes[m.group(2).replace("\\","/").lstrip("./")]=m.group(1).lower()
        def validate(x,b):
            fn=x.filename.replace("\\","/")
            hs=[h for p,h in hashes.items() if fn==p or fn.endswith("/"+p)]
            if len(hs)!=1:raise ValueError("Source SHA256 manifest not unique: "+fn)
            h=hashlib.sha256(b).hexdigest()
            if h!=hs[0]:raise ValueError("Source member SHA256 mismatch: "+fn)
            return h
        docs=[]
        for name in ("DATA_DICTIONARY.md","DATASHEET.md","CITATION.cff"):
            try:
                x,b=member(name,2*1024*1024)
                h=validate(x,b);save("GSBP_"+name,b)
                docs.append({"member":x.filename,"sha256":h,"bytes":len(b),"verified":True})
            except Exception as e:docs.append({"member":name,"status":"HOLD","reason":str(e)[:200]})
        report["gsbp"]["documentation"]=docs
        out=[]
        for suffix,dest in (("dataset_folders/S0_normal/modbus.csv","GSBP_S0_modbus.csv"),("dataset_folders/S0_normal/shelly.csv","GSBP_S0_shelly.csv")):
            try:
                x,b=member(suffix,192*1024*1024);h=validate(x,b)
                sm=schema(b);save(dest,b)
                out.append({"member":x.filename,"saved":dest,"sha256":h,"publisher_manifest_match":True,"bytes":len(b),"schema":sm})
            except Exception as e:out.append({"member":suffix,"status":"HOLD","reason":str(e)[:200]})
        report["gsbp"]["normal_members"]={"status":"INSPECTED","inventory_n":len(inv),"members":out,"range_bytes":rr.bytes,"full_archive_md5_verified":False}
except Exception as e:report["gsbp"]["normal_members"]={"status":"HOLD","reason":str(e)[:240]}
save("F4_REPORT.json",json.dumps(report,indent=2).encode())
save("SHA256.json",json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.is_file()},indent=2).encode())
print(json.dumps(report,indent=2))

"""Read-only intake of the public TECNALIA archive. Only schema, sizes and hashes leave runner.
No fault classification, rating inference, calibration claim or raw measurement redistribution.
"""
import urllib.request, urllib.parse, json, hashlib, csv, tempfile, subprocess, shutil, re, io, pathlib, collections, zipfile
from pathlib import Path, PurePosixPath
OUT=Path("tecnalia-audit-output");OUT.mkdir(exist_ok=True)
report={"doi":"10.5281/zenodo.18306410","status":"HOLD","scope":"Publisher bytes and structure only, module-level not inverter-level"}
def fetch(url,cap):
    req=urllib.request.Request(url,headers={"User-Agent":"PV academic source integrity audit/1.0","Accept-Encoding":"identity"})
    with urllib.request.urlopen(req,timeout=50) as f:
        b=f.read(cap+1)
    assert len(b)<=cap,"size cap exceeded"
    return b
def main():
    m=json.loads(fetch("https://zenodo.org/api/records/18306410",2_000_000))
    assert str(m["id"])=="18306410" and m["doi"]==report["doi"]
    md=m["metadata"]
    report["publisher"]={"title":md["title"],"publication_date":md.get("publication_date"),"license":md.get("license"),"access_right":md.get("access_right"),"related_identifiers":md.get("related_identifiers")}
    f=next(x for x in m["files"] if x["key"]=="TECNALIA.rar")
    assert f["checksum"]=="md5:15daed06b32f5debc9f3d81f0afe31d4"
    n=int(f["size"]);assert 0<n<10_000_000
    b=fetch("https://zenodo.org/api/records/18306410/files/TECNALIA.rar/content",n)
    assert len(b)==n and hashlib.md5(b).hexdigest()==f["checksum"].split(":")[1]
    report["receipt"]={"name":f["key"],"size":len(b),"md5":hashlib.md5(b).hexdigest(),"sha256":hashlib.sha256(b).hexdigest()}
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);arc=root/"TECNALIA.rar";arc.write_bytes(b)
        tool=shutil.which("7z") or shutil.which("7zz");assert tool,"archive reader absent"
        def run(*args):
            p=subprocess.run([tool,*map(str,args)],capture_output=True,text=True,timeout=90)
            if p.returncode:raise ValueError("Archive tool nonzero status")
            return p.stdout
        listing=run("l","-slt",arc)
        section=listing.split("----------")[-1]
        entries=[]
        for part in re.split(r"\n\s*\n",section.strip()):
            kv=dict(x.split(" = ",1) for x in part.splitlines() if " = " in x)
            if "Path" not in kv:continue
            name=kv["Path"].replace("\\","/");pp=PurePosixPath(name)
            assert not pp.is_absolute() and ".." not in pp.parts and ":" not in name
            assert not kv.get("Symbolic Link") and not kv.get("Hard Link")
            entries.append({"name":name,"size":int(kv.get("Size","0")),"folder":kv.get("Folder")=="+" or kv.get("Attributes","").startswith("D")})
        assert entries and len(entries)<=10000 and sum(x["size"] for x in entries)<500_000_000
        run("t",arc)
        dest=root/"unpacked";dest.mkdir();run("x","-y","-o"+str(dest),arc)
        members=[];ext=collections.Counter()
        for p in sorted(dest.rglob("*")):
            assert not p.is_symlink()
            if not p.is_file():continue
            assert p.resolve().is_relative_to(dest.resolve())
            name=p.relative_to(dest).as_posix();data=p.read_bytes();suffix=p.suffix.lower();ext[suffix]+=1
            rec={"name":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"suffix":suffix}
            if suffix in (".csv",".tsv",".txt",".dat") and len(data)<80_000_000:
                for enc in ("utf-8-sig","cp1252"):
                    try:t=data.decode(enc);break
                    except UnicodeDecodeError:continue
                else:t=None
                if t is not None:
                    rec["text_lines"]=len(t.splitlines())
                    try:
                        d=csv.Sniffer().sniff(t[:16384],delimiters=",;\t|")
                        it=csv.reader(io.StringIO(t),d);head=next(it);rec["delimiter"]=d.delimiter;rec["column_count"]=len(head)
                        # Emit short textual field names only; never a record containing numeric observations.
                        if len(head)<=250 and all(len(x)<=100 for x in head) and any(re.search(r"[A-Za-z]{2,}",x) for x in head) and not any(re.search(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}",x) for x in head):
                            rec["candidate_header"]=head
                        rec["following_rows"]=sum(1 for _ in it)
                    except (csv.Error,StopIteration):pass
            elif suffix in (".xlsx",".xlsm"):
                import openpyxl
                w=openpyxl.load_workbook(io.BytesIO(data),read_only=True,data_only=True)
                rec["sheets"]=[]
                for sh in w.worksheets:
                    head=next(sh.iter_rows(min_row=1,max_row=1,values_only=True),())
                    rec["sheets"].append({"sheet":sh.title,"rows":sh.max_row,"columns":sh.max_column,"candidate_header":[str(v)[:100] if isinstance(v,str) and not re.search(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}",v) else None for v in head[:100]]})
                w.close()
            members.append(rec)
        # Inspect only non-identifying metadata and channel availability, not raw samples.
        def read_text(p):
            b=p.read_bytes()
            for enc in ("utf-8-sig","cp1252"):
                try:return b.decode(enc)
                except UnicodeDecodeError:pass
            raise ValueError("unknown text encoding")
        import math,datetime
        metadata=[];measurements=[];time_sets=[]
        for p in sorted(dest.rglob("*.csv")):
            t=read_text(p)
            if p.name.endswith("_information_TECNALIA.csv"):
                opts=[]
                for d in [";",",","\t"]:
                    rr=list(csv.reader(io.StringIO(t),delimiter=d))
                    if rr and len(rr[0])>1 and all(len(a)==len(rr[0]) for a in rr):opts.append((len(rr[0]),d,rr))
                if not opts:
                    metadata.append({"file":p.name,"status":"HOLD_DELIMITER"});continue
                _,d,rr=max(opts,key=lambda x:x[0])
                head=rr[0]
                # Only explicitly labelled equipment/model/rating/fault/measurement and time descriptors.
                selected=[j for j,h in enumerate(head) if re.search(r"model|manufactur|nominal|peak|rated|power|fault|defect|degrad|damage|module|measuring equipment|parameter|unit|interval|measurement procedure|timestamp|installation|tilt|azimuth|technology|technology type",h,re.I) and not re.search(r"serial|identifier|latitude|longitude|address|email|contact|customer|owner",h,re.I)]
                metadata.append({"file":p.name,"delimiter":d,"header":head,"rows":len(rr)-1,"selected_fields":[head[j] for j in selected],"nonidentifying_descriptors":[{head[j]:row[j] for j in selected} for row in rr[1:]]})
                continue
            rd=csv.DictReader(io.StringIO(t),delimiter=";");cols=rd.fieldnames
            if not cols or "Fecha" not in cols:continue
            clock=[];bad=0;counts=collections.Counter();shapes=collections.Counter()
            def parse_num(x):
                try:
                    a=float(str(x).strip().replace(",","."));return a if math.isfinite(a) else None
                except (TypeError,ValueError):return None
            def parse_clock(s):
                s=str(s).strip()
                try:return datetime.datetime.fromisoformat(s.replace("Z","+00:00"))
                except ValueError:pass
                for form in ("%d/%m/%Y %H:%M:%S","%d/%m/%Y %H:%M","%d-%m-%Y %H:%M:%S","%d-%m-%Y %H:%M"):
                    try:return datetime.datetime.strptime(s,form)
                    except ValueError:pass
                return None
            wanted=[x for x in cols if x in ("Pmpp (W)","Vmpp(V)","Impp(A)","Pac(W)","Vac(V)","Iac(A)","Front GPOA (W/m²)","Temp. Mod (°C)","GHI (W/m²)","Isc(A)","Voc(A)","FF")]
            for row in rd:
                counts["rows"]+=1
                if None in row:counts["shape_invalid"]+=1;continue
                ts=parse_clock(row["Fecha"])
                if ts is None:bad+=1
                else:clock.append(ts.isoformat())
                vals={k:parse_num(row[k]) for k in wanted}
                for k,v in vals.items():
                    counts["finite:"+k]+=int(v is not None)
                    counts["negative:"+k]+=int(v is not None and v<0)
                if all(vals.get(k) is not None for k in ("Pmpp (W)","Front GPOA (W/m²)","Temp. Mod (°C)")):counts["joint_Pmpp_POA_temp"]+=1
                if all(vals.get(k) is not None for k in ("Pmpp (W)","Vmpp(V)","Impp(A)")):counts["joint_Pmpp_Vmpp_Impp"]+=1
            unique=set(clock);time_sets.append(unique)
            measurements.append({"file":p.name,"parsed_time_rows":len(clock),"unparsed_time_rows":bad,"duplicate_rows":len(clock)-len(unique),"first_label":min(unique) if unique else None,"last_label":max(unique) if unique else None,"counts":dict(counts)})
        report["metadata_audit"]=metadata
        report["measurement_support"]=measurements
        report["common_nominal_time_labels"]=len(set.intersection(*time_sets)) if time_sets else None
        assert len(members)==sum(not a["folder"] for a in entries)
        report["members"]=members
        report["summary"]={"members":len(members),"unpacked_bytes":sum(x["bytes"] for x in members),"suffix_counts":dict(ext),"archive_test":"PASS"}
    report["status"]="PASS_ARCHIVE_STRUCTURE_ONLY"
try:main()
except Exception as e:
    report["error_type"]=type(e).__name__
    report["error"]=str(e)[:240] if isinstance(e,(ValueError,AssertionError,KeyError)) else "Retrieval or parsing failed"
p=OUT/"report.json";p.write_text(json.dumps(report,indent=2,sort_keys=True,ensure_ascii=True)+"\n")
(OUT/"SHA256.json").write_text(json.dumps({"report.json":hashlib.sha256(p.read_bytes()).hexdigest()},indent=2)+"\n")
print(report["status"])

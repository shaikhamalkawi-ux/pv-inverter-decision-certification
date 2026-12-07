"""Processed recorded-reference peer decision audit, NOT field transaction/cap validation.
Source Symeonides et al., DOI 10.5281/zenodo.17775544, CC BY 4.0.
Only aggregate diagnostics leave the runner; no raw files or private records posted.
"""
import csv, io, math, hashlib, json, statistics, itertools, collections, urllib.request, urllib.parse, datetime
from pathlib import Path
OUT=Path("cyprus-peer-output");OUT.mkdir(exist_ok=True)
files=[("inverters_03.11.2023-09.02.2024.csv","2f21cad2776a3700d69955fdb2890c5d"),("inverters_18.04.2024-04.05.2024.csv","b93c2f0786d5c3d8b93faa0307cd3c7a"),("inverters_07.06.2024-25.06.2024.csv","3c8491b96d0826184dda11d17239f26f")]
report={"doi":"10.5281/zenodo.17775544","scope":"Nominal recorded power rows, not verified simultaneous physical truth. No rating/aggregate/transaction admission.","files":[],"results":[],"native":[],"checks":{}}
def fetch(url,cap):
    for attempt in range(2):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"METER public research source audit/1.0","Accept":"*/*","Accept-Encoding":"identity"})
            with urllib.request.urlopen(req,timeout=40) as r:
                b=r.read(cap+1)
                if len(b)>cap:raise ValueError("cap exceeded")
                return b
        except Exception as e:
            if attempt==1:raise e
def num(v):
    try:
        x=float(v);return x if math.isfinite(x) and x>=0 else None
    except (TypeError,ValueError):return None
def D(x,q):
    return 0 if q<.1 else 1 if x>=.95*q else 2
def quant(a,p):
    a=sorted(a);assert a
    h=(len(a)-1)*p;j=int(h);w=h-j
    return a[j]+w*(a[min(j+1,len(a)-1)]-a[j])
def main():
    m=json.loads(fetch("https://zenodo.org/api/records/17775544",2000000))
    assert m.get("doi",m.get("metadata",{}).get("doi"))==report["doi"]
    inventory={f["key"]:f for f in m["files"]}
    groups=[];clock=collections.Counter()
    for name,md5 in files:
        obj=inventory[name];assert obj["checksum"]=="md5:"+md5
        size=int(obj["size"]);assert size<20_000_000
        b=fetch("https://zenodo.org/api/records/17775544/files/"+urllib.parse.quote(name,safe="")+"/content",size)
        assert len(b)==size and hashlib.md5(b).hexdigest()==md5
        reader=csv.DictReader(io.StringIO(b.decode("utf-8-sig")))
        cols=reader.fieldnames
        receipt={"filename":name,"bytes":len(b),"md5":md5,"sha256":hashlib.sha256(b).hexdigest(),"columns":cols}
        report["files"].append(receipt)
        assert {"date","inverter1","inverter2","inverter3"}<=set(cols)
        rr=[];invalid=[0]*3;negative=[0]*3;badclock=0
        for row in reader:
            assert None not in row
            try:t=datetime.datetime.fromisoformat(row["date"].strip().replace("Z","+00:00"))
            except (TypeError,ValueError):
                badclock+=1;continue
            # Nominal labels retain wall time; no conversion, do not join different periods.
            t=t.replace(tzinfo=None);clock[t]+=1
            vals=[]
            for j in range(3):
                v=row[f"inverter{j+1}"];z=num(v);vals.append(z)
                if z is None:
                    invalid[j]+=1
                    try:negative[j]+=int(math.isfinite(float(v)) and float(v)<0)
                    except (ValueError,TypeError):pass
            rr.append((t,tuple(vals)))
        receipt.update({"rows":len(rr)+badclock,"unparseable_clock":badclock,"invalid_nonnegative_by_channel":invalid,"negative_by_channel":negative})
        groups.append(rr)
    for k,rr in enumerate(groups):
        g=[(t,x) for t,x in rr if clock[t]==1]
        ts=sorted(t for t,x in g)
        assert ts
        spans=[(b-a).total_seconds() for a,b in zip(ts,ts[1:])]
        report["files"][k].update({"duplicate_involved_rows":len(rr)-len(g),"retained_times":len(g),"start_nominal":ts[0].isoformat(),"end_nominal":ts[-1].isoformat(),"median_spacing_s":statistics.median(spans) if spans else None,"complete_nonnegative_rows":sum(all(v is not None for v in x) for t,x in g)})
        groups[k]=g
    assert max(t for t,x in groups[0])<min(t for t,x in groups[1])<min(t for t,x in groups[2])
    assert max(t for t,x in groups[1])<min(t for t,x in groups[2])
    for p in [.95,.99,.995]:
        scales=[quant([x[j] for t,x in groups[0] if x[j] is not None],p) for j in range(3)]
        assert min(scales)>0
        for k,g in enumerate(groups[1:],1):
            count=collections.Counter();byday=collections.defaultdict(collections.Counter);native=collections.Counter();checks=0
            for t,x0 in g:
                x=[v/s if v is not None else None for v,s in zip(x0,scales)]
                if any(v is None for v in x):
                    for i,v in enumerate(x):
                        if v is None:native["missing_target"]+=1;continue
                        pp=[x[j] for j in range(3) if j!=i]
                        lo=statistics.median([v if v is not None else 0 for v in pp]);hi=statistics.median([v if v is not None else math.inf for v in pp])
                        native["measured_unknown_reference"]+=1;native["cert_"+str(D(v,lo)) if D(v,lo)==D(v,hi) else "unresolved"]+=1
                    continue
                for i,v in enumerate(x):
                    pp=[j for j in range(3) if j!=i];ref=D(v,statistics.median([x[j] for j in pp]))
                    for j in pp:
                        q=x[j];lo=statistics.median([0.,q]);hi=statistics.median([math.inf,q]);a,b=D(v,lo),D(v,hi)
                        cert=a==b;naive=D(v,q)
                        # Independent two-peer derivation: upper is infinite; only low is possible.
                        direct=q/2>=.1 and v<.95*(q/2)
                        assert cert==direct and (not cert or a==2)
                        checks+=1
                        d={"n":1,"certified":int(cert),"wrong_cert":int(cert and a!=ref),"naive_wrong":int(naive!=ref),"naive_wrong_when_unresolved":int(naive!=ref and not cert),"ref_"+str(ref):1,"cert_"+str(ref):int(cert)}
                        count.update(d);byday[t.date().isoformat()].update(d)
            assert count["wrong_cert"]==0 and count["naive_wrong"]==count["naive_wrong_when_unresolved"]
            report["results"].append({"quantile":p,"test_file":files[k][0],"scales_W":scales,**{v:count[v] for v in ["n","certified","wrong_cert","naive_wrong","naive_wrong_when_unresolved","ref_0","ref_1","ref_2","cert_0","cert_1","cert_2"]},"direct_formula_checks":checks,"day_min_coverage":min((v["certified"]/v["n"] for v in byday.values()),default=None),"day_max_coverage":max((v["certified"]/v["n"] for v in byday.values()),default=None)})
            report["native"].append({"quantile":p,"test_file":files[k][0],**{v:native[v] for v in ["missing_target","measured_unknown_reference","cert_0","cert_1","cert_2","unresolved"]}})
    report["status"]="PASS_RECORDED_REFERENCE_ONLY"
try:main()
except Exception as e:
    report["status"]="HOLD";report["error_type"]=type(e).__name__;report["error"]=str(e)[:160] if isinstance(e,(AssertionError,ValueError,KeyError)) else "retrieval or parsing failed"
p=OUT/"report.json";p.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
(OUT/"SHA256.json").write_text(json.dumps({"report.json":hashlib.sha256(p.read_bytes()).hexdigest()},indent=2)+"\n")
print(report["status"])

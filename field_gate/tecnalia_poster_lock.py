"""Retrieve exact CC-BY public companion poster, not any private file."""
import urllib.request,urllib.parse,hashlib,json
from pathlib import Path
out=Path("tecnalia-poster-output");out.mkdir(exist_ok=True)
name="A Photovoltaic Performance Dataset for Benchmarking of Failure Detection and Diagnosis Algorithms.pdf";md5="530728e2a218bb33dfbc402086cc17f5"
def get(url,cap):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Academic source verification/1.0","Accept-Encoding":"identity"}),timeout=40) as f:b=f.read(cap+1)
    assert len(b)<=cap
    return b
r={"status":"HOLD","doi":"10.5281/zenodo.18326501"}
try:
    m=json.loads(get("https://zenodo.org/api/records/18326501",2000000));assert m["doi"]==r["doi"]
    f=next(x for x in m["files"] if x["key"]==name)
    assert f["checksum"]=="md5:"+md5
    n=int(f["size"]);assert 0<n<5000000
    b=get("https://zenodo.org/api/records/18326501/files/"+urllib.parse.quote(name,safe="")+"/content",n)
    assert len(b)==n and hashlib.md5(b).hexdigest()==md5 and b.startswith(b"%PDF-")
    (out/"TECNALIA_poster.pdf").write_bytes(b)
    r.update(status="PASS",size=n,md5=md5,sha256=hashlib.sha256(b).hexdigest(),license=m["metadata"].get("license"),source_name=name)
except Exception as e:r["error"]=type(e).__name__
(out/"receipt.json").write_text(json.dumps(r,indent=2)+"\n")
print(r["status"])

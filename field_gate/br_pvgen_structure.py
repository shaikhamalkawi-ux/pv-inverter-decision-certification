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
def counts(s):
    return {str(k):int(v) for k,v in s.value_counts(dropna=False).items()}
def decision(x,q):
    return np.where(q<.1,0,np.where(x>=.95*q,1,2))
def test_cohort(w,scales,n,cohort,i):
    # Full roster over release: retrospective fixed cohort, not operationally known topology.
    if (not np.isfinite(scales).all()) or (scales<=0).any():return {"status":"HOLD_SCALE","cohort":cohort,"complete_times":len(w),"results":[]}
    if not len(w):return {"status":"NO_COMPLETE_TEST","cohort":cohort,"complete_times":0,"results":[]}
    x=w/scales[None,:];assert np.isfinite(x).all();m=n-1;ks=sorted(set([1,m//2,(m+1)//2]));out=[]
    for k in ks:
        for orient in [1,-1]:
            c=np.zeros(12,dtype=np.int64);checks=0
            for j in range(n):
                # Cyclic order by sorted source pseudonymous device ID, one deterministic mask per target.
                peer=[(j+orient*h)%n for h in range(1,n)]
                v=x[:,peer[k:]];q=np.median(x[:,peer],axis=1);ref=decision(x[:,j],q)
                lo=np.median(np.column_stack((np.zeros((len(x),k)),v)),axis=1)
                hi=np.median(np.column_stack((np.full((len(x),k),np.inf),v)),axis=1)
                a=decision(x[:,j],lo);b=decision(x[:,j],hi);cert=a==b;naive=decision(x[:,j],np.median(v,axis=1))
                wrong=cert&(a!=ref);nw=naive!=ref
                assert not wrong.any() and not (nw&cert).any()
                c+=np.array([len(x),cert.sum(),wrong.sum(),nw.sum(),(nw&~cert).sum(),*((ref==q0).sum() for q0 in range(3)),*((cert&(ref==q0)).sum() for q0 in range(3)),(a>b).sum()],dtype=np.int64)
                # Separate order-statistic implementation at deterministic first/last rows.
                import statistics
                for h in sorted(set([0,len(x)//2,len(x)-1])):
                    pp=sorted(v[h].tolist())
                    low=statistics.median([0.]*k+pp);high=statistics.median(pp+[float("inf")]*k)
                    assert low==lo[h] and high==hi[h]
                    ref0=statistics.median([float(x[h,jj]) for jj in peer])
                    def scalar_dec(v,q):
                        return 0 if q<.1 else (1 if v>=.95*q else 2)
                    target=float(x[h,j]);visible_ref=statistics.median(pp)
                    assert scalar_dec(target,ref0)==int(ref[h])
                    assert scalar_dec(target,visible_ref)==int(naive[h])
                    assert (scalar_dec(target,low)==scalar_dec(target,high))==bool(cert[h])
                    checks+=2
            keys=["opportunities","certificates","wrong_certificates","naive_wrong","naive_wrong_on_abstentions","ref_0","ref_1","ref_2","cert_0","cert_1","cert_2","endpoint_order_violations"]
            row={"member_index":i,"cohort":cohort,"devices":n,"missing_peers":k,"peer_count":m,"orientation":orient,"complete_times":len(w),"independent_endpoint_checks":checks,"independent_scalar_decision_checks":checks//2*3,**{a:int(b) for a,b in zip(keys,c)}}
            assert row["endpoint_order_violations"]==0
            out.append(row)
    return {"status":"PASS_RECORDED_REFERENCE_ONLY","cohort":cohort,"complete_times":len(w),"results":out}
def main():
    rd=dl("README.md")
    (OUT/"PUBLISHER_README.md").write_bytes(rd.read_bytes())
    meta=pd.read_csv(dl("BR-PVGen_metadata.csv"))
    assert len(meta)==51 and meta["id"].nunique()==51
    md_raw=meta["id"].astype(str).str.strip()
    md_parsed=[re.fullmatch(r"PS_(\d+)",s,re.I) for s in md_raw]
    assert all(md_parsed), "Unrecognized publisher metadata plant IDs"
    md_ids={int(m.group(1)) for m in md_parsed}
    assert len(md_ids)==51
    zp=dl("BR-PVGen_inverter.zip")
    assert report["receipts"]["BR-PVGen_inverter.zip"]["sha256"]=="58ec09c4da8e8d61659bda5dd9db5fe27ebaea7bc547117464e910b7aaf902c6"
    report["members"]=[];report["results"]=[]
    report["protocol"]={"calibration":"first 25% of each member's observed nominal time span, t<cutoff; empirical q99 linear quantiles, positive finite nonnegative power only for scale validity; actual calibration includes zeros","test":"t>=cutoff, exact on-hour records, fixed whole-release roster; no fill/clip; all measured targets on complete rows","cohorts":["all_processed","flag_false_positive_document_count_same_scale","flag_false_positive_document_count_strict_scale"],"mask":"cyclic sorted ID order, forward/reverse; one mask per target at k in {1,floor(m/2),ceil(m/2)}; m=n-1","decision":"0 if q<0.1, 1 if q>=0.1 and x>=0.95*q, 2 otherwise; endpoint medians with missing peers 0,+inf","interpretation":"processed recorded reference only, not measured true snapshot, no physical capacity or transaction admission"}
    ids=[];total_rows=0
    report["crosswalk_rule"]="Complete publisher archive hash pinned; unique embedded ps_id per member, one-to-one equality with pinned metadata IDs; record actual archive name and README-pattern result; filename is not an identity substitute. A contradictory documented filename is blocked. All identities must reconcile before results release."
    report["protocol"]["cohorts"] += ["explicit_true_excluded_positive_doc_same_scale","explicit_true_excluded_positive_doc_recalibrated"]
    report["protocol"]["flag_boundary"]="Additional sensitivity excludes explicit true and requires positive integer document count. Blank flag is UNKNOWN, not false or independently noninterpolated. Original strict false cohort retained."
    cols=["datetime","inverter_id","ps_id","total_active_power_w","interpolated_keys_total_active_power_w","document_count_total_active_power_w"]
    with zipfile.ZipFile(zp) as z:
        cs=sorted([x for x in z.infolist() if not x.is_dir() and x.filename.lower().endswith(".csv")],key=lambda q:q.filename)
        assert len(cs)==51 and len(set(x.filename for x in cs))==51
        for i,member in enumerate(cs,1):
            print("member",i,flush=True)
            with z.open(member) as f:df=pd.read_csv(f,usecols=cols,low_memory=False)
            total_rows+=len(df)
            tt=pd.to_datetime(df["datetime"],errors="coerce",utc=True)
            dev=df["inverter_id"];ps=df["ps_id"].astype(str)
            assert tt.notna().all() and dev.notna().all() and ps.nunique()==1
            assert not pd.DataFrame({"t":tt,"d":dev}).duplicated().any()
            plant=str(ps.iloc[0]);pm=re.fullmatch(r"PS_(\d+)",plant,re.I);fm=re.search(r"plant_(\d+)_inverter\.csv$",member.filename,re.I)
            plantnum=int(pm.group(1)) if pm else None
            # Identity is the unique embedded ID in a pinned source, not a guessed path grammar.
            # Preserve actual filename as anonymized publisher metadata, and reject any conflicting documented name.
            mapping=bool(pm and plantnum in md_ids and (fm is None or plantnum==int(fm.group(1))))
            ids.append(plantnum)
            p=pd.to_numeric(df["total_active_power_w"],errors="coerce").to_numpy(dtype=float)
            f=df["interpolated_keys_total_active_power_w"].fillna("").astype(str).str.strip().str.lower()
            dc=pd.to_numeric(df["document_count_total_active_power_w"],errors="coerce").to_numpy(dtype=float)
            flag_false=f.isin(["false","0","0.0"]).to_numpy();flag_true=f.isin(["true","1","1.0"]).to_numpy()
            finite=np.isfinite(p);good=finite&(p>=0);validdoc=np.isfinite(dc)&(dc>0)&(dc==np.floor(dc))
            strict=good&flag_false&validdoc
            sensitivity=good&~flag_true&validdoc
            # Complete nominal record matrix; all-release roster intentionally fixed.
            a=pd.DataFrame({"t":tt,"d":dev,"p":np.where(good,p,np.nan),"s":np.where(strict,p,np.nan),"u":np.where(sensitivity,p,np.nan)})
            mat=a.pivot(index="t",columns="d",values="p").sort_index().sort_index(axis=1)
            smat=a.pivot(index="t",columns="d",values="s").reindex(index=mat.index,columns=mat.columns)
            umat=a.pivot(index="t",columns="d",values="u").reindex(index=mat.index,columns=mat.columns)
            n=len(mat.columns);assert n>=4
            cutoff=mat.index.min()+(mat.index.max()-mat.index.min())/4
            cal=mat.index<cutoff;te=(~cal)&(mat.index.minute==0)&(mat.index.second==0)&(mat.index.microsecond==0)
            cp=mat.to_numpy();sp=smat.to_numpy();up=umat.to_numpy()
            # q99 on available per-channel calibration observations, not physical capacities.
            scales=np.nanquantile(cp[cal],.99,axis=0,method="linear") if cal.any() else np.full(n,np.nan)
            strict_scales=np.nanquantile(sp[cal],.99,axis=0,method="linear") if cal.any() else np.full(n,np.nan)
            unknown_scales=np.nanquantile(up[cal],.99,axis=0,method="linear") if cal.any() else np.full(n,np.nan)
            w=cp[te];sw=sp[te];uw=up[te];w=w[np.isfinite(w).all(axis=1)];sw=sw[np.isfinite(sw).all(axis=1)];uw=uw[np.isfinite(uw).all(axis=1)]
            rec={"member_index":i,"member_name_sha256":hashlib.sha256(member.filename.encode()).hexdigest(),"crc32":format(member.CRC,"08x"),"rows":len(df),"devices":n,"plant_metadata_crosswalk_match":mapping,"finite_power":int(finite.sum()),"negative_power":int((finite&(p<0)).sum()),"nonnegative_power":int(good.sum()),"zero_power":int((finite&(p==0)).sum()),"flag_categories":counts(f),"flag_true":int(flag_true.sum()),"flag_false":int(flag_false.sum()),"flag_unknown":int((~(flag_false|flag_true)).sum()),"positive_integer_document_count":int(validdoc.sum()),"strict_eligible_rows":int(strict.sum()),"observed_times":len(mat),"complete_nonnegative_times":int(np.isfinite(cp).all(axis=1).sum()),"complete_strict_times":int(np.isfinite(sp).all(axis=1).sum()),"calibration_times":int(cal.sum()),"cutoff_utc":cutoff.isoformat(),"candidate_test_hourly_times":int(te.sum()),"complete_test_times":len(w),"strict_complete_test_times":len(sw),"finite_positive_calibration_scales":int((np.isfinite(scales)&(scales>0)).sum()),"finite_positive_strict_scales":int((np.isfinite(strict_scales)&(strict_scales>0)).sum()),"cohort_status":[]}
            rec.update({"publisher_member_name":member.filename,"embedded_plant_id":plant,"metadata_id_match":plantnum in md_ids,"documented_filename_pattern_match":bool(fm),"documented_filename_id_agrees":(plantnum==int(fm.group(1))) if fm else None,"explicit_true_excluded_positive_doc_rows":int(sensitivity.sum()),"complete_unknown_flag_sensitivity_times":int(np.isfinite(up).all(axis=1).sum()),"unknown_flag_sensitivity_test_times":len(uw),"finite_positive_unknown_flag_sensitivity_scales":int((np.isfinite(unknown_scales)&(unknown_scales>0)).sum())})
            report["members"].append(rec)
            if not mapping:
                rec["cohort_status"].append({"status":"HOLD_PLANT_CROSSWALK"});continue
            for cohort,ww,ss in [("all_processed",w,scales),("flag_false_positive_document_count_same_scale",sw,scales),("flag_false_positive_document_count_strict_scale",sw,strict_scales),("explicit_true_excluded_positive_doc_same_scale",uw,scales),("explicit_true_excluded_positive_doc_recalibrated",uw,unknown_scales)]:
                t=test_cohort(ww,ss,n,cohort,i)
                rec["cohort_status"].append({k:v for k,v in t.items() if k!="results"})
                report["results"].extend(t["results"])
            del df,mat,smat,umat,a,cp,sp,up,w,sw,uw
    assert total_rows==14400480 and len(set(ids))==51 and set(ids)==md_ids
    assert all(x["plant_metadata_crosswalk_match"] for x in report["members"]),"Plant mapping conflict"
    assert len(report["results"])>0,"No evaluated cases"
    report["status"]="PASS_RECORDED_REFERENCE_ONLY"
    report["totals"]={"rows":total_rows,"plants":len(ids),"device_plant_keys":sum(x["devices"] for x in report["members"]),"complete_nonnegative_times":sum(x["complete_nonnegative_times"] for x in report["members"]),"complete_strict_times":sum(x["complete_strict_times"] for x in report["members"]),"all_plant_crosswalks":all(x["plant_metadata_crosswalk_match"] for x in report["members"]),"result_rows":len(report["results"])}
try:main()
except Exception as e:
    report["status"]="HOLD";report["results"]=[];report["error_type"]=type(e).__name__;report["error"]=str(e)[:200] if isinstance(e,(ValueError,AssertionError,KeyError)) else "retrieval/parse failure"
p=OUT/"report.json";p.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
(OUT/"SHA256.json").write_text(json.dumps({f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(OUT.iterdir()) if f.name!="SHA256.json"},indent=2)+"\n")
print(report["status"],flush=True)

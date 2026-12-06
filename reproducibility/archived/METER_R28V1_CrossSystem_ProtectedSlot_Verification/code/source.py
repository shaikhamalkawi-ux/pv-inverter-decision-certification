from pathlib import Path
import argparse, hashlib, json, zipfile, warnings, sys
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[1]; STEP=300_000_000_000; H=288
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
TH=[.85,.90,.95,.975,1.,1.05,1.1]
PER={1:'calibration',3:'holdout'}

def unpack(path):
    with np.load(path) as z: return {k:z[k] for k in z.files}
def acts(path):
    z=unpack(path);return dict(zip(z['names'],z['actions']))
def source(data,parent):
    manifest=ROOT/'provenance/R9_ACQUISITION_MANIFEST.json'; assert sha(manifest)=='03b0640448d754a49fe3c2949c7cc64ec66156c8b809a81dad495ebf2e0964b1'
    m=json.loads(manifest.read_text());cols0=None;parts=[];aud=[]
    for ix,(o,l) in enumerate(zip(m['objects'],m['lock']['objects'])):
        mp=l['expected_mapping']['mapping']; inv=[v['source_column'] for v in mp.values() if v['role']=='inverter']; mt=[v['source_column'] for v in mp.values() if v['role']=='meter'];cols=['utc_measured_on']+inv+mt;assert len(inv)==112 and len(mt)==4
        assert cols0 is None or cols==cols0;cols0=cols
        for r in (o['projection_uploads'][-1:] if ix==0 else o['projection_uploads']):
            p=data/r['drive']['name']; assert sha(p)==r['sha256'] and p.stat().st_size==r['bytes'],p
            d=pd.read_csv(p); assert list(d)==cols; parts.append(d[cols[:113]+[mt[-1]]]);aud.append(dict(file=p.name,sha256=sha(p),rows=len(d),first=d.iloc[0,0],last=d.iloc[-1,0],drive_id=r['drive']['id']))
    assert len(aud)==50
    d=pd.concat(parts,ignore_index=True);ts=pd.DatetimeIndex(pd.to_datetime(d.pop('utc_measured_on'),utc=True)).tz_localize(None);assert ts.is_unique and ts.is_monotonic_increasing and (ts.asi8%STEP==0).all(); idx=ts.asi8//STEP
    sc=pd.read_csv(ROOT/'provenance/train_scales.csv');assert list(sc.channel)==inv;groups=np.array([int(c.split('-')[1]) for c in inv]);assert np.array_equal(groups,sc.block);scale=sc.q99_2021_kW.to_numpy();assert np.isfinite(scale).all() and (scale>0).all()
    p=d[inv].to_numpy(float)/scale; meter=d[mt[-1]].to_numpy(float); del d,parts
    gs=np.unique(groups);med=np.stack([np.median(p[:,groups==g],axis=1) for g in gs],axis=1);complete=np.stack([(np.isfinite(p[:,groups==g])&(p[:,groups==g]>=0)).all(1) for g in gs],axis=1);med[~complete]=np.nan
    pd.DataFrame(aud).to_csv(ROOT/'results/source_parts.csv',index=False)
    return idx,p,meter,groups,gs,med


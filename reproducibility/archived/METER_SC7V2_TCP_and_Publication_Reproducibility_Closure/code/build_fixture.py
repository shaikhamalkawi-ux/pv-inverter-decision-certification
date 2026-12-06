"""Reconstruct clock-only selected private snapshots from hash-verified archived inputs."""
import argparse, hashlib, json, zipfile, io
from pathlib import Path
import numpy as np
from prepare import build7333,load9069,load2107,artificial
from source import ROOT,sha

def jsonvals(x):
    return [float(v) if np.isfinite(v) else None for v in x]
def build(a):
    assert sha(a.sc7v1)=='00c1d7530bb75fd3323931643d4344910a698c58084a7197909c369d0cc329d1'
    assert sha(ROOT/'PROTOCOL.md')==(ROOT/'provenance/PROTOCOL_LOCK.txt').read_text().strip()
    (ROOT/'results').mkdir(exist_ok=True)
    data={}
    data['7333']=build7333(a.proj7333,a.parent)
    c,y,x,_=load9069(a.data9069);data['9069_first20_4x5']=artificial(c,y,x[:,:20],4,5)
    c,y,x,_=load2107(a.data2107);data['2107_4x6']=artificial(c,y,x,4,6)
    out=[]
    with zipfile.ZipFile(a.sc7v1) as z:
        for layout,(clock,year,P) in data.items():
            B=12 if layout=='7333' else 6; Y=2025 if layout.startswith('2107') else 2023
            ix=sorted(np.flatnonzero(year==Y),key=lambda i:hashlib.sha256(f'SC7V2|clock|{layout}|{clock[i]}'.encode()).digest())[:12]; assert len(ix)==12
            for profile in ('steady','burst'):
                with np.load(io.BytesIO(z.read(f'results/{layout}_B{B}_{profile}_U0.npz')),allow_pickle=False) as f:
                    assert np.array_equal(f['clock'],clock) and np.array_equal(f['year'],year)
                    for i in ix:
                        s=dict(layout=layout,clock=int(clock[i]),year=Y,profile=profile,B=int(f['cap'][i]),sizes=f['group_sizes'].tolist(),base=[jsonvals(p['base'][i]) for p in P],values=[jsonvals(p['a'][i]) for p in P],mask=[p['mask'][i].tolist() for p in P],truth=f['truth'][i].tolist(),allowed=[p['req'][i].tolist() if p['gate'][i] else [] for p in P],target=f['target'][i].tolist(),slots=[])
                        for j in range(s['B']):
                            g=int(f['omit_group'][i,j]); k=int(f['omit_channel'][i,j]); bg=int(f['guarded_group'][i,j]); bk=int(f['guarded_channel'][i,j]); released=bool(f['ref_released'][i,j]);
                            s['slots'].append(dict(j=j,service=int(f['ref_service'][i,j]),background=int(f['ref_background'][i,j]),primary=[g,k,int(f['omit_work'][i,j])] if g>=0 else None,bonus=[bg,bk,int(f['guarded_work'][i,j])] if released and bg>=0 else None,released=released))
                        assert all(k!=s['target'][g] and k in s['allowed'][g] for q in s['slots'] for p in (q['primary'],q['bonus']) if p for g,k,_ in [p])
                        assert all(not (q['primary'] and q['bonus']) for q in s['slots']);out.append(s)
    assert len(out)==72
    (ROOT/'provenance/PRIVATE_FIXTURE.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
    print('selected',len(out),'snapshot/profile cells, distinct clocks',len({(x['layout'],x['clock']) for x in out}),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();
 for n in ['proj7333','parent','data9069','data2107','sc7v1']:p.add_argument('--'+n,type=Path,required=True)
 build(p.parse_args())

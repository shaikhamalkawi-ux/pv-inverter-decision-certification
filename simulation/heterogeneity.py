"""HET-1 prospective synthetic engineering pilot, separate from locked L2."""
from pathlib import Path
from itertools import combinations
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_EVEN
from bisect import bisect_left
import csv, json, hashlib, math, random, traceback, sys
OUT=Path('pilot-output'); OUT.mkdir(exist_ok=True)
SIZES=(6,7,12,13,24,25); SCENARIOS=('uniform','patchy_shade','thermal_contrast','combined_caps'); T=24
RATINGS=(25,40,50,60,75,35); RATIOS=(1.05,1.20,1.10,1.25)
POLICIES=('fixed_id','raw_kw_oracle','normalized_oracle','lagged_complete')
BASES=('fixed_id','raw_kw_oracle','lagged_complete'); SCALE=1_000_000; H=10**12

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def quant(x,r): return int((Decimal(str(x))*SCALE/Decimal(str(r))).quantize(Decimal(1),rounding=ROUND_HALF_EVEN))
def csvwrite(name,rows,fields=None):
    rows=list(rows)
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0])); w.writeheader(); w.writerows(rows)
def mask_registry(n):
    if n<=7: return [z for m in range(n+1) for z in combinations(range(n),m)]
    rng=random.Random(int(hashlib.sha256(f'HET-1|{n}'.encode()).hexdigest(),16)); masks=[()]
    for m in sorted(set([math.ceil(n/4),math.ceil(n/2),math.ceil(3*n/4),n-1])):
        seen=set()
        while len(seen)<min(12,math.comb(n,m)): seen.add(tuple(sorted(rng.sample(range(n),m))))
        masks.extend(sorted(seen))
    masks.append(tuple(range(n))); return masks

def med2_excl(sorted_v, x):
    """Exact doubled median after removing one occurrence of x from sorted full vector."""
    n=len(sorted_v)-1; j=bisect_left(sorted_v,x)
    def at(k): return sorted_v[k+(k>=j)]
    return 2*at(n//2) if n%2 else at(n//2-1)+at(n//2)
def cls(x,q2): return 0 if q2<200000 else (1 if 200*x>=95*q2 else 2)
def certificates(v,known,targets):
    lo=sorted(v[j] if j in known else 0 for j in range(len(v)))
    hi=sorted(v[j] if j in known else H for j in range(len(v)))
    out=[]
    for j in targets:
        a,b=cls(v[j],med2_excl(lo,v[j])),cls(v[j],med2_excl(hi,v[j]))
        out.append(a if a==b else -1)
    return tuple(out)

def model(n,s):
    cmds=['Clear',f'New Circuit.het1 phases=3 bus1=sourcebus basekv=4.16 pu=1 MVAsc3=100 MVAsc1=100',
      'New XYCurve.PVT npts=4 xarray=[0,25,50,75] yarray=[1.10,1.0,0.90,0.80]',
      'New XYCurve.EFC npts=5 xarray=[0,0.1,0.2,0.5,1.2] yarray=[0.90,0.94,0.96,0.975,0.975]']
    for k in range((n+5)//6):
        left='sourcebus' if k==0 else f'mv{k-1}'
        cmds += [f'New Line.MV{k} phases=3 bus1={left} bus2=mv{k} length=0.15 units=km r1=0.3 x1=0.25 r0=0.9 x0=0.75 c1=0 c0=0',
          f'New Transformer.T{k} phases=3 windings=2 buses=[mv{k},lv{k}] conns=[delta,wye] kvs=[4.16,0.48] kvas=[500,500] xhl=4 %loadloss=1 %noloadloss=0.1']
    for i in range(n):
        r=RATINGS[i%len(RATINGS)]; dc=r*(1.1 if s=='uniform' else RATIOS[i%len(RATIOS)])
        cmds += [f'New Line.LV{i} phases=3 bus1=lv{i//6} bus2=b{i} length={0.015+0.005*(i%6):.3f} units=km r1=0.12 x1=0.08 r0=0.36 x0=0.24 c1=0 c0=0',
          f'New Load.D{i} phases=3 bus1=b{i} conn=wye kv=0.48 kW={r*.45} PF=0.98 model=1',
          f'New PVSystem.PV{i} phases=3 bus1=b{i} conn=wye kv=0.48 kVA={r} Pmpp={dc:.8f} irradiance=0.5 temperature=25 P-TCurve=PVT EffCurve=EFC PF=1 %CutIn=0 %CutOut=0 %Pmpp=100 model=1']
    return cmds+['Set VoltageBases=[4.16,0.48]','CalcVoltageBases','Set mode=snapshot','Set controlmode=off','Set maxiterations=100','Set tolerance=0.000001']
def profile(n,s,t,i):
    g=1.04*math.sin(math.pi*(t+.5)/T); temp=24+26*g/1.04; cap=100; load=RATINGS[i%6]*(.3+.20*(1+math.sin(2*math.pi*t/T+i*.13))/2)
    if s=='patchy_shade':
        # Moving, overlapping deterministic spatial shadows: not derived from results.
        if (i+2*(t//3))%7 in (0,1,2): g*= (0.25,0.55,0.75)[i%3]
        g*=.86+.14*math.cos(i*.9+t*.21)**2
    if s=='thermal_contrast': temp+=(i%7-3)*5.0
    if s=='combined_caps':
        g*= (0.18,0.42,0.68,0.93,1.0,0.83)[(i+t//4)%6]
        temp+=(i%5-2)*4
        if 6<=t<19 and i%5 in (0,2):cap=(25,45,65)[(i+t//6)%3]
    return g,temp,cap,load

def solve():
    from opendssdirect import dss
    models=OUT/'models';models.mkdir(exist_ok=True)
    rows=[]; clocks=[]
    def terminal(name):
        if dss.Circuit.SetActiveElement(name)<0 or dss.CktElement.Name().lower()!=name.lower():raise RuntimeError(name)
        return sum(dss.CktElement.Powers()[0:2*dss.CktElement.NumConductors():2])
    for n in SIZES:
        for s in SCENARIOS:
            cmd=model(n,s); (models/f'n{n}_{s}.dss').write_text('\n'.join(cmd)+'\n')
            for c in cmd:dss.Text.Command(c)
            for t in range(T):
                prof=[profile(n,s,t,i) for i in range(n)]
                for i,(g,temp,cap,load) in enumerate(prof):
                    dss.Text.Command(f'Edit PVSystem.PV{i} irradiance={g:.10f} temperature={temp:.10f} %Pmpp={cap}')
                    dss.Text.Command(f'Edit Load.D{i} kW={load:.10f} PF=0.98')
                dss.Solution.Solve()
                if not dss.Solution.Converged():raise RuntimeError(f'nonconvergence {n},{s},{t}')
                p=[float(-terminal(f'PVSystem.PV{i}')) for i in range(n)]
                ratings=[RATINGS[i%6] for i in range(n)]
                assert all(math.isfinite(x) and 0<=x<=r+.02 for x,r in zip(p,ratings)),(n,s,t,p)
                source=float(-terminal('Vsource.source'));load=float(sum(terminal(f'Load.D{i}') for i in range(n)));loss=float(dss.Circuit.Losses()[0])/1000
                residual=source+sum(p)-load-loss
                assert abs(residual)<=.02+1e-4*(abs(source)+sum(p)+load),(n,s,t,residual)
                v=[quant(x,r) for x,r in zip(p,ratings)];assert max(v)*10<H
                truth=certificates(v,set(range(n)),tuple(range(n)))
                vmins=[];vmaxs=[]
                for i in range(n):
                    assert dss.Circuit.SetActiveBus(f'b{i}')>=0
                    pu=list(dss.Bus.puVmagAngle()[::2]);assert pu and all(math.isfinite(x) and x>0 for x in pu)
                    vmins.append(min(pu));vmaxs.append(max(pu));g,temp,cap,ld=prof[i]
                    rows.append(dict(n=n,scenario=s,slot=t,inverter=i,rating_kva=ratings[i],irradiance_kw_m2=g,temp_c=temp,command_pct_pmpp=cap,load_command_kw=ld,p_ac_kw=p[i],normalized=v[i],relative_class=truth[i],v_min=min(pu),v_max=max(pu)))
                clocks.append(dict(n=n,scenario=s,slot=t,source_kw=source,pv_kw=sum(p),load_kw=load,loss_kw=loss,residual_kw=residual,v_min=min(vmins),v_max=max(vmaxs)))
    csvwrite('physical.csv',rows);csvwrite('solver_qa.csv',clocks)
    return rows,clocks,dss.Basic.Version()

def replay(rows,independent=False):
    # Second path uses explicit finite completions with independent median implementation.
    def direct(v,known,targets):
        def lab(x,peers):
            w=sorted(peers);mid=len(w)//2
            q=w[mid]*2 if len(w)%2 else w[mid]+w[mid-1]
            if q<200000:return 0
            return 1 if 200*x>=95*q else 2
        result=[]
        for i in targets:
            low=lab(v[i],[v[j] if j in known else 0 for j in range(len(v)) if i!=j]); high=lab(v[i],[v[j] if j in known else H for j in range(len(v)) if i!=j]);result.append(low if low==high else -1)
        return tuple(result)
    calc=direct if independent else certificates
    groups=defaultdict(list)
    for r in rows:groups[int(r['n']),r['scenario'],int(r['slot'])].append(r)
    totals=defaultdict(lambda:[0]*7); pairs=defaultdict(lambda:[0]*11); masks_count=checks=identity=prefix_pairs=0
    prev={}; reg={n:mask_registry(n) for n in SIZES}
    for (n,s,t),g in sorted(groups.items()):
        g=sorted(g,key=lambda x:int(x['inverter']));assert len(g)==n
        v=[int(x['normalized']) for x in g]; p=[float(x['p_ac_kw']) for x in g]
        assert v==[quant(float(x['p_ac_kw']),int(x['rating_kva'])) for x in g]
        full=calc(v,set(range(n)),tuple(range(n)));assert full==tuple(int(x['relative_class']) for x in g)
        lag=prev.get((n,s));prev[n,s]=v
        for hidden in reg[n]:
            masks_count+=1; m=len(hidden); targets=tuple(i for i in range(n) if i not in hidden);initial=set(targets)
            tr=tuple(full[i] for i in targets); true_low=tr.count(2)
            orders=(hidden,tuple(sorted(hidden,key=lambda i:(-p[i],i))),tuple(sorted(hidden,key=lambda i:(-v[i],i))),hidden if lag is None else tuple(sorted(hidden,key=lambda i:(-lag[i],i))))
            # A state cache collapses duplicate policy prefixes, but count every policy-target check.
            cache={}; outputs={}
            for policy,order in zip(POLICIES,orders):
                known=set(initial);old=None;outs=[]
                for k in range(m+1):
                    if k:known.add(order[k-1])
                    key=frozenset(known)
                    if key not in cache:cache[key]=calc(v,known,targets)
                    c=cache[key]; checks+=len(targets)
                    assert all(x<0 or x==y for x,y in zip(c,tr))
                    if old is not None:
                        identity+=sum(x>=0 for x in old);assert all(x<0 or x==y for x,y in zip(old,c))
                    if k==m:assert c==tr
                    ac=sum(x>=0 for x in c);lc=c.count(2);outs.append((ac,lc,c));old=c
                    a=totals[n,s,m,k,policy]
                    for j,x in enumerate((1,len(targets),true_low,ac,lc,k,sum(x==0 for x in c))):a[j]+=x
                outputs[policy]=outs
            for base in BASES:
                for k,(o,b) in enumerate(zip(outputs['normalized_oracle'],outputs[base])):
                    da=o[0]-b[0];dl=o[1]-b[1];assert dl>=0
                    # Set inclusion of low certificates under this value-ordering optimum.
                    assert all(y!=2 or x==2 for x,y in zip(o[2],b[2]))
                    prefix_pairs+=1; a=pairs[n,s,m,k,base]
                    for j,x in enumerate((1,da,dl,da>0,da==0,da<0,dl>0,dl==0,dl<0,dl>0 and da<0,sum(x<0 and y>=0 for x,y in zip(o[2],b[2])))):a[j]+=x
    acols=['cases','initial_targets','true_low','known_all','known_low','attempts','known_inactive'];pcols=['cases','delta_all','delta_low','all_gain_cases','all_tie_cases','all_loss_cases','low_gain_cases','low_tie_cases','low_loss_cases','low_gain_all_loss_cases','baseline_known_not_oracle_identities']
    arows=[dict(zip(['n','scenario','missing','reads','policy']+acols,(*k,*v))) for k,v in sorted(totals.items())];prows=[dict(zip(['n','scenario','missing','reads','baseline']+pcols,(*k,*v))) for k,v in sorted(pairs.items())]
    return arows,prows,dict(mask_cases=masks_count,certificate_checks=checks,identity_checks=identity,paired_prefix_checks=prefix_pairs)

def readcsv(p):
    with open(p,newline='') as f:return list(csv.DictReader(f))
def verify_saved():
    rows=readcsv(OUT/'physical.csv');clocks=readcsv(OUT/'solver_qa.csv');assert len(clocks)==576 and len(rows)==4*T*sum(SIZES)
    assert len({(r['n'],r['scenario'],r['slot'],r['inverter']) for r in rows})==len(rows)
    sums=defaultdict(float)
    for r in rows:sums[r['n'],r['scenario'],r['slot']]+=float(r['p_ac_kw'])
    for c in clocks:
        assert abs(sums[c['n'],c['scenario'],c['slot']]-float(c['pv_kw']))<1e-8
        assert abs(float(c['source_kw'])+float(c['pv_kw'])-float(c['load_kw'])-float(c['loss_kw'])-float(c['residual_kw']))<1e-8
    a,p,q=replay(rows,True)
    def compare(expected,name):
        actual=readcsv(OUT/name);assert len(actual)==len(expected)
        for x,y in zip(actual,expected):assert x=={k:str(v) for k,v in y.items()},(name,x,y)
    compare(a,'coverage.csv');compare(p,'paired.csv')
    return dict(status='PASS',scope='Independent direct finite-completion replay from exported AC values, not second AC solution',aggregate_rows=len(a),paired_rows=len(p),**q)

def main():
    rows,clocks,engine=solve()
    registry=[dict(n=n,mask_id=j,missing=len(m),indices=';'.join(map(str,m))) for n in SIZES for j,m in enumerate(mask_registry(n))];csvwrite('mask_registry.csv',registry)
    a,p,q=replay(rows);csvwrite('coverage.csv',a);csvwrite('paired.csv',p)
    audit=verify_saved();assert all(q[k]==audit[k] for k in q);(OUT/'independent_audit.json').write_text(json.dumps(audit,indent=2))
    s=dict(status='PASS',engine=engine,snapshots=len(clocks),physical_rows=len(rows),**q,coverage_rows=len(a),paired_rows=len(p),max_abs_balance_kw=max(abs(c['residual_kw']) for c in clocks),v_min=min(c['v_min'] for c in clocks),v_max=max(c['v_max'] for c in clocks),voltage_outside_band=sum(c['v_min']<.95 or c['v_max']>1.05 for c in clocks),full_class_counts={str(i):sum(r['relative_class']==i for r in rows) for i in (0,1,2)},by_baseline={},no_empirical_admission=True)
    for b in BASES:
        z=[r for r in p if r['baseline']==b]; s['by_baseline'][b]={k:sum(r[k] for r in z) for k in ['cases','all_gain_cases','all_tie_cases','all_loss_cases','low_gain_cases','low_tie_cases','low_loss_cases','low_gain_all_loss_cases','baseline_known_not_oracle_identities']};s['by_baseline'][b].update(low_gain_cells=sum(r['delta_low']>0 for r in z),all_gain_cells=sum(r['delta_all']>0 for r in z),all_loss_cells=sum(r['delta_all']<0 for r in z),aggregate_cells=len(z))
    return s
if __name__=='__main__':
    try:
        if '--audit-only' in sys.argv: print(json.dumps(verify_saved(),indent=2));sys.exit(0)
        s=main()
    except Exception as e:s=dict(status='FAILED',error=str(e),traceback=traceback.format_exc(),no_empirical_admission=True)
    (OUT/'summary.json').write_text(json.dumps(s,indent=2)+'\n');print(json.dumps(s,indent=2),flush=True)
    (OUT/'SHA256.json').write_text(json.dumps({str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='SHA256.json'},indent=2))
    if s['status']!='PASS':raise RuntimeError('HET-1 failed')

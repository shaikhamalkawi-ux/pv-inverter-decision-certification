# Prospective synthetic physical feasibility pilot. Not an admitted manuscript result.
# Source calculation body from the frozen Colab protocol; no private inputs.
from pathlib import Path
OUT = Path("pilot-output")
OUT.mkdir(exist_ok=True)

# Exact arithmetic on six-decimal, rated-AC-normalized readings.
from itertools import combinations, product
from decimal import Decimal, ROUND_HALF_EVEN
SCALE=1_000_000; A=100_000

def median2(a, upper=False):
    if not a: raise ValueError('empty peer group')
    b=sorted(a, key=lambda x:(x is None,0 if x is None else x)) if upper else sorted(0 if x is None else x for x in a)
    k=len(b)//2
    if len(b)%2: return None if b[k] is None else 2*b[k]
    return None if b[k] is None or b[k-1] is None else b[k]+b[k-1]

def label(x,m2):
    if m2 is None: return 2
    if m2<2*A: return 0
    return 1 if 200*x>=95*m2 else 2

def cert(v,i):
    if v[i] is None:return -2
    p=[x for j,x in enumerate(v) if i!=j]
    l,u=label(v[i],median2(p)),label(v[i],median2(p,True))
    return l if l==u else -1

def state(v,missing):
    return [None if j in missing else x for j,x in enumerate(v)]

def helper_checks():
    c=0
    # Finite-grid soundness only, not proof over the continuous domain.
    for v in product([0,A,500000,1000000,None],repeat=4):
        for i,x in enumerate(v):
            z=cert(v,i)
            if x is None: assert z==-2; continue
            if z>=0:
                domains=[[0,A,500000,1000000,10000000] if y is None else [y] for y in v]
                for w in product(*domains): assert cert(w,i)==z
            c+=1
    assert cert([500000,500000,None,None,None],0)==-1
    assert cert([500000,500000,1000000,1000000,None],0)==2
    return c

# Execute a new, artificial physical scenario suite, separate from the empirical manuscript.
import sys, subprocess, json, hashlib, math, traceback, platform, importlib.metadata as md
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
from opendssdirect import dss
import matplotlib.pyplot as plt

N=6; T=72; RATING=50.0
SCENARIOS=['uniform','moving_shade','temperature_contrast','commanded_curtailment']
# All parameters are prospective synthetic design choices, not measured plant settings.
commands=['Clear','New Circuit.meter_pilot phases=3 bus1=sourcebus basekv=0.48 pu=1 MVAsc3=100 MVAsc1=100',
          'New XYCurve.PVT npts=4 xarray=[0,25,50,75] yarray=[1.10,1.0,0.90,0.80]',
          'New XYCurve.EFC npts=5 xarray=[0,0.1,0.2,0.5,1.2] yarray=[0.90,0.94,0.96,0.975,0.975]']
for i in range(N):
    left='sourcebus' if i==0 else f'b{i}'
    right=f'b{i+1}'
    commands += [f'New Line.L{i+1} phases=3 bus1={left} bus2={right} length=0.05 units=km r1=0.12 x1=0.08 r0=0.36 x0=0.24 c1=0 c0=0',
                 f'New Load.D{i+1} phases=3 bus1={right} conn=wye kv=0.48 kW=20 PF=0.98 model=1',
                 f'New PVSystem.PV{i+1} phases=3 bus1={right} conn=wye kv=0.48 kVA=50 Pmpp=55 irradiance=0.5 temperature=25 P-TCurve=PVT EffCurve=EFC PF=1 %CutIn=0 %CutOut=0 %Pmpp=100 model=1']
commands += ['Set VoltageBases=[0.48]','CalcVoltageBases','Set mode=snapshot','Set controlmode=off','Set maxiterations=100','Set tolerance=0.000001']
(OUT/'master.dss').write_text('\n'.join(commands)+'\n')

def profile(s,t,i):
    g=0.30+0.78*math.sin(math.pi*(t+0.5)/T)
    temp=28+25*(g/1.08)
    cap=100
    if s=='moving_shade' and (t//12)%N==i and 8<=t<68:g*=0.45
    if s=='temperature_contrast':temp += (i-2.5)*4
    if s=='commanded_curtailment' and i==2 and 18<=t<54:cap=45
    return g,temp,cap

def terminal_kw(name):
    if dss.Circuit.SetActiveElement(name)<0 or dss.CktElement.Name().lower()!=name.lower(): raise RuntimeError(f'Cannot activate {name}')
    powers=dss.CktElement.Powers(); n=dss.CktElement.NumConductors()
    return float(sum(powers[0:2*n:2]))

def quantize_kw(p):
    if not math.isfinite(p) or p<0: raise RuntimeError(f'Non-admissible generated power {p}')
    return int((Decimal(str(p))/Decimal(str(RATING))*SCALE).quantize(Decimal('1'),rounding=ROUND_HALF_EVEN))

def run_physical():
    rows=[]; clocks=[]; states=[]; counts=defaultdict(lambda:defaultdict(int))
    for s in SCENARIOS:
        for command in commands:dss.Text.Command(command)
        for t in range(T):
            for i in range(N):
                g,temp,cap=profile(s,t,i)
                dss.Text.Command(f'Edit PVSystem.PV{i+1} irradiance={g:.10f} temperature={temp:.10f} %Pmpp={cap}')
            dss.Solution.Solve()
            if not dss.Solution.Converged():raise RuntimeError(f'Nonconvergence {s} {t}')
            p=[-terminal_kw(f'PVSystem.PV{i+1}') for i in range(N)]
            load=sum(terminal_kw(f'Load.D{i+1}') for i in range(N)); source=-terminal_kw('Vsource.source')
            loss=float(dss.Circuit.Losses()[0])/1000
            residual=source+sum(p)-load-loss
            if abs(residual)>0.02+1e-4*(abs(source)+sum(p)+load):raise RuntimeError(f'Power balance failure {s} {t}: {residual}')
            if max(p)>RATING+0.02:raise RuntimeError(f'Rating violation {s} {t}')
            voltages=[];v=[quantize_kw(x) for x in p]; truth=[cert(v,i) for i in range(N)]
            for i in range(N):
                if dss.Circuit.SetActiveBus(f'b{i+1}')<0:raise RuntimeError('Bus not found')
                pu=list(dss.Bus.puVmagAngle()[::2])
                if not pu or not all(math.isfinite(x) and x>0 for x in pu):raise RuntimeError('Bad voltage')
                voltages.extend(pu);g,temp,cap=profile(s,t,i)
                rows.append(dict(scenario=s,slot=t,minute_from_0900=5*t,inverter=i+1,irradiance_kw_m2=g,cell_temp_c=temp,command_pct_pmpp=cap,p_ac_kw=p[i],p_normalized_fixed=v[i],true_relative_class=truth[i],v_min_pu=min(pu),v_max_pu=max(pu)))
            clocks.append(dict(scenario=s,slot=t,source_import_kw=source,generated_kw=sum(p),load_kw=load,loss_kw=loss,balance_residual_kw=residual,v_min_pu=min(voltages),v_max_pu=max(voltages)))
            # Enumerate all masks at each snapshot; all comparisons concern initial measured targets only.
            # Every hidden reading is successful upon request, exactly same immutable snapshot. No timing model.
            for m in range(N+1):
                for hidden in combinations(range(N),m):
                    eligible=[i for i in range(N) if i not in hidden]
                    v0=state(v,hidden);c0=[cert(v0,i) for i in eligible]
                    orders={'fixed_id':list(hidden),'offline_largest_first':sorted(hidden,key=lambda j:(-v[j],j))}
                    policy_low={}
                    for policy,order in orders.items():
                        last=c0; policy_low[policy]=[]
                        for k in range(m+1):
                            revealed=set(order[:k]);z=state(v,set(hidden)-revealed);c=[cert(z,i) for i in eligible]
                            assert all(x<0 or x==truth[i] for i,x in zip(eligible,c)), 'unsound certificate'
                            assert all(a<0 or a==b for a,b in zip(last,c)), 'identity loss'
                            if k==m: assert c==[truth[i] for i in eligible]
                            all_known=sum(x>=0 for x in c);low_known=c.count(2);policy_low[policy].append(low_known)
                            a=counts[s,m,k,policy];a['snap_mask_cases']+=1;a['initial_measured_targets']+=len(eligible);a['true_low_targets']+=sum(truth[i]==2 for i in eligible);a['certified_all']+=all_known;a['certified_low']+=low_known;a['actual_successful_attempts']+=k
                            last=c
                    assert all(a>=b for a,b in zip(policy_low['offline_largest_first'],policy_low['fixed_id'])), 'low-frontier contradiction'
    p=pd.DataFrame(rows); c=pd.DataFrame(clocks)
    a=pd.DataFrame([dict(scenario=s,missing=m,reads=k,policy=policy,**dict(d)) for (s,m,k,policy),d in counts.items()])
    a['all_coverage']=a.certified_all/a.initial_measured_targets.replace(0,np.nan)
    a['low_coverage']=a.certified_low/a.true_low_targets.replace(0,np.nan)
    p.to_csv(OUT/'physical_pv.csv',index=False);c.to_csv(OUT/'solver_qa.csv',index=False);a.to_csv(OUT/'coverage_by_mask_and_budget.csv',index=False)
    pair=a.pivot(index=['scenario','missing','reads'],columns='policy',values=['certified_all','certified_low'])
    delta=pd.DataFrame({metric+'_offline_minus_fixed':pair[metric]['offline_largest_first']-pair[metric]['fixed_id'] for metric in ['certified_all','certified_low']}).reset_index()
    delta.to_csv(OUT/'matched_budget_differences.csv',index=False)
    fig,ax=plt.subplots(figsize=(10,5));tmp=p[p.scenario=='moving_shade'];
    for i,g in tmp.groupby('inverter'):ax.plot(g.minute_from_0900/60+9,g.p_ac_kw,label=f'PV {i}')
    ax.set(xlabel='Synthetic hour',ylabel='Solved AC power (kW)',title='Synthetic moving-shade scenario — OpenDSS-compatible solver');ax.legend(ncol=3);fig.tight_layout();fig.savefig(OUT/'moving_shade.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,5));tmp=a[(a.missing==3)&(a.scenario=='moving_shade')]
    for policy,g in tmp.groupby('policy'):ax.plot(g.reads,g.all_coverage,marker='o',label=policy)
    ax.set(xlabel='Successful same-snapshot reads',ylabel='Certified share of initially measured targets',title='Matched read budgets (synthetic only)');ax.legend();fig.tight_layout();fig.savefig(OUT/'matched_budget.png',dpi=160);plt.close(fig)
    return {'status':'PASS','engine':dss.Basic.Version(),'snapshots':len(c),'physical_rows':len(p),'mask_cases':int(a[a.policy=='fixed_id'].query('reads==0').snap_mask_cases.sum()),'summary_rows':len(a),'max_abs_balance_residual_kw':float(c.balance_residual_kw.abs().max()),'min_voltage_pu':float(c.v_min_pu.min()),'max_voltage_pu':float(c.v_max_pu.max()),'all_coverage_negative_cells':int((delta.certified_all_offline_minus_fixed<0).sum()),'no_empirical_admission':True}

if __name__ == "__main__":
    import json, traceback, hashlib
    try:
        helper=helper_checks()
        assert helper==2000
        summary=run_physical()
        summary['helper_cases']=helper
    except Exception as exc:
        summary={'status':'FAILED','error':str(exc),'traceback':traceback.format_exc(),'no_empirical_admission':True}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='SHA256.json'}
    (OUT/'SHA256.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(summary,indent=2))
    if summary['status']!='PASS': raise RuntimeError('Pilot failed; see summary.json')

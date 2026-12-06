"""Independent small direct channel-level enumeration; only theorem conformance."""
import itertools as it, random, json
from pathlib import Path
rng=random.Random(190719)
checks=0; optchecks=0; cases=0; failsets=0
for _ in range(160):
    G=rng.randint(1,4); M=[]; n=0
    for g in range(G):
        c=rng.randint(1,3); M.append(set(range(n,n+c))); n+=c
    L=[rng.randint(0,20) for g in M]; age=list(range(n)); rng.shuffle(age)
    for W in range(1,min(n,5)+1):
        sets=[set(a) for a in it.combinations(range(n),W)]
        for f in range(3):
            direct=[]
            for S in sets:
                v=[l for m,l in zip(M,L) if m<=S]; worst=10**9
                for k in range(min(f,W)+1):
                    for B in it.combinations(sorted(S),k):
                        Q=sum(l for m,l in zip(M,L) if m<=S-set(B)); worst=min(worst,Q); failsets+=1
                assert worst==sum(v)-sum(sorted(v,reverse=True)[:f]); checks+=1
                direct.append(worst)
            for r in (0,1):
                A=set(age[:r]); d=max(v for S,v in zip(sets,direct) if A<=S)
                bundle=[]; thresh=[]
                for bits in it.product((0,1),repeat=G):
                    if sum(len(m-A) for m,b in zip(M,bits) if b)>W-r:continue
                    v=[l for l,b in zip(L,bits) if b]
                    bundle.append(sum(v)-sum(sorted(v,reverse=True)[:f]))
                    thresh.append(max(sum(min(l,t) for l in v)-f*t for t in [0]+L))
                assert d==max(bundle)==max(thresh); optchecks+=1
            cases+=1
out=dict(configurations=160,workload_failure_cases=cases,direct_attempt_set_checks=checks,explicit_failure_subsets=failsets,prefix_optimum_checks=optchecks,status='PASS',scope='synthetic theorem conformance only')
(Path(__file__).resolve().parents[1]/'results'/'SYNTHETIC_QA.json').write_text(json.dumps(out,indent=2)+'\n'); print(out)

"""Independent direct channel-set enumeration for small synthetic cases.
No source outcomes, no call into replay.py; checks the general reduction.
"""
import itertools as it, random, json
from pathlib import Path
rng=random.Random(17039)
checks=0; cases=0; sets_evaluated=0
for _ in range(250):
    G=rng.randint(1,4); counts=[rng.randint(1,3) for _ in range(G)]; n=sum(counts)
    group=[]; b=0
    for c in counts:group.append(set(range(b,b+c))); b+=c
    ages=list(range(n));rng.shuffle(ages)
    L=[rng.randint(0,8) for _ in range(G)]
    for K in range(1,min(n,5)+1):
        candidates=[(set(s),sum(l for l,m in zip(L,group) if m.issubset(s))) for s in it.combinations(range(n),K)]
        sets_evaluated+=len(candidates); direct=[]; bundle=[]
        for r in range(K+1):
            A=set(ages[:r]); direct.append(max(v for s,v in candidates if A<=s))
            bundle.append(max(sum(l for l,z in zip(L,bits) if z) for bits in it.product([0,1],repeat=G) if sum(len(m-A) for m,z in zip(group,bits) if z)<=K-r))
            assert direct[-1]==bundle[-1]; checks+=1
        assert all(x>=y for x,y in zip(direct,direct[1:])); assert direct[-1]==sum(l for l,m in zip(L,group) if m<=set(ages[:K]))
        rstar=max(r for r,v in enumerate(bundle) if v==bundle[0]); actual=max(next((i for i,c in enumerate(ages[:K]) if c not in s),K) for s,v in candidates if v==direct[0]); assert actual==rstar; cases+=1
out=dict(synthetic_configurations=250,workload_cases=cases,channel_sets_evaluated=sets_evaluated,prefix_optimum_checks=checks,status='PASS',scope='small synthetic theorem conformance only')
(Path(__file__).resolve().parents[1]/'results'/'SYNTHETIC_QA.json').write_text(json.dumps(out,indent=2)+'\n'); print(out)

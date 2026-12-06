"""Exact audit of old six-unit pilot. No second physical solve, no new field results."""
from pathlib import Path
from itertools import combinations
from collections import Counter, defaultdict
import csv, json, sys
p=Path(sys.argv[1]); data=list(csv.DictReader(p.open())); groups=defaultdict(list)
for r in data:groups[r['scenario'],int(r['slot'])].append(r)
counts=defaultdict(Counter)
for (s,t),g in groups.items():
    g=sorted(g,key=lambda r:int(r['inverter']));v=[int(r['p_normalized_fixed']) for r in g]
    for m in range(7):
        for h in combinations(range(6),m):
            targets=[i for i in range(6) if i not in h]
            # Five peers: the median must be at least the activity floor and strictly above x/r.
            for i in targets:
                qual=lambda j:v[j]>=100000 and 95*v[j]>100*v[i]
                a=sum(qual(j) for j in targets if j!=i); b=sum(qual(j) for j in h); d=3-a
                C=counts[s];C['target_masks']+=1
                if d<=0:C['already_low']+=1
                elif b<d:C['cannot_certify_low']+=1
                elif b==m:C['all_hidden_qualify']+=1
                else:C['order_sensitive_possible']+=1; C['order_sensitive_prefixes']+=m-b
                # Verify analytical bounds by enumeration of every subset at every matched read count.
                for k in range(m+1):
                    flags=[a+sum(qual(j) for j in z)>=3 for z in combinations(h,k)]
                    assert any(flags)==(a+min(k,b)>=3)
                    assert all(flags)==(a+max(0,k-(m-b))>=3)
                    C['prefix_bounds_checks']+=2
out={'scope':'old pilot exact order-sensitivity diagnosis, not AC replay','by_scenario':{s:dict(c) for s,c in counts.items()},'totals':dict(sum(counts.values(),Counter()))}
print(json.dumps(out,indent=2))

from fractions import Fraction as F
from itertools import product, combinations_with_replacement
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
A=F(1,10);R=F(19,20)
vals=[F(0),F(1,20),F(19,200),F(1,10),F(3,20),F(19,100),F(1,5),F(1),F(20)]
# Finite rational exhaustive conformance of all three-state decisions; includes exact threshold ties.
def med(a):
    v=sorted(a);n=len(v);return v[n//2] if n%2 else (v[n//2-1]+v[n//2])/2
def d(x,p):
    q=med(p);return 0 if q<A else 2 if x<R*q else 1
cnt=0;completions=0;amb=0;ties=0
for n in range(1,5):
    for m in range(n+1):
        for observed in combinations_with_replacement(vals,n-m):
            for x in vals:
                H=1+2*max(A,x/R,*observed)
                lo=d(x,observed+(F(0),)*m);hi=d(x,observed+(H,)*m)
                assert lo<=hi
                possible=set()
                # Test entire rational grid of symmetric missing-value multisets with both extremal witnesses included.
                for v in combinations_with_replacement(sorted(set(vals+[H])),m):
                    c=d(x,observed+v);assert lo<=c<=hi;possible.add(c);completions+=1
                assert (len(possible)==1)==(lo==hi)
                cnt+=1;amb+=lo!=hi
                ties+=int(med(observed+(F(0),)*m)==A or x==R*med(observed+(F(0),)*m))
    print(n,cnt,completions,flush=True)
qa={'exact_rational_cases':cnt,'completion_checks':completions,'ambiguous_cases':amb,'lower_endpoint_equalities':ties}
(ROOT/'results/EXACT_CASE_QA.json').write_text(json.dumps(qa,indent=2)+'\n');print(qa)

"""Independent exact-arithmetic verification of adversary construction."""
from fractions import Fraction as F
from itertools import combinations_with_replacement
from pathlib import Path
import json
A=F(1,10); R=F(95,100)
def med(v):
    s=sorted(v);n=len(s);return (s[(n-1)//2]+s[n//2])/2
def decision(x,v):
    q=med(v); return 0 if q<A else (1 if x>=R*q else 2)
counts={'binary_threshold_adversaries':0,'ambiguous_prefix_checks':0,'exact_median_cases':0,'unresolved_exact_cases':0,'finite_witness_checks':0}
for m in range(1,21):
    for t in range(1,m+1):
        h=l=0
        for v in [1]*(t-1)+[0]*(m-t):
            assert h<t<=m-l;counts['ambiguous_prefix_checks']+=1
            h+=v;l+=1-v
        assert h==t-1 and m-l==t;counts['ambiguous_prefix_checks']+=1;counts['binary_threshold_adversaries']+=1
for n in range(1,8):
    for m in range(1,n+1):
        for obs in combinations_with_replacement([F(0),A,F(1,5),F(1)],n-m):
            for x in [F(0),F(19,200),F(1,10),F(19,100),F(1),F(2)]:
                H=2*max([A,x/R,*obs])+1
                classes=[decision(x,list(obs)+[H]*t+[F(0)]*(m-t)) for t in range(m+1)]
                assert classes==sorted(classes);counts['exact_median_cases']+=1
                if classes[0]!=classes[-1]:
                    counts['unresolved_exact_cases']+=1;t=next(i for i,c in enumerate(classes) if c>classes[0]); high=0;low=0
                    for v in [1]*(t-1)+[0]*(m-t):
                        assert decision(x,list(obs)+[H]*high+[F(0)]*(m-high))<decision(x,list(obs)+[H]*(m-low)+[F(0)]*low)
                        counts['finite_witness_checks']+=1;high+=v;low+=1-v
                    assert classes[high]<classes[m-low];counts['finite_witness_checks']+=1
p=Path(__file__).resolve().parents[1]/'results/EXACT_QA.json';p.write_text(json.dumps(counts,indent=2)+'\n');print(counts)

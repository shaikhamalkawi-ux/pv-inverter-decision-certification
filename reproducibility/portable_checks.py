"""Synthetic exact-arithmetic checks. No field or private input data required."""
from fractions import Fraction as F
from itertools import product, combinations
from collections import Counter
import json

A,R=F(1,10),F(19,20)
def decision(x,q):
    if q is None: return 2  # +infinity upper completion bound
    return 0 if q<A else 1 if x>=R*q else 2

def median(values,upper=False):
    p=sorted((v if v is not None or upper else F(0) for v in values),key=lambda x:(x is None,x or F(0)))
    m=len(p)//2
    if not p: raise ValueError('At least one peer required')
    if len(p)%2:return p[m]
    return None if p[m-1] is None or p[m] is None else (p[m-1]+p[m])/2

def cert(x,peers):
    if x is None:return -1
    lo=decision(x,median(peers)); hi=decision(x,median(peers,True))
    return lo if lo==hi else -1

def bounded(reference,proposal,support,B):
    assert B>=0 and len(reference)==len(proposal)==len(support)
    out=list(reference); k=B
    for i,(b,m,h) in enumerate(zip(reference,proposal,support)):
        if b==0 and m==1 and h and k>0:out[i]=1;k-=1
    return out

def labels_included(old,new):
    return len(old)==len(new) and all(a==-1 or a==b for a,b in zip(old,new))

def backlog(work,capacity):
    q=0; out=[]
    for w,c in zip(work,capacity):q=max(0,q+w-c);out.append(q)
    return out

def main():
    n=Counter(); grid=(F(0),F(1,10),F(1,2),F(1),F(4));
    for b,m,h in product(product((-1,0,1),repeat=3),product((0,1),repeat=3),product((0,1),repeat=3)):
      for B in range(4):
        a=bounded(b,m,h,B)
        assert sum(x!=y for x,y in zip(a,b))<=B
        assert all(y==x or x==0 and y==1 for x,y in zip(b,a))
        for y in product((0,1),repeat=3):
            fp=lambda v:sum(i==1 and j==0 for i,j in zip(v,y))
            fn=lambda v:sum(i==0 and j==1 for i,j in zip(v,y))
            assert fp(a)-fp(b)<=B and fn(a)<=fn(b)
            n['bounded_alert_checks']+=1
    for x in grid:
      for p in product((*grid,None),repeat=3):
        c=cert(x,p)
        if c>=0:
          for fill in product(*[grid if v is None else (v,) for v in p]):
            assert decision(x,median(fill))==c;n['completion_checks']+=1
        # The offline low-only frontier: largest valid replies dominate any other subset.
        u=[i for i,v in enumerate(p) if v is None]
        for reply in product(grid,repeat=len(u)):
          for cap in range(len(u)+1):
            order=sorted(zip(u,reply),key=lambda t:(-t[1],t[0])); top=dict(order[:cap]);
            best=cert(x,[top.get(i,v) for i,v in enumerate(p)])==2
            for ids in combinations(range(len(u)),cap):
              chosen={u[i]:reply[i] for i in ids};trial=[chosen.get(i,v) for i,v in enumerate(p)]
              assert not (cert(x,trial)==2 and not best);n['offline_frontier_checks']+=1
    for old,new in product(product((-1,0,1,2),repeat=3),repeat=2):
        assert labels_included(old,new)==all((i,x) in set(enumerate(new)) for i,x in enumerate(old) if x!=-1)
        n['receiver_identity_checks']+=1
    for ref,actual,cap in product(product(range(3),repeat=3),product(range(3),repeat=3),product(range(3),repeat=3)):
        if all(a<=r for a,r in zip(actual,ref)):
            assert all(a<=r for a,r in zip(backlog(actual,cap),backlog(ref,cap)));n['fifo_monotonicity_checks']+=1
    # Counterexample: a moved request may encounter different validity; a per-slot guarantee cannot be inferred.
    assert labels_included((2,-1),(2,1)) and not labels_included((2,-1),(-1,1))
    print(json.dumps({'status':'PASS','scope':'synthetic finite checks, not complete field replay',**n},indent=2))
if __name__=='__main__':main()

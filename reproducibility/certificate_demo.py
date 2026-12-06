"""Exact-rational synthetic Path B certificate, independent of browser code.

This is a demonstration of the measured-target median-endpoint proposition,
not the full manuscript reproduction pipeline. No third-party data are used.
"""
from fractions import Fraction
from itertools import product

A = Fraction(1, 10)
R = Fraction(95, 100)

def value(s):
    if s is None or s == "?":
        return None
    v = Fraction(str(s))
    if v < 0:
        raise ValueError("Power must be nonnegative")
    return v

def median_endpoint(peers, upper=False):
    # None denotes +infinity at the upper endpoint only.
    a = [v if v is not None or upper else Fraction(0) for v in peers]
    a.sort(key=lambda x: (x is None, x if x is not None else Fraction(0)))
    n = len(a)
    if not n:
        raise ValueError("At least one peer required")
    m = n // 2
    if n % 2:
        return a[m]
    return None if a[m - 1] is None or a[m] is None else (a[m - 1] + a[m]) / 2

def decision(x, q):
    if q is None:
        return 2
    if q < A:
        return 0
    return 1 if x >= R * q else 2

def certificate(target, peers):
    x = value(target)
    p = [value(v) for v in peers]
    if not p:
        raise ValueError("At least one peer required")
    if x is None:
        return "not-assessed", None, None
    lo, hi = median_endpoint(p), median_endpoint(p, True)
    dl, du = decision(x, lo), decision(x, hi)
    return (dl if dl == du else "unresolved"), lo, hi

def test():
    F = Fraction
    cases = [
        ("0.5", ["0.5","?","?","?"], ("unresolved",F(0),None)),
        ("0.5", ["0.5","1","?","?"], ("unresolved",F(1,4),None)),
        ("0.5", ["0.5","1","1","?"], (2,F(3,4),F(1))),
        ("0.95", ["1"], (1,F(1),F(1))),
        ("0", ["0.099999"], (0,F(99999,1000000),F(99999,1000000))),
        ("0.095", ["0.1"], (1,F(1,10),F(1,10))),
        ("0", ["0.1"], (2,F(1,10),F(1,10))),
        ("?", ["1"], ("not-assessed",None,None)),
        ("0.5", ["?","1"], ("unresolved",F(1,2),None)),
    ]
    for x,p,want in cases:
        assert certificate(x,p) == want
    # Finite-grid soundness checks, not an exhaustive proof on the continuous domain.
    states = 0
    for x in [F(0), F(95,1000), F(1,2), F(95,100), F(2)]:
        for n in range(1,6):
            for p in product([F(0), F(1,10), F(1), None], repeat=n):
                label,lo,hi = certificate(x,p)
                if isinstance(label,int):
                    domains = [[v] if v is not None else [F(0),F(1,10),F(1,2),F(1),F(10)] for v in p]
                    for filled in product(*domains):
                        assert decision(x,median_endpoint(filled)) == label
                states += 1
    print(f"PASS: {len(cases)} fixed cases; {states} finite-grid states")

if __name__ == "__main__":
    test()

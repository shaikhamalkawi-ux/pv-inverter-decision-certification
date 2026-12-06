"""Exact arithmetic deadline convention; no assertion about OS arrival equality."""
from itertools import product
from verify_wire import oracle
import json
n=0
for D,offset,op,kind in product(range(4),(-1,0,1),('primary','update'),('valid','conflicting','missing')):
    before=None if op=='primary' else {'0':1}
    st={'D':D,'allowed':{'0','1'},'map':before,'seq':-1 if before is None else 0}
    m={'0':1,'1':2} if kind=='valid' else {'0':2} if kind=='conflicting' else {}
    q={'op':op,'map':m,'seq':st['seq']+1}
    got=oracle(st,q,D+offset)
    eligible=(op=='primary' or kind=='valid')
    expected='deadline' if offset>0 else 'accepted' if eligible else 'not_extension'
    assert got==expected,(D,offset,op,kind,got,expected)
    n+=1
print(json.dumps({'status':'PASS','cases':n,'convention':'admission <= D; equality checked in integer-time oracle, not measured network arrival'},indent=2))

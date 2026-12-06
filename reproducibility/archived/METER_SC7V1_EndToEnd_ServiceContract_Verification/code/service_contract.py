"""Finite conformance for the S20 FIFO/service and publication contracts.
No measured service bound, historical TCP reproduction, or truth check claimed.
"""
from pathlib import Path
from itertools import product
from collections import Counter
import json,random
import numpy as np
from replay import direct
ROOT=Path(__file__).resolve().parents[1]
# Two implementations of acceptance: vector/identity map vs relational set oracle.
class Receiver:
    def __init__(self, inclusive=True): self.current=None; self.inclusive=inclusive
    def receive(self,kind,arrive,deadline,proposal):
        if arrive>deadline or (not self.inclusive and arrive==deadline):return False
        if kind=='primary':
            if self.current is not None:return False
        elif kind=='update':
            if self.current is None:return False
            if any(proposal[i]!=v for i,v in enumerate(self.current) if v>=0):return False
        else:return False
        self.current=tuple(proposal);return True

class Publisher:
    """Same-run controller gate; delivered ACKs are assumed authentic and matched."""
    def __init__(self): self.primary_sent=False; self.acknowledged=False
    def send_primary(self): self.primary_sent=True
    def handle_ack(self,accepted):
        if self.primary_sent and accepted:self.acknowledged=True
    def optional_send(self):return self.primary_sent and self.acknowledged

def pairs(v):return frozenset((i,x) for i,x in enumerate(v) if x>=0)
def oracle(old,kind,arrival,D,new,inclusive):
    ok=(arrival<=D if inclusive else arrival<D)
    if kind=='primary':return ok and old is None
    if kind=='update':return ok and old is not None and pairs(old)<=pairs(new)
    return False

def receiver_tests():
    maps=list(product((-1,0,1,2),repeat=3));q=Counter();D=2
    for inclusive,old,kind,arrival,new in product((False,True),[None]+maps,('primary','update'),(1,2,3),maps):
        r=Receiver(inclusive);r.current=old
        decision=r.receive(kind,arrival,D,new);o=oracle(old,kind,arrival,D,new,inclusive);assert decision==o
        assert r.current==(new if o else old);q['map_pair_cases']+=1
        q['accepted' if decision else 'rejected']+=1
        if decision and old is not None:assert pairs(old)<=pairs(r.current);q['accepted_update_inclusion']+=1
        if not decision: q['rejected_state_unchanged']+=1
    # Exhaustive timely update chain: all 64^3 triples; primary always committed before updates.
    for p,a,b in product(maps,repeat=3):
        r=Receiver();assert r.receive('primary',0,D,p);r.receive('update',1,D,a);before=r.current;r.receive('update',2,D,b)
        assert pairs(p)<=pairs(r.current) and pairs(before)<=pairs(r.current);q['three_map_chains']+=1
    # Full adversarial ordering within a finite predeclared sequence distribution, not random field evidence.
    rng=random.Random(733390692107)
    for inc in (True,False):
        for _ in range(10000):
            r=Receiver(inc);controller=Publisher();primary=None;old=None;ack=False
            for step in range(8):
                kind=rng.choice(('primary','update'));t=rng.randrange(5);v=rng.choice(maps)
                # Scripted arrival order is explicit; t is a synthetic receive time, can repeat.
                # Use monotone receive clocks in each trace.
                t=max(t, last if step else 0);last=t
                if kind=='primary':controller.send_primary()
                dec=r.receive(kind,t,3,v);o=oracle(old,kind,t,3,v,inc);assert dec==o
                if dec:
                    old=v
                    if kind=='primary':
                        primary=v;ack=rng.choice((False,True))
                        if ack:controller.handle_ack(True)
                assert old==r.current
                if primary is not None:assert pairs(primary)<=pairs(r.current)
                # Controller's optional-send gate uses accepted primary ACK, not receiver state alone.
                optional_allowed=controller.optional_send();assert optional_allowed==ack and (not optional_allowed or primary is not None)
                q['sequence_events']+=1
            q['sequences']+=1
    # Explicit ACK-gate cases, including accepted primary with lost acknowledgement.
    for accepted,delivered in product((False,True),repeat=2):
        # Only a delivered acknowledgement of acceptance authorizes optional traffic.
        publisher=Publisher();assert not publisher.optional_send();publisher.send_primary();assert not publisher.optional_send()
        if delivered:publisher.handle_ack(accepted)
        assert publisher.optional_send()==(accepted and delivered)
        q['ack_truth_table']+=1
    return dict(q)

def queue_tests():
    q=Counter()
    for qr in range(7):
        for qa,b,c,wr,wa in product(range(qr+1),range(5),range(1,9),range(7),range(7)):
            rn=max(0,qr+b+wr-c);an=max(0,qa+b+wa-c)
            gate=wa<=c+rn-qa-b;assert gate==(an<=rn);q['gate_equivalence']+=1
            assert max(0,qa+b-c)<=rn;q['idle_feasible']+=1
            assert max(0,qa+b+wr-c)<=rn;q['retained_monotone']+=1
            if qr+b+wr<=c:assert qa+b+wr<=c;q['timely_retained']+=1
            if gate:q['admitted_replacements']+=1
            else:q['rejected_replacements']+=1
    # Upper work/background and lower service contract: both sides independently evaluated.
    for Q,B,W,C in product(range(5),range(4),range(5),range(1,7)):
        U=max(0,Q+B+W-C)
        for q0,b,w,c in product(range(Q+1),range(B+1),range(W+1),range(C,8)):
            actual=max(0,q0+b+w-c);assert actual<=U;q['conservative_queue']+=1
            if Q+B+W<=C:assert q0+b+w<=c;q['conservative_timely']+=1
    return dict(q)

def deadline_tests():
    q=Counter()
    # Enumerate possible total observed stage times via an independent bounded sum domain.
    for A,a,l,P,B in product(range(4),range(4),range(4),range(4),range(5)):
        bound=A+B*(a+l)+P
        # exact total-duration support computed by repeated Minkowski sums of integer sets
        support={x for x in range(A+1)}
        for _ in range(B):support={t+x+y for t,x,y in product(support,range(a+1),range(l+1))}
        support={t+p for t,p in product(support,range(P+1))}
        assert max(support)==bound
        for T in support:
            for D in (bound-1,bound,bound+1):
                if bound<=D:assert T<=D;q['inclusive_sufficient']+=1
                if bound<D:assert T<D;q['strict_sufficient']+=1
                if T==D:q['equality_boundary']+=1
                q['deadline_cases']+=1
    return dict(q)

def witnesses():
    # Same immutable physical record, different accepted response maps, hence different certificates.
    base=np.array([[.1,1.,np.nan,np.nan,np.nan]]);seen=base.copy();seen[0,3]=1.
    u=int(direct(base)[0,0]);lo=int(direct(seen)[0,0]);assert (u,lo)==(-1,2)
    r=Receiver();assert r.receive('primary',1,3,(lo,-1,-1));assert not r.receive('update',2,3,(u,-1,-1));assert r.current[0]==lo
    separate=Receiver();assert separate.receive('primary',1,3,(u,-1,-1));assert not pairs(r.current)<=pairs(separate.current)
    # Exact-work counterexample from S20: delayed retained request despite identical source.
    ref=[max(0,0+1-4)];unguard=[max(0,0+6-4)];assert ref==[0] and unguard==[2];assert ref[0]+4<=4<unguard[0]+4
    # State loss: within a retained state deleting label is rejected, after state reset no guarantee.
    reset=Receiver();assert reset.receive('primary',2,3,(u,-1,-1));assert not pairs(r.current)<=pairs(reset.current)
    late=Receiver();assert not late.receive('primary',4,3,(lo,-1,-1));assert late.current is None
    inc=Receiver(True);strict=Receiver(False);assert inc.receive('primary',3,3,(lo,-1,-1));assert not strict.receive('primary',3,3,(lo,-1,-1))
    # Receiver inclusion is syntactic, not truth adjudication: accepts incompatible-with-truth new label.
    # The complete valid archived example yields active-low at first channel; send incorrect label 0.
    full=np.array([[.1,1.,1.,1.,1.]]);true=int(direct(full)[0,0]);assert true==2
    wrong=Receiver();assert wrong.receive('primary',1,3,(-1,-1,-1));assert wrong.receive('update',2,3,(0,-1,-1));assert wrong.current[0]!=true
    return {'cross_run':{'same_immutable_full_snapshot':full.tolist(),'run_A_label':lo,'run_B_label':u,'same_run_deleting_update_rejected':True,'cross_run_inclusion':False},'unguarded_queue':{'capacity':4,'reference_work':[1,4],'unguarded_work':[6,4],'queue_after_first':[0,2],'retained_timely':[True,False]},'retention':{'pre_crash_map':list(r.current),'after_state_loss_new_primary':list(reset.current),'inclusion':False},'late_primary':{'computed_label':lo,'arrival':4,'deadline':3,'published':None},'deadline_boundary':{'arrival':3,'deadline':3,'inclusive_accepts':True,'strict_accepts':False},'truth_boundary':{'known_true_label':true,'receiver_accepted_label':wrong.current[0]},'ack_boundary':{'primary_accepted':True,'ack_delivered':False,'optional_authorized':False}}

if __name__=='__main__':
    result={'receiver':receiver_tests(),'queue':queue_tests(),'timing':deadline_tests(),'counterexamples':witnesses(),'status':'PASS','scope':'Finite deterministic model conformance, not historical TCP trace recovery or measured latency.'}
    (ROOT/'results/CONTRACT_QA.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

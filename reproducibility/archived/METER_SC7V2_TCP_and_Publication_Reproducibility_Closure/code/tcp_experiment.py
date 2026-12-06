"""Actual loopback TCP transport. Separate serial worker/receiver processes.
Private frozen-schedule replay, not historical TCP reproduction or plant network test.
"""
import argparse, hashlib, json, math, multiprocessing as mp, socket, socketserver, time, sys, platform, os
from pathlib import Path
from collections import Counter
import numpy as np
from replay import direct
from source import ROOT,sha
NS=1_000_000
now=time.monotonic_ns
MAX=65536

def wire(x): return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def log(f,d): f.write(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n');f.flush()
def readframe(sock,deadline=None):
    chunks=bytearray()
    while b'\n' not in chunks:
        if deadline is not None:
            left=(deadline-now())/1e9
            if left<=0:raise TimeoutError('absolute cutoff')
            sock.settimeout(left)
        q=sock.recv(4096)
        if not q:raise EOFError('closed before frame')
        chunks.extend(q)
        if len(chunks)>MAX:raise ValueError('frame too large')
    if not chunks.endswith(b'\n') or chunks.count(b'\n')!=1:raise ValueError('one frame required')
    return json.loads(chunks),len(chunks)

def worker_process(kind,fixture,portq,path,stop):
    states={}; count=Counter()
    with open(path,'w',encoding='utf8') as f:
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.settimeout(2)
                try:q,n=readframe(self.request)
                except (OSError,EOFError,ValueError):return
                t=now();op=q.get('op');run=q.get('run'); ans={'call':q.get('call'),'run':run,'op':op};reason='';admit=None;before=None;after=None
                if kind=='read':
                    if op=='barrier':ans['ok']=True
                    elif op=='read':
                        s=fixture[q['fixture']];sl=s['slots'][q['slot']];g,k,w=q['g'],q['k'],q['work'];expected=sl[q['phase']]
                        valid=(expected==[g,k,w] and k in s['allowed'][g] and k!=s['target'][g]);assert valid
                        # Imposed synthetic work, including exogenous work preceding the request.
                        time.sleep((w+sl['background'])/1000)
                        ans.update(ok=True,g=g,k=k,value=s['values'][g][k],slot=q['slot'],phase=q['phase'])
                    else:ans['ok']=False
                else:
                    if op=='begin':
                        assert run not in states
                        states[run]={'D':q['D'],'allowed':set(q['allowed']),'map':None,'seq':-1};ans['ok']=True
                    elif op=='inspect':
                        st=states[run];ans.update(ok=True,map=st['map'],seq=st['seq'])
                    elif op=='reset':
                        # Explicit artificial state-loss probe, not recovery implementation.
                        st=states[run];before=st['map'];st['map']=None;st['seq']=-1;after=None;ans['ok']=True
                    elif op in ('primary','update'):
                        st=states.get(run);m=q.get('map');seq=q.get('seq');before=st['map'] if st else None
                        valid=isinstance(m,dict) and all(type(v) is int and v in (0,1,2) for v in m.values()) and st is not None and set(m)<=st['allowed']
                        # Admission is stamped at the decision after message parsing and validation.
                        admit=now()
                        if st is None:reason='unknown_run'
                        elif not valid:reason='invalid_map'
                        elif admit>st['D']:reason='deadline'
                        elif op=='primary' and st['map'] is not None:reason='duplicate_primary'
                        elif op=='update' and st['map'] is None:reason='no_primary'
                        elif type(seq) is not int or seq!=st['seq']+1:reason='sequence'
                        elif st['map'] is not None and not all(m.get(k)==v for k,v in st['map'].items()):reason='not_extension'
                        else:st['map']=dict(m);st['seq']=seq;reason='accepted'
                        after=st['map'] if st else None
                        ans.update(ok=reason=='accepted',reason=reason,seq=seq,admit_ns=admit)
                        # Controlled application-layer ACK fault injections; never used in main experiment.
                        if q.get('inject')=='wrong_ack':ans['run']='wrong-run'
                    else:raise AssertionError(op)
                payload=wire(ans);sent=0;failed=False
                if q.get('inject')!='drop_ack':
                    try:self.request.sendall(payload);sent=len(payload)
                    except OSError:failed=True
                log(f,dict(server=kind,request=q,request_bytes=n,received_ns=t,admit_ns=admit,completed_ns=now(),response=ans,response_sent_bytes=sent,send_failed=failed,before=before,after=after))
                count[op]+=1
        class Server(socketserver.TCPServer): allow_reuse_address=True
        with Server(('127.0.0.1',0),Handler) as s:
            portq.put((s.server_address[1],os.getpid()));s.timeout=.1
            while not stop.is_set(): s.handle_request()

def maps(v,mask):
    parts=[]
    for a,m in zip(v,mask):
        y=direct(np.array([a],dtype=float))[0];parts.extend(np.where(m,y,-2).tolist())
    return {str(i):int(x) for i,x in enumerate(parts) if x>=0}
def included(a,b):return all(b.get(k)==v for k,v in a.items())
def matched(q,r):return r is not None and r.get('ok') is True and r.get('call')==q.get('call') and r.get('run')==q.get('run') and r.get('op')==q.get('op') and ('seq' not in q or r.get('seq')==q['seq'])

class Experiment:
    def __init__(self,out,fixture,read_port,pub_port):
        self.out=out;self.fixture=fixture;self.ports={'read':read_port,'pub':pub_port};self.i=0;self.f=open(out/'client_wire.jsonl','w');self.runs=open(out/'runs.jsonl','w');self.probes=open(out/'probes.jsonl','w')
    def rpc(self,server,q,deadline=None):
        self.i+=1;q=dict(q,call=self.i);start=now();D=deadline if deadline is not None else start+2_000*NS;received=None;rx=0;sent=0;end=None;status='ok'
        try:
            left=(D-now())/1e9
            if left<=0:raise TimeoutError('before dispatch')
            with socket.create_connection(('127.0.0.1',self.ports[server]),timeout=left) as sock:
                payload=wire(q);sock.sendall(payload);sent=len(payload);received,rx=readframe(sock,D);end=now()
                if end>D:status='late'
        except (TimeoutError,socket.timeout):status='timeout'
        except EOFError:status='eof'
        except OSError as e:status='transport_error:'+type(e).__name__
        t=now() if end is None else end
        log(self.f,dict(server=server,request=q,dispatch_ns=start,cutoff_ns=D,finish_ns=t,request_sent_bytes=sent,response_received_bytes=rx,response=received,status=status))
        return (received if status=='ok' else None),q,status
    def begin(self,run,D,allowed):
        r,q,_=self.rpc('pub',dict(op='begin',run=run,D=D,allowed=allowed));assert matched(q,r)
    def inspect(self,run):
        r,q,_=self.rpc('pub',dict(op='inspect',run=run));assert matched(q,r);return r['map']
    def one(self,idx,s,margin,rep,arm):
        run=f'main-{idx:02d}-{margin}-{rep}-{arm}';start=now();c=s['slots'][0]['service'];D=start+(s['B']*(c+margin+3)+40)*NS;allowed=[str(i) for i,m in enumerate([m for a in s['mask'] for m in a]) if m];self.begin(run,D,allowed)
        v=[np.array(a,dtype=float) for a in s['base']];attempted=set();stats=Counter();read_ids=[];primary_call=None;update_call=None
        def request(sl,phase):
            nonlocal v
            g,k,w=sl[phase]
            if (g,k) in attempted:return
            if now()>=D:return
            attempted.add((g,k));stats[phase+'_attempts']+=1
            cutoff=min(D,now()+(sl['service']+margin)*NS)
            r,q,status=self.rpc('read',dict(op='read',run=run,fixture=idx,slot=sl['j'],phase=phase,g=g,k=k,work=w),cutoff);read_ids.append(q['call'])
            if matched(q,r) and r['g']==g and r['k']==k and r['slot']==sl['j'] and r['phase']==phase:
                if r['value'] is None:stats['native_invalid']+=1
                else:
                    assert math.isfinite(r['value']) and r['value']>=0 and r['value']==s['values'][g][k]
                    v[g][k]=r['value'];stats['accepted_values']+=1
            else:stats['not_admitted_reads']+=1
        for sl in s['slots']:
            if sl['primary']:request(sl,'primary')
        p=maps(v,s['mask']);r,q,status=self.rpc('pub',dict(op='primary',run=run,seq=0,map=p),D);primary_call=q['call'];ack=matched(q,r);stats['primary_ack']=int(ack)
        if arm=='deferred' and ack:
            for sl in s['slots']:
                if sl['bonus']:request(sl,'bonus')
        proposal=maps(v,s['mask']);assert included(p,proposal)
        if arm=='deferred' and ack and proposal!=p:
            r,q,status=self.rpc('pub',dict(op='update',run=run,seq=1,map=proposal),D);update_call=q['call'];stats['update_ack']=int(matched(q,r))
        final=self.inspect(run)
        assert final is None or included(p,final)
        # A worker barrier drains any abandoned late requests before the next run.
        r,q,_=self.rpc('read',dict(op='barrier',run=run));assert matched(q,r)
        log(self.runs,dict(run=run,fixture=idx,layout=s['layout'],clock=s['clock'],year=s['year'],profile=s['profile'],margin_ms=margin,repeat=rep,arm=arm,cap=s['B'],start_ns=start,deadline_ns=D,primary_map=p,primary_call=primary_call,proposal=proposal,update_call=update_call,final_map=final,read_calls=read_ids,stats=dict(stats)))
    def probe(self,name,rep):
        run=f'probe-{name}-{rep}';D=now()+(25 if name in ('late_primary','late_update') else 1000)*NS
        self.begin(run,D,['0','1','2']);calls=[];p={'0':2};x={'0':2,'1':1}
        def publish(op,m,seq,expected,inject=None,rid=None,check_ack=True):
            q=dict(op=op,run=rid or run,seq=seq,map=m)
            if inject:q['inject']=inject
            r,q,status=self.rpc('pub',q);ack=matched(q,r);calls.append(dict(call=q['call'],expected_accept=expected,expected_ack=expected and not inject,actual_ack=ack));assert ack==(expected and not inject),(name,q,r,status)
        if name=='valid':publish('primary',p,0,True);publish('update',x,1,True)
        elif name=='premature':publish('update',x,0,False);publish('primary',p,0,True)
        elif name=='conflict':publish('primary',p,0,True);publish('update',{'0':1},1,False)
        elif name=='deletion':publish('primary',p,0,True);publish('update',{},1,False)
        elif name=='duplicate':publish('primary',p,0,True);publish('primary',p,1,False)
        elif name=='stale':publish('primary',p,0,True);publish('update',x,1,True);publish('update',x,1,False)
        elif name=='wrong_run':publish('primary',p,0,False,rid=run+'-unknown')
        elif name=='malformed_label':publish('primary',{'0':3},0,False)
        elif name=='bad_identity':publish('primary',{'9':2},0,False)
        elif name=='late_primary':time.sleep(.035);publish('primary',p,0,False)
        elif name=='late_update':publish('primary',p,0,True);time.sleep(.035);publish('update',x,1,False)
        elif name=='drop_ack':publish('primary',p,0,True,inject='drop_ack')
        elif name=='wrong_ack':publish('primary',p,0,True,inject='wrong_ack')
        elif name=='reset':publish('primary',p,0,True);r,q,_=self.rpc('pub',dict(op='reset',run=run));assert matched(q,r);publish('primary',{},0,True)
        elif name=='syntactic_not_truth':publish('primary',{},0,True);publish('update',{'0':0},1,True)
        else:raise AssertionError(name)
        final=self.inspect(run);log(self.probes,dict(run=run,name=name,repeat=rep,calls=calls,final_map=final))
    def close(self):self.f.close();self.runs.close();self.probes.close()

def main(a):
    assert sha(ROOT/'PROTOCOL.md')==(ROOT/'provenance/PROTOCOL_LOCK.txt').read_text().strip();fixture=json.loads((ROOT/'provenance/PRIVATE_FIXTURE.json').read_text());a.out.mkdir(parents=True,exist_ok=False)
    ctx=mp.get_context('fork');ps=[];infos={};stop=ctx.Event()
    try:
        for kind in ('read','pub'):
            q=ctx.Queue();p=ctx.Process(target=worker_process,args=(kind,fixture,q,a.out/f'{kind}_server.jsonl',stop));p.start();ps.append(p);infos[kind]=q.get(timeout=5)
        (a.out/'environment.json').write_text(json.dumps(dict(python=sys.version,numpy=np.__version__,platform=platform.platform(),transport='IPv4 loopback TCP',controller_pid=os.getpid(),server_pids={k:v[1] for k,v in infos.items()},clock='monotonic_ns',fixture_sha256=sha(ROOT/'provenance/PRIVATE_FIXTURE.json')),indent=2)+'\n')
        e=Experiment(a.out,fixture,infos['read'][0],infos['pub'][0]);names=('valid','premature','conflict','deletion','duplicate','stale','wrong_run','malformed_label','bad_identity','late_primary','late_update','drop_ack','wrong_ack','reset','syntactic_not_truth')
        try:
            for name in names:
                for rep in range(4):e.probe(name,rep)
            print('60 actual TCP probe sequences complete',flush=True)
            if not a.probes_only:
                for idx,s in enumerate(fixture):
                    for margin in (1,6):
                        for rep in (0,1):
                            for arm in (('omit','deferred') if rep==0 else ('deferred','omit')):e.one(idx,s,margin,rep,arm)
                    if (idx+1)%12==0:print('complete fixture/profile cells',idx+1,'/72',flush=True)
        finally:e.close()
    finally:
        stop.set()
        for p in ps:
            p.join(5)
            if p.is_alive():
                p.terminate();p.join();raise RuntimeError('worker failed graceful drain')
            assert p.exitcode==0,(p.pid,p.exitcode)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--probes-only',action='store_true');main(p.parse_args())

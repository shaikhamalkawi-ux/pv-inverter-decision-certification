"""Independent audit of saved TCP frames. Scalar order-statistic evaluator and relational oracle.
No import from transport experiment or certificate implementation.
"""
import argparse,json,math,statistics,collections,csv
from pathlib import Path
from itertools import product
from hashlib import file_digest

def load(p):return [json.loads(s) for s in p.read_text().splitlines()]
def wirelen(x):return len((json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())
def pairs(x):return set((x or {}).items())
def issued(v,mask):
    out={};offset=0
    for g,a in enumerate(v):
        for k,x in enumerate(a):
            if not mask[g][k]:continue
            assert x is not None
            others=[t for j,t in enumerate(a) if j!=k]
            def label(m):return 0 if m<.1 else (2 if x<.95*m else 1)
            lo=label(statistics.median([0 if t is None else t for t in others]));hi=label(statistics.median([math.inf if t is None else t for t in others]));assert lo<=hi
            if lo==hi:out[str(offset+k)]=lo
        offset+=len(a)
    return out

def oracle(st,q,t):
    if st is None:return 'unknown_run'
    m=q['map'];valid=isinstance(m,dict) and all(type(v) is int and v in (0,1,2) for v in m.values()) and set(m)<=st['allowed']
    if not valid:return 'invalid_map'
    if t>st['D']:return 'deadline'
    if q['op']=='primary' and st['map'] is not None:return 'duplicate_primary'
    if q['op']=='update' and st['map'] is None:return 'no_primary'
    if type(q['seq']) is not int or q['seq']!=st['seq']+1:return 'sequence'
    if not pairs(st['map'])<=pairs(m):return 'not_extension'
    return 'accepted'

def ack(c):
    q=c['request'];r=c['response'];return c['status']=='ok' and r is not None and c['finish_ns']<=c['cutoff_ns'] and r.get('ok') is True and all(r.get(k)==q.get(k) for k in ('run','call','op')) and ('seq' not in q or r.get('seq')==q['seq'])

def verify(root,fixture):
    client=load(root/'client_wire.jsonl');pub=load(root/'pub_server.jsonl');read=load(root/'read_server.jsonl');runs=load(root/'runs.jsonl');probes=load(root/'probes.jsonl');C={x['request']['call']:x for x in client};S={x['request']['call']:x for x in pub+read};assert len(C)==len(client) and len(S)==len(pub)+len(read)
    qa=collections.Counter();reasons=collections.Counter();states={};
    for c in client:
        q=c['request'];i=q['call'];assert c['dispatch_ns']<=c['finish_ns'];assert c['request_sent_bytes'] in (0,wirelen(q));r=c['response'];assert c['response_received_bytes']==(wirelen(r) if r is not None else 0)
        if i in S:
            s=S[i];assert s['request']==q and s['request_bytes']==wirelen(q);assert c['dispatch_ns']<=s['received_ns']<=s['completed_ns'];assert s['response_sent_bytes'] in (0,wirelen(s['response']));
            if r is not None:assert s['response']==r and s['response_sent_bytes']==wirelen(r)
            qa['wire_frame_matches']+=1
        else:assert c['status']!='ok' and c['response'] is None
        if c['status']=='ok':assert c['finish_ns']<=c['cutoff_ns']
    for s in pub:
        q=s['request'];op=q['op'];run=q['run'];ans=s['response'];st=states.get(run)
        if op=='begin':assert st is None and ans['ok'];states[run]=dict(D=q['D'],allowed=set(q['allowed']),map=None,seq=-1)
        elif op=='inspect':assert st is not None and ans['map']==st['map'] and ans['seq']==st['seq']
        elif op=='reset':assert s['before']==st['map'];st['map']=None;st['seq']=-1;assert s['after'] is None
        else:
            d=oracle(st,q,s['admit_ns']);assert s['received_ns']<=s['admit_ns']<=s['completed_ns'];assert ans['reason']==d and ans['ok']==(d=='accepted');assert s['before']==(st['map'] if st else None);qa['receiver_oracle_cases']+=1;reasons[d]+=1
            if d=='accepted':
                assert pairs(st['map'])<=pairs(q['map']);qa['prior_issued_label_occurrences']+=len(st['map'] or {});st['map']=q['map'];st['seq']=q['seq']
            assert s['after']==(st['map'] if st else None)
    for p in probes:
        for x in p['calls']:
            c=C[x['call']];s=S[x['call']];assert s['response']['ok']==x['expected_accept'];assert ack(c)==x['expected_ack']==x['actual_ack'];qa['probe_ack_and_admission_checks']+=1
        assert p['final_map']==states[p['run']]['map']
    qa['probe_sequences']=len(probes);summ=[];grouped={};lat=[]
    for r in runs:
        f=fixture[r['fixture']];v=[x.copy() for x in f['base']];assert r['cap']==f['B'] and r['clock']==f['clock'];assert len(r['read_calls'])<=r['cap'];seen=set();stats=collections.Counter();prim=C[r['primary_call']];prim_server=S.get(r['primary_call']);ack0=ack(prim);assert ack0==bool(r['stats'].get('primary_ack',0));assert prim['request']['map']==r['primary_map'];
        t0=prim['dispatch_ns'];ta=prim['finish_ns'];primary_checked=False
        for i in r['read_calls']:
            c=C[i];q=c['request'];g,k=q['g'],q['k'];ph=q['phase'];sl=f['slots'][q['slot']];assert (g,k) not in seen and k in f['allowed'][g] and k!=f['target'][g];seen.add((g,k));assert sl[ph]==[g,k,q['work']];assert c['cutoff_ns']<=r['deadline_ns'];qa['request_identity_checks']+=1
            if ph=='bonus':
                assert ack0 and r['arm']=='deferred' and c['dispatch_ns']>=ta and sl['released'];qa['post_ack_bonus_checks']+=1
                if not primary_checked:assert issued(v,f['mask'])==r['primary_map'];qa['independent_primary_maps']+=1;primary_checked=True
            else:assert c['finish_ns']<=t0
            if i in S:
                s=S[i];assert s['response']['value']==f['values'][g][k];assert s['response']['g']==g and s['response']['k']==k and s['response']['phase']==ph and s['response']['slot']==q['slot'];qa['immutable_value_checks']+=1
            stats[ph+'_attempts']+=1
            if ack(c):
                z=c['response']['value'];assert z==f['values'][g][k]
                if z is None:stats['native_invalid']+=1
                else:v[g][k]=z;stats['accepted_values']+=1
            else:stats['not_admitted_reads']+=1
            if c['response'] is not None:lat.append((c['finish_ns']-c['dispatch_ns'])/1e6)
        if not primary_checked:assert issued(v,f['mask'])==r['primary_map'];qa['independent_primary_maps']+=1
        assert issued(v,f['mask'])==r['proposal'];qa['independent_final_proposals']+=1;assert pairs(r['primary_map'])<=pairs(r['proposal']);final=r['final_map'];assert final==states[r['run']]['map'];
        if final is not None:assert pairs(r['primary_map'])<=pairs(final);qa['same_run_primary_label_occurrences']+=len(r['primary_map'])
        for k in ('primary_attempts','bonus_attempts','accepted_values','native_invalid','not_admitted_reads'):assert stats[k]==r['stats'].get(k,0)
        if r['update_call'] is not None:assert C[r['update_call']]['request']['map']==r['proposal'] and ack(C[r['update_call']])==bool(r['stats'].get('update_ack',0))
        for m in (r['primary_map'],r['proposal'],final or {}):
            for i,x in m.items():
                truth=f['truth'][int(i)]
                if truth>=0:assert x==truth;qa['known_reference_label_occurrences']+=1
        # Independently recompute complete-reference labels for every initially measured identity with complete group.
        full=issued(f['values'],[[bool(m and all(z is not None for z in a)) for m in mm] for a,mm in zip(f['values'],f['mask'])]);assert full=={str(i):x for i,x in enumerate(f['truth']) if x>=0};qa['complete_reference_maps']+=1
        def count(m,low=False):return sum(f['truth'][int(i)]>=0 and (not low or x==2) for i,x in (m or {}).items())
        row=dict(run=r['run'],layout=r['layout'],clock=r['clock'],profile=r['profile'],margin_ms=r['margin_ms'],repeat=r['repeat'],arm=r['arm'],cap=r['cap'],attempts=len(r['read_calls']),bonus_attempts=stats['bonus_attempts'],accepted_values=stats['accepted_values'],native_invalid=stats['native_invalid'],not_admitted_reads=stats['not_admitted_reads'],primary_admitted=int(final is not None),primary_ack=int(ack0),primary_all=count(r['primary_map']) if final is not None else 0,primary_low=count(r['primary_map'],True) if final is not None else 0,final_all=count(final),final_low=count(final,True),final_total=len(final or {}),own_added_all=count(final)-count(r['primary_map']) if final is not None else 0,own_added_low=count(final,True)-count(r['primary_map'],True) if final is not None else 0,primary_admit_ms=(prim_server['admit_ns']-r['start_ns'])/1e6 if prim_server and prim_server['response']['ok'] else None,deadline_ms=(r['deadline_ns']-r['start_ns'])/1e6)
        summ.append(row);key=(r['fixture'],r['margin_ms'],r['repeat']);grouped.setdefault(key,{})[r['arm']]=(r,row)
    assert len(runs)==576 and len(grouped)==288 and all(set(x)=={'omit','deferred'} for x in grouped.values());cross=[]
    for key,arms in grouped.items():
        a,ra=arms['omit'];b,rb=arms['deferred'];f=fixture[a['fixture']];lost=pairs(a['final_map'])-pairs(b['final_map']);gain=pairs(b['final_map'])-pairs(a['final_map']);cross.append(dict(fixture=key[0],layout=a['layout'],clock=a['clock'],profile=a['profile'],margin=key[1],repeat=key[2],lost=len(lost),lost_low=sum(v==2 for k,v in lost),gained=len(gain),gained_low=sum(v==2 for k,v in gain),known_lost=sum(f['truth'][int(k)]>=0 for k,v in lost),known_gained=sum(f['truth'][int(k)]>=0 for k,v in gain)))
    def save(name,rows):
        with open(root/name,'w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    save('verified_runs.csv',summ);save('paired_identity_comparison.csv',cross)
    totals={}
    for arm in ('omit','deferred'):
        a=[x for x in summ if x['arm']==arm];ids={x['run'] for x in a};cp=[c for c in client if c['request']['run'] in ids];sp=[s for s in pub+read if s['request']['run'] in ids];totals[arm]={'runs':len(a),**{k:sum(r[k] for r in a) for k in ('cap','attempts','bonus_attempts','accepted_values','native_invalid','not_admitted_reads','primary_admitted','primary_ack','primary_all','primary_low','final_all','final_low','final_total','own_added_all','own_added_low')},'application_frame_bytes_sent':sum(c['request_sent_bytes'] for c in cp)+sum(s['response_sent_bytes'] for s in sp),'application_response_frame_bytes_received':sum(c['response_received_bytes'] for c in cp),'primary_admission_sample_max_ms':max(r['primary_admit_ms'] for r in a if r['primary_admit_ms'] is not None)}
    result=dict(status='PASS',qa=dict(qa),receiver_reasons=dict(reasons),totals=totals,cross_run={k:sum(x[k] for x in cross) for k in ('lost','lost_low','gained','gained_low','known_lost','known_gained')},pairs_with_loss=sum(x['lost']>0 for x in cross),read_complete_frame_latency_ms={'n':len(lat),'min':min(lat),'median':statistics.median(lat),'max':max(lat)},scope='Actual local loopback TCP with frozen schedules; descriptive timing only, no measured plant bound, no exact historical replay.')
    (root/'VERIFIED_QA.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True);a=p.parse_args();verify(a.run,json.loads(a.fixture.read_text()))

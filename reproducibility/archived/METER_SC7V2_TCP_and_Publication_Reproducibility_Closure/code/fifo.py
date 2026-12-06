from pathlib import Path
import argparse,json,sys,warnings,platform
import numpy as np,pandas as pd
from source import ROOT,sha
from prepare import build7333,artificial,load9069,load2107
from replay import direct
from r28_run import certs,counts,pick,potential,getcols,cat
warnings.filterwarnings('ignore',category=RuntimeWarning)
POL=['omit','unguarded','guarded']
def work(g,k,clock,j):
    return np.where(g>=0,1+(3*k.astype('int64')+2*g.astype('int64')+j+clock//288+(clock//12)%7)%6,0).astype(np.int16)
def capacity(clock,j,profile):
    if profile=='free':return 8,np.zeros(len(clock),np.int16)
    if profile=='steady':return 5,np.ones(len(clock),np.int16)
    return 4,np.where((j+clock//12+clock//288)%4<2,3,0).astype(np.int16)
def response(v,P,g,k,timely):
    status=np.full(len(g),-1,np.int8)
    for i,p in enumerate(P):
        rows=np.flatnonzero(g==i); cols=k[rows]; vals=p['a'][rows,cols]
        assert p['gate'][rows].all() and (p['target'][rows]!=cols).all() and (p['req'][rows]==cols[:,None]).any(1).all()
        ok=timely[rows]&np.isfinite(vals)
        status[rows]=np.where(~timely[rows],1,np.where(np.isfinite(vals),3,0));v[i][rows[ok],cols[ok]]=vals[ok]
    return status

def bonus_candidates(P,v,attempted,released,cap,j,rot):
    N=len(cap);G=len(P);R=np.arange(N);cc=np.full((N,G),-1,int);pa=np.zeros((N,G),int);pl=np.zeros_like(pa);hh=np.zeros_like(pa);few=np.stack([a.sum(1) for a in attempted],axis=1)
    for g,p in enumerate(P):
        ids=np.flatnonzero(released&p['gate']);req=p['req'][ids];av=~np.take_along_axis(attempted[g][ids],req,axis=1);rank=av.cumsum(1);h=np.minimum(cap[ids]-j,av.sum(1));sel=av&(rank<=h[:,None]);cand=np.zeros_like(p['mask'][ids]);ri=np.broadcast_to(np.arange(len(ids))[:,None],sel.shape);cand[ri[sel],req[sel]]=True
        a,l=potential(v[g][ids],p['mask'][ids],cand,h);pa[ids,g]=a;pl[ids,g]=l;hh[ids,g]=h;has=av.any(1);cc[ids[has],g]=req[has,np.argmax(av[has],axis=1)]
    bg=pick(np.divide(pl,hh,out=np.zeros_like(pl,float),where=hh>0),(pa>0)&(hh>0)&released[:,None],few,rot,pa);bc=np.where(bg>=0,cc[R,np.maximum(bg,0)],-1)
    return bg,bc

def run(clock,year,P,B,profile,out,tag,upper=0):
    N=len(clock);G=len(P);R=np.arange(N);K=np.stack([p['K'] for p in P],axis=1);m=np.stack([p['mask'].sum(1) for p in P],axis=1);cap=np.minimum(B,K.sum(1));rot=(np.arange(G)[None,:]-(clock[:,None]//12)%G)%G;truth=cat([p['truth'] for p in P]);mask=cat([p['mask'] for p in P]);base=[p['base'].copy() for p in P]
    ref=[x.copy() for x in base];shadow=[x.copy() for x in base];stage=np.zeros_like(K);ss=np.zeros_like(K);frozen=np.zeros_like(K,bool)
    refC=certs(ref,P);shadowC=certs(shadow,P);qr=np.zeros(N,np.int16);shq=qr.copy();RL=[cat(refC)];SL=[cat(shadowC)];RREC={k:[] for k in ('group','channel','work','status','timely','queue','released','first_freeze','background','service')}
    A={p:dict(v=[x.copy() for x in base],att=[np.zeros_like(z['mask']) for z in P],q=qr.copy(),labels=[cat(refC)],rec={k:[] for k in ('group','channel','work','status','timely','queue','bonus','candidate_group','candidate_channel','candidate_work','gate_rejected')}) for p in POL}
    qa=dict(clock_cases=N,virtual_slots=0,reference_shadow_schedule=0,reference_shadow_labels=0,shadow_queue_match=0,guarded_inclusion=0,omit_inclusion=0,known_truth=0,sampled_direct=0,known_immutable_shadow=0,gate_checks=0,guarded_backlog=0,omit_backlog=0,retained_timely=0)
    for j in range(B):
        active=j<cap;qa['virtual_slots']+=int(active.sum());c,b=capacity(clock,j,profile);b=np.where(active,b,0);c=np.broadcast_to(c,(N,));
        g=pick(m-counts(refC),(stage<K)&active[:,None],stage,rot);k=getcols(P,g,stage);w=work(g,k,clock,j)+upper*(g>=0);rt=(g>=0)&(qr+b+w<=c);qn=np.maximum(0,qr+b+w-c);rn=response(ref,P,g,k,rt);refC=certs(ref,P);rl=cat(refC);rows=R[g>=0];stage[rows,g[rows]]+=1
        sg=pick(m-counts(shadowC),(ss<K)&active[:,None],ss,rot);sk=getcols(P,sg,ss);assert np.array_equal(g,sg) and np.array_equal(k,sk);qa['reference_shadow_schedule']+=int(active.sum())
        first=np.zeros(N,bool)
        for gi,p in enumerate(P):
            ids=np.flatnonzero((sg==gi)&~frozen[:,gi]);h=np.minimum(cap[ids]-j,K[ids,gi]-ss[ids,gi]);n=p['req'].shape[1];take=(np.arange(n)[None,:]>=ss[ids,gi,None])&(np.arange(n)[None,:]<ss[ids,gi,None]+h[:,None]);cand=np.zeros_like(p['mask'][ids]);rr=np.broadcast_to(np.arange(len(ids))[:,None],take.shape);cand[rr[take],p['req'][ids][take]]=True
            poss,_=potential(shadow[gi][ids],p['mask'][ids],cand,h);ix=ids[poss==0];frozen[ix,gi]=True;first[ix]=True
        rel=(sg>=0)&frozen[R,np.maximum(sg,0)];reserve=(sg>=0)&~rel
        sw=work(sg,sk,clock,j)+upper*(sg>=0);st=(sg>=0)&(shq+b+sw<=c);shq=np.maximum(0,shq+b+sw-c);assert np.array_equal(shq,qn);qa['shadow_queue_match']+=int(active.sum());sr=response(shadow,P,np.where(reserve,sg,-1),np.where(reserve,sk,-1),st&reserve);assert np.array_equal(sr[reserve],rn[reserve]);ss[rows,sg[rows]]+=1;shadowC=certs(shadow,P);sl=cat(shadowC);assert np.array_equal(rl,sl),(tag,profile,B,j);qa['reference_shadow_labels']+=int(mask.sum());RL.append(rl);SL.append(sl)
        for key,val in zip(RREC,[g,k,w,rn,rt,qn,rel,first,b,c]):RREC[key].append(val)
        for pol,aa in A.items():
            v,att,q=aa['v'],aa['att'],aa['q'];bg,bc=(np.full(N,-1,int),np.full(N,-1,int)) if pol=='omit' else bonus_candidates(P,v,att,rel,cap,j,rot);bw=work(bg,bc,clock,j)+upper*(bg>=0);rej=(bg>=0)&(q+b+bw>c+qn) if pol=='guarded' else np.zeros(N,bool)
            if pol=='guarded':qa['gate_checks']+=int((bg>=0).sum())
            ag=np.where(reserve,g,np.where(rej,-1,bg));ak=np.where(reserve,k,np.where(rej,-1,bc));aw=work(ag,ak,clock,j)+upper*(ag>=0);at=(ag>=0)&(q+b+aw<=c);aq=np.maximum(0,q+b+aw-c);sta=response(v,P,ag,ak,at);ac=certs(v,P);al=cat(ac);known=(al>=0)&(truth>=0);assert np.array_equal(al[known],truth[known]);qa['known_truth']+=int(known.sum())
            for gi,p in enumerate(P):
                ids=np.flatnonzero(ag==gi);att[gi][ids,ak[ids]]=True;assert np.isnan(v[gi][R,p['target']]).all()
                if pol!='unguarded':
                    obs=np.isfinite(shadow[gi]);assert np.array_equal(v[gi][obs],shadow[gi][obs]);qa['known_immutable_shadow']+=int(obs.sum())
                si=np.arange(0,N,97);assert np.array_equal(ac[gi][si],np.where(p['mask'][si],direct(v[gi][si]),-2));qa['sampled_direct']+=len(si)*p['a'].shape[1]
            if pol!='unguarded':
                assert (aq<=qn).all() and (at[reserve&rt]).all();assert np.array_equal(al[rl>=0],rl[rl>=0]);qa[f'{pol}_inclusion']+=int((rl>=0).sum());qa[f'{pol}_backlog']+=int(active.sum());qa['retained_timely']+=int((reserve&rt).sum())
            aa['q']=aq;aa['labels'].append(al)
            for key,val in zip(aa['rec'],[ag,ak,aw,sta,at,aq,rel&(ag>=0),bg,bc,bw,rej]):aa['rec'][key].append(val)
        qr=qn
    assert np.array_equal(stage.sum(1),cap) and np.array_equal(ss,stage)
    arrays=dict(clock=clock,year=year,cap=cap,group_sizes=np.array([p['a'].shape[1] for p in P]),gate=K>0,truth=truth,mask=mask,target=np.stack([p['target'] for p in P],axis=1),ref_label=np.stack(RL,axis=1),shadow_label=np.stack(SL,axis=1))
    for k,v in RREC.items():arrays['ref_'+k]=np.stack(v,axis=1)
    rows=[]
    for pol,aa in A.items():
        al=np.stack(aa['labels'],axis=1);arrays[pol+'_label']=al
        for k,v in aa['rec'].items():arrays[pol+'_'+k]=np.stack(v,axis=1)
        for y in sorted(set(year)):
            select=year==y;rl=arrays['ref_label'][select];a=al[select];kn=truth[select]>=0;r=rl[:,-1];at=a[:,-1];loss=(rl>=0)&(rl!=a);final=loss[:,-1];refattempt=int((arrays['ref_group'][select]>=0).sum());attempt=int((arrays[pol+'_group'][select]>=0).sum());rows.append(dict(layout=tag,year=int(y),B=B,profile=profile,upper=upper,policy=pol,clock_cases=int(select.sum()),reference_attempts=refattempt,attempts=attempt,avoid_pct=100*(refattempt-attempt)/refattempt,ref_all=int(((r>=0)&kn).sum()),actual_all=int(((at>=0)&kn).sum()),ref_low=int(((r==2)&kn).sum()),actual_low=int(((at==2)&kn).sum()),lost_all=int(final.sum()),lost_low=int((final&(r==2)).sum()),clock_any_loss=int(loss.any((1,2)).sum()),clock_any_backlog=int((arrays[pol+'_queue'][select]>arrays['ref_queue'][select]).any(1).sum()),gate_rejected=int(arrays[pol+'_gate_rejected'][select].sum()),ref_timely=int(arrays['ref_timely'][select].sum()),actual_timely=int(arrays[pol+'_timely'][select].sum()),ref_unknown=int(((r>=0)&~kn).sum()),actual_unknown=int(((at>=0)&~kn).sum())))
    for k,v in arrays.items():
        if k.endswith(('_group','_channel','_work','_queue','_service','_background')) and v.dtype.kind=='i': assert v.min()>=-32768 and v.max()<=32767;arrays[k]=v.astype(np.int16)
    np.savez_compressed(out/f'{tag}_B{B}_{profile}_U{upper}.npz',**arrays)
    return rows,qa

def main(a):
    assert sha(ROOT/'PROTOCOL.md')==(ROOT/'provenance/PROTOCOL_LOCK.txt').read_text().strip();out=ROOT/'results';out.mkdir(exist_ok=True);layouts=[];src={};rows=[];qs=[]
    if a.site=='7333':layouts.append(('7333',build7333(a.proj7333,a.parent),(6,12)))
    if a.site=='9069':
        c,y,x,s=load9069(a.data9069);src['9069']=s
        for half,xx in [('first20',x[:,:20]),('last20',x[:,20:])]:
            for G,n in [(4,5),(2,10)]:layouts.append((f'9069_{half}_{G}x{n}',artificial(c,y,xx,G,n),(3,6)))
    if a.site=='2107':
        c,y,x,s=load2107(a.data2107);src['2107']=s
        for G,n in [(4,6),(2,12)]:layouts.append((f'2107_{G}x{n}',artificial(c,y,x,G,n),(3,6)))
    for tag,(c,y,P),bs in layouts:
        for B in bs:
            for profile in ('free','steady','burst'):
                if a.resume and (out/f'{tag}_B{B}_{profile}_U0.npz').exists():
                    print('Retain completed ledger',tag,B,profile,flush=True);continue
                r,z=run(c,y,P,B,profile,out,tag);rows+=r;qs.append(dict(layout=tag,B=B,profile=profile,upper=0,**z));print(tag,B,profile,[(v['year'],v['policy'],v['lost_all'],v['lost_low']) for v in r],flush=True)
        if tag=='7333':
            for upper in (1,2):
                if a.resume and (out/f'{tag}_B12_steady_U{upper}.npz').exists():continue
                r,z=run(c,y,P,12,'steady',out,tag,upper);rows+=r;qs.append(dict(layout=tag,B=12,profile='steady',upper=upper,**z));print(tag,'upper',upper,flush=True)
        pd.DataFrame(rows).to_csv(out/f'fifo_summary_{a.site}.csv',index=False);pd.DataFrame(qs).to_csv(out/f'fifo_qa_{a.site}.csv',index=False)
    (out/f'source_qa_{a.site}.json').write_text(json.dumps(src,indent=2)+'\n');(out/'environment.json').write_text(json.dumps(dict(python=sys.version,numpy=np.__version__,pandas=pd.__version__,platform=platform.platform()),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--proj7333',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--data9069',type=Path,required=True);p.add_argument('--data2107',type=Path,required=True);p.add_argument('--resume',action='store_true');p.add_argument('--site',choices=['7333','9069','2107'],required=True);main(p.parse_args())

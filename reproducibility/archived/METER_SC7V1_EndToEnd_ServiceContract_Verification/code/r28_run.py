from pathlib import Path
import argparse,json,sys,platform,warnings
import numpy as np,pandas as pd
from replay import certificate,direct,label,leave_one_median
from prepare import build7333,artificial,load9069,load2107
from source import ROOT,sha
warnings.filterwarnings('ignore',category=RuntimeWarning)
LOCK='6f282dbbb4085458d34119fe0914aafadce59675c251608e870ac9d9763a63d9'
def certs(v,P): return [np.where(p['mask'],certificate(w),-2).astype(np.int8) for w,p in zip(v,P)]
def counts(cs): return np.stack([(c>=0).sum(1) for c in cs],axis=1)
def pick(score,live,attempts,rot,secondary=None):
    best=live&(np.where(live,score,-np.inf)==np.where(live,score,-np.inf).max(1,keepdims=True))
    if secondary is not None:best &= np.where(best,secondary,-1)==np.where(best,secondary,-1).max(1,keepdims=True)
    best &= attempts==np.where(best,attempts,999).min(1,keepdims=True)
    return np.where(live.any(1),np.argmin(np.where(best,rot,999),axis=1),-1)
def potential(v,mask,candidate,h):
    obs=np.isfinite(v);candidate=candidate&~obs;plus=np.where(obs,v,np.where(candidate,np.inf,0.));minus=np.where(obs,v,np.where(candidate,0.,np.inf));x=np.where(obs,v,0.)
    L=label(x,leave_one_median(plus));U=label(x,leave_one_median(minus));c=certificate(v);possible=mask&(c==-1)&(L>=U)&(h[:,None]>0)
    return possible.sum(1),(possible&(L==2)).sum(1)
def apply(v,P,gpick,col,clock,j,reg):
    N=len(clock);status=np.full(N,-1,np.int8);day=clock//288
    for g,p in enumerate(P):
        ids=np.flatnonzero(gpick==g);c=col[ids];vals=p['a'][ids,c];native=~np.isfinite(vals);gb=(j+g+day[ids])%4<2 if reg>=1 else np.zeros(len(ids),bool);cb=(7*c+3*j+day[ids]+g)%5==0 if reg>=2 else np.zeros(len(ids),bool);status[ids]=np.where(native,0,np.where(gb,1,np.where(cb,2,3)));ok=status[ids]==3;v[g][ids[ok],c[ok]]=vals[ok]
        assert (p['target'][ids]!=c).all() and p['gate'][ids].all() and (p['req'][ids]==c[:,None]).any(1).all()
    return status
def getcols(P,pickg,stage):
    c=np.full(len(pickg),-1,int)
    for g,p in enumerate(P):
        ids=np.flatnonzero(pickg==g);c[ids]=p['req'][ids,stage[ids,g]]
    return c
def cat(cs): return np.concatenate(cs,axis=1)
def run(clock,year,P,B,reg,out,tag):
    N=len(clock);G=len(P);R=np.arange(N);K=np.stack([p['K'] for p in P],axis=1);m=np.stack([p['mask'].sum(1) for p in P],axis=1);cap=np.minimum(B,K.sum(1));rot=(np.arange(G)[None,:]-(clock[:,None]//12)%G)%G;truth=cat([p['truth'] for p in P]);mask=cat([p['mask'] for p in P]);base=[p['base'].copy() for p in P]
    ref=[x.copy() for x in base];stage=np.zeros_like(K);C=certs(ref,P);rlabels=[cat(C)];rgroup=[];rcol=[];rstatus=[]
    for j in range(B):
        live=(stage<K)&(j<cap[:,None]);pg=pick(m-counts(C),live,stage,rot);pc=getcols(P,pg,stage);status=apply(ref,P,pg,pc,clock,j,reg);ids=R[pg>=0];stage[ids,pg[ids]]+=1;C=certs(ref,P);rgroup.append(pg);rcol.append(pc);rstatus.append(status);rlabels.append(cat(C))
    assert np.array_equal(stage.sum(1),cap)
    shadow=[x.copy() for x in base];actual=[x.copy() for x in base];stage=np.zeros_like(K);frozen=np.zeros_like(K,bool);attempted=[np.zeros_like(p['mask']) for p in P];sc=certs(shadow,P);ac=certs(actual,P);slabels=[cat(sc)];alabels=[cat(ac)];agroup=[];acol=[];astatus=[];released=[];bonus=[];freeze_first=[]
    qa=dict(clock_cases=N,slot_cases=0,reference_schedule_checks=0,shadow_label_checks=0,inclusion_checks=0,known_truth_checks=0,direct_checks=0,freeze_checks=0,failed_no_change_checks=0,successful_observation_checks=0,target_checks=0,repeat_attempts=0,scalar_schedule_checks=0)
    for j in range(B):
        live=(stage<K)&(j<cap[:,None]);pg=pick(m-counts(sc),live,stage,rot);pc=getcols(P,pg,stage);assert np.array_equal(pg,rgroup[j]) and np.array_equal(pc,rcol[j]);qa['reference_schedule_checks']+=int((pg>=0).sum());qa['slot_cases']+=int((pg>=0).sum())
        for i in range(0,N,41):
            elig=[g for g in range(G) if live[i,g]];p0=min(elig,key=lambda g:(-int(m[i,g]-np.count_nonzero(sc[g][i]>=0)),int(stage[i,g]),int(rot[i,g]))) if elig else -1
            assert pg[i]==p0;qa['scalar_schedule_checks']+=1
        first=np.zeros(N,bool)
        for g,p in enumerate(P):
            ids=np.flatnonzero((pg==g)&~frozen[:,g]);h=np.minimum(cap[ids]-j,K[ids,g]-stage[ids,g]);k=p['req'].shape[1];take=(np.arange(k)[None,:]>=stage[ids,g,None])&(np.arange(k)[None,:]<stage[ids,g,None]+h[:,None]);cand=np.zeros_like(p['mask'][ids]);rr=np.broadcast_to(np.arange(len(ids))[:,None],take.shape);cand[rr[take],p['req'][ids][take]]=True
            poss,_=potential(shadow[g][ids],p['mask'][ids],cand,h);ix=ids[poss==0];frozen[ix,g]=True;first[ix]=True;qa['freeze_checks']+=len(ids)
        rel=(pg>=0)&frozen[R,np.maximum(pg,0)];reserved=(pg>=0)&~rel;sg=np.where(reserved,pg,-1);scol=np.where(reserved,pc,-1)
        ss=apply(shadow,P,sg,scol,clock,j,reg);assert np.array_equal(ss[reserved],rstatus[j][reserved])
        candcol=np.full((N,G),-1,int);pa=np.zeros((N,G),int);pl=np.zeros_like(pa);hh=np.zeros_like(pa);few=np.stack([a.sum(1) for a in attempted],axis=1)
        for g,p in enumerate(P):
            ids=np.flatnonzero(rel&p['gate']);req=p['req'][ids];available=~np.take_along_axis(attempted[g][ids],req,axis=1);rank=available.cumsum(1);h=np.minimum(cap[ids]-j,available.sum(1));sel=available&(rank<=h[:,None]);cand=np.zeros_like(p['mask'][ids]);ri=np.broadcast_to(np.arange(len(ids))[:,None],sel.shape);cand[ri[sel],req[sel]]=True
            a,l=potential(actual[g][ids],p['mask'][ids],cand,h);pa[ids,g]=a;pl[ids,g]=l;hh[ids,g]=h;has=available.any(1);candcol[ids[has],g]=req[has,np.argmax(available[has],axis=1)]
        bg=pick(np.divide(pl,hh,out=np.zeros_like(pl,float),where=hh>0),(pa>0)&(hh>0)&rel[:,None],few,rot,pa);bc=np.where(bg>=0,candcol[R,np.maximum(bg,0)],-1);ag=np.where(reserved,pg,bg);av=np.where(reserved,pc,bc);assert ((ag>=0)<=(pg>=0)).all()
        for g,p in enumerate(P):
            ids=np.flatnonzero(ag==g);qa['repeat_attempts']+=int(attempted[g][ids,av[ids]].sum());attempted[g][ids,av[ids]]=True
        prev=[x.copy() for x in actual];sta=apply(actual,P,ag,av,clock,j,reg);assert np.array_equal(sta[reserved],ss[reserved]);ids=R[pg>=0];stage[ids,pg[ids]]+=1
        sc=certs(shadow,P);ac=certs(actual,P);sl=cat(sc);al=cat(ac);rl=rlabels[j+1];assert np.array_equal(sl,rl),(tag,B,reg,j,'shadow');protected=rl>=0;assert np.array_equal(al[protected],rl[protected]),(tag,B,reg,j,'inclusion');qa['shadow_label_checks']+=int(mask.sum());qa['inclusion_checks']+=int(protected.sum())
        for lab in (rl,al):known=(lab>=0)&(truth>=0);assert np.array_equal(lab[known],truth[known]);qa['known_truth_checks']+=int(known.sum())
        for g,p in enumerate(P):
            assert np.isnan(shadow[g][R,p['target']]).all() and np.isnan(actual[g][R,p['target']]).all();qa['target_checks']+=2*N
            obs=np.isfinite(shadow[g]);assert np.array_equal(actual[g][obs],shadow[g][obs]);qa['successful_observation_checks']+=int(obs.sum());no=(ag!=g)|(sta!=3);assert np.array_equal(actual[g][no],prev[g][no],equal_nan=True);qa['failed_no_change_checks']+=int(no.sum())*p['a'].shape[1]
            si=np.arange(0,N,31);assert np.array_equal(ac[g][si],np.where(p['mask'][si],direct(actual[g][si]),-2)) and np.array_equal(sc[g][si],np.where(p['mask'][si],direct(shadow[g][si]),-2));qa['direct_checks']+=2*len(si)*p['a'].shape[1]
        slabels.append(sl);alabels.append(al);agroup.append(ag);acol.append(av);astatus.append(sta);released.append(rel);bonus.append(bg>=0);freeze_first.append(first)
    rg,rc,rs,ag,acx,ast,rel,bon,fr=[np.stack(v,axis=1) for v in (rgroup,rcol,rstatus,agroup,acol,astatus,released,bonus,freeze_first)]
    rl,sl,al=[np.stack(v,axis=1) for v in (rlabels,slabels,alabels)];assert np.array_equal(stage.sum(1),cap);assert np.array_equal((rg>=0).sum(1),cap)
    arrays=dict(clock=clock,year=year,cap=cap,group_sizes=np.array([p['a'].shape[1] for p in P]),gate=K>0,truth=truth,mask=mask,target=np.stack([p['target'] for p in P],axis=1),ref_group=rg.astype('int8'),ref_channel=rc.astype('int8'),ref_status=rs,actual_group=ag.astype('int8'),actual_channel=acx.astype('int8'),actual_status=ast,released=rel,bonus=bon,first_freeze=fr,ref_label=rl,shadow_label=sl,actual_label=al)
    np.savez_compressed(out/f'{tag}_B{B}_R{reg}.npz',**arrays)
    rows=[]
    for y in sorted(set(year)):
        k=year==y;rt=rl[k,-1];at=al[k,-1];t=truth[k];kn=t>=0;refatt=int(cap[k].sum());actatt=int((ag[k]>=0).sum());rlo=int(((rt==2)&kn).sum());alo=int(((at==2)&kn).sum());ral=int(((rt>=0)&kn).sum());aal=int(((at>=0)&kn).sum());
        rows.append(dict(layout=tag,year=int(y),B=B,regime=reg,clocks=int(k.sum()),initial_peers=int(mask[k].sum()),known_reference=int(kn.sum()),true_low=int((t==2).sum()),ref_low=rlo,actual_low=alo,ref_all=ral,actual_all=aal,low_gain=alo-rlo,all_gain=aal-ral,ref_unknown=int(((rt>=0)&~kn).sum()),actual_unknown=int(((at>=0)&~kn).sum()),ref_attempts=refatt,actual_attempts=actatt,released=int(rel[k].sum()),bonus=int(bon[k].sum()),idle=refatt-actatt,avoid_pct=100*(refatt-actatt)/refatt if refatt else 0,omission_only_attempts=refatt-int(rel[k].sum()),ref_native_invalid=int((rs[k]==0).sum()),ref_group_block=int((rs[k]==1).sum()),ref_channel_block=int((rs[k]==2).sum()),actual_native_invalid=int((ast[k]==0).sum()),actual_group_block=int((ast[k]==1).sum()),actual_channel_block=int((ast[k]==2).sum()),lost_all=0,lost_low=0))
    return rows,qa

def main(a):
    assert sha(ROOT/'PROTOCOL.md')==LOCK;out=ROOT/'results';out.mkdir(exist_ok=True);rows=[];q=[];src={};layouts=[]
    if a.site in ('all','7333'):layouts.append(('7333',build7333(a.proj7333,a.parent),(6,12)))
    if a.site in ('all','9069'):
        c,y,x,s=load9069(a.data9069);src['9069']=s
        for half,xx in [('first20',x[:,:20]),('last20',x[:,20:])]:
            for G,n in [(4,5),(2,10)]:layouts.append((f'9069_{half}_{G}x{n}',artificial(c,y,xx,G,n),(3,6)))
    if a.site in ('all','2107'):
        c,y,x,s=load2107(a.data2107);src['2107']=s
        for G,n in [(4,6),(2,12)]:layouts.append((f'2107_{G}x{n}',artificial(c,y,x,G,n),(3,6)))
    for tag,(c,y,P),bs in layouts:
        print('layout',tag,len(c),flush=True)
        for B in bs:
            for reg in range(3):
                r,z=run(c,y,P,B,reg,out,tag);rows+=r;q.append(dict(layout=tag,B=B,regime=reg,**z));print(tag,B,reg,[(v['year'],v['low_gain'],v['all_gain'],round(v['avoid_pct'],2)) for v in r],flush=True)
        pd.DataFrame(rows).to_csv(out/f'summary_{a.site}.csv',index=False);pd.DataFrame(q).to_csv(out/f'qa_{a.site}.csv',index=False)
    (out/f'source_qa_{a.site}.json').write_text(json.dumps(src,indent=2)+'\n');(out/'environment.json').write_text(json.dumps(dict(python=sys.version,numpy=np.__version__,pandas=pd.__version__,platform=platform.platform()),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--proj7333',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--data9069',type=Path,required=True);p.add_argument('--data2107',type=Path,required=True);p.add_argument('--site',choices=['all','7333','9069','2107'],default='all');main(p.parse_args())

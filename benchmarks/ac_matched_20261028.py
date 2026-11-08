"""Fixed-structure A/C diagnostic; production physics, no API or cluster.

This deliberately bypasses structure selection to isolate parameter search.
C reads its own first 25 evaluations, then the current-chat assistant supplies
50 direct points; the coordinator adds 25 broad draws. Nothing reads A's fits.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from collections import Counter
import argparse,json,time
import numpy as np
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig,ParameterPoint,signature
from dm_discovery.three_spin_policy import catalog,materialize_point,inventory as load_inventory
from dm_discovery.joint_memory import provider_points
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/AC_matched_20261028'
VERSION='matched-AC-six-contact-100-1'


def manifest():
    specs=[('scalar','endo',['DV']),('fermion','exo',['VV','AA','SP']),
           ('vector','exo',['JA_S']),('scalar','endo',['S','P','DV']),
           ('fermion','exo',['VV']),('vector','exo',['JA_S','JV_S','I_S'])]
    rows=[]
    for r,(family,branch,names) in enumerate(specs,1):
        chosen=sorted([v for v in catalog() if v['family']==family and v['old_name'] in names],key=lambda v:v['id'])
        if len(chosen)!=len(names):raise ValueError('Manifest construction not found uniquely')
        p=ParameterPoint(label='neutral',mass_GeV=1000,splitting_coordinate=.5,
            selected=[dict(tensor_id=v['id'],degree=1,proton0=.5,neutron0=.5,proton1=0,neutron1=0) for v in chosen])
        rows.append(dict(round=r,family=family,branch=branch,names=names,K=len(names),point=p.model_dump(mode='json')))
    return dict(version=VERSION,seed=2026102801,structures=rows,points_per_structure=100,
        point_budget_per_arm=600,common_initial=25,external_api_calls=0,global_pvalue=None,
        selection='Targeted diagnostic, including the old A-winning support but no historical numerical parameters; not a blinded cold-start or full-grammar comparison',
        C_protocol='25 shared initial points, 50 current-chat assistant direct points based on C feedback, 25 new broad points; no DE',
        A_protocol='Same 25 initial points, three deferred DE generations; broad fill if DE terminates early')


def config(arm,workers=2):
    return JointConfig(arm=arm,theory_scope='three_spin_contact',detector_response='eft2024_moments',
        rounds=6,batch_size=100 if arm=='C' else 24,population=25,generations=3,
        point_budget=600,api_budget=6,workers=workers,seed=2026102801,complete_allocation=True)


def setup_item(spec,inv):
    p=ParameterPoint.model_validate(spec['point'])
    ctx=dict(theory_scope='three_spin_contact',pole_search=False,round=spec['round'],policy=dict(
        family=spec['family'],branch=spec['branch'],allowed=[v for v in inv if v['family']==spec['family']],
        forced_support=[s.tensor_id for s in p.selected]))
    item=materialize_point(p,ctx,f'matched_{spec["round"]}','Predeclared shared structure; neutral parameters')
    return p,ctx,item


def common_population(item,r):
    x,b=item.optimizer_coordinates();b=np.asarray(b)
    pop=np.random.default_rng(2026102801+r).uniform(b[:,0],b[:,1],(25,len(b)))
    pop[0]=x
    return pop


def validate_reply(raw,request,ctx,item):
    if raw.get('request_hash')!=digest(request):raise ValueError('Reply does not match immutable C feedback')
    if not isinstance(raw.get('rationale'),str) or not raw['rationale'].strip():raise ValueError('Rationale required')
    points=[ParameterPoint.model_validate(p) for p in raw['points']]
    if len(points)!=50:raise ValueError('Exactly 50 direct assistant points required')
    seed=ParameterPoint.model_validate(request['structure']['point']);seen=set();xs=[]
    for p in points:
        if signature(p)!=signature(seed):raise ValueError('Shared support and degrees must remain fixed')
        key=digest(p.model_dump(exclude={'label'}))
        if key in seen:raise ValueError('Duplicate assistant points')
        seen.add(key)
        other=materialize_point(p,ctx,item.id,'Direct assistant parameter proposal')
        x,b=other.optimizer_coordinates()
        if b!=item.optimizer_coordinates()[1]:raise ValueError('Changed coordinate bounds')
        xs.append(x)
    return np.asarray(xs),[p.label for p in points]


def run(arm,out,*,physical=True,workers=2,pause_after_initial=False,resume=False,reply_factory=None):
    if physical and reply_factory is not None:raise ValueError('Synthetic reply factory forbidden for physical runs')
    if arm=='A' and pause_after_initial:raise ValueError('A uses one uninterrupted DE allocation; prefix pause is C-only')
    out=Path(out);out.mkdir(parents=True,exist_ok=True);cfg=config(arm,workers);runtime=js.runtime_config(cfg)
    source=js.source_fingerprint(ROOT);m=manifest()
    js.immutable(BASE/'manifest.json',m)
    if physical:
        v=json.loads((ROOT/'logs/validation_summary.json').read_text())
        if v['status']!='passed' or v['source_hash']!=source:raise ValueError('Current-source validation required')
        inv=load_inventory(BASE/'inventory',source)
    else:inv=catalog()
    with js.run_lock(out):
        ledger=js.JointLedger(out,runtime)
        if physical:
            from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
            evaluator=ThreeSpinEvaluator(ROOT,runtime,ledger)
        else:evaluator=js.MockEvaluator(ROOT,runtime,ledger)
        contract=dict(version=VERSION,source_hash=source,driver_hash=digest(Path(__file__).read_text()),
            evaluator_version=js.EVALUATOR_VERSION,experiment=evaluator.contract,config=cfg.model_dump(mode='json'),
            manifest_hash=digest(m),physical=physical,external_api_calls=0,global_pvalue=None)
        if (out/'contract.json').exists() and not resume:raise ValueError('Explicit resume required')
        js.immutable(out/'contract.json',contract)
        history=[];started=time.monotonic()
        with js.ParallelDEPool(ROOT,runtime,ledger,evaluator) as pool:
            for spec in m['structures']:
                r=spec['round'];p,ctx,item=setup_item(spec,inv);selected=p.model_dump(mode='json')['selected']
                sid=js.structure_id(spec['branch'],p,spec['family']);pop=common_population(item,r)
                js.immutable(out/'contexts'/f'{r:04d}.json',ctx)
                js.immutable(out/'initial_points'/f'{r:04d}.json',dict(population=pop.tolist(),bounds=[list(b) for b in item.optimizer_coordinates()[1]]))
                if (out/'rounds'/f'{r:04d}.json').exists():
                    history+=json.loads((out/'points'/f'{r:04d}.json').read_text());continue
                kind='de' if arm=='A' else 'point'
                if arm=='A':
                    # Let SciPy evaluate its own initial population exactly once.
                    # Its internal normalization can round-trip coordinates by
                    # a few ulps; pre-evaluating them would reserve duplicate work.
                    result=js.optimize(item,runtime,ledger,evaluator,r,parallel=pool,initial_population=pop)
                    n=result['evaluations'];labels=[]
                    if n<100:
                        bounds=np.asarray(item.optimizer_coordinates()[1]);fill=js.rng_for(cfg,r,'budget_fill').uniform(bounds[:,0],bounds[:,1],(100-n,len(bounds)))
                        pool.evaluate(item,fill,r,n)
                else:
                    pool.evaluate(item,pop,r,work_kind=kind)
                    prefix=js._point_rows(ledger,r,item,selected,spec['branch'],sid,[],0,25)
                    for x in prefix:x['origin']='shared_initial'
                    js.immutable(out/'prefix'/f'{r:04d}.json',prefix[:25])
                    print(json.dumps(dict(event='initial_complete',arm=arm,round=r,points=25,best_q=max((p['q'] for p in prefix if p['q'] is not None),default=None))),flush=True)
                    if pause_after_initial:return dict(status='paused',round=r,points=ledger._counts[kind])
                    request=dict(round=r,source_hash=source,manifest_hash=digest(m),structure=spec,
                        bounds=[dict(path=c.path,scale=c.scale,lower=c.lower,upper=c.upper) for c in item.coordinates],
                        prefix=provider_points(prefix[:25]),memory=provider_points(history),
                        instructions='Choose exactly 50 distinct direct parameter points. Only this C feedback is available; no DE or reading A results. Bounds/structure/gates are fixed. Coordinator adds 25 independent broad points.')
                    js.immutable(out/'requests'/f'{r:04d}.json',request)
                    reply=out/'replies'/f'{r:04d}.json'
                    if reply_factory is not None:js.immutable(reply,reply_factory(request))
                    print(json.dumps(dict(event='awaiting_assistant',round=r,request=str(out/'requests'/f'{r:04d}.json'))),flush=True)
                    while not reply.exists():
                        if (out/'STOP').exists():raise RuntimeError('Local stop requested')
                        time.sleep(.25)
                    seeds,labels=validate_reply(json.loads(reply.read_text()),request,ctx,item)
                    bounds=np.asarray(item.optimizer_coordinates()[1]);broad=js.rng_for(cfg,r,'parameter').uniform(bounds[:,0],bounds[:,1],(25,len(bounds)))
                    pool.evaluate(item,np.vstack([seeds,broad]),r,25,work_kind='point');n=100
                rows=js._point_rows(ledger,r,item,selected,spec['branch'],sid,[],0,25)
                if len(rows)!=100:raise RuntimeError('Incomplete 100-point allocation')
                for i,row in enumerate(rows):
                    row['origin']='shared_initial' if i<25 else ('agent' if i<75 else 'broad') if arm=='C' else 'de' if i<n else 'budget_fill'
                    if arm=='C' and 25<=i<75:row['label']=labels[i-25]
                js.immutable(out/'prefix'/f'{r:04d}.json',rows[:25])
                js.immutable(out/'points'/f'{r:04d}.json',rows);history+=rows
                best=js.winner(rows,'q');record=dict(structure=spec,evaluations=100,
                    outcomes=dict(Counter(p['status'] for p in rows)),best=best,
                    best_initial_q=max((p['q'] for p in rows[:25] if p['q'] is not None),default=None),
                    optimizer='DE' if arm=='A' else 'current_chat_assistant_direct',point_hash=digest(rows))
                js.immutable(out/'rounds'/f'{r:04d}.json',record)
                print(json.dumps(dict(event='complete_structure',arm=arm,round=r,q=best['q'] if best else None,outcomes=record['outcomes'])),flush=True)
        best=js.winner(history,'q');summary=dict(status='completed',arm=arm,attempts=len(history),best=best,
            outcomes=dict(Counter(p['status'] for p in history)),source_hash=source,
            inference_tier=evaluator.contract['inference_tier'],global_pvalue=None,external_api_calls=0,
            this_invocation_wall_seconds=time.monotonic()-started,work=ledger.counters())
        js.write_json(out/'summary.json',summary);return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--arm',required=True,choices=['A','C']);p.add_argument('--output',type=Path)
    p.add_argument('--resume',action='store_true');p.add_argument('--pause-after-initial',action='store_true');p.add_argument('--mock-score',action='store_true');p.add_argument('--workers',type=int,default=2)
    a=p.parse_args();s=run(a.arm,a.output or BASE/a.arm,physical=not a.mock_score,workers=a.workers,resume=a.resume,pause_after_initial=a.pause_after_initial)
    print(json.dumps({k:s[k] for k in ('status','arm','attempts','outcomes') if k in s},indent=2))

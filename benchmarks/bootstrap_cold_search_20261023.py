"""Predeclared cold search. Never imports historical candidates or rankings."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import Halo, digest
from dm_discovery.bootstrap_adapter import BootstrapNuclearEvaluator, REGISTERED, from_native, polynomial
from dm_discovery.f_grammar import FCandidate, FBlock, Exchange
from dm_discovery.f_matching import term
from dm_discovery.splitting_domain import endothermic_limit_keV
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig, Coordinate
from dm_discovery.unified_agent import optimize
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.parallel_de import ParallelDEPool

ROOT=Path(__file__).resolve().parents[1]
SEED=2026102307
BRANCHES=('elastic','endo','exo')
DATA='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e'
BG='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d'
GOALS=ROOT/'docs/BOOTSTRAP_COLD_SEARCH_GOALS_20261023.md'


def save(path,value):
    text=json.dumps(value,indent=2,allow_nan=False)+'\n'
    if path.exists():
        assert json.loads(path.read_text())==json.loads(text), 'Refusing overwrite: '+str(path)
    else:
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)


def config():
    return UnifiedConfig(analysis_id='bootstrap_cold_20261023',seed=SEED,max_rounds=45,
        de_population=20,de_generations=4,de_workers=8,de_updating='deferred',
        max_de_calls=6900,max_physics_calls=7000,max_profile_calls=50000,
        max_total_reserved_evaluations=250000000,max_polynomial_degree=1,
        search_policy='off',family_reflection='off')


def specs():
    rng=np.random.default_rng(SEED)
    rows=[]
    for branch in BRANCHES:
        for tensor in REGISTERED:
            rows.append(dict(branch=branch,tensors=[tensor],pole=False,kind='single'))
        for size,pole in ((2,True),(4,False),(9,False)):
            tensors=sorted(rng.choice(REGISTERED,size,replace=False).tolist(),key=REGISTERED.index)
            rows.append(dict(branch=branch,tensors=tensors,pole=pole,kind='mixture'))
        rows.append(dict(branch=branch,tensors=[],pole=True,kind='pole'))
    rng.shuffle(rows)
    return [dict(r,id=f'cold_{i+1:02d}',draw_seed=int(rng.integers(1,2**31-1))) for i,r in enumerate(rows)]


def make_item(spec,seed=None):
    rng=np.random.default_rng(spec['draw_seed'] if seed is None else seed)
    m=float(10**rng.uniform(0,5));branch=spec['branch']
    delta=0. if branch=='elastic' else (float(rng.uniform(1e-5,1)*endothermic_limit_keV(m,Halo()))
        if branch=='endo' else -float(np.sinh(rng.uniform(1e-5,np.arcsinh(200000.)))))
    blocks=tuple(FBlock(contact=term(t),**{n:polynomial(*rng.uniform(-4,4,2)) for n in ('proton','neutron')})
                 for t in spec['tensors'])
    poles=() if not spec['pole'] else (Exchange(kind='scalar',mass_GeV=float(10**rng.uniform(-2,3)),
        **{n:tuple(rng.uniform(-.001,.001,2)) for n in ('chi','proton','neutron')}),)
    c=FCandidate(name=spec['id'],mass_GeV=m,delta_keV=delta,reference_GeV=.25,
        coefficient_GeV_minus2=1e-8,blocks=blocks,exchanges=poles,max_degree=1)
    from_native(c)
    coords=[Coordinate(path='mass_GeV',lower=1,upper=100000,scale='log10')]
    if branch!='elastic':coords.append(Coordinate(path='delta_keV',lower=0 if branch=='endo' else -200000,
        upper=1000 if branch=='endo' else 0,scale='endo_fraction' if branch=='endo' else 'asinh'))
    for j in range(len(blocks)):
        for n in ('proton','neutron'):
            for suffix in ('args.0.value','args.1.args.0.value'):
                coords.append(Coordinate(path=f'blocks.{j}.{n}.{suffix}',lower=-4,upper=4))
    if poles:
        coords.append(Coordinate(path='exchanges.0.mass_GeV',lower=.01,upper=1000,scale='log10'))
        for n in ('chi','proton','neutron'):
            for i in range(2):coords.append(Coordinate(path=f'exchanges.0.{n}.{i}',lower=-.001,upper=.001))
    return UnifiedCandidate(id=spec['id'],family='fermion',amplitude_json=c.model_dump_json(),coordinates=tuple(coords),
        rationale='Predeclared cold finite-adapter search; no historical seeds or proposal memory')


def protocol():
    source=source_fingerprint(ROOT)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    assert validation['status']=='passed' and validation['source_hash']==source
    return dict(version='cold-finite-adapter-1',source_hash=source,evaluator_version=EVALUATOR_VERSION,
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        goals_sha256=hashlib.sha256(GOALS.read_bytes()).hexdigest(),config=config().model_dump(mode='json'),
        dataset_hash=DATA,background_hash=BG,seed=SEED,inference_tier='approximate_recast',global_pvalue=None,
        prehistory_used=False,real_llm_calls=0,global_optimum_certified=False,
        screen=dict(candidates=39,max_points_each=100),refine=dict(top=3,max_points_each=500,restarts=2),
        q_absolute_tolerance=1e-5,physical_scope='Real Dirac registered tree contact t-linear and scalar poles only')


def check_contract(ev):
    assert ev.contract['dataset_hash']==DATA and ev.contract['background_hash']==BG


def task_best(ledger,start_index):
    """Raw-q and reward winners among this task's actual points, without old runs."""
    scored=[];outcomes=Counter()
    for entry in ledger.rows[start_index:]:
        if entry['event']!='completed' or entry['kind']!='de':continue
        wrapped=json.loads(ledger.result_path('de',entry['key']).read_text())
        if wrapped['status']!='returned':
            outcomes['infrastructure_failure']+=1;continue
        r=wrapped['value'];outcomes[r['status']]+=1
        if r['status']=='scored':
            assert r['unitarity_summary']['status']=='passed_tested_hard_gate'
            assert r['global_pvalue'] is None and r['inference_tier']=='approximate_recast'
            scored.append(r)
        else:assert r.get('q') is None and r.get('reward') is None
    return dict(best_q=max(scored,key=lambda r:r['q']) if scored else None,
                best_reward=max(scored,key=lambda r:r['reward']) if scored else None,
                point_outcomes=dict(outcomes))


def run_task(out,label,item,cfg,ledger,ev,pool,index,metadata):
    path=out/'rounds'/(label+'.json')
    if path.exists():return json.loads(path.read_text())
    start=time.monotonic();begin=len(ledger.rows)
    save(out/'proposals'/(label+'.json'),dict(item=item.model_dump(mode='json'),config=cfg.model_dump(mode='json'),metadata=metadata))
    result=optimize(item,cfg,ledger,ev,index,parallel=pool)
    # A normal completed task's points all occurred after begin. On interrupted
    # task resume, include cached points by the predeclared round identity too.
    if any(r['event']=='reserved' and r['kind']=='de' and r['identity'].get('round')==index for r in ledger.rows[:begin]):
        keys={r['key'] for r in ledger.rows if r['event']=='reserved' and r['kind']=='de' and r['identity'].get('round')==index}
        old_rows=ledger.rows
        try:
            ledger.rows=[r for r in old_rows if r['kind']=='de' and r['key'] in keys]
            bests=task_best(ledger,0)
        finally:ledger.rows=old_rows
    else:bests=task_best(ledger,begin)
    row=dict(result,**bests,metadata=metadata,seconds=time.monotonic()-start)
    save(path,row)
    print(json.dumps(dict(stage=metadata['stage'],label=label,evaluations=row['evaluations'],
        q=(row['best_q'] or {}).get('q'),reward=(row['best_reward'] or {}).get('reward'),
        outcomes=row['outcome_counts'],seconds=row['seconds'])),flush=True)
    return row


def replay(out,best,source):
    target=out/'winner_replay'
    if (target/'summary.json').exists():return json.loads((target/'summary.json').read_text())
    cfg=config().model_copy(update={'de_workers':1});rows=[]
    card=FCandidate.model_validate(best['card'])
    for label,cls in (('native',UnifiedEvaluator),('adapter',BootstrapNuclearEvaluator)):
        sub=target/label;sub.mkdir(parents=True,exist_ok=True)
        ledger=WorkLedger(sub,cfg);ev=cls(ROOT,cfg,ledger);check_contract(ev)
        item=UnifiedCandidate(id='fresh_winner_'+label,family='fermion',amplitude_json=card.model_dump_json(),rationale='Current-run winner independent replay, no DE')
        r=ev.evaluate(item,card);save(sub/'result.json',r)
        assert r['status']=='scored'
        ev.load_forward();tensor,_,_=ev.forwards['fermion'](card);engine=ev.exp.make(tensor,cfg.background)
        upper=r['normalization_cap']['profile_upper'];engine.upper[engine.index['signal_strength']]=upper
        engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,upper=upper,normalization=item.normalization))
        null=ev.profile(engine,{'signal_strength':0.},None,'independent_null_start')
        alt=ev.profile(engine,None,None,'independent_signal_start')
        save(sub/'null.json',null);save(sub/'signal.json',alt)
        q=2*(null['evaluation']['nll']-alt['evaluation']['nll'])
        rows.append(dict(label=label,search_q=best['q'],replayed_q=r['q'],independent_start_q=q,
            replay_difference=r['q']-best['q'],independent_difference=q-best['q'],counters=ledger.counters()))
    passed=all(abs(r['replay_difference'])<1e-5 and abs(r['independent_difference'])<1e-5 for r in rows)
    result=dict(status='passed' if passed else 'profile_start_dependence_unresolved',rows=rows,source_hash=source)
    save(target/'summary.json',result);return result


def self_test():
    from tempfile import TemporaryDirectory
    ss=specs();assert len(ss)==39 and ss==specs()
    assert Counter(s['branch'] for s in ss)==dict.fromkeys(BRANCHES,13)
    assert {(s['branch'],s['tensors'][0]) for s in ss if s['kind']=='single'}=={(b,t) for b in BRANCHES for t in REGISTERED}
    for s in ss:
        item=make_item(s);x,b=item.optimizer_coordinates();assert len(x)==len(b)
        card=item.at(x);from_native(card)
        assert abs(card.delta_keV-item.card().delta_keV)<1e-9
        assert item.model_dump()==make_item(s).model_dump()
        assert make_item(s,seed=s['draw_seed']+1).identity!=item.identity
        assert all(e.degree==1 for block in card.blocks for e in (block.proton,block.neutron))
    with TemporaryDirectory() as d:
        p=Path(d)/'x.json';save(p,{'x':(1,2)});save(p,{'x':(1,2)})
        try:save(p,{'x':(2,3)})
        except AssertionError:pass
        else:raise AssertionError('Overwrite guard failed')
    assert 39*100+3*2*500==config().max_de_calls
    print(json.dumps(dict(status='passed',checks='39 reproducible valid cold cards, balanced branches, linear F, fresh restarts, immutable files, exact budget')))


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path);p.add_argument('--resume',action='store_true');p.add_argument('--self-test',action='store_true')
    args=p.parse_args()
    if args.self_test:self_test();return
    if args.output is None:p.error('--output required')
    out=args.output.resolve();pr=protocol();cfg=config()
    if not args.resume:out.mkdir(exist_ok=False)
    else:assert out.exists()
    save(out/'protocol.json',pr)
    if not args.resume:
        shutil.copy2(Path(__file__),out/'driver_executed.py');shutil.copy2(GOALS,out/'goals.md')
        shutil.copy2(ROOT/'logs/validation_summary.json',out/'validation_summary.json')
    plan=[dict(spec=s,item=make_item(s).model_dump(mode='json')) for s in specs()]
    save(out/'cold_manifest.json',plan)
    ledger=WorkLedger(out,cfg);ev=BootstrapNuclearEvaluator(ROOT,cfg,ledger);check_contract(ev)
    save(out/'experiment.json',ev.contract);rows=[]
    with ParallelDEPool(ROOT,cfg,ledger,ev) as pool:
        for i,pair in enumerate(plan,1):
            item=UnifiedCandidate.model_validate(pair['item'])
            rows.append(run_task(out,item.id,item,cfg,ledger,ev,pool,i,dict(stage='screen',spec=pair['spec'])))
        ranked=sorted((r for r in rows if r['best_q']),key=lambda r:r['best_q']['q'],reverse=True)[:3]
        save(out/'refinement_selection.json',[dict(id=r['candidate_id'],q=r['best_q']['q'],card=r['best_q']['card']) for r in ranked])
        spec_by_id={p['spec']['id']:p['spec'] for p in plan}
        for rank,r in enumerate(ranked,1):
            original=UnifiedCandidate.model_validate(r['proposal']);sp=spec_by_id[r['candidate_id']]
            for restart in ('warm','cold'):
                label=f'refine_{rank}_{restart}'
                if restart=='warm':item=original.model_copy(update={'id':label,'amplitude_json':json.dumps(r['best_q']['card'])})
                else:item=make_item(sp,seed=SEED+10000+rank).model_copy(update={'id':label})
                stage=cfg.model_copy(update={'de_population':25,'de_generations':19,'seed':SEED+20000+rank+(100 if restart=='cold' else 0)})
                rows.append(run_task(out,label,item,stage,ledger,ev,pool,39+(rank-1)*2+(1 if restart=='warm' else 2),
                    dict(stage='refine',restart=restart,parent=r['candidate_id'],rank=rank)))
    best=max((r['best_q'] for r in rows if r['best_q']),key=lambda r:r['q'],default=None)
    reward=max((r['best_reward'] for r in rows if r['best_reward']),key=lambda r:r['reward'],default=None)
    counters=ledger.counters();assert counters['reserved']['de']<=6900 and counters['unresolved']==0 and counters['real_api_calls']==0
    assert source_fingerprint(ROOT)==pr['source_hash']
    save(out/'search_summary.json',dict(status='search_completed',protocol=pr,best_q=best,best_reward=reward,
        rounds=[dict(label=r['candidate_id'],metadata=r['metadata'],evaluations=r['evaluations'],q=(r['best_q'] or {}).get('q'),
            reward=(r['best_reward'] or {}).get('reward'),outcomes=r['outcome_counts'],seconds=r['seconds'],
            solver=r['optimization_feedback']['solver']) for r in rows],counters=counters))
    validation=None if best is None else replay(out,best,pr['source_hash'])
    save(out/'summary.json',dict(status='completed',protocol=pr,best_q=best,best_reward=reward,counters=counters,
        winner_validation=validation,inference_tier='approximate_recast',global_pvalue=None,global_optimum_certified=False))
    print(json.dumps(dict(status='completed',q=None if best is None else best['q'],out=str(out))),flush=True)


if __name__=='__main__':main()

"""D: nonadaptive random proposals + DE, current A/B/C physics and budget.

The precommitted random500 proposal prior is reused; its evaluator, refinement
stage and old results are not. No provider or cross-candidate memory is used.
"""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
os.environ['LANGSMITH_TRACING'] = 'false'
os.environ['LANGCHAIN_TRACING_V2'] = 'false'
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import signal
import sys
import time
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks import contact_random500_20261024 as prior
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.contact_search import DATA, BG, load_inventory, save
from dm_discovery.contact_adapter import ContactNuclearEvaluator
from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate
from dm_discovery.unified_agent import optimize, compact
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.search import source_fingerprint, utc
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json

ROOT = Path(__file__).resolve().parents[1]
GOALS = ROOT/'docs/D100_RANDOM_BASELINE_GOALS_20261024.md'
VERSION = 'D-random-contact-100-v1'
SEED = prior.SEED
STOP = False


class NoProviderLedger(WorkLedger):
    def reserve(self, kind, identity, units=0):
        if kind == 'provider':
            raise RuntimeError('D forbids provider calls, including mock providers')
        return super().reserve(kind, identity, units)


def request_stop(*_):
    global STOP
    STOP = True


def config(count=100):
    if not 1 <= count <= 100: raise ValueError('D authorization: at most 100 slots')
    cap = count*100
    return UnifiedConfig(analysis_id='joint_D_random', seed=SEED, max_rounds=count,
        de_population=25, de_generations=3, de_workers=8, de_updating='deferred',
        search_policy='off', family_reflection='off', max_polynomial_degree=1,
        nuclear_response='consistent_gcn_contacts', max_de_calls=cap,
        max_physics_calls=cap, max_profile_calls=7*cap+3,
        max_total_reserved_evaluations=5000*(7*cap+3))


def manifest(inventory, count=100):
    config(count)  # enforce authorization even in plan-only mode
    return prior.manifest(inventory, count)


def round_points(ledger, index):
    points = []
    for row in ledger.rows:
        ident = row.get('identity', {})
        if row['event'] != 'reserved' or row['kind'] != 'de' or ident.get('round') != index:
            continue
        wrapped = json.loads(ledger.result_path('de',row['key']).read_text())
        value = wrapped['value'] if wrapped['status']=='returned' else dict(
            status='numerical_unresolved',q=None,reward=None,
            reason=wrapped.get('reason',wrapped.get('error_type')))
        points.append(dict(index=ident['index'],x=ident['x'],result=value,key=row['key']))
    return sorted(points,key=lambda p:p['index'])


def execute(spec, cfg, ledger, evaluator, pool):
    index = spec['index']
    meta = dict(round=index,candidate_id=spec['candidate_id'],branch=spec['branch'],
        selected=spec['selected'],structure_hash=spec['structure_hash'],arm='D',
        best=None,best_q=None,best_reward=None,evaluations=0,outcome_counts={},seconds=0.)
    if spec['item'] is None:
        return dict(meta,status=spec['construction_status'],construction_error=spec['construction_error'])
    item = UnifiedCandidate.model_validate(spec['item'])
    started = time.monotonic()
    result = optimize(item,cfg,ledger,evaluator,index,parallel=pool)
    optimizer_points = result['evaluations']
    allocated = cfg.de_population*(cfg.de_generations+1)
    if optimizer_points > allocated: raise RuntimeError('Optimizer exceeded allocation')
    if optimizer_points < allocated:
        bounds = np.asarray(item.optimizer_coordinates()[1])
        rng = np.random.default_rng(np.random.SeedSequence([SEED,index,0xD100]))
        fill = rng.uniform(bounds[:,0],bounds[:,1],size=(allocated-optimizer_points,len(bounds)))
        if pool is not None: pool.evaluate(item,fill,index,optimizer_points)
        else:
            for i,x in enumerate(fill,start=optimizer_points):
                ident = dict(round=index,candidate=item.identity,index=i,x=x.tolist())
                ledger.perform('de',ident,lambda x=x:evaluator.evaluate(item,item.at(x)))
    points = round_points(ledger,index)
    if [p['index'] for p in points] != list(range(allocated)):
        raise RuntimeError('Missing or duplicated point allocation')
    scored = [p for p in points if p['result'].get('status')=='scored'
              and p['result'].get('reward') is not None]
    best_q = max(scored,key=lambda p:p['result']['q']) if scored else None
    best_reward = max(scored,key=lambda p:p['result']['reward']) if scored else None
    result.update(meta)
    result.update(status='completed_candidate',proposal=item.model_dump(mode='json'),
        evaluations=len(points),scored=len(scored),optimizer_point_attempts=optimizer_points,
        budget_fill_point_attempts=len(points)-optimizer_points,
        best_q=compact(best_q['result']) if best_q else None,
        best_reward=compact(best_reward['result']) if best_reward else None,
        best=compact(best_reward['result']) if best_reward else None,
        best_coordinates=best_reward['x'] if best_reward else None,
        outcome_counts=dict(Counter(p['result']['status'] for p in points)),
        failures=[compact(p['result']) for p in points if p['result'].get('status')!='scored'],
        point_records=[dict(index=p['index'],work_key=p['key'],
            origin='random_initial' if p['index']<cfg.de_population else
                   'de' if p['index']<optimizer_points else 'budget_fill') for p in points],
        seconds=time.monotonic()-started,parameter_dimension=len(item.coordinates),
        optimizer_interpretation='no_scorable_points_sentinel_not_physical_convergence'
            if not scored else 'finite_budget_not_global_optimum',
        historical_seeds=0,adaptive_proposals=False,real_api_calls=0)
    result['optimizer_point_hashes']=result.pop('point_hashes')
    result['optimization_feedback_scope']='DE stage only; final best and outcomes include budget_fill'
    return result


def run(out, inventory_path, *, resume=False, count=100, through=None, wall_seconds=71*3600):
    started=time.monotonic(); source=source_fingerprint(ROOT)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=source:
        raise ValueError('Full validation must cover the unchanged production source')
    inventory=load_inventory(inventory_path,source);plan=manifest(inventory,count);cfg=config(count)
    protocol=dict(version=VERSION,arm='D',seed=SEED,source_hash=source,
        evaluator_version=EVALUATOR_VERSION,dataset_hash=DATA,background_hash=BG,
        config=cfg.model_dump(mode='json'),inventory_hash=digest(inventory),manifest_hash=digest(plan),
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        sampler_sha256=hashlib.sha256(Path(prior.__file__).read_bytes()).hexdigest(),
        goals_sha256=hashlib.sha256(GOALS.read_bytes()).hexdigest(),
        proposal_slots=count,points_per_constructed_proposal=100,refinement_top=0,
        real_api_calls=0,mock_provider_calls=0,memory=False,adaptive_proposals=False,
        support_probability=.5,historical_seeds=0,no_redraw=True,
        sampling='random.md: branch cycle; Bernoulli coordinate support; uniform allowed degree and coefficients',
        cold_start_scope='No signal seeds/history; existing frozen detector banks and background-null initialization',
        inference_tier='approximate_recast',global_pvalue=None)
    if resume:
        if not out.is_dir():raise ValueError('Missing D resume directory')
    else:out.mkdir(parents=True,exist_ok=False)
    with run_lock(out):
        for name,value in [('protocol',protocol),('cold_manifest',plan),('coverage',prior.coverage(plan))]:
            save(out/(name+'.json'),value)
        if not (out/'validation_summary.json').exists(): save(out/'validation_summary.json',validation)
        ledger=NoProviderLedger(out,cfg)
        if (out/'summary.json').exists():
            finished=json.loads((out/'summary.json').read_text())
            if finished['counters']!=ledger.counters():raise RuntimeError('Completed D ledger changed')
            return finished
        ev=ContactNuclearEvaluator(ROOT,cfg,ledger)
        if ev.contract['dataset_hash']!=DATA or ev.contract['background_hash']!=BG:
            raise ValueError('Frozen experiment changed')
        save(out/'experiment.json',ev.contract);rows=[]
        def snapshot(status,active=None):
            return dict(status=status,updated_utc=utc(),arm='D',active=active,
                completed_screens=len(rows),planned_screens=count,completed_refinements=0,
                scored_screen_candidates=sum(bool(r.get('best_q')) for r in rows),
                best_q=max((r['best_q'] for r in rows if r.get('best_q')),key=lambda r:r['q'],default=None),
                best_reward=max((r['best_reward'] for r in rows if r.get('best_reward')),key=lambda r:r['reward'],default=None),
                point_outcomes=dict(sum((Counter(r['outcome_counts']) for r in rows),Counter())),
                counters=ledger.counters(),source_hash=source,dataset_hash=DATA,background_hash=BG,
                evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',global_pvalue=None,
                adaptive_proposals=False,api_calls=0)
        try:
            with ParallelDEPool(ROOT,cfg,ledger,ev) as pool:
                for spec in plan:
                    path=out/'rounds'/(spec['candidate_id']+'.json')
                    receipt=out/'receipts'/path.name
                    if path.exists():
                        row=json.loads(path.read_text())
                        if json.loads(receipt.read_text())!=dict(row_hash=digest(row),protocol_hash=digest(protocol)):
                            raise RuntimeError('Changed immutable round or protocol')
                    else:
                        if STOP or time.monotonic()-started>=wall_seconds or (through is not None and spec['index']>through):break
                        if source_fingerprint(ROOT)!=source:raise RuntimeError('Production source changed')
                        ledger.assert_unchanged()
                        write_json(out/'progress.json',snapshot('screening',spec['candidate_id']))
                        row=execute(spec,cfg,ledger,ev,pool)
                        save(path,row);save(receipt,dict(row_hash=digest(row),protocol_hash=digest(protocol)))
                    rows.append(row)
                    write_json(out/'progress.json',snapshot('screening'))
                    print(json.dumps(dict(arm='D',index=spec['index'],evaluations=row['evaluations'],
                        outcomes=row['outcome_counts'],q=(row.get('best_q') or {}).get('q'),seconds=row['seconds'])),flush=True)
            report=snapshot('completed' if len(rows)==count else 'paused_at_boundary')
            if ledger.counters()['reserved']['de']>cfg.max_de_calls:raise RuntimeError('Point ceiling exceeded')
            if ledger.counters()['reserved']['provider']!=0:raise RuntimeError('D must never call provider')
            if len(rows)==count:save(out/'summary.json',report)
            write_json(out/'progress.json',report)
            return report
        except Exception as exc:
            write_json(out/'progress.json',dict(snapshot('infrastructure_or_integrity_blocked'),
                error_type=type(exc).__name__,reason=str(exc)[:1500],physical_exclusion=False))
            raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--inventory',type=Path,required=True)
    p.add_argument('--resume',action='store_true');p.add_argument('--plan-only',action='store_true')
    args=p.parse_args()
    if args.plan_only:
        rows=manifest(load_inventory(args.inventory,source_fingerprint(ROOT)))
        args.output.mkdir(parents=True,exist_ok=False)
        save(args.output/'cold_manifest.json',rows);save(args.output/'coverage.json',prior.coverage(rows))
        print(json.dumps(prior.coverage(rows)));return
    for sig in (signal.SIGUSR1,signal.SIGTERM,signal.SIGINT):signal.signal(sig,request_stop)
    result=run(args.output.resolve(),args.inventory.resolve(),resume=args.resume)
    print(json.dumps({k:result[k] for k in ('status','completed_screens','counters')}),flush=True)

if __name__=='__main__':main()

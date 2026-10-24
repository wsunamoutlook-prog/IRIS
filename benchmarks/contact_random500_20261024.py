"""Cold random-support baseline using the unchanged current contact evaluator.

No provider, historical-card input, adaptive proposals or legacy result imports.
All proposals are committed before the first likelihood evaluation.
"""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'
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
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.contact_search import DATA, BG, BRANCHES, load_inventory, materialize, save
from dm_discovery.contact_adapter import PairedContactEvaluator
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig
from dm_discovery.unified_agent import optimize, compact
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint, utc
from dm_discovery.storage import run_lock, write_json

ROOT = Path(__file__).resolve().parents[1]
GOALS = ROOT / 'docs/RANDOM500_COLD_START_GOALS_20261024.md'
VERSION = 'expanded-contact-random500-cold-1'
SEED = 2026102401
STOP = False


def request_stop(*_):
    global STOP
    STOP = True


def config(count=500, refinement=False):
    cap = count * 100 + min(count, 5) * 500
    return UnifiedConfig(analysis_id='expanded_random500_cold_20261024', seed=SEED,
        max_rounds=count, de_population=25, de_generations=19 if refinement else 3,
        de_workers=8, de_updating='deferred', search_policy='off', family_reflection='off',
        max_polynomial_degree=1, max_de_calls=cap, max_physics_calls=cap+2,
        max_profile_calls=7*(cap+2), max_total_reserved_evaluations=5000*7*(cap+2))


def draw(index, inventory, seed=SEED):
    if not 1 <= index <= 500:
        raise ValueError('Outside the authorized 500 proposal slots')
    branch = BRANCHES[(index-1) % 3]
    allowed = [dict(id=r['id'], tensor=r['tensor'], old_name=r['old_name'],
                    max_degree=r['max_degree'])
               for r in inventory if branch in r['pilot_branches']]
    rng = np.random.default_rng(np.random.SeedSequence([seed, index]))
    active = [r for r in allowed if rng.random() < .5]
    selected = []
    for r in active:
        degree = int(rng.integers(0, r['max_degree']+1))
        c = rng.uniform(-4, 4, 4)
        selected.append(dict(tensor_id=r['id'], degree=degree,
            proton0=float(c[0]), neutron0=float(c[1]),
            proton1=float(c[2]) if degree else 0., neutron1=float(c[3]) if degree else 0.))
    # The existing provider schema has a 20-round wire limit. Reuse it only as
    # a serializer/validator; the independent campaign index/id is 1..500.
    wire_round = (index-1) % 20 + 1
    context = dict(round=wire_round, memory_hash=digest([]), policy=dict(
        arm='expanded', branch=branch, forced_support=[r['id'] for r in active], allowed=allowed))
    proposal = dict(round=wire_round, memory_hash=digest([]),
        rationale='Precommitted cold random draw; no historical or current-result feedback.',
        mass_GeV=float(10**rng.uniform(0, 5)),
        splitting_coordinate=0. if branch=='elastic' else float(rng.uniform(np.finfo(float).eps, 1)),
        selected=selected)
    label = f'expanded_random_{index:03d}'
    result = dict(index=index, candidate_id=label, branch=branch, seed=seed,
        allowed_count=len(allowed), selected=selected, raw_proposal=proposal,
        construction_status='constructed', construction_error=None, item=None,
        structure_hash=digest(dict(branch=branch, selected=[(s['tensor_id'],s['degree']) for s in selected])))
    try:
        item, _ = materialize(json.dumps(proposal), context)
        if item is None:
            result['construction_status'] = 'null_draw'
        else:
            item = item.model_copy(update={'id':label,
                'amplitude_json':item.card().model_copy(update={'name':label}).model_dump_json()})
            item.optimizer_coordinates()
            result['item'] = item.model_dump(mode='json')
    except (ValueError, KeyError, TypeError, ArithmeticError, NotImplementedError) as exc:
        result['construction_status'] = 'construction_unresolved'
        result['construction_error'] = dict(type=type(exc).__name__, reason=str(exc)[:1500])
    return result


def manifest(inventory, count=500):
    return [draw(i, inventory) for i in range(1, count+1)]


def coverage(plan):
    return dict(slots=len(plan), branches=dict(Counter(r['branch'] for r in plan)),
        construction_outcomes=dict(Counter(r['construction_status'] for r in plan)),
        support_sizes=dict(Counter(len(r['selected']) for r in plan)),
        distinct_structure_branch_degree_keys=len({r['structure_hash'] for r in plan}),
        independent_physical_theory_count=None,
        degrees=dict(Counter(s['degree'] for r in plan for s in r['selected'])),
        all_draws_precommitted=True, historical_seeds=0, real_api_calls=0, mock_calls=0)


def point_bests(ledger, index):
    scored = []
    for entry in ledger.rows:
        if entry['event']!='reserved' or entry['kind']!='de' or entry['identity']['round']!=index:
            continue
        path = ledger.result_path('de', entry['key'])
        if not path.exists():
            continue
        wrapped = json.loads(path.read_text())
        if wrapped['status']=='returned' and wrapped['value'].get('status')=='scored':
            r = wrapped['value']
            scored.append(dict(compact(r), **{k:r[k] for k in
                ('inference_tier','global_pvalue','dataset_hash','source_hash','evaluator_version') if k in r}))
    return {name:max(scored,key=lambda r:r[key]) if scored else None
            for name,key in (('best_q','q'),('best_reward','reward'))}


def rank(rows):
    return sorted((r for r in rows if r.get('best_q')),
        key=lambda r:(-r['best_q']['q'],r['candidate_id']))[:5]


def refinement_item(row, index):
    original = UnifiedCandidate.model_validate(row['proposal'])
    return original.model_copy(update=dict(id=f'expanded_random_refine_{index:02d}',
        amplitude_json=json.dumps(row['best_q']['card']),
        rationale='Only this cold campaign screening winner; fixed structure and bounds.'))


def execute(spec, cfg, ledger, evaluator, pool, index):
    meta = dict(round=spec['index'], candidate_id=spec['candidate_id'], branch=spec['branch'],
        selected=spec['selected'], structure_hash=spec['structure_hash'], stage='screen',
        best=None, best_q=None, best_reward=None, evaluations=0, outcome_counts={}, seconds=0.)
    if spec['item'] is None:
        return dict(meta, status=spec['construction_status'], construction_error=spec['construction_error'])
    item = UnifiedCandidate.model_validate(spec['item'])
    start = time.monotonic()
    result = optimize(item, cfg, ledger, evaluator, index, parallel=pool)
    return dict(meta, **{k:v for k,v in result.items() if k not in meta},
        status='completed_candidate', best=result['best'], evaluations=result['evaluations'],
        outcome_counts=result['outcome_counts'], seconds=time.monotonic()-start,
        parameter_dimension=len(item.coordinates),
        optimizer_interpretation=('no_scorable_points_sentinel_not_physical_convergence'
            if not result['scored'] else ('solver_tolerance_reached_not_global_optimum'
            if result['DE_converged'] else 'budget_limited_not_convergence_certificate')),
        **point_bests(ledger,index))


def verify_winner(out, winner, source):
    target = out/'winner_replay'
    if (target/'summary.json').exists():
        return json.loads((target/'summary.json').read_text())
    cfg = config().model_copy(update=dict(de_workers=1, max_physics_calls=10,
        max_profile_calls=70, max_total_reserved_evaluations=350000))
    rows = []
    for label, cls in (('expanded_adapter',PairedContactEvaluator),('native',UnifiedEvaluator)):
        sub = target/label
        sub.mkdir(parents=True, exist_ok=True)
        ledger = WorkLedger(sub,cfg)
        ev = cls(ROOT,cfg,ledger)
        item = UnifiedCandidate(id='expanded_random_replay_'+label,family='fermion',
            amplitude_json=json.dumps(winner['card']),rationale='Current-run winner replay only')
        result = ev.evaluate(item,item.card())
        save(sub/'result.json',result)
        row = dict(label=label,status=result['status'],search_q=winner['q'],
                   replayed_q=result.get('q'),independent_start_q=None)
        if result['status']=='scored':
            ev.load_forward()
            tensor,_,_ = ev.forwards['fermion'](item.card())
            engine = ev.exp.make(tensor,cfg.background)
            upper = result['normalization_cap']['profile_upper']
            engine.upper[engine.index['signal_strength']] = upper
            engine.likelihood_hash = digest(dict(parent=engine.likelihood_hash,upper=upper,normalization=item.normalization))
            null = ev.profile(engine,{'signal_strength':0.},None,'random500_independent_null')
            alt = ev.profile(engine,None,None,'random500_independent_signal')
            save(sub/'null.json',null);save(sub/'signal.json',alt)
            row['independent_start_q'] = 2*(null['evaluation']['nll']-alt['evaluation']['nll'])
        row['counters'] = ledger.counters()
        rows.append(row)
    passed = all(r['status']=='scored' and abs(r['replayed_q']-winner['q'])<=1e-5
        and r['independent_start_q'] is not None and abs(r['independent_start_q']-winner['q'])<=1e-5 for r in rows)
    report = dict(status='passed' if passed else 'winner_replay_unresolved', rows=rows,
        q_absolute_tolerance=1e-5, source_hash=source, dataset_hash=DATA,
        background_hash=BG,evaluator_version=EVALUATOR_VERSION,
        inference_tier='approximate_recast',global_pvalue=None,independent_physics_validation=False)
    save(target/'summary.json',report)
    return report


def run(out, inventory_path, *, resume=False, count=500, through=None, wall_seconds=70*3600):
    started = time.monotonic()
    source = source_fingerprint(ROOT)
    validation = json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=source:
        raise ValueError('Full validation must cover unchanged production source')
    inventory = load_inventory(inventory_path,source)
    plan = manifest(inventory,count)
    cfg = config(count)
    protocol = dict(version=VERSION,seed=SEED,source_hash=source,evaluator_version=EVALUATOR_VERSION,
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        goals_sha256=hashlib.sha256(GOALS.read_bytes()).hexdigest(),
        inventory_hash=digest(inventory),manifest_hash=digest(plan),config=cfg.model_dump(mode='json'),
        dataset_hash=DATA,background_hash=BG,screening_slots=count,screening_max_points=100,
        refinement_top=5,refinement_max_points_each=500,real_api_calls=0,mock_calls=0,
        historical_seeds=0,adaptive_proposals=False,support_probability=.5,
        cold_start_scope='Signal proposal/parameter search only; frozen response banks and existing background-null initialization reused',
        degree_rule='uniform over allowed integer degrees',no_redraw=True,
        scope='Expanded Dirac contact only; elastic/endo/exo; not all-spin or pole/cut search',
        inference_tier='approximate_recast',global_pvalue=None,global_optimum_certified=False)
    if resume:
        if not out.is_dir():raise ValueError('Missing resume directory')
    else:out.mkdir(parents=True,exist_ok=False)
    with run_lock(out):
        save(out/'protocol.json',protocol)
        save(out/'cold_manifest.json',plan)
        save(out/'coverage.json',coverage(plan))
        if not (out/'validation_summary.json').exists():save(out/'validation_summary.json',validation)
        ledger = WorkLedger(out,cfg)
        if (out/'summary.json').exists():
            finished=json.loads((out/'summary.json').read_text())
            if finished['counters']!=ledger.counters():raise RuntimeError('Completed campaign ledger changed')
            return finished
        ev = PairedContactEvaluator(ROOT,cfg,ledger)
        if ev.contract['dataset_hash']!=DATA or ev.contract['background_hash']!=BG:
            raise ValueError('Frozen inputs changed')
        save(out/'experiment.json',ev.contract)
        screens,refinements = [],[]
        def stopping():
            return STOP or time.monotonic()-started>=wall_seconds
        def snapshot(status,active=None):
            all_rows = screens+refinements
            b = max((r['best_q'] for r in all_rows if r.get('best_q')),key=lambda r:r['q'],default=None)
            reward = max((r['best_reward'] for r in all_rows if r.get('best_reward')),key=lambda r:r['reward'],default=None)
            return dict(status=status,updated_utc=utc(),active=active,completed_screens=len(screens),
                planned_screens=count,completed_refinements=len(refinements),
                scored_screen_candidates=sum(bool(r.get('best_q')) for r in screens),
                best_q=b,best_reward=reward,
                point_outcomes=dict(sum((Counter(r['outcome_counts']) for r in all_rows),Counter())),
                counters=ledger.counters(),source_hash=source,dataset_hash=DATA,background_hash=BG,
                evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',global_pvalue=None)
        def commit(path,row):
            save(path,row)
            save(out/'receipts'/path.name,dict(row_hash=digest(row),protocol_hash=digest(protocol)))
        def read(path):
            row = json.loads(path.read_text())
            receipt = json.loads((out/'receipts'/path.name).read_text())
            if receipt!=dict(row_hash=digest(row),protocol_hash=digest(protocol)):
                raise RuntimeError('Changed immutable result or protocol')
            return row
        try:
            with ParallelDEPool(ROOT,cfg,ledger,ev) as pool:
                for spec in plan:
                    index = spec['index']
                    path = out/'rounds'/(spec['candidate_id']+'.json')
                    if path.exists():row=read(path)
                    else:
                        if stopping() or (through is not None and index>through):break
                        if source_fingerprint(ROOT)!=source:raise RuntimeError('Production source changed')
                        ledger.assert_unchanged()
                        write_json(out/'progress.json',snapshot('screening',spec['candidate_id']))
                        row = execute(spec,cfg,ledger,ev,pool,index)
                        commit(path,row)
                    screens.append(row)
                    write_json(out/'progress.json',snapshot('screening'))
                    if index in (20,40,100,250,500):
                        prefix=out/'prefixes'/f'{index:03d}.json'
                        if not prefix.exists():save(prefix,snapshot('prefix'))
                    print(json.dumps(dict(stage='screen',index=index,status=row['status'],
                        evaluations=row['evaluations'],outcomes=row['outcome_counts'],
                        q=(row.get('best_q') or {}).get('q'),seconds=row['seconds'])),flush=True)
                if len(screens)==count:
                    selected = rank(screens)
                    save(out/'refinement_selection.json',[dict(candidate_id=r['candidate_id'],
                        q=r['best_q']['q'],row_hash=digest(r)) for r in selected])
                    for i,parent in enumerate(selected,1):
                        path = out/'refinements'/f'expanded_random_refine_{i:02d}.json'
                        if path.exists():row=read(path)
                        else:
                            if stopping():break
                            if source_fingerprint(ROOT)!=source:raise RuntimeError('Production source changed')
                            ledger.assert_unchanged()
                            item = refinement_item(parent,i)
                            write_json(out/'progress.json',snapshot('refining',item.id))
                            start = time.monotonic()
                            result = optimize(item,config(count,True),ledger,ev,count+i,parallel=pool)
                            row = dict(result,**point_bests(ledger,count+i),stage='refine',
                                parent=parent['candidate_id'],screening_q=parent['best_q']['q'],
                                seconds=time.monotonic()-start)
                            commit(path,row)
                        refinements.append(row)
                        write_json(out/'progress.json',snapshot('refining'))
                        print(json.dumps(dict(stage='refine',index=i,q=row['best_q']['q'] if row['best_q'] else None)),flush=True)
            complete = len(screens)==count and len(refinements)==len(rank(screens))
            report = snapshot('search_completed' if complete else 'paused_at_boundary')
            if complete:
                if (out/'search_summary.json').exists():
                    saved=json.loads((out/'search_summary.json').read_text())
                    if saved['counters']!=report['counters'] or saved['best_q']!=report['best_q']:
                        raise RuntimeError('Completed search differs on resume')
                    report=saved
                else:save(out/'search_summary.json',report)
                if not stopping():
                    replay = verify_winner(out,report['best_q'],source) if report['best_q'] else None
                    report.update(status='completed',winner_validation=replay)
                    save(out/'summary.json',report)
            write_json(out/'progress.json',report)
            assert ledger.counters()['reserved']['de']<=cfg.max_de_calls
            assert ledger.counters()['real_api_calls']==0
            return report
        except Exception as exc:
            write_json(out/'progress.json',dict(snapshot('infrastructure_or_integrity_blocked'),
                error_type=type(exc).__name__,reason=str(exc)[:1500],physical_exclusion=False))
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--inventory',required=True,type=Path)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--plan-only',action='store_true')
    args = parser.parse_args()
    if args.plan_only:
        source = source_fingerprint(ROOT)
        rows = manifest(load_inventory(args.inventory,source))
        args.output.mkdir(parents=True,exist_ok=False)
        save(args.output/'cold_manifest.json',rows)
        save(args.output/'coverage.json',coverage(rows))
        print(json.dumps(coverage(rows)),flush=True)
        return
    for sig in (signal.SIGUSR1,signal.SIGTERM,signal.SIGINT):signal.signal(sig,request_stop)
    result = run(args.output.resolve(),args.inventory.resolve(),resume=args.resume)
    print(json.dumps({k:result[k] for k in ('status','completed_screens','completed_refinements')}),flush=True)


if __name__=='__main__':main()

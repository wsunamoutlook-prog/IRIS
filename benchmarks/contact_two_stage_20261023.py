"""Budget-only continuation: 100-point screens, five 500-point refinements/arm.

Production physics and the original running driver are intentionally unchanged.
The first legacy proposal/ledger are imported with provenance. Only its first
100 points enter the new screening memory; old extra work remains accounted.
"""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[_key] = '1'
os.environ['LANGSMITH_TRACING'] = 'false'
os.environ['LANGCHAIN_TRACING_V2'] = 'false'
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import signal
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks import contact_claude_comparison_20261023 as prior
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.contact_search import (ARMS, DATA, BG, make_context, materialize,
    mock_response, response_schema, load_inventory, save)
from dm_discovery.contact_claude import ClaudeContactProvider, ProposalJournal, load_private_key, MODEL
from dm_discovery.contact_adapter import PairedContactEvaluator
from dm_discovery.unified_agent import optimize, compact
from dm_discovery.unified_schema import UnifiedCandidate
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import run_lock, write_json

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'contact-screen100-top5-1'
STOP = False


def request_stop(*_):
    global STOP
    STOP = True


def config(*, mock=False, refinement=False, legacy_extra=0):
    base = prior.run_config(mock=mock)
    return base.model_copy(update=dict(
        analysis_id='contact_screen100_top5_20261023', max_rounds=50,
        de_population=5 if mock else 25,
        de_generations=(3 if refinement else 1) if mock else (19 if refinement else 3),
        max_de_calls=9000 + legacy_extra, max_physics_calls=9020 + legacy_extra,
        max_profile_calls=7 * (9020 + legacy_extra),
        max_total_reserved_evaluations=5000 * 7 * (9020 + legacy_extra)))


def context_for_screen(arm, r, inventory, memory, out, contract, cfg):
    c = make_context(arm, r, inventory, memory, out, contract)
    c['version'] = VERSION
    c['grammar']['instructions'] = c['grammar']['instructions'].replace('500-point DE', '100-point screening DE')
    c['optimizer'].update(max_points=cfg.de_population * (cfg.de_generations + 1),
                          population=cfg.de_population, generations=cfg.de_generations)
    c['refinement_policy'] = dict(top_per_arm=5, ranking='raw_q', additional_points=500,
        new_api_calls=0, initialization='screening raw-q best; all original coordinate bounds retained')
    return c


def point_bests(ledger, index, limit):
    # Crucial during migration: never select from old points beyond the prefix.
    keys = {r['key'] for r in ledger.rows if r['kind'] == 'de' and r['event'] == 'reserved'
            and r['identity']['round'] == index and r['identity']['index'] < limit}
    scored = []
    for key in sorted(keys):
        result = json.loads(ledger.result_path('de', key).read_text())
        if result['status'] == 'returned' and result['value'].get('status') == 'scored':
            scored.append(result['value'])
    def kept(row):
        return dict(compact(row), **{k: row[k] for k in ('inference_tier', 'global_pvalue',
            'dataset_hash', 'source_hash', 'evaluator_version') if k in row})
    return {name: kept(max(scored, key=lambda r: r[key])) if scored else None
            for name, key in (('best_q', 'q'), ('best_reward', 'reward'))}


def screen(context, reply, cfg, ledger, evaluator, pool, index):
    row = dict(round=context['round'], arm=context['policy']['arm'], family='fermion',
        branch=context['policy']['branch'], uniform=context['policy']['uniform'],
        candidate_id=f'{context["policy"]["arm"]}_{context["round"]:02d}', stage='screen',
        best=None, best_q=None, best_reward=None, evaluations=0, outcome_counts={})
    if reply.get('provider_failure'):
        return dict(row, status='provider_failed', provider_failure=reply['provider_failure'])
    try:
        item, proposal = materialize(reply['text'], context)
    except (ValueError, KeyError, TypeError, NotImplementedError) as exc:
        return dict(row, status='proposal_invalid', validation_error=str(exc)[:1500])
    row['selected'] = [s.model_dump(mode='json') for s in proposal.selected]
    if item is None:
        return dict(row, status='null_draw', reason='Uniform support all off; not redrawn')
    started = time.monotonic()
    result = optimize(item, cfg, ledger, evaluator, index, parallel=pool)
    return {**result, **row, 'status': 'completed_candidate', 'best': result['best'],
        **point_bests(ledger, index, result['evaluations']),
        'evaluations': result['evaluations'], 'outcome_counts': result['outcome_counts'],
        'seconds': time.monotonic() - started}


def top_five(memory):
    return {arm: sorted((r for r in memory[arm] if r.get('best_q')),
        key=lambda r: (-r['best_q']['q'], r['candidate_id']))[:5] for arm in ARMS}


def refinement_item(row, rank):
    original = UnifiedCandidate.model_validate(row['proposal'])
    item = original.model_copy(update=dict(id=f'{row["arm"]}_refine_{rank:02d}',
        amplitude_json=json.dumps(row['best_q']['card']),
        rationale='Current-campaign screening raw-q best; same structure and bounds; no new API request'))
    item.optimizer_coordinates()  # Fail rather than silently dropping a fitted coordinate.
    return item


def migrate(parent, out, source):
    """One completed first legacy round only; copy, never modify the old run."""
    parent = Path(parent).resolve()
    with run_lock(parent):
        p = json.loads((parent / 'protocol.json').read_text())
        progress = json.loads((parent / 'progress.json').read_text())
        if progress['status'] != 'paused_at_boundary':
            raise ValueError('Parent must be stopped at a safe boundary')
        if (p['source_hash'], p['dataset_hash'], p['background_hash'], p['model']) != (source, DATA, BG, MODEL):
            raise ValueError('Parent physics, data or provider differs')
        if sorted(f.name for f in (parent / 'rounds').glob('*.json')) != ['old9_01.json']:
            raise ValueError('Migration is limited to the verified first legacy round')
        old = WorkLedger(parent, prior.run_config())
        if old.counters()['unresolved']:
            raise ValueError('Unresolved parent work cannot be silently retried')
        journal = ProposalJournal(parent / 'claude_requests')
        counts = journal.counters()
        if counts['reserved_api_calls'] != 1 or counts['unknown_reservations'] or counts['failed_responses']:
            raise ValueError('Expected exactly one completed successful parent request')
        row = json.loads((parent / 'rounds/old9_01.json').read_text())
        receipt = json.loads((parent / 'receipts/old9_01.json').read_text())
        if receipt['round_hash'] != digest(row):
            raise ValueError('Changed parent round')
        req = json.loads(next((parent / 'claude_requests').glob('*.reserved.json')).read_text())
        response_file = parent / 'claude_requests' / (digest(req) + '.result.json')
        reply = json.loads(response_file.read_text())['reply']
        context = json.loads((parent / 'contexts/old9_01.json').read_text())
        if req != dict(label='old9_01', context_hash=digest(context), protocol_hash=digest(p)):
            raise ValueError('Changed parent request/context')
        if receipt['request'] != digest(req):
            raise ValueError('Changed parent receipt')
        manifest = dict(parent=str(parent), parent_protocol_hash=digest(p),
            parent_journal_tip=old.rows[-1]['hash'], parent_request_hash=digest(req),
            parent_response_hash=digest(reply), parent_context_hash=digest(context),
            parent_round_hash=digest(row), legacy_de_points=row['evaluations'],
            legacy_extra_points=max(0, row['evaluations'] - 100),
            screening_uses='Only original DE indices 0..99; all legacy work stays accounted',
            proposal_budget_exception='First proposal saw the old 500-point context; later ones see 100')
        save(out / 'migration.json', manifest)
        for name in ('work', 'claude_requests'):
            shutil.copytree(parent / name, out / name)
        shutil.copy2(parent / 'work.jsonl', out / 'work.jsonl')
        save(out / 'legacy/context.json', context)
        save(out / 'legacy/reply.json', reply)
        save(out / 'legacy/round.json', row)
        return manifest


def run(out, inventory_path, *, live=False, credential=None, parent=None, resume=False, through_round=20):
    if not 1 <= through_round <= 20:
        raise ValueError('At most 20 proposals per arm')
    source = source_fingerprint(ROOT)
    validation = json.loads((ROOT / 'logs/validation_summary.json').read_text())
    if validation['status'] != 'passed' or validation['source_hash'] != source:
        raise ValueError('Full validation must cover unchanged production source')
    inventory = load_inventory(inventory_path, source)
    if not resume:
        out.mkdir(parents=True, exist_ok=False)
    elif not out.is_dir():
        raise ValueError('Resume directory missing')
    with run_lock(out):
        if parent and not live:
            raise ValueError('Live legacy work cannot be imported as mock')
        migration = None
        if parent:
            if resume:
                migration = json.loads((out / 'migration.json').read_text())
                if migration['parent'] != str(Path(parent).resolve()):
                    raise ValueError('Changed migration parent')
            else:
                migration = migrate(parent, out, source)
        cfg = config(mock=not live, legacy_extra=0 if migration is None else migration['legacy_extra_points'])
        protocol = dict(version=VERSION, source_hash=source, evaluator_version=EVALUATOR_VERSION,
            driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            reused_driver_sha256=hashlib.sha256(Path(prior.__file__).read_bytes()).hexdigest(),
            model=MODEL if live else None, provider_mode='claude_live' if live else 'offline_mock',
            config=cfg.model_dump(mode='json'), inventory_hash=digest(inventory),
            dataset_hash=DATA, background_hash=BG, migration=migration,
            screening_points=100, refinement_points=500, top_per_arm=5, rank_by='raw_q',
            max_api_calls=40, max_proposals_per_arm=20, new_policy_de_cap=9000,
            legacy_extra_points=0 if migration is None else migration['legacy_extra_points'],
            global_pvalue=None, inference_tier='approximate_recast')
        save(out / 'protocol.json', protocol)
        save(out / 'validation_summary.json', validation)
        ledger = WorkLedger(out, cfg)
        evaluator = PairedContactEvaluator(ROOT, cfg, ledger)
        if evaluator.contract['dataset_hash'] != DATA or evaluator.contract['background_hash'] != BG:
            raise ValueError('Frozen inputs changed')
        save(out / 'experiment.json', evaluator.contract)
        provider = None
        if live:
            if credential is None:
                raise ValueError('Explicit authorized credential file required')
            provider = ClaudeContactProvider(key=load_private_key(credential), allow_live=True)
            save(out / 'provider_preflight.json', provider.preflight())
        journal = ProposalJournal(out / ('claude_requests' if live else 'mock_requests'), limit=40)
        memory = {a: [] for a in ARMS}
        refinements = {a: [] for a in ARMS}
        def progress(status):
            all_rows = {a: memory[a] + refinements[a] for a in ARMS}
            return dict(status=status, completed_by_arm={a: len(memory[a]) for a in ARMS},
                refined_by_arm={a: len(refinements[a]) for a in ARMS},
                best_q_by_arm={a: max((r['best_q']['q'] for r in all_rows[a] if r.get('best_q')), default=None) for a in ARMS},
                proposal_counters=prior.proposal_counts(journal, live), physics_counters=ledger.counters(),
                source_hash=source, dataset_hash=DATA, background_hash=BG,
                inference_tier='approximate_recast', global_pvalue=None)
        def persist(path, row):
            save(path, row)
            save(out / 'receipts' / path.name, dict(round_hash=digest(row), protocol_hash=digest(protocol)))
        def read_round(path):
            row = json.loads(path.read_text())
            receipt = json.loads((out / 'receipts' / path.name).read_text())
            if receipt != dict(round_hash=digest(row), protocol_hash=digest(protocol)):
                raise RuntimeError('Changed round or protocol')
            return row
        with ParallelDEPool(ROOT, cfg, ledger, evaluator) as pool:
            for r in range(1, through_round + 1):
                for arm_idx, arm in enumerate(ARMS):
                    label = f'{arm}_{r:02d}'
                    path = out / 'rounds' / (label + '.json')
                    if path.exists():
                        row = read_round(path)
                    else:
                        if STOP:
                            break
                        if source_fingerprint(ROOT) != source:
                            raise RuntimeError('Production source changed during run')
                        ledger.assert_unchanged()
                        if migration and label == 'old9_01':
                            context = json.loads((out / 'legacy/context.json').read_text())
                            reply = json.loads((out / 'legacy/reply.json').read_text())
                            if digest(context) != migration['parent_context_hash'] or digest(reply) != migration['parent_response_hash']:
                                raise RuntimeError('Changed imported response or context')
                        else:
                            context = context_for_screen(arm, r, inventory, memory[arm], out, evaluator.contract, cfg)
                            save(out / 'contexts' / (label + '.json'), context)
                            ident = dict(label=label, context_hash=digest(context), protocol_hash=digest(protocol))
                            reply = journal.request(ident, lambda: provider.propose(context, response_schema()) if live else mock_response(context))
                        row = screen(context, reply, cfg, ledger, evaluator, pool, (r - 1) * 2 + arm_idx + 1)
                        persist(path, row)
                    memory[arm].append(row)
                    write_json(out / 'progress.json', progress('screening'))
                    print(json.dumps(dict(stage='screen', arm=arm, round=r, evaluations=row['evaluations'],
                        q=(row.get('best_q') or {}).get('q'), status=row['status'])), flush=True)
                    if row.get('provider_failure'):
                        request_stop()
                if STOP:
                    break
            screened = all(len(memory[a]) == 20 for a in ARMS)
            selected = top_five(memory) if screened else {a: [] for a in ARMS}
            if screened:
                save(out / 'refinement_selection.json', {a: [dict(candidate_id=r['candidate_id'],
                    screening_q=r['best_q']['q'], screening_row_hash=digest(r)) for r in selected[a]] for a in ARMS})
                refine_cfg = config(mock=not live, refinement=True, legacy_extra=protocol['legacy_extra_points'])
                for ai, arm in enumerate(ARMS):
                    for rank, parent_row in enumerate(selected[arm], 1):
                        path = out / 'refinements' / f'{arm}_refine_{rank:02d}.json'
                        if path.exists():
                            row = read_round(path)
                        else:
                            if STOP:
                                break
                            if source_fingerprint(ROOT) != source:
                                raise RuntimeError('Production source changed during refinement')
                            ledger.assert_unchanged()
                            item = refinement_item(parent_row, rank)
                            started = time.monotonic()
                            index = 41 + ai * 5 + rank - 1
                            result = optimize(item, refine_cfg, ledger, evaluator, index, parallel=pool)
                            row = dict(result, **point_bests(ledger, index, result['evaluations']),
                                stage='refine', arm=arm, parent=parent_row['candidate_id'],
                                screening_q=parent_row['best_q']['q'], seconds=time.monotonic() - started,
                                additional_api_calls=0)
                            persist(path, row)
                        refinements[arm].append(row)
                        write_json(out / 'progress.json', progress('refining'))
                        print(json.dumps(dict(stage='refine', arm=arm, rank=rank, evaluations=row['evaluations'],
                            q=(row.get('best_q') or {}).get('q'))), flush=True)
                    if STOP:
                        break
        complete = screened and all(len(refinements[a]) == len(selected[a]) for a in ARMS)
        summary = progress('completed' if complete else 'paused_at_boundary')
        summary['best_by_arm'] = {a: max((r['best_q'] for r in memory[a] + refinements[a]
            if r.get('best_q')), key=lambda b: b['q'], default=None) for a in ARMS}
        if complete and live:
            summary['winner_checks'] = {a: prior.check_winner(out, a, b, cfg) if b else None
                                       for a, b in summary['best_by_arm'].items()}
        write_json(out / 'progress.json', summary)
        if complete:
            save(out / 'summary.json', summary)
        return summary


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--parent-run', type=Path)
    p.add_argument('--credential-file', type=Path)
    p.add_argument('--allow-live-api', action='store_true')
    p.add_argument('--resume', action='store_true')
    p.add_argument('--through-round', type=int, default=20)
    a = p.parse_args()
    signal.signal(signal.SIGUSR1, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    summary = run(a.output.resolve(), a.inventory.resolve(), live=a.allow_live_api,
        credential=a.credential_file, parent=a.parent_run, resume=a.resume, through_round=a.through_round)
    print(json.dumps({k: summary[k] for k in ('status', 'completed_by_arm', 'refined_by_arm', 'proposal_counters')}), flush=True)


if __name__ == '__main__':
    main()

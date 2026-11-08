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
import copy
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
from dm_discovery.fit_feedback import latest_feedback
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import run_lock, write_json

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'contact-screen100-top5-context2'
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


def encoded_bytes(value):
    return len(json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':')).encode())


def compact_context(c, inventory):
    """Remove duplicate history, never the current full-bin diagnostic arrays."""
    c = copy.deepcopy(c)
    catalog = sorted(inventory, key=lambda x: x['id'])
    indices = {x['id']: i for i, x in enumerate(catalog)}
    c['memory_tensor_catalog'] = [dict(id=x['id'], tensor=x['tensor'], old_name=x['old_name']) for x in catalog]
    c['memory_encoding'] = dict(selected='Pairs [memory_tensor_catalog index, polynomial degree]. Initial coefficients remain in full artifacts; fitted best cards are kept when within budget.',
        failures='Typed summaries; repeated cards/witnesses are hashed. All original failure diagnostics remain in immutable round files.',
        feedback='Latest valid fit: all bin arrays preserved at the existing declared precision. Repeated historical summaries are hashed.',
        shared='Any *_shared_ref indexes memory_shared, restoring the original field exactly. Shared records are deduplicated, not omitted.')
    shared = []
    shared_index = {}
    def intern(obj, field):
        if field not in obj:
            return
        value = obj.pop(field)
        key = digest(value)
        if key not in shared_index:
            shared_index[key] = len(shared)
            shared.append(value)
        obj[field + '_shared_ref'] = shared_index[key]
    for row in c['memory']:
        row['selected'] = [[indices[s['tensor_id']], s['degree']] for s in row.get('selected', [])]
        for failure in row.get('failures', []):
            intern(failure, 'complexity')
            if 'card' in failure:
                failure['card_hash'] = digest(failure.pop('card'))
            if encoded_bytes(failure) > 3000:
                original = copy.deepcopy(failure)
                detail = failure.get('failure') or {}
                failure.clear()
                failure.update({k: original[k] for k in ('status', 'reason', 'failure_class', 'optimizer_action') if k in original})
                failure['failure'] = {k: detail[k] for k in ('stage', 'code', 'reason') if k in detail}
                failure['full_diagnostic_hash'] = digest(original)
        best = row.get('best')
        if best:
            intern(best, 'complexity')
            intern(best, 'population')
            if 'fit_feedback_summary' in best:
                best['fit_feedback_summary_hash'] = digest(best.pop('fit_feedback_summary'))
            gate = best.get('unitarity_summary')
            if gate:
                intern(gate, 'channels')
            if gate and 'witness' in gate:
                gate['witness_hash'] = digest(gate.pop('witness'))
    c['memory_shared'] = shared
    # Keep complete cards for best/latest fits whenever possible. The original
    # builder's fallback already records hashes; we perform the final check only
    # AFTER every wrapper field and the encoding dictionary have been added.
    if encoded_bytes(c) > 290000:
        for row in c['memory']:
            best = row.get('best') or {}
            if 'card' in best:
                card = best.pop('card')
                best['card_hash'] = digest(card)
                best['fitted_mass_GeV'] = card.get('mass_GeV')
                best['fitted_delta_keV'] = card.get('delta_keV')
        c['memory_cards_omitted_for_byte_budget'] = True
    if encoded_bytes(c) > 295000:
        raise ValueError('Essential bounded context exceeds budget before provider reservation')
    return c


def context_for_screen(arm, r, inventory, memory, out, contract, cfg):
    # Build the fixed grammar without asking the old builder to fit an already
    # oversized history. Project its exact documented memory fields ourselves.
    c = make_context(arm, r, inventory, [], out, contract)
    scored = [i for i, row in enumerate(memory) if row.get('best')]
    keep = set(scored[-1:])
    if scored:
        keep.add(max(scored, key=lambda i: memory[i]['best']['q']))
    from dm_discovery.unified_agent import failure_memory
    view = []
    for i, row in enumerate(memory):
        v = {k: copy.deepcopy(row[k]) for k in ('round', 'candidate_id', 'family', 'selected', 'branch',
            'evaluations', 'outcome_counts', 'validation_error', 'provider_failure') if k in row}
        if row.get('best'):
            v['best'] = copy.deepcopy(compact(row['best']))
            if i not in keep and 'card' in v['best']:
                v['best']['card_hash'] = digest(v['best'].pop('card'))
        v['failures'] = copy.deepcopy(failure_memory(row.get('failures', []), limit=3))
        view.append(v)
    c.update(memory=view, memory_hash=digest(memory), fit_diagnostics=latest_feedback(memory, out) if memory else None)
    c['version'] = VERSION
    c['grammar']['instructions'] = c['grammar']['instructions'].replace('500-point DE', '100-point screening DE')
    c['optimizer'].update(max_points=cfg.de_population * (cfg.de_generations + 1),
                          population=cfg.de_population, generations=cfg.de_generations)
    c['refinement_policy'] = dict(top_per_arm=5, ranking='raw_q', additional_points=500,
        new_api_calls=0, initialization='screening raw-q best; all original coordinate bounds retained')
    return compact_context(c, inventory)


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


def recover_checkpoint(checkpoint, out, source):
    """Preserve all reservations, acknowledge only a proved pre-transport error."""
    checkpoint = Path(checkpoint).resolve()
    with run_lock(checkpoint):
        protocol = json.loads((checkpoint / 'protocol.json').read_text())
        progress = json.loads((checkpoint / 'progress.json').read_text())
        original_driver = Path(__file__).with_name('contact_two_stage_20261023.py')
        if progress['status'] != 'paused_at_boundary':
            raise ValueError('Recovery requires a paused checkpoint')
        if (protocol['source_hash'], protocol['dataset_hash'], protocol['background_hash'], protocol['model']) != (source, DATA, BG, MODEL):
            raise ValueError('Recovery physics/data/provider mismatch')
        if protocol['driver_sha256'] != hashlib.sha256(original_driver.read_bytes()).hexdigest():
            raise ValueError('Recovery requires the inspected original coordinator')
        from dm_discovery.unified_schema import UnifiedConfig
        ledger = WorkLedger(checkpoint, UnifiedConfig.model_validate(protocol['config']))
        if ledger.counters()['unresolved']:
            raise ValueError('Unknown physical work requires separate recovery')
        journal = ProposalJournal(checkpoint / 'claude_requests')
        counts = journal.counters()
        if counts['unknown_reservations']:
            raise ValueError('Unknown API reservations cannot be automatically retried')
        acknowledged = {}
        proofs = []
        for f in sorted((checkpoint / 'rounds').glob('*.json')):
            row = json.loads(f.read_text())
            receipt = json.loads((checkpoint / 'receipts' / f.name).read_text())
            if receipt != dict(round_hash=digest(row), protocol_hash=digest(protocol)):
                raise ValueError('Changed checkpoint round receipt')
            if not row.get('provider_failure'):
                continue
            context = json.loads((checkpoint / 'contexts' / f.name).read_text())
            identity = dict(label=f.stem, context_hash=digest(context), protocol_hash=digest(protocol))
            wrapped = json.loads((checkpoint / 'claude_requests' / (digest(identity) + '.result.json')).read_text())
            if wrapped['identity_hash'] != digest(identity) or wrapped['reply_hash'] != digest(wrapped['reply']):
                raise ValueError('Changed failed provider result')
            reply = wrapped['reply']
            if reply.get('provider_failure', {}).get('code') != 'adapter_exception' or encoded_bytes(context) <= 300000:
                raise ValueError('Failure is not the known pre-transport context overflow')
            calls = []
            def fake_transport(*args):
                calls.append(True)
                return {}
            dummy = 'diagnostic-placeholder-not-a-credential'
            if dummy in json.dumps(context):
                raise ValueError('Unexpected fixture collision')
            provider = ClaudeContactProvider(key=dummy, transport=fake_transport)
            try:
                provider.propose(context, response_schema())
            except ValueError as exc:
                if str(exc) != 'Context budget exceeded' or calls:
                    raise ValueError('Pre-transport proof failed') from None
            else:
                raise ValueError('Pre-transport proof failed')
            acknowledged[f.stem] = digest(row)
            proofs.append(dict(label=f.stem, encoded_context_bytes=encoded_bytes(context), transport_calls=0,
                response_hash=wrapped['reply_hash'], action='Keep failed slot; do not retry or refund reservation'))
        if not acknowledged:
            raise ValueError('No verified context overflow to acknowledge')
        manifest = dict(checkpoint=str(checkpoint), checkpoint_protocol_hash=digest(protocol),
            checkpoint_journal_tip=ledger.rows[-1]['hash'], carried_api_reservations=counts['reserved_api_calls'],
            acknowledged_failures=acknowledged, proofs=proofs)
        for name in ('work', 'claude_requests', 'rounds', 'receipts', 'contexts', 'legacy', 'refinements'):
            if (checkpoint / name).is_dir():
                shutil.copytree(checkpoint / name, out / name)
        for name in ('work.jsonl', 'migration.json'):
            if (checkpoint / name).exists():
                shutil.copy2(checkpoint / name, out / name)
        save(out / 'recovery/parent_protocol.json', protocol)
        save(out / 'recovery/parent_progress.json', progress)
        save(out / 'context_recovery.json', manifest)
        return manifest


def acknowledged_failure(recovery, label, row):
    return bool(recovery and recovery['acknowledged_failures'].get(label) == digest(row))


def run(out, inventory_path, *, live=False, credential=None, parent=None, resume=False, through_round=20, recover_from=None):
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
        recovery = None
        if recover_from:
            if not live:
                raise ValueError('A live checkpoint cannot be relabeled as mock')
            if resume:
                recovery = json.loads((out / 'context_recovery.json').read_text())
                if recovery['checkpoint'] != str(Path(recover_from).resolve()):
                    raise ValueError('Changed recovery checkpoint')
            else:
                recovery = recover_checkpoint(recover_from, out, source)
        elif (out / 'context_recovery.json').exists():
            raise ValueError('Recovery checkpoint argument required on resume')
        if recovery and (out / 'migration.json').exists() and not parent:
            raise ValueError('Original legacy parent argument required for carried work accounting')
        if parent and not live:
            raise ValueError('Live legacy work cannot be imported as mock')
        migration = None
        if parent:
            if resume or recovery:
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
            dataset_hash=DATA, background_hash=BG, migration=migration, context_recovery=recovery,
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
                computed_by_arm={a: sum(r.get('status') == 'completed_candidate' for r in memory[a]) for a in ARMS},
                scored_by_arm={a: sum(bool(r.get('best_q')) for r in memory[a]) for a in ARMS},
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
            allowed = {digest(protocol)}
            if recovery:
                allowed.add(recovery['checkpoint_protocol_hash'])
            if receipt.get('round_hash') != digest(row) or receipt.get('protocol_hash') not in allowed:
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
                    if row.get('provider_failure') and not acknowledged_failure(recovery, label, row):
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
    p.add_argument('--recover-from', type=Path)
    p.add_argument('--credential-file', type=Path)
    p.add_argument('--allow-live-api', action='store_true')
    p.add_argument('--resume', action='store_true')
    p.add_argument('--through-round', type=int, default=20)
    a = p.parse_args()
    signal.signal(signal.SIGUSR1, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    summary = run(a.output.resolve(), a.inventory.resolve(), live=a.allow_live_api,
        credential=a.credential_file, parent=a.parent_run, resume=a.resume,
        through_round=a.through_round, recover_from=a.recover_from)
    print(json.dumps({k: summary[k] for k in ('status', 'completed_by_arm', 'refined_by_arm', 'proposal_counters')}), flush=True)


if __name__ == '__main__':
    main()

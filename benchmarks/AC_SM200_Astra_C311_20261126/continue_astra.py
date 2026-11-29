"""Start the authorized C262 from an independently verified C261 checkpoint."""
from contextlib import contextmanager
import gc
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from unittest.mock import patch

import diagnostic_columns
import focused_history
from resume_focused import verify_focus
import warm_start as warm
from phase_budget import START, END, LIMIT, PARENT_POINTS, budget_scope, from_parent
from phase_history import copy_history
from dm_discovery import joint_context
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json

m, js = warm.migration, warm.js
VERSION = 'Astra-C261-plus50-v1'
AUTH_SHA = '8fe8fec24b74d38462ff24846b358e86c7e06e4f1babddb318dce3dc24dd4c6f'


def scheduler(parent, auth):
    path = parent.parent / 'maintenance/recovery_c241_v2/submission.json'
    owner = m.load(path)
    job = str(owner['job_id'])
    if (m.sha(path) != auth['parent_submission_sha256'] or job != auth['parent_job']
            or owner['target'] != str(parent) or owner['model'] != warm.MODEL):
        raise ValueError('Terminal Astra owner differs')
    def query(*args):
        return subprocess.check_output(list(args), text=True, timeout=40).splitlines()
    accounting = query('sacct', '-nP', '-j', job, '--format=JobIDRaw,State,ExitCode')
    if any(j + '|COMPLETED|0:0' not in accounting for j in (job, job + '.batch')):
        raise ValueError('C261 owner or batch step is not cleanly terminal')
    for row in query('squeue', '-h', '-u', str(os.getuid()), '-o', '%i|%j'):
        jid, name = row.split('|', 1)
        if jid != os.environ.get('SLURM_JOB_ID'):
            details = ' '.join(query('scontrol', 'show', 'job', '-o', jid))
            if (jid == job or name.startswith('AImplitude-C-SM200') or str(parent.parent) in details
                    or auth['target'].split('/')[0] in details):
                raise ValueError('Another Astra campaign allocation is present: ' + jid)
    return accounting


def ensure_boundary(parent, auth):
    for rel, expected in auth['parent_files'].items():
        if m.sha(parent / rel) != expected:
            raise ValueError('Changed parent evidence: ' + rel)
    for path in [parent / n for n in ('STOP', 'STOP.json', 'STOP_AFTER_ROUND', 'boundary_pause.json', m.CLAIM)] + [
            parent.parent / n for n in ('STOP_AC.json', 'STOP_CONTEXT_C.json')]:
        if path.exists():
            raise ValueError('Inspect the existing marker or claim: ' + str(path))
    for folder in ('rounds', 'contexts', 'points', 'provider_transport'):
        if any(int(p.name[:4]) >= START for p in (parent / folder).glob('[0-9][0-9][0-9][0-9].*')):
            raise ValueError('Unexpected future ' + folder + ' artifact')
    summary = m.load(parent / 'summary.json')
    if ((summary['status'], summary['stop_reason'], summary['rounds_completed'], summary['point_evaluations'],
            summary['api_calls_reserved'], summary['unresolved_work']) !=
            ('completed', 'requested_rounds', START-1, PARENT_POINTS, START-1, 0)
            or summary['reserved_work'] != auth['terminal_counts']):
        raise ValueError('Expected the closed C261 terminal totals')
    old = m.load(parent / 'contract.json')
    if summary['contract'] != old or old['provider'] != warm.AstraProvider.provider_id:
        raise ValueError('Parent terminal contract differs')
    prep = m.load(parent / 'astra_preparation.json')
    old_auth = parent.parent / 'maintenance/run/authorization.json'
    grand = Path(prep['parent'])
    if (prep['status'] != 'prepared' or prep['target'] != str(parent)
            or m.sha(old_auth) != auth['original_astra_authorization_sha256'] or prep['authorization'] != m.load(old_auth)
            or grand != parent.parent.parent / prep['authorization']['parent']
            or m.load(grand / m.CLAIM) != dict(version=warm.VERSION, target=str(parent), receipt_hash=digest(prep))
            or prep['child_contract_hash'] != digest(old)):
        raise ValueError('Inherited migration or parent claim differs')
    return old


def check_transports(parent, ledger):
    for entry in ledger.reserved.values():
        if entry['kind'] != 'provider' or entry['identity']['round'] < 232:
            continue
        n = entry['identity']['round']
        prefix = parent / 'provider_transport' / f'{n:04d}'
        req, wire, receipt = (m.load(prefix.with_suffix('.' + s + '.json')) for s in ('request', 'wire', 'receipt'))
        stored = m.load(ledger.result_path('provider', entry['key']))['value']
        if (req['round'] != n or req['model'] != warm.MODEL or wire['model'] != warm.MODEL or receipt['model'] != warm.MODEL
                or digest(m.load(parent / 'contexts' / f'{n:04d}.json')) != req['context_hash']
                or entry['identity']['context'] != req['context_hash'] or digest(req['context']) != req['wire_hash']
                or any(receipt[k] != req[k] for k in ('round','context_hash','wire_hash','request_hash','schema_hash'))
                or not wire['response_id'] or wire['response_id'] != receipt['response_id']
                or wire['response_id'] != stored['response_id']):
            raise ValueError('Changed Astra provider evidence in C' + str(n))
        if 'text' in stored and receipt.get('expanded_hash') != digest(stored['text']):
            raise ValueError('Changed expanded Astra response in C' + str(n))


@contextmanager
def focused(gate=None):
    with diagnostic_columns.presentation(), warm.feedback.feedback_session():
        original = joint_context.bounded_context
        def build(base, history, points, diagnostics, cfg, budget_status=None):
            ctx = original(focused_history.focus_context(base, history), history, points, diagnostics, cfg, budget_status)
            if gate:
                gate(ctx, history, points, budget_status)
            return ctx
        with patch.object(joint_context, 'bounded_context', build):
            yield


def wire_proof(ctx, history, diagnostics, cfg):
    if (ctx['round'] != START or len(history) != START-1 or not ctx['memory_selection']['diagnostic_complete']
            or ctx['memory_selection']['original_history_hash'] != digest(history)):
        raise ValueError('C262 offline fixture lacks the complete C261 lineage')
    amp = m.fixture_revisit(warm.agent_structure.mock_proposal(ctx), ctx, history, cfg)
    native = warm.sm_competition.envelope_schema(warm.c_agent_transport.wire_schema(ctx))
    sample = warm.sm_sonnet_transport.encode(warm.sm_competition.wrap(
        ctx, warm.named_base_from_vector(warm.encode_proposal(amp))), native)
    sent = []
    def transport(payload, _key, _timeout):
        sent.append(payload)
        return dict(id='offline_C262', model=warm.MODEL, status='completed',
                    usage=dict(input_tokens=0, output_tokens=0, total_tokens=0),
                    output=[dict(type='message', content=[dict(type='output_text', text=json.dumps(sample))])])
    provider = warm.AstraProvider('offline-C262-fixture', transport=transport, lookup=lambda _: dict(id=warm.MODEL))
    response = provider.propose(ctx, warm.sm_competition.envelope_schema(warm.agent_structure.response_schema()))
    if response.get('provider_failure') or response.get('format_error') or len(sent) != 1:
        raise ValueError('C262 offline Astra proposal failed: ' + str(response.get('format_error')))
    _, restored = warm.sm_competition.unwrap(json.loads(response['text']), ctx)
    if restored != amp or len(restored['points']) != cfg.agent_points:
        raise ValueError('C262 offline candidate changed in transport')
    seen = {r['structure_id'] for r in history if r.get('points_ref')}
    proposal, selection = warm.agent_structure.resolve(restored, ctx, cfg, seen)
    js.validate_proposal(proposal, selection, cfg, seen)
    wire = json.loads(sent[0]['input'])
    decoded = diagnostic_columns.unpack(wire['fit_diagnostics'])
    if joint_context.encoded(decoded) != joint_context.encoded(diagnostics):
        raise ValueError('Incomplete C262 diagnostic bins on the actual Astra wire')
    proof = dict(round=START, context_hash=digest(ctx), wire_hash=digest(wire),
                 input_bytes=len(sent[0]['input'].encode()),
                 input_with_instructions_bytes=len((sent[0]['instructions'] + sent[0]['input']).encode()),
                 verified_dm_rows=len(restored['points']), selected_history_points=len(ctx['parameter_memory']),
                 bins=sum(len(s['expected']) for s in decoded['samples']))
    focus = verify_focus(ctx, history, proof)
    return dict(**proof, history_hash=digest(history), diagnostics_hash=digest(diagnostics),
                selected_rounds=focus['selection']['selected_rows'], archive_rounds=len(history),
                paid_requests=0, physics_points=0)


def offline_context(root, out, old, cfg, inventory, history, ledger):
    points = js.read_points(history, out, {})
    diagnostics = js.latest_feedback(history, out, cfg.search_metric)
    budget = dict(provider_used=ledger._counts['provider'], provider_limit=cfg.api_budget,
                  points_used=ledger._counts['point']+ledger._counts['de'], points_limit=cfg.point_budget)
    with focused():
        base = warm.feedback.context_factory(root, out.parent, 'C')(cfg, START, inventory, history, out, old['experiment'])
        ctx = joint_context.bounded_context(base, history, points, diagnostics, cfg, budget)
        proof = wire_proof(ctx, history, diagnostics, cfg)
    return dict(**proof, verified_point_memory_rows=len(points), budget=budget)


def science_check(root, parent, old, auth):
    cold = m.load(parent / 'parent_contract.json')
    checks = root / m.load(root / 'logs/ac_sm200_preparation.json')['checks']
    _, inventory = m.scientific_inputs(root, cold, checks / 'matching', checks / 'poles')
    fields = ('experiment', 'source_hash', 'inventory_hash', 'pole_certificate_hash', 'evaluator_version', 'global_pvalue')
    actual = dict(source_hash=old['source_hash'], evaluator_version=old['evaluator_version'],
                  inference_tier=old['experiment']['inference_tier'], dataset_hash=old['experiment']['dataset_hash'],
                  global_pvalue=old['global_pvalue'])
    if actual != auth['science'] or any(cold[k] != old[k] for k in fields):
        raise ValueError('Scientific identity mismatch across generations')
    return checks, inventory


def prepare(root, parent, target, stage, auth):
    accounting = scheduler(parent, auth)
    old = ensure_boundary(parent, auth)
    checks, inventory = science_check(root, parent, old, auth)
    cfg = from_parent(old['config'])
    old_cfg = warm.JointConfig.model_validate(old['config'])
    history = m.rows_in(parent)
    if len(history) != START-1 or warm.original.fault(history[-1], parent):
        raise ValueError('Unresolved or incomplete last round')
    warm.report('C261_parent_verification_started', parent_job=auth['parent_job'])
    ledger = warm.ParentLedger(parent, js.runtime_config(old_cfg, True), recent_rounds=3)
    warm.check_providers(ledger, history, m.load(parent / 'continuation_authorization.json'))
    check_transports(parent, ledger)
    if ledger.rows[-1]['hash'] != auth['journal_tail'] or ledger._counts != auth['terminal_counts']:
        raise ValueError('C261 journal tail or totals differ')
    warm.report('C261_parent_ledger_verified', **ledger.verification_report)
    proof = offline_context(root, parent, old, cfg, inventory, history, ledger)
    write_json(stage / 'parent_C262_context.json', proof, exclusive=True)
    warm.report('C262_parent_fixture_passed', **proof)
    checkpoint = m.checkpoint_files(parent)
    target.mkdir()
    with run_lock(target):
        stamps, count = copy_history(parent, target, warm.report)
        contract = json.loads(json.dumps(old))
        contract.update(config=cfg.model_dump(mode='json'), runtime=js.runtime_config(cfg, True).model_dump(mode='json'))
        contract['protocol'].update(proposals_per_arm=END, physical_point_limit_per_arm=LIMIT,
            continuation_version=VERSION, phase_authorization=auth, stage_manifest_sha256=m.sha(stage / 'manifest.json'),
            memory_lineage=dict(parent=str(parent), parent_contract_hash=digest(old), history_hash=digest(history),
                                parent_journal_tail=auth['journal_tail']))
        write_json(target / 'contract.json', contract, exclusive=True)
        warm.c250.clone_cache(ledger, target, cfg, True, stamps)
        del stamps
        before = warm.advance_checkpoint(target, root, cfg, ledger, history)
        actual = offline_context(root, target, contract, cfg, inventory, m.rows_in(target), ledger)
        if actual != proof or m.sha(target/'work.jsonl') != m.sha(parent/'work.jsonl'):
            raise ValueError('Independent C262 memory, wire or journal does not match the parent')
        if m.checkpoint_files(parent) != checkpoint or any(m.sha(target/'lineage'/n) != h for n,h in checkpoint.items()):
            raise ValueError('C261 checkpoint changed during preparation')
        receipt = dict(version=VERSION, parent=str(parent), target=str(target), job=os.environ['SLURM_JOB_ID'],
                       status='prepared', authorization_sha256=AUTH_SHA, parent_accounting=accounting,
                       terminal_counts=ledger._counts, journal_tail=auth['journal_tail'], checked_ledger=ledger.verification_report,
                       archived_files=count, copy_index_sha256=m.sha(target/'lineage/copied_sha256.jsonl'),
                       parent_checkpoint=checkpoint, parent_state_hash=before, starting_checkpoint=m.checkpoint_files(target),
                       child_contract_sha256=m.sha(target/'contract.json'), actual_C262=actual,
                       new_paid_requests=0, new_physics_points=0)
        scheduler(parent, auth)
        write_json(target/'astra_c311_preparation.json', receipt, exclusive=True)
        write_json(parent/m.CLAIM, dict(version=VERSION, target=str(target), receipt_hash=digest(receipt)), exclusive=True)
    return cfg, contract, checks, receipt


def main(root, stage):
    if m.sha(stage/'authorization.json') != AUTH_SHA:
        raise ValueError('C311 authorization changed')
    auth = m.load(stage/'authorization.json')
    parent, target = (root.parent / auth[n] for n in ('parent','target'))
    owner = m.load(target.parent/'submission.json')
    if (stage != target.parent/'maintenance/continuation' or owner['job_id'] != os.environ['SLURM_JOB_ID']
            or owner['target'] != str(target) or owner['manifest_sha256'] != m.sha(stage/'manifest.json')
            or owner['authorization_sha256'] != AUTH_SHA or target.exists()):
        raise ValueError('Unexpected C311 owner, stage, or previously started child')
    stop = [False]
    def pause(*_):
        stop[0] = True
    for sig in (signal.SIGUSR1, signal.SIGTERM):
        signal.signal(sig, pause)
    with run_lock(parent), budget_scope():
        cfg, contract, checks, receipt = prepare(root, parent, target, stage, auth)
        gc.collect()
        if stop[0]:
            raise RuntimeError('Allocation pause before generation; preserved prepared child')
        if (m.load(parent/m.CLAIM) != dict(version=VERSION, target=str(target), receipt_hash=digest(receipt))
                or receipt['starting_checkpoint'] != m.checkpoint_files(target)
                or receipt['child_contract_sha256'] != m.sha(target/'contract.json')):
            raise ValueError('Prepared boundary changed before startup')
        def gate(ctx, history, points, budget):
            n = ctx['round']
            if not START <= n <= END or len(history) != n-1 or budget['provider_used'] != n-1:
                raise ValueError('Outside authorized Astra round boundary')
            if n == START:
                expected = receipt['actual_C262']
                if (digest(ctx) != expected['context_hash'] or digest(history) != expected['history_hash']
                        or budget != expected['budget'] or len(points) != expected['verified_point_memory_rows']):
                    raise ValueError('Live C262 context diverges from both offline fixtures')
                write_json(stage/'verified_live_C262_input.json', expected, exclusive=True)
                warm.report('C262_live_input_verified', context_hash=digest(ctx), archived_rounds=len(history))
        provider = warm.AstraProvider(warm.application_key(), allow_live=True, audit_dir=target/'provider_transport')
        provider.preflight()
        try:
            with warm.c250.policy_scope(m.load(target/'continuation_authorization.json'), target), focused(gate):
                summary = js.run(root, cfg, target, provider=provider, inventory=checks/'matching',
                    pole_certificate=checks/'poles', physical=True, allow_live=True, resume=True,
                    protocol=contract['protocol'], context_factory=warm.feedback.context_factory(root, target.parent, 'C', stop))
        except (warm.original.APause, warm.original.CPause) as exc:
            write_json(target/'boundary_pause.json', dict(status='paused', job=owner['job_id'],
                round=m.rows_in(target)[-1]['round'], reason=type(exc).__name__), exclusive=True)
            return 75
        last = m.rows_in(target)[-1]
        fault = warm.original.fault(last, target)
        if fault or summary['status'] == 'blocked':
            warm.original.mark_fault(target.parent, 'C', fault or dict(kind='blocked_run'), last['round'])
            return 2
        warm.report('astra_C311_driver_finished', status=summary['status'], rounds=summary['rounds_completed'],
                    points=summary['point_evaluations'], stop_reason=summary['stop_reason'])
        return 0 if summary['status']=='completed' else 75


if __name__ == '__main__':
    raise SystemExit(main(*(Path(v).resolve() for v in sys.argv[1:])))

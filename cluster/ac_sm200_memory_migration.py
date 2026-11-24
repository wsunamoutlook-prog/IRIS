"""Versioned, budget-preserving SM200 warm continuation. Never submits a job.

inspect works on partial exports and reports their limits. prepare requires a
complete stopped parent, all known paid outcomes, the original scientific
identity, full journal/result verification and a safe SQLite boundary. It
copies evidence and creates a NEW contract; it cannot extend any budget.
"""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

from dm_discovery import EVALUATOR_VERSION, joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json
from cluster import ac_sm200_feedback_v2 as feedback

VERSION = 'AC-SM200-memory-migration-1'
RECEIPT = 'memory_migration.json'
CLAIM = 'memory_continuation_claim.json'
DRIVERS = ('ac_sm200_feedback_v2.py', 'ac_sm200_memory_migration.py', 'ac_sm200_feedback_v2_runner.py',
           'verify_ac_sm200_feedback_v2.py')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def driver_manifest(root):
    return {f'cluster/{name}': sha(Path(root)/'cluster'/name) for name in DRIVERS}


def load(path):
    return json.loads(Path(path).read_text())


def verify_feedback_certificate(root, path):
    if path is None:
        raise ValueError('Run the offline feedback release verification before a physical migration')
    path = Path(path).resolve()
    record = load(path)
    from cluster.verify_ac_sm200_feedback_v2 import TESTS, environment
    if (record.get('version') != feedback.VERSION or record.get('status') != 'passed'
            or record.get('environment') != environment()
            or record.get('source_hash') != js.source_fingerprint(root)
            or record.get('evaluator_version') != EVALUATOR_VERSION
            or record.get('driver_manifest') != driver_manifest(root)
            or record.get('failed') != 0 or record.get('skipped') != 0 or not record.get('tests')):
        raise ValueError('Feedback release identity/test result changed; verify in this deployment environment')
    if record['tests_sha256'] != {p:sha(Path(root)/p) for p in TESTS}:
        raise ValueError('Feedback regression suite changed')
    for name, expected in record['evidence_sha256'].items():
        p = path.parent/name
        if p.resolve().parent != path.parent or sha(p) != expected:
            raise ValueError('Release test evidence changed')
    return dict(path=str(path), sha256=sha(path), driver_manifest=record['driver_manifest'])


def rows_in(parent):
    paths = sorted((Path(parent)/'rounds').glob('*.json'))
    rows = [load(p) for p in paths]
    if [r['round'] for r in rows] != list(range(1, len(rows)+1)):
        raise ValueError('Noncontiguous historical rounds')
    if [p.name for p in paths] != [f'{r["round"]:04d}.json' for r in rows]:
        raise ValueError('Round filenames disagree with contents')
    return rows


def inspect(parent):
    parent = Path(parent).resolve()
    old, history = load(parent/'contract.json'), rows_in(parent)
    cfg = JointConfig.model_validate(old['config'])
    blockers = []
    unknown = [r['round'] for r in history if r.get('provider_failure')
               and r['provider_failure'].get('outcome_unknown', True)]
    if unknown:
        blockers.append('unknown_provider_outcome:' + ','.join(map(str, unknown)))
    if len(history) >= min(cfg.rounds, cfg.api_budget):
        blockers.append('original_proposal_budget_exhausted')
    attempted = sum(r.get('evaluations', 0) for r in history)
    if attempted >= cfg.point_budget:
        blockers.append('original_point_budget_exhausted')
    missing = [name for name in ('work.jsonl', 'work', 'checkpoints.sqlite') if not (parent/name).exists()]
    if missing:
        blockers.append('partial_export_missing:' + ','.join(missing))
    markers = [p for p in [parent/'STOP', parent/'STOP.json', parent.parent/'STOP_AC.json',
                          parent.parent/f'STOP_CONTEXT_{cfg.arm}.json'] if p.exists()]
    if markers:
        blockers.append('unresolved_stop_marker')
    return dict(version=VERSION, inspected_utc=datetime.now(timezone.utc).isoformat(), parent=str(parent),
        arm=cfg.arm, closed_records=len(history), completed_round_points=attempted,
        unknown_provider_rounds=unknown, original_caps=dict(proposals=cfg.api_budget, rounds=cfg.rounds, points=cfg.point_budget),
        history_hash=digest(history), contract_hash=digest(old), source_hash=old['source_hash'],
        evaluator_version=old['evaluator_version'], experiment=old['experiment'],
        stop_evidence=[dict(path=str(p), sha256=sha(p)) for p in markers],
        reusable_evidence='Recorded histories may be read; full migration additionally requires complete original artifacts.',
        status='blocked' if blockers else 'requires_full_verification', blockers=blockers,
        live_ready=False, queries_to_cluster=0, real_api_calls=0, physical_scores=0)


def scheduler_check(parent, arm):
    """Run on the cluster. Fail closed on unavailable accounting or pending jobs."""
    parent = Path(parent).resolve()
    submission = load(parent.parent/'submission.json')
    job = str(submission['jobs'][arm]['job_id'])
    if not job.isdecimal():
        raise ValueError('Invalid parent job ID')
    def command(args):
        return subprocess.run(args, check=True, capture_output=True, text=True, timeout=30).stdout
    accounting = command(['sacct', '-n', '-P', '-j', job, '--format=JobIDRaw,State,ExitCode'])
    lines = [s.split('|') for s in accounting.splitlines() if s.startswith(job+'|')]
    terminal = {'COMPLETED', 'FAILED', 'CANCELLED', 'TIMEOUT', 'OUT_OF_MEMORY', 'NODE_FAIL', 'PREEMPTED'}
    if len(lines) != 1 or lines[0][1].split()[0] not in terminal:
        raise ValueError('Parent Slurm allocation is not confirmed terminal')
    queued = command(['squeue', '-h', '-u', str(os.getuid()), '-o', '%i|%j'])
    for line in queued.splitlines():
        jid, name = line.split('|', 1)
        if jid == os.environ.get('SLURM_JOB_ID'):
            continue  # preparation allocation; the parent still must be terminal
        detail = command(['scontrol', 'show', 'job', '-o', jid])
        if str(parent.parent) in detail or name.startswith(f'AImplitude-{arm}-SM200'):
            raise ValueError('Active or queued duplicate/parent campaign allocation: '+jid)
    return dict(checked_utc=datetime.now(timezone.utc).isoformat(), parent_job=job,
                accounting=accounting, active_jobs_checked=queued, status='terminal_no_duplicate')


def scientific_inputs(root, old, inventory=None, poles=None):
    """Identity checks use the same evaluator, matching and physical gates as run."""
    cfg = JointConfig.model_validate(old['config'])
    if old['source_hash'] != js.source_fingerprint(root) or old['evaluator_version'] != EVALUATOR_VERSION:
        raise ValueError('Scientific source/evaluator changed; this migration cannot reuse it')
    if old.get('global_pvalue') is not None:
        raise ValueError('Unexpected inference contract')
    if old['physical']:
        from cluster.ac_sm200_20261103 import config, protocol
        from cluster.prepare_ac_sm200_20261103 import verify
        from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
        from dm_discovery.three_spin_policy import inventory as read_inventory
        from dm_discovery.three_spin_poles import load_certificate
        # The old deployment preparation is still bound to its original base.
        prepared = load(Path(root)/'logs/ac_sm200_preparation.json')
        verify(root, Path(prepared['base']))
        if cfg.model_dump(mode='json') != config(cfg.arm, cfg.workers, cfg.rounds).model_dump(mode='json'):
            raise ValueError('Unsupported physical config or budget transition')
        expected_protocol = protocol(root, cfg.arm, cfg.rounds)
        if old['protocol'] != expected_protocol:
            raise ValueError('Parent driver protocol differs from the verified original deployment')
        actual_inventory = read_inventory(inventory, old['source_hash'])
        experiment = SMCompetitionEvaluator(root, js.runtime_config(cfg, True), None).contract
        pole_hash = digest(load_certificate(poles, old['source_hash']))
        if pole_hash != old.get('pole_certificate_hash'):
            raise ValueError('Pole certificate changed')
    else:
        actual_inventory = inventory if inventory is not None else js.mock_inventory()
        experiment = js.MockEvaluator(root, js.runtime_config(cfg, False), None).contract
    if experiment != old['experiment'] or digest(actual_inventory) != old['inventory_hash']:
        raise ValueError('Dataset/background/detector/inventory identity changed')
    return cfg, actual_inventory


def checkpoint_files(parent):
    return {p.name: sha(p) for p in (Path(parent)/'checkpoints.sqlite', Path(parent)/'checkpoints.sqlite-wal') if p.exists()}


@contextmanager
def sqlite_snapshot(parent):
    """Read a private byte copy including WAL; never open the parent's database.

    SQLite readers can touch shared-memory files. Inspection therefore happens
    on a copy made under the caller's run lock, with before/after byte checks.
    """
    before = checkpoint_files(parent)
    with tempfile.TemporaryDirectory(prefix='sm200-checkpoint-') as directory:
        for name in before:
            shutil.copy2(Path(parent)/name, Path(directory)/name)
        if checkpoint_files(parent) != before or any(sha(Path(directory)/n) != h for n,h in before.items()):
            raise ValueError('Parent SQLite changed while copying; preserve and inspect')
        with closing(sqlite3.connect('file:'+str(Path(directory)/'checkpoints.sqlite')+'?mode=ro',
                                    uri=True, check_same_thread=False)) as conn:
            yield conn


def checkpoint(parent, cfg, ledger, root):
    with sqlite_snapshot(parent) as conn:
        saver = js.SqliteSaver(conn, serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
        app = js.build_graph(root, cfg, parent, [], ledger, None, None).compile(checkpointer=saver)
        return app.get_state(dict(configurable={'thread_id': 'joint_'+cfg.arm}))


def full_boundary(root, parent, old, cfg):
    history = rows_in(parent)
    ledger = js.JointLedger(parent, js.runtime_config(cfg, old['physical']))
    if not history or set(ledger.reserved) != set(ledger.completed):
        raise ValueError('Unfinished or empty work ledger; no replay or refund')
    providers = [r for r in ledger.reserved.values() if r['kind'] == 'provider']
    if sorted(p['identity']['round'] for p in providers) != list(range(1, len(history)+1)):
        raise ValueError('Provider reservations do not cover exactly the closed rounds')
    for p in providers:
        result = load(ledger.result_path('provider', p['key']))
        v = result.get('value') or {}
        failure = v.get('provider_failure')
        if result.get('status') != 'returned' or (failure and failure.get('outcome_unknown', True)):
            raise ValueError('Unknown paid provider outcome; no retry permitted')
        if old['physical'] and not failure and (not v.get('transport_attempted') or not v.get('response_received')):
            raise ValueError('Provider lacks a known completed response')
        row_failure = history[p['identity']['round']-1].get('provider_failure')
        if row_failure != failure:
            raise ValueError('Round/provider outcome mismatch')
    if ledger._counts['point'] + ledger._counts['de'] + cfg.points_per_round > cfg.point_budget:
        raise ValueError('Remaining point budget cannot fund the next batch; no extension authorized')
    state = checkpoint(parent, cfg, ledger, root)
    n = len(history)
    valid = (state.next == ('context',) and state.values.get('round') == n+1 or
             state.next in ((), ('advance',)) and state.values.get('round') == n)
    if not valid or state.values.get('memory') != history or state.values.get('provider_failure'):
        raise ValueError('SQLite is not at a verified closed round boundary')
    if any(int(p.stem) > n for p in (Path(parent)/'contexts').glob('*.json')):
        raise ValueError('An unclosed future context exists; preserve it for explicit recovery')
    if old['physical']:
        from cluster.ac_sm200_20261103 import fault
        if fault(history[-1], parent) is not None:
            raise ValueError('Last round has an unresolved fault')
    # Validate references independently of the work ledger, without computing physics.
    points = js.read_points(history, parent, {}) if cfg.arm == 'C' else []
    diagnostics = js.latest_feedback(history, parent, cfg.search_metric)
    record = dict(closed_rounds=n, next_round=n+1, history_hash=digest(history),
        journal_hash=ledger.rows[-1]['hash'], counts=dict(ledger._counts), units=dict(ledger._units),
        checkpoint_values_hash=digest(state.values), checkpoint_next=list(state.next),
        checkpoint_sha256=sha(Path(parent)/'checkpoints.sqlite'),
        checkpoint_files_sha256=checkpoint_files(parent),
        verified_points=len(points), diagnostics_hash=digest(diagnostics))
    return record, history, ledger


def offline_context(root, target, old, cfg, inventory, history, ledger):
    """Build the actual next context; serialize/validate a MOCK proposal only."""
    if old['physical']:
        factory = feedback.context_factory(root, Path(target).parent, cfg.arm)
    else:
        def factory(c, r, inv, memory, out, contract):
            ctx = js.joint_base_context(c, r, inv, memory, out, contract)
            ctx['feedback_version'] = feedback.VERSION
            return ctx
    ctx = factory(cfg, len(history)+1, inventory, history, target, old['experiment'])
    diagnostics = js.latest_feedback(history, target, cfg.search_metric)
    if cfg.arm == 'C':
        points = js.read_points(history, target, {})
        from dm_discovery import joint_context as jc
        with feedback.feedback_session():
            ctx = jc.bounded_context(ctx, history, points, diagnostics, cfg,
                dict(provider_used=ledger._counts['provider'], provider_limit=cfg.api_budget,
                     points_used=ledger._counts['point']+ledger._counts['de'], points_limit=cfg.point_budget))
    if old['physical']:
        # Actual wire schema, full bin arrays and native finite coordinates.
        from cluster.joint_sonnet import SonnetProvider, MODEL, named_base_from_vector
        from cluster.sm_sonnet_transport import encode
        from cluster.c_agent_transport import wire_schema
        from dm_discovery.agent_structure import mock_proposal, response_schema, resolve
        from dm_discovery.sm_competition import wrap, unwrap, envelope_schema
        from dm_discovery.joint_transport import encode_proposal
        amp = mock_proposal(ctx)
        # Offline fixture obeys the same revisit rule as a real paid proposal.
        # mock_proposal may select a seen structure; resolve supplies the exact
        # native structure ID, so use existing historical selection when needed.
        amp = fixture_revisit(amp, ctx, history, cfg)
        raw = wrap(ctx, named_base_from_vector(encode_proposal(amp)) if cfg.arm == 'C' else amp)
        native = envelope_schema(wire_schema(ctx) if cfg.arm == 'C' else response_schema())
        sent = []
        def transport(path, key, payload):
            sent.append(payload)
            return dict(model=MODEL, stop_reason='end_turn', usage={}, content=[dict(type='text', text=json.dumps(encode(raw, native)))])
        reply = SonnetProvider('offline-placeholder', arm=cfg.arm, sm_wire=True, sm_json_prompt=True,
                               transport=transport).propose(ctx, envelope_schema(response_schema()))
        if reply.get('format_error') or reply.get('provider_failure'):
            raise ValueError('Offline provider wire verification failed')
        _, decoded = unwrap(json.loads(reply['text']), ctx)
        if decoded != amp or len(sent) != 1:
            raise ValueError('Offline wire changed proposal')
        structures = {r['structure_id'] for r in history if r.get('points_ref')}
        native_proposal, selected_context = resolve(decoded, ctx, cfg, structures)
        js.validate_proposal(native_proposal, selected_context, cfg, structures)
        wire = json.loads(sent[0]['messages'][0]['content'])
        from dm_discovery.joint_context import unpack_diagnostics
        if feedback.encoded(unpack_diagnostics(wire['fit_diagnostics'])) != feedback.encoded(diagnostics):
            raise ValueError('Outbound bin diagnostics changed')
        wire_bytes = len(sent[0]['messages'][0]['content'].encode())
    else:
        wire_bytes = len(feedback.encoded(ctx))
    return dict(status='passed', next_round=len(history)+1, context_hash=digest(ctx), wire_bytes=wire_bytes,
                diagnostic_hash=digest(diagnostics), real_api_calls=0, physical_scores=0)


def fixture_revisit(proposal, context, history, cfg):
    """Make a protocol fixture without relaxing real exploration/revisit rules."""
    import copy
    import itertools
    from dm_discovery.novel_theory import descriptor
    def proposal_sid(raw):
        p = raw["points"][0]
        return descriptor(raw["family"], raw["branch"], p["selected"], len(p["poles"]))["structure_id"]
    raw = copy.deepcopy(proposal)
    spec = context['agent_structure']
    cell = spec['eligible_cells'][0]
    seen = set(spec['coverage'][cell['id']]['structure_ids'])
    sid = proposal_sid(raw)
    if sid not in seen:
        return raw
    if not spec['exploration'] or len(seen) == int(spec['category_universe_sizes'][cell['id']]):
        raw.update(mode='revisit', revisit_structure=sid)
        return raw
    # Exploration requires an unseen signature in this very same category.
    # Enumerate only enough legal signatures to find one; no q guides this
    # synthetic choice and none of the resulting points is physically scored.
    allowed = sorted((r for r in spec['registry'] if r['family'] == cell['family']
                      and cell['branch'] in r['pilot_branches']), key=lambda r: r['id'])
    size = cell['contact_cardinality']
    sizes = [0] if size == 'none' else [1] if size == 'single' else range(2 if size == 'multi' else 1, len(allowed) + 1)
    poles = [0] if cell['interaction_class'] == 'C' else [cell['pole_count']] if cell['pole_count'] else [1, 2]
    for k in sizes:
        for support in itertools.combinations(allowed, k):
            for degrees in itertools.product(*(range(r['max_degree'] + 1) for r in support)):
                selected = [dict(tensor_id=r['id'], degree=d) for r, d in zip(support, degrees)]
                for count in poles:
                    candidate = descriptor(cell['family'], cell['branch'], selected, count)
                    if candidate['structure_id'] in seen:
                        continue
                    from dm_discovery.three_spin_poles import mock_proposal as native_fixture
                    ctx = copy.deepcopy(context)
                    ctx['parameter_memory'] = []
                    ctx['policy'].update(family=cell['family'], branch=cell['branch'],
                        forced_support=[r['id'] for r in support], suggested_pole_count=count,
                        suggested_interaction_class=cell['interaction_class'])
                    new = native_fixture(ctx)
                    for point in new['points']:
                        for term, degree in zip(point['selected'], degrees):
                            term.update(degree=degree, proton1=.1 if degree else 0., neutron1=-.1 if degree else 0.)
                    new.update(family=cell['family'], branch=cell['branch'], relationships=[],
                        rationale='Synthetic offline recovery fixture; no evaluation or empirical search claim.')
                    if proposal_sid(new) != candidate['structure_id']:
                        raise ValueError('Fixture signature differs from enumerated category choice')
                    return new
    raise ValueError('Category claims an unseen structure but none can be constructed')


def prepare(root, parent, target, *, inventory=None, poles=None, certificate=None):
    root, parent, target = map(lambda p: Path(p).resolve(), (root, parent, target))
    if target.exists() or target.is_relative_to(parent) or parent.is_relative_to(target):
        raise ValueError('Continuation requires a new, separate target directory')
    with run_lock(parent):
        report = inspect(parent)
        if report['blockers']:
            raise ValueError('Migration blocked: '+', '.join(report['blockers']))
        if (parent/CLAIM).exists():
            raise ValueError('Parent already assigned a continuation; never duplicate it')
        old = load(parent/'contract.json')
        release = verify_feedback_certificate(root, certificate) if old['physical'] else None
        cfg, inv = scientific_inputs(root, old, inventory, poles)
        scheduler = scheduler_check(parent, cfg.arm) if old['physical'] else dict(status='synthetic_offline')
        boundary, history, ledger = full_boundary(root, parent, old, cfg)
        # Copy mutable journals and immutable results alike; no hard links, so
        # accidental child writes cannot alter the archived parent evidence.
        target.mkdir(parents=True)
        with run_lock(target):
            copied = {}
            for src in sorted(parent.rglob('*')):
                rel = src.relative_to(parent)
                if src.is_symlink():
                    raise ValueError('Symlink in parent run: '+str(rel))
                if not src.is_file() or rel.name == '.lock' or rel.parts[0].startswith('checkpoints.sqlite'):
                    continue
                dst = target/rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                copied[str(rel)] = sha(src)
                if sha(dst) != copied[str(rel)]:
                    raise ValueError('Copied evidence differs')
            raw_checkpoint = target/'parent_checkpoint_files'
            raw_checkpoint.mkdir()
            for name, expected in boundary['checkpoint_files_sha256'].items():
                shutil.copy2(parent/name, raw_checkpoint/name)
                if sha(raw_checkpoint/name) != expected:
                    raise ValueError('Checkpoint bytes changed since boundary verification')
            with sqlite_snapshot(parent) as src:
                with closing(sqlite3.connect(target/'checkpoints.sqlite')) as dst:
                    src.backup(dst)
            write_json(target/'parent_contract.json', old, exclusive=True)
            lineage = dict(version=VERSION, parent=str(parent), parent_contract_hash=digest(old), boundary=boundary)
            new = json.loads(json.dumps(old))
            new['protocol'] = dict(old.get('protocol') or {}, feedback_policy=feedback.POLICY,
                                   feedback_driver_manifest=driver_manifest(root), memory_lineage=lineage)
            write_json(target/'contract.json', new)
            child_ledger = js.JointLedger(target, js.runtime_config(cfg, old['physical']))
            before_state = checkpoint(target, cfg, child_ledger, root)
            if digest(before_state.values) != boundary['checkpoint_values_hash']:
                raise ValueError('Copied SQLite state differs')
            # Explicitly place a NEW checkpoint after advance. Never re-enter an
            # old propose/evaluate node and never reset the cumulative memory.
            with closing(sqlite3.connect(target/'checkpoints.sqlite', check_same_thread=False)) as conn:
                saver = js.SqliteSaver(conn, serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
                app = js.build_graph(root, cfg, target, [], child_ledger, None, None).compile(checkpointer=saver)
                opts = dict(configurable={'thread_id': 'joint_'+cfg.arm})
                app.update_state(opts, dict(round=len(history)+1, memory=history), as_node='advance')
                state = app.get_state(opts)
                if state.next != ('context',) or state.values['memory'] != history:
                    raise ValueError('Continuation did not land at next context')
            archived = {}
            for name in ('summary.json', 'boundary_pause.json', 'STOP_AFTER_ROUND'):
                if (target/name).exists():
                    destination = 'parent_'+name
                    if (target/destination).exists():
                        raise ValueError('Ambiguous archived boundary evidence')
                    (target/name).rename(target/destination)
                    archived[name] = destination
            preflight = offline_context(root, target, old, cfg, inv, history, child_ledger)
            if child_ledger.rows != ledger.rows or child_ledger._counts != ledger._counts:
                raise ValueError('Migration changed charged work')
            for rel, expected in copied.items():
                if sha(parent/rel) != expected:
                    raise ValueError('Parent changed during migration')
                if rel != 'contract.json' and sha(target/archived.get(rel, rel)) != expected:
                    raise ValueError('Child history changed during preflight')
            if checkpoint_files(parent) != boundary['checkpoint_files_sha256']:
                raise ValueError('Parent checkpoint changed during migration')
            # Check allocation again after potentially slow result copying.
            if old['physical']:
                scheduler = scheduler_check(parent, cfg.arm)
            record = dict(version=VERSION, status='prepared_offline', parent=str(parent), target=str(target),
                old_contract_hash=digest(old), new_contract_hash=digest(new), boundary=boundary,
                copied_sha256=copied, archived=archived, scheduler=scheduler, actual_context=preflight,
                feedback_release=release,
                checkpoint_sha256=sha(target/'checkpoints.sqlite'), budgets_unchanged=True,
                original_rows_unchanged=True, physics_cache_preserved=True, failed_calls_refunded=False,
                real_api_calls=0, physical_scores=0, job_submitted=False, automation_resumed=False)
            write_json(target/RECEIPT, record, exclusive=True)
            write_json(parent/CLAIM, dict(version=VERSION, target=str(target), receipt_hash=digest(record)), exclusive=True)
            return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['inspect', 'prepare'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--parent', type=Path, required=True)
    parser.add_argument('--target', type=Path)
    parser.add_argument('--inventory', type=Path)
    parser.add_argument('--poles', type=Path)
    parser.add_argument('--certificate', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.action == 'prepare' and args.target is None:
        parser.error('prepare requires --target')
    result = inspect(args.parent) if args.action == 'inspect' else prepare(
        args.root, args.parent, args.target, inventory=args.inventory, poles=args.poles, certificate=args.certificate)
    write_json(args.report, result, exclusive=True)
    print(json.dumps({k: result[k] for k in ('version', 'status', 'parent')}))


if __name__ == '__main__':
    main()

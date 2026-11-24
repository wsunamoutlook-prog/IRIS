"""Prepare and run the authorized independent Astra child of the completed C231 run."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import itertools
import json
import os
from pathlib import Path
import signal
import sqlite3
import sys

from astra_provider import AstraProvider, MODEL, application_key
from cluster import ac_sm200_20261103 as original
from cluster import ac_sm200_c250 as c250
from cluster import ac_sm200_feedback_v2 as feedback
from cluster import ac_sm200_memory_migration as migration
from cluster import c_agent_transport, sm_sonnet_transport
from cluster.joint_sonnet import named_base_from_vector
from cluster.recent_rounds_ledger import RecentJointLedger, fingerprint
from dm_discovery import agent_structure, joint_context, joint_search as js, sm_competition
from dm_discovery.joint_context import unpack_diagnostics
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_transport import encode_proposal
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json

VERSION = 'C231-Astra-warm-1'


def report(event, **values):
    print(json.dumps({**values, 'event':event, 'logged_utc':datetime.now(timezone.utc).isoformat()}), flush=True)


def continuation_config(contract, auth):
    old = JointConfig.model_validate(contract['config'])
    if (auth['version'] != VERSION or auth['model'] != MODEL or auth['inherit_memory'] is not True
            or (auth['parent_rounds'], auth['parent_points'], auth['new_proposals'], auth['new_point_ceiling'])
               != (231, 200000, 30, 100000)
            or (old.arm, old.api_budget, old.rounds, old.point_budget, old.points_per_round, old.agent_points)
               != ('C', 250, 250, 200000, 1000, 750)
            or (auth['explicit_points_per_dm'], auth['exploration_points_per_dm']) != (750, 250)):
        raise ValueError('Astra C231 continuation authorization or parent budget differs')
    rounds = auth['parent_rounds'] + auth['new_proposals']
    points = auth['parent_points'] + min(auth['new_point_ceiling'], auth['new_proposals']*old.points_per_round)
    return JointConfig.model_validate(dict(contract['config'], rounds=rounds, api_budget=rounds, point_budget=points))


class ParentLedger(RecentJointLedger):
    def _publish(self):
        # Reuse the parent's valid receipts without replacing its latest pointer.
        pass


def check_providers(ledger, history, old_auth):
    if set(ledger.reserved) != set(ledger.completed):
        raise ValueError('Unfinished charged work; preserve it before any new request')
    providers = [v for v in ledger.reserved.values() if v['kind'] == 'provider']
    if [v['identity']['round'] for v in providers] != list(range(1, len(history) + 1)):
        raise ValueError('Provider reservations and immutable history differ')
    for p, row in zip(providers, history, strict=True):
        path = ledger.result_path('provider', p['key'])
        wrapped = migration.load(path)
        v = wrapped.get('value') or {}
        failure = v.get('provider_failure')
        if wrapped.get('status') != 'returned' or row.get('provider_failure') != failure:
            raise ValueError('Provider and round outcomes differ')
        if failure and not c250.inherited_known_failure(row, old_auth):
            if (row['round'] != old_auth['abandoned_round'] or p['key'] != old_auth['provider_key']
                    or migration.sha(path) != old_auth['provider_result_sha256']
                    or migration.sha(ledger.out/'rounds'/f"{row['round']:04d}.json") != old_auth['failed_round_sha256']):
                raise ValueError('New or altered unknown provider outcome')
        if not failure and (v.get('transport_attempted') is not True or v.get('response_received') is not True):
            raise ValueError('Missing completed provider response')


def copy_history(parent, target):
    """Copy independent bytes; record and verify source and destination for each file."""
    lineage = target/'lineage'
    lineage.mkdir()
    stamps = {}
    count = 0
    def entries():
        for folder, dirs, files in os.walk(parent):
            directory = Path(folder)
            if directory == parent:
                # Older archive and cache remain bound to the original generation.
                dirs[:] = [s for s in dirs if s not in ('startup_integrity', 'parent_checkpoint_files')]
            if any((directory/s).is_symlink() for s in dirs):
                raise ValueError('Unexpected symlink in parent directory')
            for name in sorted(files):
                rel = (directory/name).relative_to(parent)
                if rel in (Path('.lock'), Path('checkpoints.sqlite-shm')):
                    continue
                archived = (len(rel.parts) == 1 and (name.startswith('checkpoints.sqlite') or
                            name in ('contract.json','summary.json','provider_preflight.json')))
                yield rel, (lineage if archived else target)/rel
    def copy_one(entry):
        rel, dest = entry
        source = parent/rel
        if source.is_symlink() or not source.is_file():
            raise ValueError('Unexpected parent file type')
        stamp = fingerprint(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256()
        with source.open('rb') as src, dest.open('xb') as dst:
            for block in iter(lambda: src.read(1024*1024), b''):
                h.update(block)
                dst.write(block)
        checksum = h.hexdigest()
        if fingerprint(source) != stamp or migration.sha(dest) != checksum:
            raise ValueError('History copy changed: '+str(rel))
        return str(rel), checksum, dict(parent=stamp, child=fingerprint(dest))
    with (lineage/'copied_sha256.jsonl').open('x') as log, ThreadPoolExecutor(max_workers=8) as pool:
        for chunk in itertools.batched(entries(), 256):
            for rel, sha, stamps_for_file in pool.map(copy_one, chunk):
                log.write(json.dumps([rel,sha])+chr(10))
                if rel.startswith('work/'):
                    stamps[rel] = stamps_for_file
                count += 1
                if count % 50000 == 0:
                    report('independent_history_copy', verified_files=count)
        log.flush()
        os.fsync(log.fileno())
    return stamps, count


def advance_checkpoint(target, root, cfg, ledger, history):
    archived = target/'lineage/checkpoints.sqlite'
    opts = {'configurable': {'thread_id': 'joint_C'}}
    graph = js.build_graph(root, cfg, target, [], ledger, None, None)
    with closing(sqlite3.connect(archived.as_uri()+'?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(target/'checkpoints.sqlite', check_same_thread=False)) as conn:
            source.backup(conn)
            app = graph.compile(checkpointer=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[])))
            before = app.get_state(opts)
            if (before.next or before.values.get('round') != len(history) or before.values.get('memory') != history
                    or before.values.get('provider_failure') or before.values.get('error')):
                raise ValueError('Parent SQLite and closed history do not agree')
            app.update_state(opts,dict(round=len(history)+1, memory=history, provider_failure={}, error='', response={},
                                       proposal={}, result={}, items=[], points_ref={}, sm_choice={}), as_node='advance')
            after = app.get_state(opts)
            if after.next != ('context',) or after.values['round'] != len(history)+1 or after.values['memory'] != history:
                raise ValueError('Child did not retain the exact history at the next context boundary')
    return digest(before.values)


def verify_next_context(root, target, contract, cfg, inventory, history, ledger):
    diagnostics = js.latest_feedback(history,target,cfg.search_metric)
    points = js.read_points(history,target,{})
    with feedback.feedback_session():
        base = feedback.context_factory(root,target.parent,'C')(cfg,len(history)+1,inventory,history,target,contract['experiment'])
        ctx = joint_context.bounded_context(base,history,points,diagnostics,cfg,dict(
            provider_used=ledger._counts['provider'],provider_limit=cfg.api_budget,
            points_used=ledger._counts['point']+ledger._counts['de'],points_limit=cfg.point_budget))
    amp = migration.fixture_revisit(agent_structure.mock_proposal(ctx),ctx,history,cfg)
    native = sm_competition.envelope_schema(c_agent_transport.wire_schema(ctx))
    wire = sm_sonnet_transport.encode(sm_competition.wrap(ctx,named_base_from_vector(encode_proposal(amp))),native)
    requests = []
    def local_transport(payload, _key, _timeout):
        requests.append(payload)
        return dict(id='offline_C232',model=MODEL,status='completed',usage=dict(input_tokens=0,output_tokens=0,total_tokens=0),
                    output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(wire))])])
    provider = AstraProvider('offline-fixture-only',transport=local_transport,lookup=lambda _:dict(id=MODEL))
    result = provider.propose(ctx,sm_competition.envelope_schema(agent_structure.response_schema()))
    if result.get('provider_failure') or result.get('format_error') or len(requests) != 1:
        raise ValueError('Offline Astra C232 proposal did not round-trip: '+str(result.get('format_error')))
    _, decoded = sm_competition.unwrap(json.loads(result['text']),ctx)
    if decoded != amp:
        raise ValueError('Offline Astra proposal changed in transport')
    seen = {r['structure_id'] for r in history if r.get('points_ref')}
    proposed, selected = agent_structure.resolve(decoded,ctx,cfg,seen)
    js.validate_proposal(proposed,selected,cfg,seen)
    outbound = json.loads(requests[0]['input'])
    if feedback.encoded(unpack_diagnostics(outbound['fit_diagnostics'])) != feedback.encoded(diagnostics):
        raise ValueError('Astra outbound diagnostics differ from C231')
    if ctx['memory_selection']['original_history_hash'] != digest(history):
        raise ValueError('Outbound feedback is not bound to the full original history')
    return dict(next_round=len(history)+1,context_hash=digest(ctx),memory_hash=ctx['memory_hash'],
                diagnostics_hash=digest(diagnostics),verified_points=len(points),explicit_rows=len(decoded['points']),
                input_bytes=len(requests[0]['input'].encode()),physical_scores=0,paid_requests=0)


def prepare(root, parent, target, release, auth):
    if target.exists() or (parent/migration.CLAIM).exists():
        raise ValueError('Existing child or claim; reconcile without resubmission')
    for rel,key in [('contract.json','parent_contract_sha256'),('summary.json','parent_summary_sha256'),
                    ('rounds/0231.json','last_round_sha256'),('c250_migration.json','prior_migration_sha256'),
                    ('continuation_authorization.json','prior_authorization_sha256')]:
        if migration.sha(parent/rel) != auth[key]:
            raise ValueError('Parent evidence changed: '+rel)
    old_record, old, old_auth, cold, old_cfg = c250.checked_target(root,parent)
    if c250.verified_release(root,old_record['release']['path']) != old_record['release']:
        raise ValueError('C250 verification release changed')
    if (old['source_hash']!=auth['source_hash'] or old['evaluator_version']!=auth['evaluator_version']
            or old['experiment']['dataset_hash']!=auth['dataset_hash'] or old['global_pvalue'] is not None
            or old['experiment']['inference_tier']!=auth['inference_tier']):
        raise ValueError('Science identity changed')
    if any((parent/n).exists() for n in ('STOP_AFTER_ROUND','boundary_pause.json')):
        raise ValueError('Parent has a pause requiring inspection')
    summary = migration.load(parent/'summary.json')
    if (summary['status'],summary['stop_reason'],summary['rounds_completed'],summary['point_evaluations'],
            summary['api_calls_reserved'],summary['unresolved_work']) != ('completed','point_budget',231,200000,231,0):
        raise ValueError('Expected clean point-budget terminal boundary')
    scheduler = migration.scheduler_check(parent,'C')
    if scheduler['parent_job'] != auth['parent_job'] or '9242720.batch|COMPLETED|0:0' not in scheduler['accounting'].splitlines():
        raise ValueError('Parent job and batch step must have completed')
    checks = root/migration.load(root/'logs/ac_sm200_preparation.json')['checks']
    _, inventory = migration.scientific_inputs(root,cold,checks/'matching',checks/'poles')
    if any(old[k]!=cold[k] for k in ('experiment','source_hash','inventory_hash','pole_certificate_hash','evaluator_version')):
        raise ValueError('Scientific identity changed across previous generation')
    cfg = continuation_config(old,auth)
    history = migration.rows_in(parent)
    if len(history)!=231 or any(int(p.stem)>231 for p in (parent/'contexts').glob('*.json')):
        raise ValueError('Unexpected parent round or open next context')
    report('checking_parent_ledger',rounds=len(history),points=summary['point_evaluations'])
    ledger = ParentLedger(parent,js.runtime_config(old_cfg,True),recent_rounds=3)
    check_providers(ledger,history,old_auth)
    if ledger.rows[-1]['hash'] != auth['journal_tail'] or ledger._counts['point']+ledger._counts['de'] != auth['parent_points']:
        raise ValueError('Wrong parent ledger tail or point count')
    if original.fault(history[-1],parent):
        raise ValueError('Unresolved C231 physical or provider fault')
    report('parent_ledger_verified',**ledger.verification_report)
    parent_proof = verify_next_context(root,parent,old,cfg,inventory,history,ledger)
    write_json(release/'parent_context_proof.json',parent_proof,exclusive=True)
    report('source_C232_offline_context',**parent_proof)
    checkpoint_files = migration.checkpoint_files(parent)
    target.mkdir()
    with run_lock(target):
        stamps, files = copy_history(parent,target)
        contract = json.loads(json.dumps(old))
        contract.update(config=cfg.model_dump(mode='json'),runtime=js.runtime_config(cfg,True).model_dump(mode='json'),
                        provider=AstraProvider.provider_id,transport_output_token_limit=AstraProvider.max_output_tokens)
        contract['protocol'].update(model=MODEL,proposals_per_arm=cfg.rounds,physical_point_limit_per_arm=cfg.point_budget,
             continuation_version=VERSION,provider_transition=dict(first_round=232,previous=old['provider'],new=AstraProvider.provider_id),
             phase_authorization=auth,stage_manifest_sha256=migration.sha(release/'manifest.json'),
             memory_lineage=dict(parent=str(parent),parent_contract_hash=digest(old),history_hash=digest(history),
                                 parent_journal_tail=auth['journal_tail']))
        write_json(target/'contract.json',contract,exclusive=True)
        c250.clone_cache(ledger,target,cfg,True,stamps)
        checkpoint_hash = advance_checkpoint(target,root,cfg,ledger,history)
        context = verify_next_context(root,target,contract,cfg,inventory,history,ledger)
        if context != parent_proof:
            raise ValueError('Independent child does not reproduce the parent-derived C232 context')
        if (migration.checkpoint_files(parent) != checkpoint_files
                or any(migration.sha(target/'lineage'/n) != h for n,h in checkpoint_files.items())):
            raise ValueError('Source checkpoint or archived bytes changed during preparation')
        if migration.sha(parent/'work.jsonl') != migration.sha(target/'work.jsonl'):
            raise ValueError('Copied journal differs')
        receipt = dict(version=VERSION,parent=str(parent),target=str(target),copied_files=files,
                       copy_index_sha256=migration.sha(target/'lineage/copied_sha256.jsonl'),
                       parent_history_hash=digest(history),parent_checkpoint_state_hash=checkpoint_hash,
                       parent_checkpoint_files=checkpoint_files, child_checkpoint_files=migration.checkpoint_files(target),
                       parent_journal_tail=ledger.rows[-1]['hash'],parent_ledger_validation=ledger.verification_report,
                       starting_counts=ledger._counts,authorization=auth,actual_context=context,
                       child_contract_hash=digest(contract),status='prepared',new_paid_calls=0,new_physics_points=0)
        write_json(target/'astra_preparation.json',receipt,exclusive=True)
        migration.scheduler_check(parent,'C')
        write_json(parent/migration.CLAIM,dict(version=VERSION,target=str(target),receipt_hash=digest(receipt)),exclusive=True)
    report('verified_C232',**context)
    return receipt


def prepared_for_first_live(root, parent, target, release, auth):
    proof = migration.load(target/'astra_preparation.json')
    contract = migration.load(target/'contract.json')
    claim = migration.load(parent/migration.CLAIM)
    stage_hash = migration.sha(release/'manifest.json')
    if (claim != dict(version=VERSION,target=str(target),receipt_hash=digest(proof))
            or proof['authorization'] != auth or proof['status'] != 'prepared'
            or proof['child_contract_hash'] != digest(contract) or contract['protocol']['stage_manifest_sha256'] != stage_hash
            or proof['target'] != str(target) or proof['parent'] != str(parent)
            or proof['actual_context']['next_round'] != 232 or proof['actual_context']['verified_points'] != 200000
            or proof['parent_journal_tail'] != auth['journal_tail']):
        raise ValueError('Child preparation, claim, deployment or budgets changed')
    old = migration.load(parent/'contract.json')
    cfg = continuation_config(old,auth)
    if contract['config'] != cfg.model_dump(mode='json') or contract['provider'] != AstraProvider.provider_id:
        raise ValueError('Prepared provider or budget differs')
    history = migration.rows_in(target)
    if (len(history)!=231 or digest(history)!=proof['parent_history_hash']
            or migration.sha(target/'work.jsonl') != migration.sha(parent/'work.jsonl')
            or migration.checkpoint_files(target)!=proof['child_checkpoint_files']
            or (target/'contexts/0232.json').exists() or (target/'provider_transport/0232.request.json').exists()):
        raise ValueError('Existing live work or changed parent; inspect before submission')
    checks = root/migration.load(root/'logs/ac_sm200_preparation.json')['checks']
    old_auth = migration.load(parent/'continuation_authorization.json')
    if migration.sha(parent/'continuation_authorization.json') != auth['prior_authorization_sha256']:
        raise ValueError('C197 disposition changed')
    migration.scheduler_check(parent,'C')
    return cfg,contract,old_auth,checks,proof['actual_context']['context_hash']


def main():
    action = sys.argv[1]
    if action not in ('prepare','run'):
        raise ValueError('Expected an explicit preparation or live stage')
    root,release = (Path(v).resolve() for v in sys.argv[2:])
    auth = migration.load(release/'authorization.json')
    parent, target = root.parent/auth['parent'], root.parent/auth['target']
    if release.parent.parent != target.parent or target.parent == parent.parent:
        raise ValueError('Expected the independent Astra campaign')
    stop = [False]
    def pause(*_):
        stop[0] = True
    for sig in (signal.SIGUSR1,signal.SIGTERM):
        signal.signal(sig,pause)
    with run_lock(parent):
        if action=='prepare':
            prepare(root,parent,target,release,auth)
            return 0
        with run_lock(target):
            cfg,contract,old_auth,checks,ctx_hash = prepared_for_first_live(root,parent,target,release,auth)
        if stop[0]:
            raise SystemExit('Allocation signalled during preparation; no generation requested')
        key = application_key()
        provider = AstraProvider(key,allow_live=True,audit_dir=target/'provider_transport',first_context_hash=ctx_hash)
        provider.preflight()
        try:
            with c250.policy_scope(old_auth,target), feedback.feedback_session():
                summary = js.run(root,cfg,target,provider=provider,inventory=checks/'matching',pole_certificate=checks/'poles',
                             physical=True,allow_live=True,resume=True,protocol=contract['protocol'],
                             context_factory=feedback.context_factory(root,target.parent,'C',stop))
        except (original.APause,original.CPause) as exc:
            last = migration.rows_in(target)[-1]
            write_json(target/'boundary_pause.json',dict(status='paused',job=os.environ.get('SLURM_JOB_ID'),
                       round=last['round'],reason=type(exc).__name__,at_utc=datetime.now(timezone.utc).isoformat()),exclusive=True)
            return 75
        last = migration.rows_in(target)[-1]
        fault = original.fault(last,target)
        if fault or summary['status']=='blocked':
            original.mark_fault(target.parent,'C',fault or dict(kind='blocked_run'),last['round'])
            return 2
        report('astra_driver_finished',status=summary['status'],rounds=summary['rounds_completed'],
               points=summary['point_evaluations'],stop_reason=summary['stop_reason'])
        return 0 if summary['status']=='completed' else 75


if __name__ == '__main__':
    raise SystemExit(main())

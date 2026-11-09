"""Audited continuation of the closed A93/C46 context-capacity failure."""
import copy
import json
import sqlite3
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from pathlib import Path

from dm_discovery import EVALUATOR_VERSION
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock
from cluster.ac_sm200_fence_repair import SOURCE
from cluster.ac_sm200_wrapper_continue import copy_history, boundary

VERSION = 'SM200-context-budget-continuation-1'
RECEIPT = 'context_budget_continuation.json'
EVIDENCE = 'deployment_local_evidence/context_budget_parent_boundary_20261108.json'
CALLS = {'A': 93, 'C': 46}


def check_protocol(old, new):
    from cluster.ac_sm200_20261103 import VERSION as CURRENT, CONTEXT_POLICY
    a, b = copy.deepcopy(old), copy.deepcopy(new)
    if (a.pop('deployment_protocol') != 'AC-SM200-proposal-skip-4'
            or b.pop('deployment_protocol') != CURRENT
            or b.pop('context_policy') != CONTEXT_POLICY):
        raise ValueError('Unexpected context presentation transition')
    before, after = a.pop('driver_hashes'), b.pop('driver_hashes')
    if (a != b or set(before)-set(after)
            or set(after)-set(before) != {'context_presentation.py', 'ac_sm200_context_repair.py'}
            or any(after[n] != h and n not in {'ac_sm200_20261103.py', 'a_agent_structure.py', 'c_agent_structure.py'}
                   for n, h in before.items())):
        raise ValueError('Unrelated scientific, budget or search-policy change')


def offline_context(root, base, arm, ready, ledger, history, *, source_out=None):
    """Actual full points AND latest bins, then exact native provider roundtrip."""
    from cluster.ac_sm200_20261103 import config, guarded_context
    from cluster.joint_sonnet import SonnetProvider, MODEL, named_base_from_vector
    from cluster.c_agent_transport import wire_schema as c_schema
    from cluster.sm_sonnet_transport import encode
    from cluster.context_presentation import unpack as unpack_presentation
    from dm_discovery.agent_structure import mock_proposal, response_schema
    from dm_discovery.sm_competition import wrap, envelope_schema, unwrap
    from dm_discovery.joint_context import bounded_context, unpack_diagnostics, encoded
    from dm_discovery.joint_transport import encode_proposal
    from dm_discovery.three_spin_policy import inventory
    cfg = config(arm); out = Path(source_out) if source_out is not None else base/f'run_{arm}'
    contract = json.loads((out/'contract.json').read_text())
    before = (out/'work.jsonl').read_bytes()
    ctx = guarded_context(root, base, arm)(cfg, len(history)+1,
        inventory(root/ready['checks']/'matching', SOURCE), history, out, contract['experiment'])
    points, diagnostics = [], None
    if arm == 'C':
        points = js.read_points(history, out, {})
        diagnostics = js.latest_feedback(history, out, cfg.search_metric)
        if diagnostics is None and any((r.get('best') or {}).get('fit_feedback_ref') for r in history):
            raise ValueError('Actual diagnostic evidence is missing')
        ctx = bounded_context(ctx, history, points, diagnostics, cfg,
            dict(provider_used=ledger._counts['provider'], provider_limit=cfg.api_budget,
                 points_used=ledger._counts['de']+ledger._counts['point'], points_limit=cfg.point_budget))
        if encoded(unpack_diagnostics(ctx['fit_diagnostics'])) != encoded(diagnostics):
            raise ValueError('Complete bin feedback changed')
        if ctx['memory_selection']['total_points'] != len(points):
            raise ValueError('Actual point memory was not included in preflight')
    # Scope-based table hashes remain verifiable after wire instructions are added.
    from cluster.a_history_transport import unpack as unpack_history, META as HISTORY_META
    checked = unpack_history(ctx) if arm == 'A' and HISTORY_META in ctx else ctx
    unpack_presentation(checked)
    amp = mock_proposal(ctx)
    raw = wrap(ctx, named_base_from_vector(encode_proposal(amp)) if arm == 'C' else amp)
    native = envelope_schema(c_schema(ctx) if arm == 'C' else response_schema())
    sent = []
    def transport(path, key, payload):
        sent.append(payload)
        return dict(model=MODEL, stop_reason='end_turn', usage={},
                    content=[dict(type='text', text=json.dumps(encode(raw, native)))])
    reply = SonnetProvider('offline-placeholder', arm=arm, sm_wire=True, sm_json_prompt=True,
                           transport=transport).propose(ctx, envelope_schema(response_schema()))
    if reply.get('format_error') or reply.get('provider_failure'):
        raise ValueError('Actual next-context provider roundtrip failed: '+str(reply))
    _, decoded = unwrap(json.loads(reply['text']), ctx)
    if (decoded != amp or len(sent) != 1 or 'format' in sent[0]['output_config']
            or 'tools' in sent[0] or (out/'work.jsonl').read_bytes() != before):
        raise ValueError('Preflight changed parameters, transport or charged work')
    wire = json.loads(sent[0]['messages'][0]['content'])
    unpack_presentation(wire)
    if arm == 'C':
        if encoded(unpack_diagnostics(wire['fit_diagnostics'])) != encoded(diagnostics):
            raise ValueError('Outbound diagnostic bins changed')
    return dict(status='passed', next_round=len(history)+1, context_hash=digest(ctx),
        context_bytes=len(encoded(ctx)), wire_bytes=len(sent[0]['messages'][0]['content'].encode()),
        actual_point_records=len(points), complete_diagnostic_hash=digest(diagnostics),
        diagnostic_bins=sum(len(s['expected']) for s in (diagnostics or {}).get('samples', [])),
        mock_points=len(amp['points']), real_api_calls=0, physical_scores=0,
        mandatory_bytes=(ctx.get('memory_selection') or {}).get('mandatory_bytes'),
        memory_selection=ctx.get('memory_selection'), full_actual_history=True,
        exact_contract_and_checkpoint_verified=True, startup_will_reverify_full_ledger=True)


def clone_arm(root, base, parent, arm, ready, expected):
    from cluster.ac_sm200_20261103 import config, protocol
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    from dm_discovery.three_spin_policy import inventory
    from dm_discovery.three_spin_poles import load_certificate
    root, base, parent = map(Path, (root, base, parent))
    source = parent/f'run_{arm}'; target = base/f'run_{arm}'; cfg = config(arm)
    if target.exists():raise ValueError('Target exists; inspect instead of replaying')
    with run_lock(source):
        old = json.loads((source/'contract.json').read_text())
        new_protocol = protocol(root, arm); check_protocol(old['protocol'], new_protocol)
        if (digest(old) != expected['contract_hash'] or old['source_hash'] != SOURCE
                or not old['physical'] or old['config'] != cfg.model_dump(mode='json')):
            raise ValueError('Original contract, source or budget changed')
        experiment = SMCompetitionEvaluator(root, js.runtime_config(cfg, True), None).contract
        ih = digest(inventory(root/ready['checks']/'matching', SOURCE))
        ph = digest(load_certificate(root/ready['checks']/'poles', SOURCE))
        if old['experiment'] != experiment or old['inventory_hash'] != ih:
            raise ValueError('Scientific inputs or matching inventory changed')
        ledger = js.JointLedger(source, js.runtime_config(cfg, True))
        before, history = boundary(root, source, arm, cfg, ledger)
        if (before['closed_rounds'] != CALLS[arm] or before['history_hash'] != expected['history_hash']
                or before['journal_hash'] != expected['journal_hash']
                or Counter(before['counts']) != Counter(expected['counts'])):
            raise ValueError('Not the captured closed A93/C46 boundary')
        source_probe = offline_context(root, base, arm, ready, ledger, history, source_out=source)
        for key in ('actual_point_records','complete_diagnostic_hash','diagnostic_bins'):
            if source_probe[key] != expected[key]:
                raise ValueError('Actual next-context evidence differs from captured '+key)
        print(json.dumps(dict(event='actual_source_preflight_passed',arm=arm,
            next_round=len(history)+1,wire_bytes=source_probe['wire_bytes'],
            point_records=source_probe['actual_point_records'])),flush=True)
        copies = copy_history(source, target)
        with closing(sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro', uri=True)) as src:
            with closing(sqlite3.connect(target/'checkpoints.sqlite')) as dst:src.backup(dst)
        new = copy.deepcopy(old); new.update(protocol=new_protocol, pole_certificate_hash=ph)
        js.immutable(target/'contract.before_context_budget.json', old)
        js.write_json(target/'contract.json', new)
        copied = js.JointLedger(target, js.runtime_config(cfg, True))
        after, copied_history = boundary(root, target, arm, cfg, copied)
        if after != before or copied_history != history or copied.rows != ledger.rows:
            raise ValueError('Copied history, checkpoint or charged work changed')
        for name in ('boundary_pause.json', 'STOP_AFTER_ROUND'):
            if (target/name).exists():(target/name).rename(target/(name+'.before_context_budget'))
        probe = offline_context(root, base, arm, ready, copied, history)
        if probe != source_probe:
            raise ValueError('Migrated actual context differs from verified source preflight')
        record = dict(version=VERSION, arm=arm, parent=str(source), boundary=before,
            old_contract_hash=digest(old), new_contract_hash=digest(new),
            configuration_unchanged=True, scientific_source_unchanged=True,
            experiment_unchanged=True, history_preserved=True, checkpoint_state_preserved=True,
            real_api_calls=0, physical_scores=0, failed_calls_refunded=False,
            unscored_points_replayed=False, copy_statistics=copies, actual_history_preflight=probe)
        js.immutable(target/RECEIPT, record)
        if (target/'summary.json').exists():(target/'summary.json').rename(target/'summary.before_context_budget.json')
        js.write_json(target/'summary.json', dict(status='prepared_not_started', continuation=record))
        return record


def prepare_continuation(root, base, parent):
    import subprocess
    from cluster.prepare_ac_sm200_20261103 import verify
    root, base, parent = map(Path, (root, base, parent))
    if js.source_fingerprint(root) != SOURCE or EVALUATOR_VERSION != 'deterministic-evaluator-0.30.1':
        raise ValueError('Scientific evaluator changed')
    ready = verify(root, base); evidence = json.loads((root/EVIDENCE).read_text())
    stage = json.loads((base/'context_budget_stage.json').read_text())
    if (stage['parent'] != str(parent) or stage['base'] != str(base) or stage['project'] != str(root)
            or evidence['parent'] != str(parent)):
        raise ValueError('Continuation identity differs from the captured boundary')
    stop = json.loads((parent/'STOP_AC.json').read_text())
    if digest(stop) != evidence['stop_hash'] or stop != evidence['stop']:
        raise ValueError('Parent stop cause changed')
    text = subprocess.check_output(['sacct','-X','-n','-j',','.join(stage['parent_jobs'].values()),
                                    '--format=JobID,State,ExitCode','-P'], text=True)
    states = {p[0]:p[1:] for line in text.splitlines() if len(p:=line.strip().split('|')) == 3}
    if (states.get(stage['parent_jobs']['A']) != ['FAILED','75:0']
            or states.get(stage['parent_jobs']['C']) != ['FAILED','1:0']):
        raise ValueError('Original arms are not at the investigated stopped boundary')
    with ProcessPoolExecutor(max_workers=2) as pool:
        pending = {a:pool.submit(clone_arm, root, base, parent, a, ready, evidence['arms'][a]) for a in ('A','C')}
        records = {a:f.result() for a,f in pending.items()}
    js.immutable(base/'continuation_prepared.json', dict(status='passed', version=VERSION,
        project=str(root), base=str(base), parent=str(parent), arms=records,
        preparation_hash=digest(ready), source_hash=SOURCE, parent_evidence_hash=digest(evidence),
        real_api_calls=0, physical_scores=0,
        actual_history_preflight={a:r['actual_history_preflight'] for a,r in records.items()}))
    return records


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root','base','parent'):parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare_continuation(args.root,args.base,args.parent),indent=2),flush=True)

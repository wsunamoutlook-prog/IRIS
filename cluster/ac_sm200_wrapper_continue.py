"""Continue closed SM200 arms after only the lossless JSON framing extension."""
import copy
import json
import os
import shutil
import sqlite3
from contextlib import closing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from dm_discovery import EVALUATOR_VERSION
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock
from cluster.ac_sm200_fence_repair import SOURCE

VERSION = 'SM200-bare-wrapper-continuation-1'
RECEIPT = 'bare_wrapper_continuation.json'


def check_protocol(old, new):
    a, b = copy.deepcopy(old), copy.deepcopy(new)
    before, after = a.pop('driver_hashes'), b.pop('driver_hashes')
    if (a != b or set(before) != set(after)
            or any(before[n] != after[n] for n in before if n != 'sm_prompt_json.py')
            or before['sm_prompt_json.py'] == after['sm_prompt_json.py']):
        raise ValueError('Only the JSON framing driver may change')


def copy_history(source, target):
    """Link immutable work results; copy journals, contracts and other files."""
    source, target = Path(source), Path(target)
    stats = dict(linked_immutable_results=0, copied_files=0)
    def transfer(src, dst):
        p = Path(src)
        if p.is_symlink():
            raise ValueError('Unexpected symlink in historical output')
        parts = p.relative_to(source).parts
        if len(parts) == 3 and parts[0] == 'work' and p.suffix == '.json':
            os.link(p, dst)
            stats['linked_immutable_results'] += 1
        else:
            shutil.copy2(p, dst)
            stats['copied_files'] += 1
        return dst
    shutil.copytree(source, target, copy_function=transfer,
                    ignore=shutil.ignore_patterns('.lock', 'checkpoints.sqlite*'))
    return stats


def boundary(root, out, arm, cfg, ledger):
    rows = [json.loads(p.read_text()) for p in sorted((out/'rounds').glob('*.json'))]
    with closing(sqlite3.connect('file:'+str(out/'checkpoints.sqlite')+'?mode=ro',
                                uri=True, check_same_thread=False)) as conn:
        saver = js.SqliteSaver(conn, serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
        app = js.build_graph(root, cfg, out, [], ledger, None, None).compile(checkpointer=saver)
        state = app.get_state(dict(configurable={'thread_id':'joint_'+arm}))
    n = len(rows)
    if (not n or n >= cfg.api_budget or state.next != ('context',)
            or state.values.get('round') != n+1 or state.values.get('memory') != rows
            or state.values.get('provider_failure')
            or set(ledger.reserved) != set(ledger.completed)):
        raise ValueError('Expected an intact closed boundary with remaining budget')
    providers = [r for r in ledger.reserved.values() if r['kind'] == 'provider']
    if sorted(p['identity']['round'] for p in providers) != list(range(1, n+1)):
        raise ValueError('Incomplete or repeated provider history')
    from cluster.ac_sm200_20261103 import fault
    if fault(rows[-1], out) is not None:
        raise ValueError('A diagnosed fault remains at the boundary')
    latest = next(p for p in providers if p['identity']['round'] == n)
    result = json.loads(ledger.result_path('provider', latest['key']).read_text())
    value = result.get('value', {})
    if (result.get('status') != 'returned' or value.get('provider_failure')
            or not value.get('transport_attempted') or not value.get('response_received')):
        raise ValueError('Latest provider outcome is not a known completed response')
    return dict(closed_rounds=n, next_round=n+1, history_hash=digest(rows),
                counts=dict(ledger._counts), journal_hash=ledger.rows[-1]['hash'],
                last_round_hash=digest(rows[-1])), rows


def offline_context(root, base, arm, ready, ledger, history):
    """Use the already verified ledger; startup itself will verify it again.

    No NoCallProvider run or second ledger load is needed here: clone_arm has
    checked the exact scientific contract and SQLite boundary. This checks the
    actual next context, wire schema and native roundtrip without a live call.
    """
    from cluster.ac_sm200_20261103 import config, guarded_context
    from cluster.joint_sonnet import SonnetProvider, MODEL, named_base_from_vector
    from cluster.c_agent_transport import wire_schema as c_schema
    from cluster.sm_sonnet_transport import encode
    from dm_discovery.agent_structure import mock_proposal, response_schema
    from dm_discovery.sm_competition import wrap, envelope_schema, unwrap
    from dm_discovery.joint_context import bounded_context
    from dm_discovery.joint_transport import encode_proposal
    from dm_discovery.three_spin_policy import inventory
    cfg = config(arm);out = base/f'run_{arm}'
    old_journal = (out/'work.jsonl').read_bytes()
    contract = json.loads((out/'contract.json').read_text())
    ctx = guarded_context(root, base, arm)(cfg, len(history)+1,
        inventory(root/ready['checks']/'matching', SOURCE), history, out, contract['experiment'])
    if arm == 'C':
        ctx = bounded_context(ctx, history, [], None, cfg,
            dict(provider_used=ledger._counts['provider'], provider_limit=cfg.api_budget,
                 points_used=ledger._counts['de']+ledger._counts['point'], points_limit=cfg.point_budget))
    amp = mock_proposal(ctx)
    raw = wrap(ctx, named_base_from_vector(encode_proposal(amp)) if arm == 'C' else amp)
    native = envelope_schema(c_schema(ctx) if arm == 'C' else response_schema())
    sent = []
    def transport(path, key, payload):
        sent.append(payload)
        text = '<invoke name="note"></invoke>\n'+json.dumps(encode(raw, native))
        return dict(model=MODEL, stop_reason='end_turn', usage={}, content=[dict(type='text', text=text)])
    reply = SonnetProvider('offline-placeholder', arm=arm, sm_wire=True, sm_json_prompt=True,
                           transport=transport).propose(ctx, envelope_schema(response_schema()))
    if reply.get('format_error') or reply.get('provider_failure'):
        raise ValueError('Actual-history wrapper roundtrip failed')
    _, decoded = unwrap(json.loads(reply['text']), ctx)
    if (decoded != amp or len(sent) != 1 or 'format' in sent[0]['output_config']
            or 'tools' in sent[0] or old_journal != (out/'work.jsonl').read_bytes()):
        raise ValueError('Offline preflight changed values, transport or charged work')
    return dict(status='passed', next_round=len(history)+1, context_hash=digest(ctx),
        mock_points=len(amp['points']), real_api_calls=0, physical_scores=0,
        exact_contract_and_checkpoint_verified=True, startup_will_reverify_full_ledger=True)


def clone_arm(root, base, parent, arm, ready):
    from cluster.ac_sm200_20261103 import config, protocol
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    from dm_discovery.three_spin_policy import inventory
    from dm_discovery.three_spin_poles import load_certificate
    root, base, parent = map(Path, (root, base, parent))
    source = parent/f'run_{arm}';target = base/f'run_{arm}';cfg = config(arm)
    if target.exists():
        raise ValueError('Target exists; inspect rather than replay')
    with run_lock(source):
        pause = json.loads((source/'boundary_pause.json').read_text())
        if pause.get('status') != 'paused_at_round_boundary':
            raise ValueError('Expected the requested graceful boundary pause')
        old = json.loads((source/'contract.json').read_text())
        new_protocol = protocol(root, arm);check_protocol(old['protocol'], new_protocol)
        if (old['source_hash'] != SOURCE or not old['physical']
                or old['config'] != cfg.model_dump(mode='json')):
            raise ValueError('Scientific source or authorized config changed')
        experiment = SMCompetitionEvaluator(root, js.runtime_config(cfg, True), None).contract
        ih = digest(inventory(root/ready['checks']/'matching', SOURCE))
        ph = digest(load_certificate(root/ready['checks']/'poles', SOURCE))
        if old['experiment'] != experiment or old['inventory_hash'] != ih:
            raise ValueError('Scientific inputs or matching changed')
        ledger = js.JointLedger(source, js.runtime_config(cfg, True))
        before, history = boundary(root, source, arm, cfg, ledger)
        copied_files = copy_history(source, target)
        with closing(sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro', uri=True)) as src:
            with closing(sqlite3.connect(target/'checkpoints.sqlite')) as dst:
                src.backup(dst)
        new = copy.deepcopy(old);new.update(protocol=new_protocol, pole_certificate_hash=ph)
        js.immutable(target/'contract.before_bare_wrapper.json', old)
        js.write_json(target/'contract.json', new)
        copied = js.JointLedger(target, js.runtime_config(cfg, True))
        after, copied_history = boundary(root, target, arm, cfg, copied)
        if after != before or copied_history != history or copied.rows != ledger.rows:
            raise ValueError('Copied history, checkpoint or charged work changed')
        for name in ('boundary_pause.json', 'STOP_AFTER_ROUND'):
            if (target/name).exists():(target/name).rename(target/(name+'.before_bare_wrapper'))
        probe = offline_context(root, base, arm, ready, copied, history)
        record = dict(version=VERSION, arm=arm, parent=str(source), boundary=before,
            old_contract_hash=digest(old), new_contract_hash=digest(new),
            configuration_unchanged=True, scientific_source_unchanged=True,
            experiment_unchanged=True, history_preserved=True, checkpoint_state_preserved=True,
            real_api_calls=0, physical_scores=0, failed_calls_refunded=False,
            unscored_points_replayed=False, copy_statistics=copied_files,
            actual_history_preflight=probe)
        js.immutable(target/RECEIPT, record)
        if (target/'summary.json').exists():
            (target/'summary.json').rename(target/'summary.before_bare_wrapper.json')
        js.write_json(target/'summary.json', dict(status='prepared_not_started', continuation=record))
        return record


def prepare_continuation(root, base, parent):
    import subprocess
    from cluster.prepare_ac_sm200_20261103 import verify
    root, base, parent = map(Path, (root, base, parent))
    if js.source_fingerprint(root) != SOURCE or EVALUATOR_VERSION != 'deterministic-evaluator-0.30.1':
        raise ValueError('Scientific evaluator changed')
    ready = verify(root, base)
    stage = json.loads((base/'wrapper_fix_stage.json').read_text())
    if stage['parent'] != str(parent) or stage['base'] != str(base) or stage['project'] != str(root):
        raise ValueError('Unapproved continuation identity')
    jobs = stage['parent_jobs']
    text = subprocess.check_output(['sacct','-X','-n','-j',','.join(jobs.values()),
                                    '--format=JobID,State,ExitCode','-P'], text=True)
    states = {p[0]:p[1:] for line in text.splitlines() if len(p:=line.strip().split('|')) == 3}
    if any(states.get(j) != ['FAILED','75:0'] for j in jobs.values()):
        raise ValueError('Both original arms must have completed their graceful pauses')
    if (parent/'STOP_AC.json').exists():
        raise ValueError('A new parent fault needs diagnosis before continuation')
    with ProcessPoolExecutor(max_workers=2) as pool:
        pending = {a:pool.submit(clone_arm, root, base, parent, a, ready) for a in ('A','C')}
        records = {a:f.result() for a,f in pending.items()}
    js.immutable(base/'continuation_prepared.json', dict(status='passed', version=VERSION,
        project=str(root), base=str(base), parent=str(parent), arms=records,
        preparation_hash=digest(ready), source_hash=SOURCE, real_api_calls=0, physical_scores=0,
        actual_history_preflight={a:r['actual_history_preflight'] for a,r in records.items()}))
    return records


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root','base','parent'):parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare_continuation(args.root, args.base, args.parent), indent=2), flush=True)

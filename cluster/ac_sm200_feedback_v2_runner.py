"""Resume an explicitly prepared feedback-v2 child; never submit or reset work."""
import argparse
import json
import os
from pathlib import Path
import signal

from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock
from cluster import ac_sm200_feedback_v2 as feedback
from cluster.ac_sm200_memory_migration import (load, sha, driver_manifest, inspect,
    scientific_inputs, full_boundary, scheduler_check, verify_feedback_certificate, checkpoint_files, RECEIPT, CLAIM, VERSION)


def checked_target(root, target):
    target = Path(target).resolve()
    receipt, contract = load(target/RECEIPT), load(target/'contract.json')
    parent = Path(receipt['parent'])
    if receipt['version'] != VERSION or receipt['status'] != 'prepared_offline' or receipt['target'] != str(target):
        raise ValueError('Unverified continuation receipt')
    claim = load(parent/CLAIM)
    if claim != dict(version=VERSION, target=str(target), receipt_hash=digest(receipt)):
        raise ValueError('Parent continuation ownership differs')
    if digest(contract) != receipt['new_contract_hash']:
        raise ValueError('Prepared contract changed')
    protocol = contract['protocol']
    if protocol['feedback_policy'] != feedback.POLICY or protocol['feedback_driver_manifest'] != driver_manifest(root):
        raise ValueError('Feedback implementation or policy differs from preparation')
    if checkpoint_files(parent) != receipt['boundary']['checkpoint_files_sha256']:
        raise ValueError('Archived parent checkpoint changed after migration')
    for rel, h in receipt['copied_sha256'].items():
        if sha(parent/rel) != h:
            raise ValueError('Parent evidence changed: '+rel)
        child_path = target/receipt['archived'].get(rel, rel)
        if rel == 'contract.json':
            continue
        if rel in ('work.jsonl', 'graph_trace.jsonl'):
            # A later allocation may have appended valid new work. The parent
            # prefix must remain exact; full_boundary verifies the entire chain.
            with child_path.open('rb') as f:
                if f.read((parent/rel).stat().st_size) != (parent/rel).read_bytes():
                    raise ValueError('Charged parent journal prefix changed')
        elif sha(child_path) != h:
            raise ValueError('Inherited immutable evidence changed: '+rel)
    return receipt, contract


def resume(root, target, *, provider, inventory=None, poles=None, allow_live=False,
           pause_after_round=False, stop=None):
    root, target = Path(root).resolve(), Path(target).resolve()
    receipt = load(target/RECEIPT)
    # Keeping the parent lock for this coordinator's lifetime also prevents an
    # accidental old-driver restart while its child consumes remaining budget.
    with run_lock(Path(receipt['parent'])):
        receipt, contract = checked_target(root, target)
        cfg = JointConfig.model_validate(contract['config'])
        old = load(target/'parent_contract.json')
        scientific_inputs(root, old, inventory, poles)
        if inspect(target)['blockers']:
            raise ValueError('Child has a stop, unknown outcome or exhausted budget')
        full_boundary(root, target, contract, cfg)
        physical = contract['physical']
        if physical:
            if not allow_live or getattr(provider, 'offline', False):
                raise ValueError('Physical continuation requires explicit live opt-in')
            release = receipt['feedback_release']
            if verify_feedback_certificate(root, release['path']) != release:
                raise ValueError('Release verification changed after migration')
            scheduler_check(Path(receipt['parent']), cfg.arm)
            factory = feedback.context_factory(root, target.parent, cfg.arm, stop)
        else:
            if not getattr(provider, 'offline', False):
                raise ValueError('Synthetic migration forbids live provider')
            def factory(c, r, inv, memory, out, experiment):
                ctx = js.joint_base_context(c, r, inv, memory, out, experiment)
                ctx['feedback_version'] = feedback.VERSION
                return ctx
        with feedback.feedback_session():
            return js.run(root, cfg, target, inventory=inventory, physical=physical,
                provider=provider, allow_live=allow_live, resume=True,
                pole_certificate=poles, pause_after_round=pause_after_round,
                context_factory=factory, protocol=contract['protocol'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'target', 'inventory', 'poles'):
        parser.add_argument('--'+key, type=Path, required=True)
    parser.add_argument('--allow-live', action='store_true')
    parser.add_argument('--key-env', default='ANTHROPIC_API_KEY')
    args = parser.parse_args()
    if not args.allow_live:
        parser.error('Explicit --allow-live required; preparation never starts compute')
    # No private-key files are read and no credentials are printed. The cluster
    # job owner supplies an environment variable using their existing workflow.
    checked_target(args.root, args.target)
    key = os.environ.get(args.key_env)
    if not key:
        raise SystemExit('Provider environment variable is missing')
    from cluster.joint_sonnet import SonnetProvider
    arm = load(args.target/'contract.json')['config']['arm']
    stop = [False]
    def pause(*_):
        stop[0] = True
    for sig in (signal.SIGUSR1, signal.SIGTERM):
        signal.signal(sig, pause)
    provider = SonnetProvider(key, arm=arm, allow_live=True,
        audit_dir=args.target/'provider_transport', sm_wire=True, sm_json_prompt=True)
    from cluster.ac_sm200_20261103 import GuardPause, APause, CPause, mark_fault, fault
    try:
        summary = resume(args.root, args.target, provider=provider, inventory=args.inventory,
            poles=args.poles, allow_live=True, stop=stop)
        last = sorted((args.target/'rounds').glob('*.json'))[-1]
        why = fault(load(last), args.target)
        if summary['status'] == 'blocked' or why:
            mark_fault(args.target.parent, arm, why or dict(kind='blocked_run'), load(last)['round'])
            return 2
        print(json.dumps({k: summary[k] for k in ('status', 'rounds_completed', 'stop_reason')}))
        return 0 if summary['status'] == 'completed' else 75
    except (GuardPause, APause, CPause) as exc:
        from dm_discovery.storage import write_json
        write_json(args.target/'boundary_pause.json', dict(status='paused_at_round_boundary', reason=str(exc), budget_preserved=True))
        return 75


if __name__ == '__main__':
    raise SystemExit(main())

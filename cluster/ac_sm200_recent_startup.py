"""Explicit resume-only operational overlay for recent-round result checks.

This does not submit jobs, remove stop/pause markers, load another campaign,
or change the frozen production driver, physics contract or budgets.
"""
import argparse
import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from dm_discovery import joint_search as js
from dm_discovery.storage import run_lock, write_json
from cluster.recent_rounds_ledger import RecentJointLedger, VERSION, file_sha


@contextmanager
def recent_ledger_scope(*, expected_out=None, recent_rounds=3, force_full=False,
                        verified_recovery=None):
    original = js.JointLedger
    def ledger(out, config):
        if expected_out is not None and Path(out).resolve() != Path(expected_out).resolve():
            raise ValueError('Recent startup was authorized for a different output')
        result = RecentJointLedger(out, config, recent_rounds=recent_rounds,
            force_full=force_full, verified_recovery=verified_recovery)
        record = dict(result.verification_report,
            operational_overlay={Path(__file__).name:file_sha(__file__),
                'recent_rounds_ledger.py':file_sha(sys.modules[RecentJointLedger.__module__].__file__)})
        path = Path(out)/'startup_integrity'
        path.mkdir(exist_ok=True)
        if path.is_symlink():
            raise RuntimeError('Verification directory must not be a symlink')
        write_json(path/('invocation_'+str(time.time_ns())+'.json'), record, exclusive=True)
        print(json.dumps(dict(event='startup_result_verification_complete', **record)), flush=True)
        return result
    js.JointLedger = ledger
    try:
        yield
    finally:
        js.JointLedger = original


def checked_resume_target(base):
    """Completed A/pilot searches and fresh searches are outside this adapter."""
    base = Path(base)
    out = base/'run_C'
    if not (out/'contract.json').is_file() or not (out/'checkpoints.sqlite').is_file():
        raise ValueError('Existing C contract and checkpoint are required')
    for name in ('STOP_AC.json', 'STOP_CONTEXT_C.json'):
        if (base/name).exists():
            raise ValueError('Diagnose and repair the recorded stop before resuming')
    rows = sorted((out/'rounds').glob('*.json'))
    if not rows or len(rows) >= 200:
        raise ValueError('Only an unfinished authorized C search can resume')
    summary = out/'summary.json'
    if summary.exists() and json.loads(summary.read_text()).get('status') == 'completed':
        raise ValueError('The C search is already complete')
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--resume', action='store_true', required=True)
    parser.add_argument('--recent-rounds', type=int, choices=(1, 3), default=3)
    parser.add_argument('--force-full', action='store_true')
    parser.add_argument('--verified-recovery', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--inspect-only', action='store_true')
    mode.add_argument('--allow-live', action='store_true')
    args = parser.parse_args(argv)
    out = checked_resume_target(args.base)
    from cluster import ac_sm200_20261103 as driver
    from cluster.prepare_ac_sm200_20261103 import verify
    verify(args.root, args.base)
    with recent_ledger_scope(expected_out=out, recent_rounds=args.recent_rounds,
            force_full=args.force_full, verified_recovery=args.verified_recovery):
        if args.inspect_only:
            from cluster.ac_sm200_wrapper_continue import boundary
            with run_lock(out):
                cfg = driver.config('C')
                ledger = js.JointLedger(out, js.runtime_config(cfg, True))
                checked, _ = boundary(args.root, out, 'C', cfg, ledger)
                print(json.dumps(dict(status='passed', mode='inspect_only', version=VERSION,
                    boundary=checked, real_api_calls=0, physical_scores=0)), flush=True)
            return 0
        if (out/'boundary_pause.json').exists():
            raise ValueError('Verify and archive the safe pause before live continuation')
        old_argv = sys.argv
        sys.argv = [str(__file__), '--root', str(args.root), '--base', str(args.base),
                    '--arm', 'C', '--resume', '--allow-live']
        try:
            # Original main retains preparation checks, scientific contracts,
            # run lock, paid-call rules, checkpoint resume and signal handling.
            return driver.main()
        finally:
            sys.argv = old_argv


if __name__ == '__main__':
    raise SystemExit(main())

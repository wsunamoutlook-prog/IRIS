"""Bounded round-boundary driver for a single, persistent unified campaign.

This module does not change proposals, physics, reward or the run contract.
Exit 75 permits a new scheduler allocation; 76 is an explicit operator/signal
stop. API errors, invalid input streaks and unknown work do not auto-retry.
"""
import argparse
import fcntl
import json
import signal
import time
from pathlib import Path

from .storage import write_json
from .unified_agent import run, CampaignSession
from .unified_schema import UnifiedConfig


def validation_streak(memory):
    count = 0
    for row in reversed(memory):
        if not row.get('validation_error') or row.get('provider_failure') or row.get('construction_failure'):
            break
        count += 1
    return count


def drive(root, config, output, *, rounds_this_job=50, max_seconds=72000,
          allow_live=False, stop_requested=lambda: False, runner=run,
          clock=time.monotonic, run_options=None):
    if not 1 <= rounds_this_job <= 500 or max_seconds <= 0:
        raise ValueError('Positive bounded round/time limits required')
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    started = clock()
    completed_here = 0
    last = None
    # Separate from the evaluator's .lock so concurrent drivers cannot alternate
    # paid rounds while each one individually respects the evaluator lock.
    with output.with_name(output.name + '.driver.lock').open('a') as lock, CampaignSession(**(run_options or {})) as session:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if runner is run:runner=session.run
        while True:
            if stop_requested() or (output / 'STOP_AFTER_ROUND').exists():
                reason, code = 'operator_or_scheduler_stop', 76
                break
            if completed_here >= rounds_this_job or clock() - started >= max_seconds:
                reason, code = 'allocation_boundary', 75
                break
            saved = output / 'summary.json'
            if saved.exists():
                old = json.loads(saved.read_text())
                if validation_streak(old.get('memory', [])) >= 3:
                    reason, code = 'three_consecutive_invalid_proposals', 2
                    last = old
                    break
                before = old.get('rounds_completed', 0)
            else:
                before = 0
            # A fresh run still requires a nonexistent output directory. Driver
            # metadata lives beside it and cannot masquerade as a run contract.
            kwargs = dict(resume=(output / 'contract.json').exists(),
                          allow_live=allow_live, pause_after_round=True)
            last = runner(root, config, output, **kwargs)
            after = last.get('rounds_completed', 0)
            completed_here += max(0, after - before)
            print(json.dumps(dict(status=last['status'], rounds_completed=after,
                scored_candidates=last.get('scored_candidates', 0),
                counters=last.get('counters', {})), allow_nan=False), flush=True)
            if last['status'] == 'completed':
                reason, code = 'campaign_completed', 0
                break
            if last['status'] != 'paused':
                reason, code = 'campaign_blocked', 2
                break
            if after <= before:
                reason, code = 'no_round_progress', 2
                break
            if validation_streak(last.get('memory', [])) >= 3:
                reason, code = 'three_consecutive_invalid_proposals', 2
                break
        report = dict(reason=reason, exit_code=code, completed_this_job=completed_here,
                      rounds_completed=(last or {}).get('rounds_completed'),
                      elapsed_seconds=clock() - started)
        write_json(output.with_name(output.name + '.job_progress.json'), report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--rounds-this-job', type=int, default=50)
    parser.add_argument('--max-seconds', type=float, default=72000)
    parser.add_argument('--allow-live-api', action='store_true')
    args = parser.parse_args(argv)
    config = UnifiedConfig.model_validate_json(Path(args.config).read_text())
    stop = [False]
    def request_stop(signum, frame):
        stop[0] = True
    signal.signal(signal.SIGUSR1, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    result = drive(Path(args.root), config, Path(args.output),
        rounds_this_job=args.rounds_this_job, max_seconds=args.max_seconds,
        allow_live=args.allow_live_api, stop_requested=lambda: stop[0])
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())

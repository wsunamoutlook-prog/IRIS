"""Allocation-local controller: use the existing round-boundary stop marker.

No proposal, scientific config, checkpoint, result or API credential is edited.
The target context exists only after that round has passed the driver's stop
check, so setting the marker then lets that round finish and prevents the next.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import time


def emit(event, **fields):
    print(json.dumps(dict(event=event, utc=datetime.datetime.now(
        datetime.timezone.utc).isoformat(), **fields)), flush=True)


def identity(pid, output):
    try:
        proc = Path('/proc') / str(pid)
        stat = (proc / 'stat').read_text().rsplit(')', 1)[1].split()
        cmd = (proc / 'cmdline').read_bytes().split(b'\0')
        if stat[0] == 'Z' or b'dm_discovery.unified_campaign' not in cmd:
            return None
        if os.fsencode(str(output)) not in cmd:
            return None
        return stat[19]
    except (FileNotFoundError, ProcessLookupError):
        return None


def target_context(output, target):
    path = output / 'contexts' / ('round_%d.json' % target)
    if not path.exists():
        return None
    try:
        raw = path.read_bytes()
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None  # The context writer may still be finishing its write.
    if data.get('round') != target:
        raise ValueError('Target context round mismatch')
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--target', type=int, required=True)
    parser.add_argument('--pid', type=int, required=True)
    parser.add_argument('--job-id', required=True)
    parser.add_argument('--max-seconds', type=int, default=259200)
    args = parser.parse_args()
    if not 1 <= args.target <= 500 or args.max_seconds <= 0:
        raise ValueError('Invalid finite stop budget')
    if os.environ.get('SLURM_JOB_ID') != args.job_id:
        raise ValueError('Controller must run inside the intended allocation')
    token = identity(args.pid, args.output)
    if token is None:
        raise RuntimeError('Expected campaign process is absent')
    marker = args.output / 'STOP_AFTER_ROUND'
    deadline = time.monotonic() + args.max_seconds
    emit('armed', job_id=args.job_id, pid=args.pid, target=args.target,
         current_round=json.loads((args.output / 'summary.json').read_text())['rounds_completed'])
    placed = False
    while time.monotonic() < deadline:
        if identity(args.pid, args.output) != token:
            summary = json.loads((args.output / 'summary.json').read_text())
            emit('campaign_process_exited', marker_placed=placed,
                 rounds_completed=summary['rounds_completed'], status=summary['status'],
                 next_context_exists=(args.output / 'contexts' / ('round_%d.json' % (args.target + 1))).exists())
            return 0 if placed and summary['rounds_completed'] == args.target else 2
        if not placed:
            if marker.exists():
                emit('existing_operator_stop_respected')
                return 0
            witness = target_context(args.output, args.target)
            if witness:
                with marker.open('x') as handle:
                    json.dump(dict(reason='user_requested_pause_after_round',
                                   target_round=args.target, job_id=args.job_id,
                                   context_sha256=witness), handle)
                    handle.write('\n')
                    handle.flush()
                    os.fsync(handle.fileno())
                placed = True
                emit('stop_marker_placed', target=args.target, context_sha256=witness)
        time.sleep(10)
    emit('controller_deadline_reached', marker_placed=placed)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())

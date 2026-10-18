"""Check completed-grid replay without changing any cell result or work count."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[name] = '1'

import mass_profile_20261018 as scan
from dm_discovery.amplitude_agent import immutable


def snapshot():
    rows = []
    for spin in scan.SPINS:
        for mass in scan.MASSES:
            base = scan.BASE / spin / scan.mass_key(mass)
            result = json.loads((base / 'summary.json').read_text())
            rows.append(dict(spin=spin, mass_GeV=mass, counters=result['counters'],
                source_hash=result['contract']['source_hash'],
                journal_sha256=hashlib.sha256((base / 'work.jsonl').read_bytes()).hexdigest(),
                summary_sha256=hashlib.sha256((base / 'summary.json').read_bytes()).hexdigest()))
    return rows


def main():
    before = snapshot()  # Fail before launch if any declared cell is incomplete.
    command = [sys.executable, str(Path(scan.__file__).resolve()), '--workers', '2']
    result = subprocess.run(command, cwd=scan.ROOT, env=os.environ.copy())
    if result.returncode:
        raise SystemExit('Completed-grid replay failed; preserve outputs for inspection')
    after = snapshot()
    assert before == after, 'Completed-cell journals or counters changed during replay'
    out = scan.BASE / 'verification'
    out.mkdir(exist_ok=True)
    immutable(out / 'full_grid_replay.json', dict(
        passed=True, cells=len(before), command=command, additional_physics_evaluations=0,
        journal_and_summary_hashes_unchanged=True, counters_unchanged=True,
        records=after, driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        note='Completed-grid reuse only; does not assert recovery of arbitrary interrupted calls.'))
    print(json.dumps(dict(passed=True, cells=len(before), additional_physics_evaluations=0)))


if __name__ == '__main__':
    main()

"""Bounded fresh runs for four interrupted local cells; retain old ledgers."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[name] = '1'

import mass_profile_20261018 as scan
from dm_discovery.amplitude_agent import immutable


def main():
    archive = scan.BASE / 'interrupted_attempts_20261018'
    manifest = json.loads((archive / 'manifest.json').read_text())
    tasks = []
    for row in manifest['cells']:
        old = scan.ROOT / row['archive_path']
        for name, expected in row['file_sha256'].items():
            assert hashlib.sha256((old / name).read_bytes()).hexdigest() == expected
        tasks.append((row['spin'], row['mass_GeV']))
    assert len(tasks) == 4 and manifest['maximum_new_DE_calls'] == 768
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(lambda task: scan.launch(*task), tasks))
    if any(codes):
        raise SystemExit('Fresh replay failed; inspect logs without altering prior attempts')
    rows = []
    for spin, mass in tasks:
        result = json.loads((scan.BASE / spin / scan.mass_key(mass) / 'summary.json').read_text())
        assert result['counters']['reserved']['de'] <= 192
        rows.append(dict(spin=spin, mass_GeV=mass, counters=result['counters']))
    immutable(archive / 'replay_summary.json', dict(
        status='completed', method='fresh deterministic runs; no unknown outcome replay',
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), cells=rows,
        old_work_included_in_main_scan_counters=False,
        note='Interrupted reservations remain separately counted in manifest.json.'))


if __name__ == '__main__':
    main()

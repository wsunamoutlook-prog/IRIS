"""Snapshot only stopped B/C outputs and verify every copied byte."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

BASE = Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260')


def files(root):
    result = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError('Unexpected run symlink: '+str(p))
        if p.is_file():
            h=hashlib.sha256()
            with p.open('rb') as f:
                for block in iter(lambda:f.read(1048576), b''):
                    h.update(block)
            result[p.relative_to(root).as_posix()]=h.hexdigest()
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('arm',choices=['B','C']);a=p.parse_args()
    arm=a.arm
    jobs=['7903738'] if arm=='B' else ['7903739','7904704']
    # Completed jobs can disappear from squeue's retained job-ID table.
    state=subprocess.run(['squeue','-h','-u','wsun47','-o','%i %T'],check=True,capture_output=True,text=True)
    active={row.split()[0] for row in state.stdout.splitlines() if row.strip()}
    if active.intersection(jobs):
        raise ValueError('Original job is active; refusing to copy a running checkpoint')
    source=BASE/('run_B' if arm=='B' else 'run_C_output_v1')
    target=BASE/f'run_{arm}_feedback_v1'
    receipt=BASE/f'{arm}_feedback_snapshot.json'
    if target.exists() or receipt.exists():
        raise ValueError('Continuation snapshot exists; inspect instead of replacing')
    before=files(source)
    shutil.copytree(source,target,copy_function=shutil.copy2)
    after=files(source);copied=files(target)
    if before!=after or copied!=before:
        raise ValueError('Snapshot mismatch or original run changed')
    record=dict(arm=arm,source=str(source),target=str(target),files=before,
        file_count=len(before),original_jobs=jobs,unchanged_source=True,
        checkpoints_rewound=False,budgets_reset=False)
    with receipt.open('x') as f:json.dump(record,f,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in record.items() if k!='files'}),flush=True)


if __name__=='__main__':main()

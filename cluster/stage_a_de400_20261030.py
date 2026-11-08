"""Submit the explicitly authorized A100 x 400 campaign once, after fresh gates.

Run with the existing cluster Python. This copies frozen inputs into a separate
checkout, never writes the C checkout/results, never reads a credential, and
never enables monitoring. Preparation has zero provider calls.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime,timezone
from pathlib import Path

BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')


def main():
    old=BASE/'project_context1';new=BASE/'project_A_de400_20261030'
    out=BASE/'run_A_de400_20261030';receipt=BASE/'a_de400_submission_20261030.json'
    if any(p.exists() for p in (new,out,receipt)):
        raise SystemExit('A400 path/receipt already exists; inspect before any further action')
    jobs=subprocess.run(['squeue','-h','-u','wsun47','--name=AImplitude-A-DE400,AImplitude-A400-check',
        '-o','%i|%j|%T'],text=True,capture_output=True,check=True).stdout.strip()
    if jobs:raise SystemExit('An A400 job already exists; no duplicate submission: '+jobs)
    patch=json.loads((BASE/'a_de400_patch_20261030.json').read_text())
    local=json.loads((BASE/'a_de400_local_gate_20261030.json').read_text())
    if (local['status']!='passed' or local['full_validation']['status']!='passed'
            or local['source_hash']!=local['full_validation']['source_hash']
            or local['authorized_rounds']!=100 or local['authorized_points']!=40000):
        raise ValueError('Missing complete local validation or explicit campaign budget')
    parent_manifest=json.loads((old/'deployment_manifest.json').read_text())
    if parent_manifest['source_hash']!=local['parent_source_hash']:
        raise ValueError('Frozen input source changed')
    def ignore(path,names):
        ignored={'__pycache__','.pytest_cache'}
        if Path(path)==old:ignored|={'.venv-cluster','logs','cache'}
        if Path(path)==old/'benchmarks':ignored|={'continuation_checks'}
        return set(names)&ignored
    shutil.copytree(old,new,symlinks=True,ignore=ignore)
    (new/'.venv-cluster').symlink_to((old/'.venv-cluster').resolve(),target_is_directory=True)
    (new/'logs').mkdir();(new/'cache').mkdir()
    with tarfile.open(BASE/'a_de400_20261030.tar.gz') as tar:
        members=tar.getmembers()
        if len(members)!=len(patch) or {m.name for m in members}!=set(patch):
            raise ValueError('Unexpected A400 archive members')
        for member in members:
            p=Path(member.name)
            if (not member.isfile() or p.is_absolute() or '..' in p.parts
                    or not (new/p).resolve().is_relative_to(new)):
                raise ValueError('Unsafe A400 patch member')
        tar.extractall(new,filter='data')
    sys.path[:0]=[str(new/'src'),str(new)]
    from dm_discovery.search import source_fingerprint
    from cluster.a_de400_20261030 import config
    source=source_fingerprint(new)
    if source!=local['source_hash']:raise ValueError('New A source differs from local validated source')
    manifest=dict(parent_manifest)
    manifest['files']=dict(parent_manifest['files'])
    for rel,h in patch.items():
        if hashlib.sha256((new/rel).read_bytes()).hexdigest()!=h:raise ValueError('Patch bytes differ: '+rel)
        manifest['files'][rel]=h
    for rel,h in manifest['files'].items():
        if hashlib.sha256((new/rel).read_bytes()).hexdigest()!=h:raise ValueError('Frozen deployment bytes differ: '+rel)
    manifest.update(source_hash=source,A_DE400=dict(parent_source=local['parent_source_hash'],
        local_validation=local['full_validation'],patch_hashes=patch,physics_changed=False))
    (new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    record=dict(created_at=datetime.now(timezone.utc).isoformat(),status='staged_before_submission',
        project=str(new),output=str(out),source_hash=source,config=config(100).model_dump(mode='json'),
        provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=40000,
        CPUs_per_job=8,search_time_limit='72:00:00',cold_start=True,
        historical_A_preserved=True,C_modified=False,automatic_monitoring=False,
        local_gate=local,preparation_job=None,search_job=None)
    def save(exclusive=False):
        if exclusive:
            with receipt.open('x') as f:
                json.dump(record,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        else:
            temp=receipt.with_suffix('.tmp')
            with temp.open('w') as f:
                json.dump(record,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
            os.replace(temp,receipt)
    def submit(args):
        result=subprocess.run(['sbatch','--parsable',*args],text=True,capture_output=True,check=True)
        value=result.stdout.strip().split(';')[0]
        if not value.isdigit():raise RuntimeError('Unknown submission result; inspect Slurm before retrying')
        return value
    save(exclusive=True)
    prep=submit([f'--output={BASE}/scheduler_logs/A_de400_check_%j.out',
        f'--error={BASE}/scheduler_logs/A_de400_check_%j.err',
        str(new/'cluster/a_de400_prepare_20261030.sbatch'),str(new),str(out),'100'])
    record.update(status='validation_submitted',preparation_job=prep);save()
    job=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
        f'--output={BASE}/scheduler_logs/A_de400_%j.out',f'--error={BASE}/scheduler_logs/A_de400_%j.err',
        str(new/'cluster/a_de400_run_20261030.sbatch'),str(new),str(out),'100'])
    record.update(status='submitted_with_validation_dependency',search_job=job);save()
    print(json.dumps({k:record[k] for k in ('status','project','output','source_hash','preparation_job','search_job')},indent=2))


if __name__=='__main__':main()

"""Stage the reviewed archive and submit one validation plus two dependent jobs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from datetime import datetime,timezone

BASE=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def save(path,value,exclusive=False):
    with Path(path).open('x' if exclusive else 'w') as f:
        json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())

def submit_jobs(root,base,record,execute=subprocess.run,*,continuation_parent=None,continuation_project=None,continuation_kind=None):
    if continuation_project is not None and continuation_parent is None:
        raise ValueError('Parent project requires a continuation checkpoint')
    if continuation_kind is not None and (continuation_kind not in ('json_fence_20261105','unitarity_skip_20261105','numerical_skip_20261105','proposal_skip_20261106') or continuation_project is None):
        raise ValueError('Unknown continuation or missing numerical reference project')
    target=base/'submission.json'
    save(target,dict(record,jobs={},complete=False),exclusive=True)
    receipt=json.loads(target.read_text())
    for arm in ('preparation','A','C'):
        args=['sbatch','--parsable']
        if arm=='preparation':
            args += [f'--output={base}/scheduler_logs/check_%j.out',f'--error={base}/scheduler_logs/check_%j.err',
                     str(root/'cluster/ac_sm200_prepare_20261103.sbatch'),str(root),str(base)]
            if continuation_parent is not None:args.append(str(continuation_parent))
            if continuation_project is not None:args.append(str(continuation_project))
            if continuation_kind is not None:args.append(continuation_kind)
        else:
            prep=receipt['jobs']['preparation']['job_id']
            args += [f'--job-name=AImplitude-{arm}-SM200',f'--dependency=afterok:{prep}','--kill-on-invalid-dep=yes',
                     f'--output={base}/scheduler_logs/{arm}_%j.out',f'--error={base}/scheduler_logs/{arm}_%j.err',
                     str(root/'cluster/ac_sm200_run_20261103.sbatch'),str(root),str(base),arm]
            if continuation_parent is not None:args.append('--resume')
        receipt['jobs'][arm]=dict(status='submission_pending_or_unknown',command=args)
        save(target,receipt)
        raw=execute(args,text=True,capture_output=True,check=True).stdout.strip()
        job=raw.split(';')[0]
        if not job.isdigit():raise RuntimeError('Unknown submission result; inspect Slurm and receipt before any further submission')
        receipt['jobs'][arm].update(status='submitted',job_id=job)
        save(target,receipt)
        print(json.dumps(dict(arm=arm,job_id=job)),flush=True)
    receipt.update(complete=True,status='submitted_with_validation_dependency')
    save(target,receipt)
    return receipt

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--parent-environment',type=Path,required=True);a=p.parse_args()
    base=BASE;root=base/'project'
    if (base/'submission.json').exists() or root.exists():raise SystemExit('Existing project/receipt: inspect; never blindly restage or resubmit')
    jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],check=True,text=True,capture_output=True).stdout
    if any('SM200' in line for line in jobs.splitlines()):raise SystemExit('Existing SM200 Slurm job; inspect before proceeding')
    plan=json.loads((base/'delivery_plan.json').read_text())
    if (plan['provider']!='anthropic:claude-sonnet-5-5' or plan['rounds_per_arm']!=200
            or plan['point_caps']!={'A':80000,'C':200000} or plan['status']!='locally_ready'):
        raise ValueError('Authorized campaign contract mismatch')
    archive=base/'project.tar.gz'
    if sha(archive)!=plan['archive_sha256']:raise ValueError('Archive checksum mismatch')
    parent=a.parent_environment.resolve()
    for name in ('.venv-cluster','.venv-wimpydd'):
        if not (parent/name/'bin/python').is_file():raise ValueError('Missing verified cluster environment: '+name)
    root.mkdir()
    with tarfile.open(archive) as tar:
        for m in tar.getmembers():
            rel=Path(m.name)
            if not m.isfile() or rel.is_absolute() or '..' in rel.parts:raise ValueError('Unsafe archive member')
        tar.extractall(root,filter='data')
    if sha(root/'deployment_manifest.json')!=plan['manifest_sha256']:raise ValueError('Manifest checksum mismatch')
    manifest=json.loads((root/'deployment_manifest.json').read_text())
    for rel,h in manifest['files'].items():
        if sha(root/rel)!=h:raise ValueError('Deployment bytes mismatch: '+rel)
    for name in ('.venv-cluster','.venv-wimpydd','.validation-packages'):
        if (parent/name).exists():(root/name).symlink_to((parent/name).resolve(),target_is_directory=True)
    for name in ('logs','cache'):(root/name).mkdir(exist_ok=True)
    (base/'scheduler_logs').mkdir(exist_ok=True)
    sys.path[:0]=[str(root/'src'),str(root)]
    from dm_discovery.search import source_fingerprint
    if source_fingerprint(root)!=plan['source_hash']:raise ValueError('Source differs from local complete validation')
    from cluster.ac_sm200_20261103 import config,protocol
    record=dict(status='staged',created_at=datetime.now(timezone.utc).isoformat(),
        project=str(root),base=str(base),outputs={x:str(base/f'run_{x}') for x in ('A','C')},
        source_hash=plan['source_hash'],provider=plan['provider'],model='claude-sonnet-5-5',
        configs={x:config(x).model_dump(mode='json') for x in ('A','C')},
        protocols={x:protocol(root,x) for x in ('A','C')},CPUs_per_job=8,search_time_limit='72:00:00',
        delivery_plan_sha256=sha(base/'delivery_plan.json'),manifest_sha256=plan['manifest_sha256'],
        automatic_monitoring=False,previous_campaigns_modified=False,real_api_calls_during_staging=0,
        environment_parent=str(parent),existing_queue_at_staging=jobs.splitlines())
    save(base/'staged.json',record,exclusive=True)
    submit_jobs(root,base,record)

if __name__=='__main__':main()

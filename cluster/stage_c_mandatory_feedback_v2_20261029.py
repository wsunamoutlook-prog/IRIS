"""Isolated C feedback-only repair; no API calls and no budget reset.

One-use deployment. If any receipt exists, inspect it instead of resubmitting.
The prior validation is allowed to finish; its pending paid continuation must
be held before this script runs. Actual scientific validation runs again here.
"""
import hashlib,json,os,shutil,subprocess,sys,tarfile
from pathlib import Path
from dm_discovery.search import source_fingerprint

base=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=base/'project_namedcoords2';new=base/'project_feedback2'
parent_root=base/'project_novelty4';parent=base/'run_C_novelty4';out=base/'run_C_feedback2'
receipt=base/'feedback2_submission.json'
if new.exists() or out.exists() or receipt.exists():raise SystemExit('Already staged: inspect before retrying')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j|%T|%r'],check=True,text=True,capture_output=True).stdout
held=False
for line in jobs.splitlines():
    ident,name,state,reason=line.split('|',3)
    if ident=='8101579':
        if state!='PENDING' or reason!='JobHeldUser':raise SystemExit('Prior continuation is not safely held')
        held=True
    elif name.startswith('AImplitude-C-') and ident!='8101578':
        raise SystemExit('Unexpected other C job: '+ident)
if not held:
    prior=subprocess.run(['sacct','-j','8101579','--noheader','--parsable2','--format=JobID,State'],check=True,text=True,capture_output=True).stdout
    if '8101579|CANCELLED' not in prior:raise SystemExit('Inspect missing predecessor before staging: '+prior)
shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster','__pycache__'))
(new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
patch=json.loads((base/'feedback2_patch.json').read_text())
with tarfile.open(base/'feedback2.tar.gz') as tar:
    if set(m.name for m in tar.getmembers())!=set(patch):raise ValueError('Unexpected archive members')
    for m in tar.getmembers():
        p=Path(m.name)
        if p.is_absolute() or '..' in p.parts or not m.isfile():raise ValueError('Unsafe patch member')
        if not (new/p).resolve().is_relative_to(new):raise ValueError('Patch would write outside isolated checkout')
    tar.extractall(new,filter='data')
manifest=json.loads((new/'deployment_manifest.json').read_text())
for p,h in patch.items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Patch bytes differ: '+p)
    manifest['files'][p]=h
if source_fingerprint(new)!=source_fingerprint(old) or source_fingerprint(new)!=manifest['source_hash']:
    raise ValueError('Scientific source/tests unexpectedly changed')
for p,h in manifest['files'].items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Manifest differs: '+p)
manifest['mandatory_proposal_feedback']=dict(parent=str(old),patch_hashes=patch,science_unchanged=True)
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
record=dict(status='staged_before_submission',project=str(new),output=str(out),parent=str(parent),
    source_hash=manifest['source_hash'],patch_hashes=patch,
    provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=100000,
    CPUs_per_job=8,search_time_limit='72:00:00',A_restarted=False,
    held_predecessor_job='8101579',prior_validation_preserved='8101578',old_results_preserved=True)
with receipt.open('x') as f:json.dump(record,f,indent=2)
# Exercise real historical memory before submitting anything, but never send
# that data to a provider here. The transport is an offline deterministic mock.
subprocess.run([sys.executable,str(new/'cluster/check_c_feedback_context_20261029.py'),
    '--root',str(new),'--parent',str(parent)],cwd=new,
    env=dict(os.environ,PYTHONPATH=f'{new}/src:{new}:{new}/.validation-packages'),check=True)
record['actual_history_offline_preflight']=json.loads((new/'logs/mandatory_feedback_preflight.json').read_text())
receipt.write_text(json.dumps(record,indent=2)+'\n')
def submit(args):
    value=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not value.isdigit():raise RuntimeError('Unknown submission; inspect before retry')
    return value
prep=submit(['--dependency=afterany:8101578','--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_feedback_check_%j.out',f'--error={base}/scheduler_logs/C_feedback_check_%j.err',
    str(new/'cluster/c_novelty_prepare_20261029.sbatch'),str(new),str(parent_root),str(parent),str(out),'mandatory_feedback_20261029'])
record.update(status='validation_submitted',preparation_job=prep)
receipt.write_text(json.dumps(record,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_feedback_%j.out',f'--error={base}/scheduler_logs/C_feedback_%j.err',
    str(new/'cluster/c_novelty_run_20261029.sbatch'),str(new),str(out)])
record.update(status='submitted_after_validation',search_job=run)
receipt.write_text(json.dumps(record,indent=2)+'\n')
# The predecessor remains pending/held until the replacement receipt is durable.
if held:subprocess.run(['scancel','8101579'],check=True)
record['held_predecessor_cancelled_before_live_calls']=True
record['prior_preparation_failure']='8101578 full tests passed; subsequent inventory output directory already existed. This deployment uses fresh job-specific outputs and reruns every required check.'
receipt.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))

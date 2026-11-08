"""Stage one isolated explicit-point policy; existing C keeps running during tests.

Preparation requests a graceful old-round boundary only after all physical
checks pass. The sole dependent continuation cannot run before old C exits.
No provider requests or credentials are used by this staging program.
"""
import hashlib,json,os,shutil,subprocess,sys,tarfile
from pathlib import Path

base=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=base/'project_context1';new=base/'project_explicit750_20261031'
parent=base/'run_C_context1';out=base/'run_C_explicit750_20261031'
receipt=base/'explicit750_submission.json'
if new.exists() or out.exists() or receipt.exists():raise SystemExit('Already staged; inspect existing receipts')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],check=True,text=True,capture_output=True).stdout
c_jobs=[r for r in jobs.splitlines() if '|AImplitude-C-' in r]
if c_jobs!=['8118704|AImplitude-C-novel-S55|RUNNING']:
    raise SystemExit('Parent or other C jobs changed; inspect before staging: '+str(c_jobs))
oldcontract=json.loads((parent/'contract.json').read_text())
closed=sorted((parent/'rounds').glob('*.json'))
if closed and int(closed[-1].stem)>=oldcontract['config']['rounds']:raise SystemExit('Original C proposal budget exhausted')
shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster','__pycache__'))
(new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
patch=json.loads((base/'explicit750_patch.json').read_text())
with tarfile.open(base/'explicit750.tar.gz') as tar:
    if set(m.name for m in tar.getmembers())!=set(patch):raise ValueError('Unexpected archive members')
    for m in tar.getmembers():
        p=Path(m.name)
        if p.is_absolute() or '..' in p.parts or not m.isfile():raise ValueError('Unsafe patch member')
        if not (new/p).resolve().is_relative_to(new):raise ValueError('Patch escapes isolated checkout')
    tar.extractall(new,filter='data')
# Import only from the newly staged checkout, not the still-running parent.
sys.path[:0]=[str(new/'src'),str(new)]
from cluster.c_explicit750_deploy import certificate
from dm_discovery.search import source_fingerprint
repair=certificate(new,old,oldcontract)
manifest=json.loads((new/'deployment_manifest.json').read_text())
for p,h in patch.items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Patch bytes differ: '+p)
    manifest['files'][p]=h
for p,h in manifest['files'].items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Unchanged deployment input differs: '+p)
manifest['source_hash']=source_fingerprint(new)
manifest['explicit_point_policy']=dict(parent=str(old),patch_hashes=patch,certificate=repair)
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
record=dict(status='staged_before_submission',project=str(new),output=str(out),parent=str(parent),
    parent_job='8118704',source_hash=manifest['source_hash'],patch_hashes=patch,parameter_policy_change=repair,
    provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=100000,
    CPUs_per_job=8,search_time_limit='72:00:00',A_restarted=False,old_results_preserved=True,
    boundary_policy='Old C continues during validation; USR1 only after all checks pass; clone only after exit75',
    budget_policy='Read actual closed-parent ledger at migration; no failed-call or point refunds')
with receipt.open('x') as f:json.dump(record,f,indent=2)
# The parent's closed immutable rounds can be checked while its current batch runs.
# Full journal/result validation remains mandatory after the safe boundary pause.
subprocess.run([sys.executable,str(new/'cluster/check_c_explicit750_context.py'),
    '--root',str(new),'--parent',str(parent)],cwd=new,
    env=dict(os.environ,PYTHONPATH=f'{new}/src:{new}:{new}/.validation-packages'),check=True)
record['actual_history_offline_preflight']=json.loads((new/'logs/explicit750_context_preflight.json').read_text())
receipt.write_text(json.dumps(record,indent=2)+'\n')
def submit(args):
    value=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not value.isdigit():raise RuntimeError('Unknown submission; inspect before retrying')
    return value
prep=submit([f'--output={base}/scheduler_logs/C_explicit750_check_%j.out',
    f'--error={base}/scheduler_logs/C_explicit750_check_%j.err',
    str(new/'cluster/c_explicit750_prepare.sbatch'),str(new),str(old),str(parent),str(out),
    'explicit_points_20261031','8118704'])
record.update(status='validation_submitted',preparation_job=prep)
receipt.write_text(json.dumps(record,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_explicit750_%j.out',f'--error={base}/scheduler_logs/C_explicit750_%j.err',
    str(new/'cluster/c_novelty_run_20261029.sbatch'),str(new),str(out)])
record.update(status='submitted_after_validation_and_closed_parent',search_job=run)
receipt.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))

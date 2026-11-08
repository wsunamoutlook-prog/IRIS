"""Stage one isolated numerical repair; existing C keeps running during tests.

Preparation requests a graceful old-round boundary only after all physical
checks pass. The sole dependent continuation cannot run before old C exits.
No provider requests or credentials are used by this staging program.
"""
import hashlib,json,os,shutil,subprocess,sys,tarfile
from pathlib import Path

base=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=base/'project_flatrows3';new=base/'project_transition2'
parent=base/'run_C_flatrows3';out=base/'run_C_transition2'
receipt=base/'transition2_submission.json'
if new.exists() or out.exists() or receipt.exists():raise SystemExit('Already staged; inspect existing receipts')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],check=True,text=True,capture_output=True).stdout
c_jobs=[r for r in jobs.splitlines() if '|AImplitude-C-' in r]
if c_jobs!=['8108833|AImplitude-C-novel-S55|RUNNING']:
    raise SystemExit('Parent or other C jobs changed; inspect before staging: '+str(c_jobs))
oldcontract=json.loads((parent/'contract.json').read_text())
shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster','__pycache__'))
(new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
patch=json.loads((base/'transition2_patch.json').read_text())
with tarfile.open(base/'transition2.tar.gz') as tar:
    if set(m.name for m in tar.getmembers())!=set(patch):raise ValueError('Unexpected archive members')
    for m in tar.getmembers():
        p=Path(m.name)
        if p.is_absolute() or '..' in p.parts or not m.isfile():raise ValueError('Unsafe patch member')
        if not (new/p).resolve().is_relative_to(new):raise ValueError('Patch escapes isolated checkout')
    tar.extractall(new,filter='data')
# Import only from the newly staged checkout, not the still-running parent.
sys.path[:0]=[str(new/'src'),str(new)]
from cluster.c_transition_repair_20261030 import certificate
from dm_discovery.search import source_fingerprint
repair=certificate(new,old,oldcontract)
manifest=json.loads((new/'deployment_manifest.json').read_text())
for p,h in patch.items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Patch bytes differ: '+p)
    manifest['files'][p]=h
for p,h in manifest['files'].items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Unchanged deployment input differs: '+p)
manifest['source_hash']=source_fingerprint(new)
manifest['transition_root_repair']=dict(parent=str(old),patch_hashes=patch,certificate=repair)
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
record=dict(status='staged_before_submission',project=str(new),output=str(out),parent=str(parent),
    parent_job='8108833',source_hash=manifest['source_hash'],patch_hashes=patch,numerical_repair=repair,
    provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=100000,
    CPUs_per_job=8,search_time_limit='72:00:00',A_restarted=False,old_results_preserved=True,
    boundary_policy='Old C continues during validation; USR1 only after all checks pass; clone only after exit75',
    budget_policy='Read actual closed-parent ledger at migration; no failed-call or point refunds')
with receipt.open('x') as f:json.dump(record,f,indent=2)
# Use the last frozen closed ancestor for this early context check: the active
# parent's journal legitimately has unfinished reservations. The preparation
# job separately checks the CURRENT history after its graceful boundary pause.
history_preflight_parent=base/'run_C_feedback2'
record['early_preflight_closed_ancestor']=str(history_preflight_parent)
subprocess.run([sys.executable,str(new/'cluster/check_c_feedback_context_20261029.py'),
    '--root',str(new),'--parent',str(history_preflight_parent)],cwd=new,
    env=dict(os.environ,PYTHONPATH=f'{new}/src:{new}:{new}/.validation-packages'),check=True)
record['actual_history_offline_preflight']=json.loads((new/'logs/mandatory_feedback_preflight.json').read_text())
receipt.write_text(json.dumps(record,indent=2)+'\n')
def submit(args):
    value=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not value.isdigit():raise RuntimeError('Unknown submission; inspect before retrying')
    return value
prep=submit([f'--output={base}/scheduler_logs/C_transition2_check_%j.out',
    f'--error={base}/scheduler_logs/C_transition2_check_%j.err',
    str(new/'cluster/c_novelty_prepare_20261029.sbatch'),str(new),str(old),str(parent),str(out),
    'transition_bracket_20261030','8108833'])
record.update(status='validation_submitted',preparation_job=prep)
receipt.write_text(json.dumps(record,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_transition2_%j.out',f'--error={base}/scheduler_logs/C_transition2_%j.err',
    str(new/'cluster/c_novelty_run_20261029.sbatch'),str(new),str(out)])
record.update(status='submitted_after_validation_and_closed_parent',search_job=run)
receipt.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))

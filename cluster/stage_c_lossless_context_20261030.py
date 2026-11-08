"""Isolate the investigated closed round46 context repair; never restart parent."""
import hashlib,json,os,shutil,subprocess,sys,tarfile
from pathlib import Path

base=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=base/'project_transition2';new=base/'project_context1'
parent=base/'run_C_transition2';out=base/'run_C_context1'
receipt=base/'context1_submission.json'
if new.exists() or out.exists() or receipt.exists():raise SystemExit('Already staged; inspect existing receipts')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],check=True,text=True,capture_output=True).stdout
if any('|AImplitude-C-' in row for row in jobs.splitlines()):
    raise SystemExit('Existing C job; inspect rather than duplicate')
rows=subprocess.run(['sacct','-j','8113866','--noheader','--parsable2','--format=JobIDRaw,State,ExitCode'],
                    check=True,text=True,capture_output=True).stdout.splitlines()
if not any(row.split('|')[:3]==['8113866','FAILED','1:0'] for row in rows):
    raise SystemExit('Parent is not the observed failed context job')
prior_receipt=json.loads((base/'transition2_submission.json').read_text())
if (str(prior_receipt['search_job'])!='8113866' or Path(prior_receipt['project'])!=old
        or Path(prior_receipt['output'])!=parent):raise ValueError('Parent receipt mismatch')
oldcontract=json.loads((parent/'contract.json').read_text())
shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster','__pycache__'))
(new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
patch=json.loads((base/'context1_patch.json').read_text())
with tarfile.open(base/'context1.tar.gz') as tar:
    if set(m.name for m in tar.getmembers())!=set(patch):raise ValueError('Unexpected archive members')
    for m in tar.getmembers():
        p=Path(m.name)
        if p.is_absolute() or '..' in p.parts or not m.isfile():raise ValueError('Unsafe patch member')
        if not (new/p).resolve().is_relative_to(new):raise ValueError('Patch escapes isolated checkout')
    tar.extractall(new,filter='data')
sys.path[:0]=[str(new/'src'),str(new)]
from cluster.c_lossless_context_20261030 import certificate
from dm_discovery.search import source_fingerprint
repair=certificate(new,old,oldcontract)
manifest=json.loads((new/'deployment_manifest.json').read_text())
for p,h in patch.items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Patch bytes differ: '+p)
    manifest['files'][p]=h
for p,h in manifest['files'].items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Unchanged deployment input differs: '+p)
manifest['source_hash']=source_fingerprint(new)
manifest['lossless_context_repair']=dict(parent=str(old),patch_hashes=patch,certificate=repair)
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
record=dict(status='staged_before_submission',project=str(new),output=str(out),parent=str(parent),
    parent_job='8113866',source_hash=manifest['source_hash'],patch_hashes=patch,context_repair=repair,
    provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=100000,
    CPUs_per_job=8,search_time_limit='72:00:00',A_restarted=False,old_results_preserved=True,
    boundary_policy='Parent already stopped after round46; no signals or old-job restart',
    budget_policy='46 calls and 22000 points remain charged; start47 only after complete validation')
with receipt.open('x') as f:json.dump(record,f,indent=2)
subprocess.run([sys.executable,str(new/'cluster/check_c_feedback_context_20261029.py'),
    '--root',str(new),'--parent',str(parent)],cwd=new,
    env=dict(os.environ,PYTHONPATH=f'{new}/src:{new}:{new}/.validation-packages'),check=True)
record['actual_history_offline_preflight']=json.loads((new/'logs/mandatory_feedback_preflight.json').read_text())
if (record['actual_history_offline_preflight']['next_round']!=47
        or record['actual_history_offline_preflight']['inherited_provider_calls']!=46
        or record['actual_history_offline_preflight']['inherited_points']!=22000):
    raise ValueError('Unexpected closed history; no submission')
receipt.write_text(json.dumps(record,indent=2)+'\n')
def submit(args):
    value=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not value.isdigit():raise RuntimeError('Unknown submission; inspect before retrying')
    return value
prep=submit([f'--output={base}/scheduler_logs/C_context1_check_%j.out',
    f'--error={base}/scheduler_logs/C_context1_check_%j.err',
    str(new/'cluster/c_novelty_prepare_20261029.sbatch'),str(new),str(old),str(parent),str(out),
    'lossless_context_20261030'])
record.update(status='validation_submitted',preparation_job=prep)
receipt.write_text(json.dumps(record,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_context1_%j.out',f'--error={base}/scheduler_logs/C_context1_%j.err',
    str(new/'cluster/c_novelty_run_20261029.sbatch'),str(new),str(out)])
record.update(status='submitted_after_validation_and_closed_parent',search_job=run)
receipt.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))

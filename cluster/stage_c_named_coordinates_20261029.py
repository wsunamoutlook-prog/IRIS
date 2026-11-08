"""Stage the isolated transport-only continuation; preserve original allocation.

Run on the existing authorized cluster account. Never reads a credential.
Submission receipts precede/record sbatch calls; inspect any partial receipt
instead of retrying an uncertain submission.
"""
import hashlib,json,shutil,subprocess,tarfile
from pathlib import Path
from dm_discovery.search import source_fingerprint

base=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=base/'project_novelty4';new=base/'project_namedcoords2'
parent=base/'run_C_novelty4';out=base/'run_C_namedcoords2'
receipt=base/'namedcoords2_submission.json'
if new.exists() or out.exists() or receipt.exists():raise SystemExit('Already staged: inspect before retrying')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j'],check=True,text=True,capture_output=True).stdout
for line in jobs.splitlines():
    ident,name=line.split('|',1)
    if name.startswith('AImplitude-C-') and ident!='8090361':
        raise SystemExit('Unexpected other C job: '+ident)
shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster','__pycache__'))
(new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
patch=json.loads((base/'namedcoords2_patch.json').read_text())
with tarfile.open(base/'namedcoords2.tar.gz') as tar:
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
if source_fingerprint(new)!=source_fingerprint(old):raise ValueError('Scientific source/tests unexpectedly changed')
if source_fingerprint(new)!=manifest['source_hash']:raise ValueError('Parent source fingerprint differs')
for p,h in manifest['files'].items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Manifest differs: '+p)
manifest['named_coordinate_repair']=dict(parent=str(old),patch_hashes=patch,science_unchanged=True)
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
record=dict(status='staged_before_submission',project=str(new),output=str(out),parent=str(parent),
    source_hash=manifest['source_hash'],patch_hashes=patch,
    provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=100000,
    CPUs_per_job=8,search_time_limit='72:00:00',A_restarted=False,
    pause_predecessor_job='8090361',old_results_preserved=True)
with receipt.open('x') as f:json.dump(record,f,indent=2)
def submit(args):
    result=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not result.isdigit():raise RuntimeError('Unknown submission; inspect before retry')
    return result
# afterany is deliberate: the tested boundary handler exits 75 after saving.
# The preparation job independently rejects an open ledger or unclean checkpoint.
prep=submit(['--dependency=afterany:8090361',
    f'--output={base}/scheduler_logs/C_namedcoords_check_%j.out',f'--error={base}/scheduler_logs/C_namedcoords_check_%j.err',
    str(new/'cluster/c_novelty_prepare_20261029.sbatch'),str(new),str(old),str(parent),str(out),'named_coordinates_20261029'])
record.update(status='validation_submitted',preparation_job=prep)
receipt.write_text(json.dumps(record,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_namedcoords_%j.out',f'--error={base}/scheduler_logs/C_namedcoords_%j.err',
    str(new/'cluster/c_novelty_run_20261029.sbatch'),str(new),str(out)])
record.update(status='submitted_after_validation',search_job=run)
receipt.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))

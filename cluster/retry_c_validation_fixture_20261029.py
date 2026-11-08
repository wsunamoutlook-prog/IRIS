"""Isolated validation retry after restoring an omitted historical fixture.

No provider call; no changes to the scientific source, tests, or old outputs.
The failed validation's event stream remains in project_novelty2.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess
from dm_discovery.search import source_fingerprint
from dm_discovery.amplitude_lz_evaluator import verified_inputs

base=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=base/'project_novelty2';new=base/'project_novelty3'
out=base/'run_C_novelty3';receipt=base/'novelty3_submission.json'
p=argparse.ArgumentParser();p.add_argument('--finish-staged',action='store_true');args=p.parse_args()
if out.exists() or receipt.exists() or (new.exists() and not args.finish_staged):
    raise SystemExit('Retry already staged/submitted; inspect instead of duplicating')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j'],check=True,text=True,capture_output=True).stdout
if any(name in jobs for name in ('AImplitude-C-novel','AImplitude-C-S55-flex')):
    raise SystemExit('Prior C jobs still present; inspect first')
if not args.finish_staged:
    shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster','__pycache__'))
    (new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
dependencies=json.loads((base/'historical_fixture_dependencies.json').read_text())
restored=[]
for name in ('latent_both.npz','source_snapshot_manifest.json'):
    rel='benchmarks/amplitude_campaign_20261011/'+name
    expected=dependencies[rel];payload=base/('validation_fixture_'+name)
    if hashlib.sha256(payload.read_bytes()).hexdigest()!=expected:raise ValueError('Historical fixture differs')
    parent=new
    for part in Path(rel).parts[:-1]:
        parent=parent/part
        if parent.is_symlink():
            target=parent.resolve();entries=list(target.iterdir())
            parent.unlink();parent.mkdir()
            for entry in entries:(parent/entry.name).symlink_to(entry,target_is_directory=entry.is_dir())
        else:parent.mkdir(exist_ok=True)
    if (new/rel).exists():
        if hashlib.sha256((new/rel).read_bytes()).hexdigest()!=expected:raise ValueError('Refuse to replace different historical input')
    else:
        if (new/rel).is_symlink():raise ValueError('Refuse to overwrite broken link')
        shutil.copyfile(payload,new/rel)
    restored.append(rel)
manifest=json.loads((new/'deployment_manifest.json').read_text())
for name,expected in dependencies.items():
    if hashlib.sha256((new/name).read_bytes()).hexdigest()!=expected:raise ValueError('Historical dependency mismatch: '+name)
    manifest['files'][name]=expected
manifest['fixture_retry']=dict(parent_project=str(old),reason='Omitted historical response fixture and provenance manifest',
    source_unchanged=True,tests_unchanged=True,scientific_inputs_replaced=False)
if source_fingerprint(new)!=manifest['source_hash']:raise ValueError('Unexpected source change')
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
contract=verified_inputs(new)
for name,expected_hash in manifest['files'].items():
    if hashlib.sha256((new/name).read_bytes()).hexdigest()!=expected_hash:raise ValueError('Deployment mismatch: '+name)
(new/'logs/fixture_retry_preflight.json').write_text(json.dumps(dict(status='passed',
    historical_contract_files=len(contract['files']),manifest_files=len(manifest['files']),
    source_hash=manifest['source_hash'],restored_files=restored,dependency_files_checked=len(dependencies)),indent=2)+'\n')
record=dict(status='submission_pending',project=str(new),output=str(out),
    parent=str(base/'run_C_transport6'),provider='anthropic:claude-sonnet-5-5',
    total_proposal_cap=100,total_point_cap=100000,CPUs_per_job=8,
    search_time_limit='72:00:00',A_restarted=False,old_results_preserved=True)
with receipt.open('x') as f:json.dump(record,f,indent=2)
def submit(args):
    value=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not value.isdigit():raise RuntimeError('Unknown submission outcome; inspect before retry')
    return value
prep=submit([f'--output={base}/scheduler_logs/C_novelty_check_%j.out',f'--error={base}/scheduler_logs/C_novelty_check_%j.err',
    str(new/'cluster/c_novelty_prepare_20261029.sbatch'),str(new),str(base/'project_transport6'),str(base/'run_C_transport6'),str(out)])
record.update(status='validation_submitted',preparation_job=prep);receipt.write_text(json.dumps(record,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_novelty_%j.out',f'--error={base}/scheduler_logs/C_novelty_%j.err',
    str(new/'cluster/c_novelty_run_20261029.sbatch'),str(new),str(out)])
record.update(status='submitted_after_validation',search_job=run);receipt.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))

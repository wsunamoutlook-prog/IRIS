"""Restore hash-verified test dependencies in an isolated continuation copy."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess,tarfile,tempfile
from dm_discovery.search import source_fingerprint
from dm_discovery.amplitude_lz_evaluator import verified_inputs
from dm_discovery.lz_2d_approx import MomentResponse
from dm_discovery.explanation_evaluator import ExplanationEvaluator

base=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
old=base/'project_novelty3';new=base/'project_novelty4';out=base/'run_C_novelty4'
receipt=base/'novelty4_submission.json'
p=argparse.ArgumentParser();p.add_argument('--finish-staged',action='store_true');args=p.parse_args()
if (new.exists() and not args.finish_staged) or out.exists() or receipt.exists():raise SystemExit('Already staged: inspect before retry')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j'],check=True,text=True,capture_output=True).stdout
if any(n in jobs for n in ('AImplitude-C-novel','AImplitude-C-S55-flex')):raise SystemExit('Prior C job still exists')
if not args.finish_staged:
    shutil.copytree(old,new,symlinks=True,ignore=shutil.ignore_patterns('.venv-cluster','__pycache__'))
    (new/'.venv-cluster').symlink_to(old/'.venv-cluster',target_is_directory=True)
patch=json.loads((base/'historical_complete_patch.json').read_text())
with tarfile.open(base/'historical_complete.tar.gz') as tar:
    if set(m.name for m in tar.getmembers())!=set(patch):raise ValueError('Unexpected archive member')
    for m in tar.getmembers():
        p=Path(m.name)
        if p.is_absolute() or '..' in p.parts or not m.isfile():raise ValueError('Unsafe patch')
        parent=new
        for part in p.parts[:-1]:
            parent=parent/part
            if parent.is_symlink():
                entries=list(parent.resolve().iterdir());parent.unlink();parent.mkdir()
                for e in entries:(parent/e.name).symlink_to(e,target_is_directory=e.is_dir())
            else:parent.mkdir(exist_ok=True)
        if (new/p).is_symlink():raise ValueError('Refuse to overwrite symlink: '+str(p))
        if (new/p).exists() and (not args.finish_staged or hashlib.sha256((new/p).read_bytes()).hexdigest()!=patch[m.name]):
            raise ValueError('Refuse to overwrite different existing file: '+str(p))
    tar.extractall(new,filter='data')
deps=json.loads((base/'historical_complete_manifest.json').read_text())
manifest=json.loads((new/'deployment_manifest.json').read_text())
for p,h in deps.items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Dependency differs: '+p)
    manifest['files'][p]=h
script='cluster/c_fixture_complete_prepare_20261029.sbatch'
shutil.copyfile(base/'c_fixture_complete_prepare_20261029.sbatch',new/script)
manifest['files'][script]=hashlib.sha256((new/script).read_bytes()).hexdigest()
manifest['fixture_complete_retry']=dict(parent=str(old),added_files=patch,unchanged_scientific_source=True)
if source_fingerprint(new)!=manifest['source_hash']:raise ValueError('Source changed')
for p,h in manifest['files'].items():
    if hashlib.sha256((new/p).read_bytes()).hexdigest()!=h:raise ValueError('Deployment differs: '+p)
(new/'deployment_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
verified_inputs(new);MomentResponse(new/'benchmarks/lz_2d_response_v1_20261010')
e=ExplanationEvaluator(new,Path(tempfile.mkdtemp(prefix='aimplitude-fixture-')))
for scenario in e.contract['registry']:e.engine(scenario)
(new/'logs/fixture_complete_preflight.json').write_text(json.dumps(dict(status='passed',
    dependencies=len(deps),restored=len(patch),manifest_files=len(manifest['files']),
    source_hash=manifest['source_hash'],all_historical_scenarios_loaded=True),indent=2)+'\n')
record=dict(status='submission_pending',project=str(new),output=str(out),parent=str(base/'run_C_transport6'),
    provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=100000,
    CPUs_per_job=8,search_time_limit='72:00:00',A_restarted=False,old_results_preserved=True)
with receipt.open('x') as f:json.dump(record,f,indent=2)
def submit(args):
    s=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not s.isdigit():raise RuntimeError('Unknown submission; inspect before retry')
    return s
prep=submit([f'--output={base}/scheduler_logs/C_novelty_check_%j.out',f'--error={base}/scheduler_logs/C_novelty_check_%j.err',
    str(new/script),str(new),str(base/'project_transport6'),str(base/'run_C_transport6'),str(out)])
record.update(status='validation_submitted',preparation_job=prep);receipt.write_text(json.dumps(record,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
    f'--output={base}/scheduler_logs/C_novelty_%j.out',f'--error={base}/scheduler_logs/C_novelty_%j.err',
    str(new/'cluster/c_novelty_run_20261029.sbatch'),str(new),str(out)])
record.update(status='submitted_after_validation',search_job=run);receipt.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))

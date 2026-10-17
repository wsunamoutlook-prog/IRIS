"""Read-only verification of the new production artifacts and historical bytes."""
from pathlib import Path
import hashlib,json,zipfile
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.sm_portal import verify_portal
from dm_discovery.joint_physics import JointPhysicalConfig,evaluate_joint,validate_dataset
from dm_discovery.pipeline import verify_evaluation
from dm_discovery.backend_audit import verify_vendor
ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
old=read('logs/round5/baseline/historical_inventory.json')
changed=[str(p) for p,h in old.items() if not (ROOT/p).exists() or sha(ROOT/p)!=h]
assert not changed,changed
source=source_fingerprint(ROOT);gate=read('logs/validation_summary.json')
assert gate['source_hash']==source and gate['status']=='passed'
portal=Path(read('logs/round5/portal_run.log')['output_dir'])
result=json.loads((portal/'result.json').read_text());data=json.loads((portal/'dataset.json').read_text())
verify_portal(result,data);snapshot_sources(ROOT,portal)
run=read('logs/round5/joint_physical_run.log');joint=Path(run['output_dir'])
data=json.loads((joint/'dataset.json').read_text());manifest=json.loads((joint/'manifest.json').read_text())
config=JointPhysicalConfig.model_validate(manifest['config']);validate_dataset(data,config)
saved=json.loads((joint/run['evaluator_artifact']['path']).read_text())
actual=evaluate_joint(config,data,run['best_parameters']['wilson'])
assert actual==saved and manifest['source_hash']==source
assert len((joint/'physics_calls.jsonl').read_text().splitlines())==run['physics_calls']==17
assert read('logs/round5/joint_completed_resume.log')['already_completed'] is True
assert run['global_pvalue'] is None and run['converged']
snapshot_sources(ROOT,joint)
archive=Path(read('logs/round5/archive_forward.log')['output_dir'])
verify_evaluation(json.loads((archive/'result.json').read_text()),json.loads((archive/'dataset.json').read_text()))
snapshot_sources(ROOT,archive)
verify_evaluation(read('logs/round5/cancellation_forward/result.json'),read('logs/round5/cancellation_forward/dataset.json'))
vendor=verify_vendor(ROOT)
official=ROOT/'data/acquisition_round5_xenon'
with zipfile.ZipFile(official/'release.zip') as z:
    members=[n for n in z.namelist() if not n.endswith('/')]
    for n in members:assert sha(official/'source'/n)==hashlib.sha256(z.read(n)).hexdigest(),n
assert sha(official/'release.zip')=='2272faab3c49f7a5a766411a219f143330b62f5f31eec173b90abc1a787551d8'
for path in ['benchmarks/round5_physics_verified/summary.json','benchmarks/round5_portal_final/summary.json','benchmarks/round5_xenon_final/summary.json']:
    assert read(path)['source_hash']==source
comparison_dirs=['benchmarks/round5_physics_verified','benchmarks/round5_portal_final','benchmarks/round5_xenon_final']
primary=[portal,joint,archive]
summary=dict(status='passed',source_hash=source,tests=gate['tests'],
 historical_files_checked=len(old),historical_files_changed=changed,
 upstream_xenon_members_verified=len(members),vendor_status='publisher_archive_and_extracted_files_verified',
 primary_run_directories=[str(d.relative_to(ROOT)) for d in primary],
 primary_artifact_files=sum(sum(p.is_file() for p in d.rglob('*')) for d in primary),
 primary_top_level_evaluation_artifacts=3,
 final_benchmark_files=sum(sum(p.is_file() for p in (ROOT/d).rglob('*')) for d in comparison_dirs),
 primary_joint_physical_structures=1,primary_joint_completed_fits=1,
 primary_joint_physics_calls=run['physics_calls'],primary_joint_statistics_evaluations=run['statistics_evaluations'],
 verification_extra_physics_calls=1,verification_extra_statistics_evaluations=actual['profile']['evaluations']+actual['profile']['result_evaluations'],
 new_full_search_calibration_toys=0,real_llm_calls=0,mock_llm_calls=0,api_cost_usd=0,
 note='File counts are file inventory, not independent scientific results. Primary runs are portal fixed, joint fit, AA fixed; benchmarks/tests/fixtures are separate. No old ranking is regenerated.')
(ROOT/'logs/round5/production_verification.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))

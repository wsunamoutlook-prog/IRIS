"""Build a credential-free deployment from pinned inputs and current tested code."""
import hashlib,json,tarfile,xml.etree.ElementTree as ET
from pathlib import Path
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

root=Path.cwd();out=root/'benchmarks/AC_SM200_20261103'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=source_fingerprint(root)
accept=json.loads((root/'benchmarks/SM_processes_20261103/acceptance.json').read_text())
assert accept['source_hash']==source and accept['status']=='passed_local_implementation_controls'
for name,h in accept['implementation_file_sha256'].items():assert sha(root/name)==h,name
v=json.loads((root/'logs/validation_summary.json').read_text())
assert v['status']=='passed' and v['source_hash']==source and v['source_unchanged'] and v['coverage_complete']
for filename in ['operational_final.xml','related_final.xml']:
    doc=ET.parse(out/filename).getroot();suites=list(doc) if doc.tag=='testsuites' else [doc]
    assert sum(int(s.get('tests',0)) for s in suites)>=18
    assert not any(int(s.get(k,0)) for s in suites for k in ('errors','failures','skipped'))
parent=json.loads((root/'benchmarks/AC_sonnet55_20261028/deployment_manifest.json').read_text())
files={k:root/k for k in parent['files'] if k!='expected_experiment.json'}
for group in ['src','tests','cluster','configs']:
    for p in (root/group).rglob('*'):
        if p.is_file() and not any(n in p.parts for n in ('__pycache__','.pytest_cache')) and p.suffix in ('.py','.json','.yaml','.yml','.sbatch','.sh'):
            files[p.relative_to(root).as_posix()]=p
for p in (root/'benchmarks').glob('*.py'):files[p.relative_to(root).as_posix()]=p
extra_files=[
 'benchmarks/nuclear_closure_20261024/forward_cards.json',
 'benchmarks/novel_theory_20261029/round47_context_fixture.json',
 'benchmarks/mass_profile_20261018/delivery/summary.json',
 'benchmarks/joint_search_20261024/baseline/src/dm_discovery/unified_agent.py',
 'benchmarks/BC_feedback_recovery_20261024/fixtures/C_last_context.json',
 'benchmarks/lz_public_conditional_20261011/public_rates/r1_constant_delta300/likelihood_spec.json',
 'benchmarks/lz_round7_kinematics_20260914/event_anchor.json',
 'benchmarks/round5_xenon_final/expected_counts_comparison.csv',
 'benchmarks/lz_ec_measured_final_v2_20261012/activity_selection/null.json',
 'benchmarks/SM_processes_20261103/acceptance.json',
 'benchmarks/SM_processes_20261103/full_validation_receipt.json',
 'benchmarks/SM_processes_20261103/fixed_forward/summary.json',
 'docs/AC_SM200_CLUSTER_GOAL_20261103.md','docs/SM_PROCESS_AMPLITUDE_REPORT_20261103.md']
for name in extra_files:files[name]=root/name
for name in (
    'amplitude_campaign_20261011', 'complete_nuclear_gcn_refined_v1_20261016',
    'f_de_metadata_verified_20261013', 'f_signal_kernels_20261013',
    'f_spin_bank_20261013', 'lz_2d_response_v1_20261010',
    'lz_ec_measured_bank_v3_20261012', 'lz_ec_rare_20261012/EC_q0p9',
    'lz_eft2024_bundle_20261025', 'lz_eft2024_response_20261025',
    'lz_round12_event_recast_20260917', 'lz_round12_thermal_refinement_20260917',
    'round5_xenon_final',
):
    # Complete historical fixtures used by full validation, including sibling
    # summaries and grids opened indirectly by the legacy evaluators.
    for p in (root/'benchmarks'/name).rglob('*'):
        if p.is_file() and not any(x.startswith('.') or x=='__pycache__' for x in p.relative_to(root).parts):
            files[p.relative_to(root).as_posix()]=p
for p in (root/'benchmarks/lz_latent_response_v1_20261010').iterdir():
    if p.is_file():files[p.relative_to(root).as_posix()]=p
# Some legacy integrity tests follow references held in the historical input
# contract rather than literal paths in Python. Include that dependency closure.
historical=json.loads((root/'benchmarks/amplitude_campaign_20261011/input_contract.json').read_text())
for name,h in historical['files'].items():
    assert sha(root/name)==h,'Changed historical dependency: '+name
    files[name]=root/name
for name in ['expected_SM_experiment.json','expected_experiment.json']:files[name]=out/name
for name in ['operational_final.xml','related_final.xml','offline_wire.json']:
    files['deployment_local_evidence/'+name]=out/name
for name in ('pyproject.toml','requirements.lock','requirements-wimpydd.lock','AGENTS.md'):files[name]=root/name
# The validation command replaces its current receipt. Preserve the packaged
# local receipt as evidence, rather than treating that output path as an input.
if 'logs/validation_summary.json' in files:
    files['deployment_local_evidence/initial_validation_summary.json']=files.pop('logs/validation_summary.json')
for name,p in files.items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts,name
    assert p.is_file(),name
    assert not any(part.startswith('.env') or part.endswith(('.key','.pem')) for part in Path(name).parts),name
hashes={name:sha(p) for name,p in sorted(files.items())}
for name,h in parent['files'].items():
    if name.startswith(('data/','vendor/','calibrations/','benchmarks/')):
        assert hashes[name]==h,'Changed frozen input: '+name
manifest=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,files=hashes,
    input_parent_manifest_sha256=sha(root/'benchmarks/AC_sonnet55_20261028/deployment_manifest.json'),
    runtime_input_policy='Original archived inputs plus explicit later test fixtures; no history/checkpoints or credentials')
with (out/'deployment_manifest.json').open('x') as f:json.dump(manifest,f,indent=2,sort_keys=True)
archive=out/'project.tar.gz'
with tarfile.open(archive,'x:gz',compresslevel=3) as tar:
    for name,p in sorted(files.items()):tar.add(p.resolve(),arcname=name,recursive=False)
    tar.add(out/'deployment_manifest.json',arcname='deployment_manifest.json',recursive=False)
plan=dict(status='locally_ready',source_hash=source,evaluator_version=EVALUATOR_VERSION,
    provider='anthropic:claude-sonnet-5-5',rounds_per_arm=200,point_caps={'A':80000,'C':200000},
    CPUs_per_job=8,search_time_limit='72:00:00',automatic_monitoring=False,
    files=len(files),input_bytes=sum(p.stat().st_size for p in files.values()),
    archive_bytes=archive.stat().st_size,archive_sha256=sha(archive),manifest_sha256=sha(out/'deployment_manifest.json'),
    stage_script_sha256=sha(root/'cluster/stage_ac_sm200_20261103.py'),
    local_acceptance_sha256=sha(root/'benchmarks/SM_processes_20261103/acceptance.json'),
    local_operational_tests_sha256=sha(out/'operational_final.xml'),local_related_tests_sha256=sha(out/'related_final.xml'),
    expected_remote_base='/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103',
    real_api_calls=0,cluster_submissions=0)
with (out/'delivery_plan.json').open('x') as f:json.dump(plan,f,indent=2)
print(json.dumps(plan,indent=2))

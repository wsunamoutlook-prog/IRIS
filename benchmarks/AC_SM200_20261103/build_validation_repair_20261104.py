"""Build an explicit immutable patch only after the final offline suite passes."""
from pathlib import Path
import hashlib,json,shutil,tarfile,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from cluster.ac_sm200_20261103 import config,protocol
from cluster.ac_sm200_validation_repair import NEW_SOURCE,OLD_SOURCE,check_experiment
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint

root=Path(__file__).resolve().parents[2];b=root/'benchmarks/AC_SM200_20261103'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
xml=b/'validation_recovery_related_final_20261104.xml';suites=ET.parse(xml).getroot()
suites=list(suites) if suites.tag=='testsuites' else [suites]
counts={key:sum(int(s.get(key,0)) for s in suites) for key in ('tests','errors','failures','skipped')}
assert counts['tests']>=182 and not any(counts[k] for k in ('errors','failures','skipped')),counts
assert source_fingerprint(root)==NEW_SOURCE
oldfile=b/'deployment_manifest.prompt1.json';old=json.loads(oldfile.read_text());assert old['source_hash']==OLD_SOURCE
stage=b/'validation_repair_patch_files_20261104';stage.mkdir(exist_ok=False)
files=[
 'src/dm_discovery/profile_refinement.py','src/dm_discovery/unified_evaluator.py','src/dm_discovery/__init__.py',
 'tests/test_profile_terminal_selection.py',
 'cluster/joint_sonnet.py','cluster/sm_prompt_json.py','cluster/c_agent_structure.py','cluster/ac_sm200_20261103.py',
 'cluster/ac_sm200_prompt_repair.py','cluster/ac_sm200_validation_repair.py','cluster/ac_sm200_fixed_repair_check.py',
 'cluster/prepare_ac_sm200_20261103.py','cluster/ac_sm200_prepare_20261103.sbatch','cluster/stage_ac_sm200_20261103.py',
 'cluster/test_sm_prompt_json.py','cluster/test_sm_prompt_constraints.py','cluster/test_ac_sm200_validation_repair.py',
 'docs/AC_SM200_VALIDATION_RECOVERY_GOAL_20261104.md','docs/AC_SM200_VALIDATION_RECOVERY_REPORT_20261104.md']
for rel in files:
 target=stage/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/rel,target)
proofs={
 'profile_cluster_diagnostic_20261104/profile_terminal_probe_cluster_20261104.json':'profile_original.json',
 'profile_cluster_diagnostic_20261104/profile_terminal_repaired_cluster_20261104.json':'profile_repaired.json',
 'validation_recovery_related_final_20261104.xml':'validation_recovery_related_final_20261104.xml',
 'validation_source_pair_certificate_20261104.json':'validation_source_pair_certificate_20261104.json',
 'validation_parent_boundary_20261104.json':'validation_parent_boundary_20261104.json',
 'validation_actual_context_preflight_20261104.json':'validation_actual_context_preflight_20261104.json'}
for source,name in proofs.items():
 rel='deployment_local_evidence/'+name;target=stage/rel;target.parent.mkdir(exist_ok=True)
 shutil.copy2(b/source,target);files.append(rel)
for name in ('expected_experiment.json','expected_SM_experiment.json'):
 inp=b/'validation_repair_inputs_20261104';a=json.loads((inp/name).read_text());c=json.loads((inp/('new_'+name)).read_text())
 check_experiment(a,c);assert sha(inp/name)==old['files'][name]
 shutil.copy2(inp/('new_'+name),stage/name);files.append(name)
new=dict(old);new['files']=dict(old['files'])
new.update(source_hash=NEW_SOURCE,evaluator_version=EVALUATOR_VERSION,replaces_manifest_sha256=sha(oldfile),
 validation_repair=dict(parent_manifest_sha256=sha(oldfile),old_source=OLD_SOURCE,new_source=NEW_SOURCE,
  original_result_evaluator='deterministic-evaluator-0.30.0',new_evaluator=EVALUATOR_VERSION,
  local_related_tests=counts['tests'],sampling_and_budgets_unchanged=True,experimental_inputs_unchanged=True,
  physical_tolerances_unchanged=True,original_provider_slots={'A':3,'C':2},original_point_attempts={'A':400,'C':0},
  live_repair_validated=False,automatic_monitoring=False))
for rel in files:new['files'][rel]=sha(stage/rel)
manifest=stage/'deployment_manifest.json';manifest.write_text(json.dumps(new,indent=2,sort_keys=True)+'\n');files.append('deployment_manifest.json')
shutil.copy2(manifest,b/'deployment_manifest.validation1.json')
archive=b/'validation_repair_patch_20261104.tar.gz'
with tarfile.open(archive,'w:gz') as tar:
 for rel in sorted(files):tar.add(stage/rel,arcname=rel)
top='/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103'
plan=dict(created_at=datetime.now(timezone.utc).isoformat(),status='locally_ready',
 project=top+'/project_validation1',base=top+'/validation_campaign1',parent=top+'/prompt_campaign1',
 prior_project=top+'/project_prompt1',source_hash=NEW_SOURCE,evaluator_version=EVALUATOR_VERSION,
 manifest_sha256=sha(manifest),parent_manifest_sha256=sha(oldfile),patch_sha256=sha(archive),
 patch_files={rel:sha(stage/rel) for rel in files},configs={a:config(a).model_dump(mode='json') for a in ('A','C')},
 protocols={a:protocol(root,a) for a in ('A','C')},provider='anthropic:claude-sonnet-5-5',CPUs_per_job=8,
 search_time_limit='72:00:00',real_api_calls_in_repair=0,local_related_tests=counts['tests'],
 local_related_failed=counts['failures']+counts['errors'],local_related_skipped=counts['skipped'],
 inherited_provider_calls={'A':3,'C':2},inherited_parameter_attempts={'A':400,'C':0},automatic_monitoring=False)
(b/'validation_repair_plan_20261104.json').write_text(json.dumps(plan,indent=2)+'\n')
print(json.dumps(dict(status=plan['status'],patch_files=len(files),manifest_files=len(new['files']),
 patch_bytes=archive.stat().st_size,source_hash=NEW_SOURCE,manifest_sha256=plan['manifest_sha256'],tests=counts)))

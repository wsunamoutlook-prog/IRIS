"""Build the exact operational patch; no network, submission or API calls."""
import hashlib,json,tarfile,io,xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime,timezone
from dm_discovery.search import source_fingerprint
from cluster.ac_sm200_20261103 import config,protocol
from cluster.ac_sm200_fence_repair import SOURCE,STOP_HASH
root=Path.cwd();evidence=root/'benchmarks/AC_SM200_20261103'
def sha(data):return hashlib.sha256(data).hexdigest()
def save(p,v):
 with p.open('x') as f:json.dump(v,f,indent=2,sort_keys=True)
xml=evidence/'json_fence_related_final_20261105.xml';s=ET.parse(xml).getroot()
suites=list(s) if s.tag=='testsuites' else [s]
counts={k:sum(int(n.get(k,0)) for n in suites) for k in ('tests','failures','errors','skipped')}
if counts['tests']<180 or any(counts[k] for k in ('failures','errors','skipped')):raise ValueError('Related tests incomplete or failed')
if source_fingerprint(root)!=SOURCE:raise ValueError('Scientific source changed')
old=(evidence/'deployment_manifest.validation1.json').read_bytes();manifest=json.loads(old)
files=['cluster/ac_sm200_fence_repair.py','cluster/test_ac_sm200_fence_repair.py','cluster/ac_sm200_20261103.py',
 'cluster/ac_sm200_prepare_20261103.sbatch','cluster/stage_ac_sm200_20261103.py','cluster/joint_sonnet.py',
 'cluster/sm_prompt_json.py','cluster/test_sm_prompt_json.py','docs/AC_SM200_JSON_FENCE_CONTINUATION_20261105.md']
patch={p:(root/p).read_bytes() for p in files}
for name in ('json_fence_related_final_20261105.xml','a7_fence_migration_replay_20261105.json','a7_json_fence_offline_repair_20261105.json','json_fence_local_permissions_20261105.json','json_fence_related_20261105.xml'):
 patch['deployment_local_evidence/'+name]=(evidence/name).read_bytes()
for p,b in patch.items():manifest['files'][p]=sha(b)
manifest.update(replaces_manifest_sha256=sha(old),json_fence_repair=dict(version=1,science_unchanged=True,
 parent_boundary='closed A7/C4',paid_calls_in_repair=0,failed_calls_refunded=False))
new=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
with (evidence/'deployment_manifest.fence1.json').open('xb') as f:f.write(new)
patch['deployment_manifest.json']=new
archive=evidence/'json_fence_patch_20261105.tar.gz'
with archive.open('xb') as out:
 with tarfile.open(fileobj=out,mode='w:gz') as tar:
  for name,b in patch.items():
   info=tarfile.TarInfo(name);info.size=len(b);info.mode=0o600;tar.addfile(info,io.BytesIO(b))
top=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
plan=dict(status='locally_ready',created_at=datetime.now(timezone.utc).isoformat(),project=str(top/'project_fence1'),
 base=str(top/'fence_campaign1'),parent=str(top/'validation_campaign1'),parent_project=str(top/'project_validation1'),
 numerical_reference_project=str(top/'project_prompt1'),continuation_kind='json_fence_20261105',
 source_hash=SOURCE,evaluator_version='deterministic-evaluator-0.30.1',
 dataset_hash='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e',
 inference_tier='approximate_recast',global_pvalue=None,parent_stop_hash=STOP_HASH,
 parent_manifest_sha256=sha(old),manifest_sha256=sha(new),patch_sha256=sha(archive.read_bytes()),
 patch_files={p:sha(b) for p,b in patch.items()},local_related_passed=counts['tests'],
 local_related_failed=counts['failures']+counts['errors'],local_related_skipped=counts['skipped'],
 stage_script_sha256=sha((evidence/'stage_json_fence_20261105.py').read_bytes()),
 configs={a:config(a).model_dump(mode='json') for a in ('A','C')},protocols={a:protocol(root,a) for a in ('A','C')},
 automatic_monitoring=False,real_api_calls_in_local_checks=0,physical_scores_in_local_checks=0)
save(evidence/'json_fence_plan_20261105.json',plan)
print(json.dumps(dict(status='ready',tests=counts,patch_bytes=archive.stat().st_size,source_hash=SOURCE,manifest_sha256=sha(new))))

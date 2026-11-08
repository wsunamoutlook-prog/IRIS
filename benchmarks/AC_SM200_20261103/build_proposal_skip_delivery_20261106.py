"""Package the minimal operational continuation; no network or paid calls."""
import hashlib
import io
import json
import tarfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from dm_discovery.search import source_fingerprint
from cluster.ac_sm200_20261103 import config, protocol
from cluster.ac_sm200_proposal_skip import SOURCE, check_protocol

root=Path.cwd();folder=root/'benchmarks/AC_SM200_20261103'
def sha(data):return hashlib.sha256(data).hexdigest()
def save(p,v):
    with p.open('x') as f:json.dump(v,f,indent=2,sort_keys=True)
xml=folder/'proposal_skip_related_frozen_20261106.xml';s=ET.parse(xml).getroot()
suites=list(s) if s.tag=='testsuites' else [s]
counts={k:sum(int(n.get(k,0)) for n in suites) for k in ('tests','failures','errors','skipped')}
if counts['tests']<290 or any(counts[k] for k in ('failures','errors','skipped')):raise ValueError('Related tests incomplete or failed')
if source_fingerprint(root)!=SOURCE:raise ValueError('Scientific source changed')
boundary=json.loads((folder/'proposal_skip_parent_boundary_20261106.json').read_text())
for arm in ('A','C'):
    check_protocol(boundary['arms'][arm]['protocol'],protocol(root,arm))
    if boundary['arms'][arm]['source_hash']!=SOURCE:raise ValueError('Parent scientific source differs')
replay=json.loads((folder/'proposal_skip_actual_replay_20261106.json').read_text())
if replay['status']!='passed' or replay['points']!=750:raise ValueError('Actual C12 replay did not pass')
old=(folder/'deployment_manifest.numerical_skip1.json').read_bytes();manifest=json.loads(old)
files=['cluster/ac_sm200_20261103.py','cluster/ac_sm200_proposal_skip.py',
    'cluster/ac_sm200_reuse_physics.py','cluster/prepare_ac_sm200_20261103.py',
    'cluster/c_agent_structure.py','cluster/sm_prompt_json.py','cluster/joint_sonnet.py','cluster/test_ac_sm200_20261103.py',
    'cluster/test_sm_prompt_json.py','cluster/test_ac_sm200_proposal_skip.py',
    'cluster/test_ac_sm200_unitarity_skip.py','cluster/test_ac_sm200_numerical_skip.py',
    'cluster/ac_sm200_prepare_20261103.sbatch','cluster/stage_ac_sm200_20261103.py',
    'docs/AC_SM200_PROPOSAL_SKIP_GOAL_20261106.md']
patch={p:(root/p).read_bytes() for p in files}
for name in ('proposal_skip_related_frozen_20261106.xml','proposal_skip_focused_20261106.xml','proposal_skip_parent_boundary_20261106.json','proposal_skip_actual_replay_20261106.json'):
    patch['deployment_local_evidence/'+name]=(folder/name).read_bytes()
for p,b in patch.items():manifest['files'][p]=sha(b)
manifest.update(replaces_manifest_sha256=sha(old),proposal_skip_repair=dict(version=1,science_unchanged=True,
    parent_boundary='closed A19/C12',paid_calls_in_repair=0,failed_calls_refunded=False,unscored_points_replayed=False))
new=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
with (folder/'deployment_manifest.proposal_skip1.json').open('xb') as f:f.write(new)
patch['deployment_manifest.json']=new
archive=folder/'proposal_skip_patch_20261106.tar.gz'
with archive.open('xb') as out:
    with tarfile.open(fileobj=out,mode='w:gz') as tar:
        for name,b in patch.items():
            info=tarfile.TarInfo(name);info.size=len(b);info.mode=0o600;tar.addfile(info,io.BytesIO(b))
top=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
plan=dict(status='locally_ready',created_at=datetime.now(timezone.utc).isoformat(),project=str(top/'project_proposal_skip1'),
    base=str(top/'proposal_skip_campaign1'),parent=str(top/'numerical_skip_campaign1'),parent_project=str(top/'project_numerical_skip1'),
    numerical_reference_project=str(top/'project_prompt1'),continuation_kind='proposal_skip_20261106',
    source_hash=SOURCE,evaluator_version='deterministic-evaluator-0.30.1',
    dataset_hash='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e',
    inference_tier='approximate_recast',global_pvalue=None,parent_stop_hash=boundary['stop_hash'],
    parent_manifest_sha256=sha(old),manifest_sha256=sha(new),patch_sha256=sha(archive.read_bytes()),
    patch_files={p:sha(b) for p,b in patch.items()},local_related_passed=counts['tests'],
    local_related_failed=counts['failures']+counts['errors'],local_related_skipped=counts['skipped'],
    stage_script_sha256=sha((folder/'stage_proposal_skip_20261106.py').read_bytes()),
    configs={a:config(a).model_dump(mode='json') for a in ('A','C')},protocols={a:protocol(root,a) for a in ('A','C')},
    automatic_monitoring=False,real_api_calls_in_local_checks=0,physical_scores_in_local_checks=0)
save(folder/'proposal_skip_plan_20261106.json',plan)
print(json.dumps(dict(status='ready',tests=counts,patch_bytes=archive.stat().st_size,source_hash=SOURCE,manifest_sha256=sha(new))))

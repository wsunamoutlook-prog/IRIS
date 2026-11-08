"""Stage the tested framing extension and validate while the old arms run."""
import base64
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from cluster.ac_sm200_20261103 import config, protocol
from cluster.ac_sm200_wrapper_continue import check_protocol, SOURCE
from dm_discovery.search import source_fingerprint

root=Path.cwd();folder=Path(__file__).resolve().parent
top='/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,v):
    with p.open('x') as f:json.dump(v,f,indent=2)
def counts(name):
    t=ET.parse(folder/name).getroot();s=list(t) if t.tag=='testsuites' else [t]
    return {k:sum(int(x.get(k,0)) for x in s) for k in ('tests','failures','errors','skipped')}
checks={n:counts(n) for n in ('bare_wrapper_related_20261107.xml','bare_wrapper_continuation_tests_final_20261107.xml')}
if sum(c['tests'] for c in checks.values())!=327 or any(c[k] for c in checks.values() for k in ('failures','errors','skipped')):
    raise ValueError('327 complete passing tests required')
replay=json.loads((folder/'bare_wrapper_actual_C15_replay_20261107.json').read_text())
if replay['status']!='passed' or replay['points']!=750 or not replay['raw_text_unchanged']:
    raise ValueError('Actual C15 replay missing')
if source_fingerprint(root)!=SOURCE:raise ValueError('Scientific source changed')
for arm in ('A','C'):
    old=json.loads((folder/f'proposal_skip_cluster_evidence_20261106/campaign/run_{arm}/contract.json').read_text())
    check_protocol(old['protocol'],protocol(root,arm))
    if old['config']!=config(arm).model_dump(mode='json'):raise ValueError('Search config changed')
before=(folder/'deployment_manifest.proposal_skip1.json').read_bytes()
manifest=json.loads(before)
names=('cluster/sm_prompt_json.py','cluster/test_sm_prompt_json.py',
       'cluster/ac_sm200_wrapper_continue.py','cluster/test_ac_sm200_wrapper_continue.py',
       'cluster/ac_sm200_wrapper_prepare.sbatch','cluster/ac_sm200_wrapper_continue.sbatch')
patch={n:(root/n).read_bytes() for n in names}
for n in (*checks,'bare_wrapper_actual_C15_replay_20261107.json'):
    patch['deployment_local_evidence/'+n]=(folder/n).read_bytes()
for n,b in patch.items():manifest['files'][n]=sha(b)
manifest.update(replaces_manifest_sha256=sha(before),bare_wrapper_repair=dict(version=1,
    scientific_source_unchanged=True,values_repaired=False,only_runtime_change='sm_prompt_json.py'))
after=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
with (folder/'deployment_manifest.proposal_skip2.json').open('xb') as f:f.write(after)
patch['deployment_manifest.json']=after
plan=dict(created_at=datetime.now(timezone.utc).isoformat(),status='locally_ready',
    project=top+'/project_proposal_skip2',base=top+'/proposal_skip_campaign2',
    parent=top+'/proposal_skip_campaign1',parent_project=top+'/project_proposal_skip1',
    parent_jobs={'A':'8491485','C':'8491486'},source_hash=SOURCE,
    evaluator_version='deterministic-evaluator-0.30.1',
    dataset_hash='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e',
    inference_tier='approximate_recast',global_pvalue=None,
    parent_manifest_sha256=sha(before),manifest_sha256=sha(after),
    patch_hashes={n:sha(b) for n,b in patch.items()},local_tests=checks,
    configs={a:config(a).model_dump(mode='json') for a in ('A','C')},
    protocols={a:protocol(root,a) for a in ('A','C')},
    real_api_calls_during_preparation=0,standing_automation_created=False)
save(folder/'bare_wrapper_plan_20261107.json',plan)
payload={n:base64.b64encode(b).decode() for n,b in patch.items()}
remote='''import base64,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
plan=json.loads(PLAN_VALUE);payload=json.loads(PAYLOAD_VALUE)
root=Path(plan['project']);base=Path(plan['base']);old=Path(plan['parent_project'])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v,exclusive=False):
 with p.open('x' if exclusive else 'w') as f:json.dump(v,f,indent=2);f.flush();os.fsync(f.fileno())
if root.exists() or base.exists():raise ValueError('Target already exists; inspect before repeating')
if sha(old/'deployment_manifest.json')!=plan['parent_manifest_sha256']:raise ValueError('Parent deployment changed')
queue=subprocess.check_output(['squeue','-h','-j',','.join(plan['parent_jobs'].values()),'-o','%i|%T'],text=True)
states=dict(line.split('|') for line in queue.strip().splitlines())
if any(states.get(j)!='RUNNING' for j in plan['parent_jobs'].values()):raise ValueError('Unexpected old-arm state')
root.mkdir();base.mkdir();(base/'scheduler_logs').mkdir()
save(base/'wrapper_fix_stage.json',plan,True)
prior=json.loads((old/'deployment_manifest.json').read_text())
for rel,h in prior['files'].items():
 src=old/rel;dst=root/rel
 if sha(src)!=h:raise ValueError('Changed original deployment file: '+rel)
 dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
for rel,encoded in payload.items():
 data=base64.b64decode(encoded,validate=True)
 if hashlib.sha256(data).hexdigest()!=plan['patch_hashes'][rel]:raise ValueError('Patch hash mismatch')
 dst=root/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
if sha(root/'deployment_manifest.json')!=plan['manifest_sha256']:raise ValueError('New manifest mismatch')
manifest=json.loads((root/'deployment_manifest.json').read_text())
for rel,h in manifest['files'].items():
 if sha(root/rel)!=h:raise ValueError('New deployment bytes differ: '+rel)
for name in ('.venv-cluster','.venv-wimpydd','.validation-packages'):
 (root/name).symlink_to((old/name).resolve(),target_is_directory=True)
for name in ('logs','cache'):(root/name).mkdir(exist_ok=True)
sys.path[:0]=[str(root/'src'),str(root)]
from dm_discovery.search import source_fingerprint
from cluster.ac_sm200_20261103 import config,protocol
if source_fingerprint(root)!=plan['source_hash'] or source_fingerprint(old)!=plan['source_hash']:
 raise ValueError('Scientific source mismatch')
if {a:config(a).model_dump(mode='json') for a in ('A','C')}!=plan['configs'] or {a:protocol(root,a) for a in ('A','C')}!=plan['protocols']:
 raise ValueError('Search contract changed')
for name in ('expected_experiment.json','expected_SM_experiment.json'):
 if (root/name).read_bytes()!=(old/name).read_bytes():raise ValueError('Experimental inputs changed')
args=['sbatch','--parsable',f'--output={base}/scheduler_logs/check_%j.out',f'--error={base}/scheduler_logs/check_%j.err',str(root/'cluster/ac_sm200_wrapper_prepare.sbatch'),str(root),str(base),str(old)]
receipt=dict(status='submitting_validation_only',jobs={'preparation':dict(status='pending_or_unknown',command=args)},parent_jobs=plan['parent_jobs'],real_api_calls=0)
save(base/'submission.json',receipt,True)
raw=subprocess.check_output(args,text=True).strip();job=raw.split(';')[0]
if not job.isdigit():raise ValueError('Unknown sbatch outcome; inspect before retry')
receipt['jobs']['preparation'].update(status='submitted',job_id=job)
receipt['status']='validation_submitted_old_search_uninterrupted';save(base/'submission.json',receipt)
print(json.dumps(receipt))
'''.replace('PLAN_VALUE',repr(json.dumps(plan))).replace('PAYLOAD_VALUE',repr(json.dumps(payload)))
with (folder/'stage_bare_wrapper_exact_20261107.py').open('x') as f:f.write(remote)
ssh=['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu']
# Use the existing verified environment only for read-only staging imports.
script=f'''set -euo pipefail
module load python/3.13.5-dz6t
{top}/project_proposal_skip1/.venv-cluster/bin/python - <<'STAGE_PY'
{remote}
STAGE_PY
'''
p=subprocess.run(ssh+['bash -l -s'],input=script,text=True,capture_output=True)
save(folder/'bare_wrapper_stage_result_20261107.json',dict(returncode=p.returncode,stdout=p.stdout,stderr=p.stderr))
if p.returncode:print(p.stderr);print(p.stdout[-2000:]);raise SystemExit(p.returncode)
receipt=json.loads(p.stdout);save(folder/'submission_proposal_skip2_validation.json',receipt)
print(json.dumps(dict(status=receipt['status'],preparation=receipt['jobs']['preparation']['job_id'],manifest_sha256=plan['manifest_sha256'])))

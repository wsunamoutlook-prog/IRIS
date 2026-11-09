"""Stage the exact tested context repair; frozen science and old runs preserved."""
import base64,hashlib,json,subprocess,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from pathlib import Path
from cluster.ac_sm200_20261103 import config,protocol
from cluster.ac_sm200_context_repair import check_protocol,SOURCE
from dm_discovery.search import source_fingerprint
root=Path.cwd();folder=Path(__file__).resolve().parent
top='/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,v):
 with p.open('x') as f:json.dump(v,f,indent=2)
def counts(name):
 t=ET.parse(folder/name).getroot();s=list(t) if t.tag=='testsuites' else [t]
 return {k:sum(int(x.get(k,0)) for x in s) for k in ('tests','failures','errors','skipped')}
checks={'context_related_v2.xml':counts('context_related_v2.xml')}
if checks['context_related_v2.xml']!={'tests':367,'failures':0,'errors':0,'skipped':0}:
 raise ValueError('Complete 367-test operational regression required')
if source_fingerprint(root)!=SOURCE:raise ValueError('Scientific source changed')
parents=json.loads((root/'cluster/fixtures/context_budget_parent_protocols.json').read_text())['arms']
for arm in ('A','C'):check_protocol(parents[arm],protocol(root,arm))
before=(root/'benchmarks/AC_SM200_20261103/deployment_manifest.proposal_skip2.json').read_bytes()
manifest=json.loads(before)
names=('cluster/a_agent_structure.py','cluster/c_agent_structure.py','cluster/ac_sm200_20261103.py',
 'cluster/context_presentation.py','cluster/ac_sm200_context_repair.py','cluster/ac_sm200_reuse_physics.py',
 'cluster/test_context_presentation.py','cluster/test_ac_sm200_context_repair.py',
 'cluster/test_ac_sm200_proposal_skip.py','cluster/test_ac_sm200_fence_repair.py',
 'cluster/fixtures/context_budget_C47.json','cluster/fixtures/context_budget_parent_protocols.json',
 'cluster/ac_sm200_context_prepare.sbatch','cluster/ac_sm200_context_continue.sbatch',
 'docs/AC_SM200_CONTEXT_BUDGET_GOAL_20261108.md')
patch={n:(root/n).read_bytes() for n in names}
for n in (*checks,'context_budget_parent_boundary_20261108.json'):
 patch['deployment_local_evidence/'+n]=(folder/n).read_bytes()
for n,b in patch.items():manifest['files'][n]=sha(b)
manifest.update(replaces_manifest_sha256=sha(before),context_capacity_repair=dict(version=2,
 scientific_source_unchanged=True,physics_and_native_bounds_unchanged=True,complete_bins=True,
 presentation='readable exact tables and repeated-value references',
 scoreboard='explicit bounded advisory view; complete archived rounds, native coverage and seen IDs retained',
 preflight='actual full history and parameter records and complete diagnostic bins'))
after=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
with (folder/'deployment_manifest.context_budget2.json').open('xb') as f:f.write(after)
patch['deployment_manifest.json']=after
plan=dict(created_at=datetime.now(timezone.utc).isoformat(),status='locally_ready',
 project=top+'/project_context_budget2',base=top+'/context_budget_campaign2',
 parent=top+'/proposal_skip_campaign2',parent_project=top+'/project_proposal_skip2',
 parent_jobs={'A':'8518147','C':'8518148'},source_hash=SOURCE,
 evaluator_version='deterministic-evaluator-0.30.1',
 dataset_hash='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e',
 inference_tier='approximate_recast',global_pvalue=None,
 parent_manifest_sha256=sha(before),manifest_sha256=sha(after),
 patch_hashes={n:sha(b) for n,b in patch.items()},local_tests=checks,
 configs={a:config(a).model_dump(mode='json') for a in ('A','C')},
 protocols={a:protocol(root,a) for a in ('A','C')},
 real_api_calls_during_preparation=0,standing_automation_created=False)
save(folder/'context_budget_plan_v2.json',plan)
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
text=subprocess.check_output(['sacct','-X','-n','-j',','.join(plan['parent_jobs'].values()),'--format=JobID,State,ExitCode','-P'],text=True)
states={p[0]:p[1:] for line in text.splitlines() if len(p:=line.strip().split('|'))==3}
if states.get(plan['parent_jobs']['A'])!=['FAILED','75:0'] or states.get(plan['parent_jobs']['C'])!=['FAILED','1:0']:
 raise ValueError('Parent stopped boundary changed')
root.mkdir();base.mkdir();(base/'scheduler_logs').mkdir()
save(base/'context_budget_stage.json',plan,True)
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
args=['sbatch','--parsable',f'--output={base}/scheduler_logs/check_%j.out',f'--error={base}/scheduler_logs/check_%j.err',str(root/'cluster/ac_sm200_context_prepare.sbatch'),str(root),str(base),str(old)]
receipt=dict(status='submitting_validation_only',jobs={'preparation':dict(status='pending_or_unknown',command=args)},parent_jobs=plan['parent_jobs'],real_api_calls=0)
save(base/'submission.json',receipt,True)
raw=subprocess.check_output(args,text=True).strip();job=raw.split(';')[0]
if not job.isdigit():raise ValueError('Unknown sbatch outcome; inspect before retry')
receipt['jobs']['preparation'].update(status='submitted',job_id=job)
receipt['status']='validation_submitted_parent_preserved';save(base/'submission.json',receipt)
print(json.dumps(receipt))
'''.replace('PLAN_VALUE',repr(json.dumps(plan))).replace('PAYLOAD_VALUE',repr(json.dumps(payload)))
with (folder/'stage_context_budget_exact_v2.py').open('x') as f:f.write(remote)
ssh=['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu']
# Use the existing verified environment only for read-only staging imports.
script=f'''set -euo pipefail
module load python/3.13.5-dz6t
{top}/project_proposal_skip2/.venv-cluster/bin/python - <<'STAGE_PY'
{remote}
STAGE_PY
'''
p=subprocess.run(ssh+['bash -l -s'],input=script,text=True,capture_output=True)
save(folder/'context_budget_stage_result_v2.json',dict(returncode=p.returncode,stdout=p.stdout,stderr=p.stderr))
if p.returncode:print(p.stderr);print(p.stdout[-2000:]);raise SystemExit(p.returncode)
receipt=json.loads(p.stdout);save(folder/'submission_context_budget_validation_v2.json',receipt)
print(json.dumps(dict(status=receipt['status'],preparation=receipt['jobs']['preparation']['job_id'],manifest_sha256=plan['manifest_sha256'])))

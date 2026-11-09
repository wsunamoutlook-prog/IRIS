"""Retrieve a small whitelist of context-repair evidence; never credentials."""
import base64,hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
folder=Path(__file__).resolve().parent
remote='''import base64,hashlib,json
from pathlib import Path
T=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
R=T/'project_context_budget2';B=T/'context_budget_campaign2'
paths={}
for rel in ('deployment_manifest.json','logs/ac_sm200_preparation.json','logs/ac_sm200_related.xml','logs/physics_validation_origin.json','logs/validation_summary.json'):
 paths['project/'+rel]=R/rel
for rel in ('submission.json','submission.validation_only.json','context_continuation_submission.json','continuation_prepared.json','context_budget_stage.json'):
 paths['campaign/'+rel]=B/rel
for arm,rounds in (('A',(94,95)),('C',(47,48))):
 for rel in ('contract.json','contract.before_context_budget.json','context_budget_continuation.json'):
  paths[f'campaign/run_{arm}/'+rel]=B/f'run_{arm}'/rel
 for r in rounds:
  rel=f'rounds/{r:04d}.json';paths[f'campaign/run_{arm}/'+rel]=B/f'run_{arm}'/rel
files={}
for name,path in paths.items():
 if path.exists():
  data=path.read_bytes();files[name]={'sha256':hashlib.sha256(data).hexdigest(),'data':base64.b64encode(data).decode()}
print(json.dumps({'project':str(R),'base':str(B),'files':files}))
'''
p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu','python3 -B -'],input=remote,text=True,capture_output=True)
if p.returncode:print(p.stderr);raise SystemExit(p.returncode)
x=json.loads(p.stdout);stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
out=folder/'cluster_evidence_v2'/stamp;out.mkdir(parents=True)
proof={'at_utc':stamp,'project':x['project'],'base':x['base'],'files':{}}
for name,item in x['files'].items():
 data=base64.b64decode(item['data'],validate=True);assert hashlib.sha256(data).hexdigest()==item['sha256']
 path=out/name;path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(data)
 proof['files'][name]={'sha256':item['sha256'],'bytes':len(data)}
with (out/'retrieval.json').open('x') as f:json.dump(proof,f,indent=2)
print(json.dumps({'path':str(out),'files':len(proof['files'])}))

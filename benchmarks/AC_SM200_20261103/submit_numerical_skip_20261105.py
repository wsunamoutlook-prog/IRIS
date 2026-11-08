"""Upload the exact reviewed delivery, then make one durable Slurm submission."""
import base64
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

folder=Path(__file__).resolve().parent
top='/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103'
ssh=['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu']
names=('numerical_skip_plan_20261105.json','numerical_skip_patch_20261105.tar.gz','stage_numerical_skip_20261105.py')
payload={name:base64.b64encode((folder/name).read_bytes()).decode() for name in names}
upload="""import base64,hashlib,json,os
from pathlib import Path
top=Path(TOP_LITERAL)
payload=json.loads(PAYLOAD_LITERAL)
for name in payload:
 if (top/name).exists():raise ValueError('Existing upload: inspect before resubmission: '+name)
receipt={}
for name,encoded in payload.items():
 data=base64.b64decode(encoded,validate=True)
 with (top/name).open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 receipt[name]=hashlib.sha256(data).hexdigest()
print(json.dumps(receipt))
""".replace('TOP_LITERAL',repr(top)).replace('PAYLOAD_LITERAL',repr(json.dumps(payload)))
p=subprocess.run(ssh+['python3 -B -'],input=upload,text=True,capture_output=True)
if p.returncode:print(p.stderr);raise SystemExit(p.returncode)
uploaded=json.loads(p.stdout)
if uploaded!={n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in names}:
    raise ValueError('Upload hashes differ')
with (folder/'numerical_skip_upload_20261105.json').open('x') as f:
    json.dump(dict(at_utc=datetime.now(timezone.utc).isoformat(),files=uploaded),f,indent=2)
script=f'''set -euo pipefail
module load python/3.13.5-dz6t
cd {top}
{top}/project_unitarity_skip1/.venv-cluster/bin/python -u {top}/stage_numerical_skip_20261105.py
'''
p=subprocess.run(ssh+['bash -l -s'],input=script,text=True,capture_output=True)
with (folder/'numerical_skip_stage_20261105.json').open('x') as f:
    json.dump(dict(at_utc=datetime.now(timezone.utc).isoformat(),returncode=p.returncode,stdout=p.stdout,stderr=p.stderr),f,indent=2)
if p.returncode:
    print(p.stderr);print(p.stdout[-2000:]);raise SystemExit(p.returncode)
receipt=json.loads(p.stdout.splitlines()[-1])
with (folder/'submission_numerical_skip1.json').open('x') as f:json.dump(receipt,f,indent=2)
print(json.dumps(dict(status=receipt['status'],jobs={k:v['job_id'] for k,v in receipt['jobs'].items()},
    source_hash=receipt['source_hash'],automatic_monitoring=False)))

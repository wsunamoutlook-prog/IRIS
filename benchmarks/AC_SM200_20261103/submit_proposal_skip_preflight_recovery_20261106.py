"""One audited replacement of timed-out preparation and unstarted dependents."""
import base64
import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = '/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103'
ROOT = TOP + '/project_proposal_skip1'
BASE = TOP + '/proposal_skip_campaign1'
name = 'resume_proposal_skip_preflight_20261106.py'
batch = f'''#!/bin/bash
#SBATCH --job-name=AImplitude-SM200-preflight
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
set -euo pipefail
umask 077
cd {ROOT}
module load python/3.13.5-dz6t
export PYTHONPATH="{ROOT}/src:{ROOT}:{ROOT}/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${{SLURM_TMPDIR:-/tmp}}/aimplitude-recheck-${{SLURM_JOB_ID:?}}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"{ROOT}/.venv-cluster/bin/python" cluster/check_environment.py "{ROOT}"
"{ROOT}/.venv-cluster/bin/python" cluster/abc100_manifest.py --check deployment_manifest.json
"{ROOT}/.venv-cluster/bin/python" -u "{TOP}/{name}"
'''
files = {name: (HERE / name).read_bytes(), 'resume_proposal_skip_preflight_20261106.sbatch': batch.encode()}
payload = {n: base64.b64encode(b).decode() for n, b in files.items()}
script = '''import base64,hashlib,json,os,subprocess
from datetime import datetime,timezone
from pathlib import Path
top=Path(TOP_VALUE);root=top/'project_proposal_skip1';base=top/'proposal_skip_campaign1'
payload=json.loads(PAYLOAD_VALUE)
receipt_path=base/'preflight_timeout_recovery_submission.json'
def save(path,value,exclusive=False):
 with path.open('x' if exclusive else 'w') as f:json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
if receipt_path.exists():raise ValueError('Recovery already attempted; inspect before resubmission')
original=json.loads((base/'submission.json').read_text())
if {k:v['job_id'] for k,v in original['jobs'].items()}!={'preparation':'8483001','A':'8483002','C':'8483003'}:
 raise ValueError('Unexpected current submission')
account=subprocess.check_output(['sacct','-X','-n','-j','8483001,8483002,8483003','--format=JobID,State','-P'],text=True)
states=dict(line.strip().split('|') for line in account.splitlines() if line.strip())
if states.get('8483001')!='TIMEOUT' or any(states.get(j,'').split()[0] not in ('PENDING','CANCELLED') for j in ('8483002','8483003')):
 raise ValueError('Original jobs not at confirmed preflight-only timeout boundary: '+str(states))
if (base/'continuation_prepared.json').exists() or not all((base/f'run_{a}'/'proposal_skip_continuation.json').exists() for a in ('A','C')):
 raise ValueError('Expected completed clones and unfinished preflight')
receipt=dict(status='preparing',created_at=datetime.now(timezone.utc).isoformat(),jobs={},original_states=states,files={})
save(receipt_path,receipt,True)
for name,encoded in payload.items():
 data=base64.b64decode(encoded,validate=True)
 with (top/name).open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 receipt['files'][name]=hashlib.sha256(data).hexdigest()
save(receipt_path,receipt)
for j in ('8483002','8483003'):
 if states[j]=='PENDING':subprocess.run(['scancel',j],check=True)
save(base/'submission.before_preflight_timeout.json',original,True)
for arm in ('preparation','A','C'):
 if arm=='preparation':
  args=['sbatch','--parsable','--dependency=afterany:8483001',f'--output={base}/scheduler_logs/recheck_%j.out',f'--error={base}/scheduler_logs/recheck_%j.err',str(top/'resume_proposal_skip_preflight_20261106.sbatch')]
 else:
  dep=receipt['jobs']['preparation']['job_id']
  args=['sbatch','--parsable',f'--job-name=AImplitude-{arm}-SM200',f'--dependency=afterok:{dep}','--kill-on-invalid-dep=yes',f'--output={base}/scheduler_logs/{arm}_%j.out',f'--error={base}/scheduler_logs/{arm}_%j.err',str(root/'cluster/ac_sm200_run_20261103.sbatch'),str(root),str(base),arm,'--resume']
 receipt['jobs'][arm]=dict(status='submission_pending_or_unknown',command=args);save(receipt_path,receipt)
 raw=subprocess.check_output(args,text=True).strip();job=raw.split(';')[0]
 if not job.isdigit():raise ValueError('Unknown submission result; inspect receipt before retry')
 receipt['jobs'][arm].update(status='submitted',job_id=job);save(receipt_path,receipt)
replacement=dict(original,jobs=receipt['jobs'],recovery_of_preparation='8483001',previous_jobs={k:v['job_id'] for k,v in original['jobs'].items()})
save(base/'submission.json',replacement)
receipt['status']='submitted';save(receipt_path,receipt)
print(json.dumps(receipt))
'''.replace('TOP_VALUE',repr(TOP)).replace('PAYLOAD_VALUE',repr(json.dumps(payload)))
ssh=['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu','python3 -B -']
p=subprocess.run(ssh,input=script,text=True,capture_output=True)
if p.returncode:
    print(p.stderr);print(p.stdout);raise SystemExit(p.returncode)
r=json.loads(p.stdout)
assert r['files']=={n:hashlib.sha256(b).hexdigest() for n,b in files.items()}
with (HERE/'preflight_timeout_recovery_submission_20261106.json').open('x') as f:json.dump(r,f,indent=2)
print(json.dumps(dict(status=r['status'],jobs={k:v['job_id'] for k,v in r['jobs'].items()})))

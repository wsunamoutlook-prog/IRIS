"""After cluster validation, queue the continuation and request closed pauses."""
import json
import subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
TOP='/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103'
remote='''import hashlib,json,os,subprocess,sys,xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime,timezone
top=Path(TOP_VALUE);root=top/'project_proposal_skip2';base=top/'proposal_skip_campaign2'
plan=json.loads((base/'wrapper_fix_stage.json').read_text());parent=Path(plan['parent'])
def save(path,value,exclusive=False):
 with path.open('x' if exclusive else 'w') as f:json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
path=base/'boundary_switch_submission.json'
if path.exists():raise ValueError('Boundary switch already attempted; inspect before repeating')
submission=json.loads((base/'submission.json').read_text());prep=submission['jobs']['preparation']['job_id']
if submission['status']!='validation_submitted_old_search_uninterrupted':raise ValueError('Unexpected staging status')
text=subprocess.check_output(['sacct','-X','-n','-j',prep,'--format=JobID,State,ExitCode','-P'],text=True)
if text.strip()!=prep+'|COMPLETED|0:0':raise ValueError('Cluster validation not yet successfully completed')
queue=subprocess.check_output(['squeue','-h','-j',','.join(plan['parent_jobs'].values()),'-o','%i|%T'],text=True)
states=dict(line.split('|') for line in queue.strip().splitlines())
if any(states.get(j)!='RUNNING' for j in plan['parent_jobs'].values()):raise ValueError('Old arm stopped unexpectedly; inspect first')
if (parent/'STOP_AC.json').exists():raise ValueError('A new fault needs diagnosis first')
if hashlib.sha256((root/'deployment_manifest.json').read_bytes()).hexdigest()!=plan['manifest_sha256']:
 raise ValueError('Frozen deployment changed')
sys.path[:0]=[str(root/'src'),str(root)]
from cluster.prepare_ac_sm200_20261103 import verify
ready=verify(root,base)
t=ET.parse(root/'logs/ac_sm200_related.xml').getroot();s=list(t) if t.tag=='testsuites' else [t]
counts={k:sum(int(x.get(k,0)) for x in s) for k in ('tests','failures','errors','skipped')}
if counts!={'tests':327,'failures':0,'errors':0,'skipped':0}:raise ValueError('Cluster regression not complete')
receipt=dict(status='submitting_before_pause',at_utc=datetime.now(timezone.utc).isoformat(),
 validation_job=prep,cluster_tests=counts,parent_jobs=plan['parent_jobs'],jobs={},signals={})
save(path,receipt,True)
for arm in ('preparation','A','C'):
 if arm=='preparation':
  parents=':'.join(plan['parent_jobs'].values())
  args=['sbatch','--parsable',f'--dependency=afterok:{prep},afterany:{parents}','--kill-on-invalid-dep=yes',f'--output={base}/scheduler_logs/continue_%j.out',f'--error={base}/scheduler_logs/continue_%j.err',str(root/'cluster/ac_sm200_wrapper_continue.sbatch'),str(root),str(base),str(parent)]
 else:
  dep=receipt['jobs']['preparation']['job_id']
  args=['sbatch','--parsable',f'--job-name=AImplitude-{arm}-SM200',f'--dependency=afterok:{dep}','--kill-on-invalid-dep=yes',f'--output={base}/scheduler_logs/{arm}_%j.out',f'--error={base}/scheduler_logs/{arm}_%j.err',str(root/'cluster/ac_sm200_run_20261103.sbatch'),str(root),str(base),arm,'--resume']
 receipt['jobs'][arm]=dict(status='submission_pending_or_unknown',command=args);save(path,receipt)
 raw=subprocess.check_output(args,text=True).strip();job=raw.split(';')[0]
 if not job.isdigit():raise ValueError('Unknown sbatch result; inspect before resubmission')
 receipt['jobs'][arm].update(status='submitted',job_id=job);save(path,receipt)
save(base/'submission.validation_only.json',submission,True)
submission.update(status='continuation_queued_awaiting_old_boundaries',jobs=dict(validation=submission['jobs']['preparation'],**receipt['jobs']))
save(base/'submission.json',submission)
for arm,job in plan['parent_jobs'].items():
 receipt['signals'][arm]=dict(job_id=job,status='signal_pending_or_unknown');save(path,receipt)
 subprocess.run(['scancel','--signal=USR1','--batch',job],check=True)
 receipt['signals'][arm]['status']='graceful_boundary_pause_requested';save(path,receipt)
receipt['status']='queued_and_boundary_pauses_requested';save(path,receipt)
print(json.dumps(receipt))
'''.replace('TOP_VALUE',repr(TOP))
ssh=['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu']
script=f'''set -euo pipefail
module load python/3.13.5-dz6t
{TOP}/project_proposal_skip2/.venv-cluster/bin/python - <<'SWITCH_PY'
{remote}
SWITCH_PY
'''
p=subprocess.run(ssh+['bash -l -s'],input=script,text=True,capture_output=True)
if p.returncode:print(p.stderr);print(p.stdout);raise SystemExit(p.returncode)
r=json.loads(p.stdout)
with (HERE/'bare_wrapper_boundary_switch_20261107.json').open('x') as f:json.dump(r,f,indent=2)
print(json.dumps(dict(status=r['status'],jobs={k:v['job_id'] for k,v in r['jobs'].items()},signals=r['signals'])))

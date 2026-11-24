"""One-time C198 continuation submission after completed, hash-bound preparation.

The compute application uses its established private authentication loader.
This submission controller never reads or transports credential contents.
Never rerun after an uncertain response: inspect the saved submission intent.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import subprocess

HERE=Path(__file__).resolve().parent
REMOTE=r'''
import json,hashlib,os,subprocess
from pathlib import Path
from datetime import datetime,timezone
root=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_context_budget2')
e=Path(preparation['evidence']);target=Path(preparation['target']);parent=Path(preparation['parent'])
def load(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,value):
 with p.open('x') as f:json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
def cmd(args):return subprocess.check_output(args,text=True,env={**os.environ,'TZ':'UTC'},timeout=30)
if (e/'live_submission_started.json').exists() or (target.parent/'submission.json').exists():
 raise ValueError('Prior live submission intent/receipt exists; inspect rather than repeat')
if cmd(['squeue','-h','-u','wsun47','-o','%i|%j|%T']).strip():
 raise ValueError('Active allocations require review before unique continuation')
jid=str(preparation['job_id'])
if jid+'|COMPLETED|0:0' not in cmd(['sacct','-j',jid,'-Pn','--format=JobID,State,ExitCode']).splitlines():
 raise ValueError('Offline preparation is not COMPLETED/0:0')
p=load(e/'preparation_passed.json');stage=load(e/'stage_manifest.json')
if sha(e/'stage_manifest.json')!=preparation['stage_manifest_sha256']:raise ValueError('Stage manifest changed')
if (p['status']!='passed' or p['slurm_job_id']!=jid or p['target']!=str(target) or p['next_round']!=198
    or p['proposal_cap_new']!=250 or p['point_cap']!=200000 or p['real_api_calls'] or p['search_submitted']):
 raise ValueError('Wrong preparation scope')
for path,h in ((target/'c250_migration.json',p['receipt_sha256']),
    (e/'authorization.json',p['authorization_sha256']),
    (e/'verification_01/verification.json',p['release_sha256'])):
 if sha(path)!=h:raise ValueError('Preparation proof changed: '+str(path))
for name,h in stage['runtime_manifest'].items():
 if sha(root/name)!=h:raise ValueError('Runtime changed: '+name)
for name,h in stage['protected_files_sha256'].items():
 if sha(Path(name))!=h:raise ValueError('Original evidence changed: '+name)
claim=load(parent/'memory_continuation_claim.json')
if claim['target']!=str(target):raise ValueError('Parent claimed by another continuation')
contract=load(target/'contract.json');cfg=contract['config']
if cfg['arm']!='C' or cfg['rounds']!=250 or cfg['api_budget']!=250 or cfg['point_budget']!=200000 or cfg['workers']!=8:
 raise ValueError('Unapproved search settings')
if len(list((target/'rounds').glob('*.json')))!=197 or (target/'contexts/0198.json').exists():
 raise ValueError('Target already advanced; inspect rather than submit again')
for name in ('STOP_AC.json','STOP_CONTEXT_C.json'):
 if (target.parent/name).exists():raise ValueError('New stop marker exists')
script=e/'run_C250.sbatch'
with script.open('x') as f:f.write(batch_script)
if sha(script)!=batch_sha256:raise ValueError('Batch script changed')
launcher=e/'launch_C250.py'
with launcher.open('x') as f:f.write(launcher_source)
if sha(launcher)!=launcher_sha256:raise ValueError('Application launcher changed')
save(e/'live_launch_manifest.json',dict(files={'run_C250.sbatch':batch_sha256,'launch_C250.py':launcher_sha256},
 authentication='existing application private loader on compute node; no credential retrieval or logging',
 adapter_offline_verification=launch_check,
 authorization_sha256=p['authorization_sha256'],preparation_sha256=sha(e/'preparation_passed.json')))
command=['sbatch','--parsable','--export=ALL','--output='+str(target.parent/'C_%j.out'),
 '--error='+str(target.parent/'C_%j.err'),str(script),str(root),str(e),str(target)]
save(e/'live_submission_started.json',dict(at_utc=datetime.now(timezone.utc).isoformat(),command=command,
 preparation_sha256=sha(e/'preparation_passed.json'),batch_sha256=batch_sha256,
 authorization_sha256=p['authorization_sha256'],old_stop_preserved=True,automation_changed_by_submission=False,
 monitoring_status_at_submission='ACTIVE, user-authorized two-hour heartbeat'))
result=subprocess.run(command,text=True,capture_output=True)
receipt=dict(at_utc=datetime.now(timezone.utc).isoformat(),command=command,returncode=result.returncode,
 stdout=result.stdout,stderr=result.stderr,project=str(root),parent=str(parent),target=str(target),
 preparation_job_id=jid,preparation_evidence=str(e),preparation_sha256=sha(e/'preparation_passed.json'),
 batch_sha256=batch_sha256,launcher_sha256=launcher_sha256,proposal_cap=250,point_cap=200000,first_new_round=198,
 original_A_job='8654293',original_C_job='8952270',automation_changed_by_submission=False,
 monitoring_status_at_submission='ACTIVE, user-authorized two-hour heartbeat')
if result.returncode==0:
 job=result.stdout.strip().split(';')[0]
 if not job.isdecimal():raise ValueError('Uncertain submission; inspect intent and queue')
 receipt.update(status='submitted_not_yet_verified_running',jobs=dict(C=dict(job_id=job,cpus=8),
   A=dict(job_id='8654293',state='completed_not_restarted')))
else:receipt['status']='submission_failed_inspect_before_retry'
save(e/'live_submission.json',receipt)
save(target.parent/'submission.json',receipt)
print(json.dumps(receipt),flush=True)
if result.returncode:raise SystemExit(result.returncode)
'''


def main():
    preparation=json.loads((HERE/'preparation_submission_v2.json').read_text())
    batch=(HERE/'run_C250.sbatch').read_text()
    launcher=(HERE/'launch_C250.py').read_text()
    check=json.loads((HERE/'launch_adapter_check.json').read_text())
    if check['status']!='passed' or check['launcher_sha256']!=hashlib.sha256(launcher.encode()).hexdigest():
        raise ValueError('Authentication adapter is not verified')
    values=dict(preparation=preparation,batch_script=batch,batch_sha256=hashlib.sha256(batch.encode()).hexdigest(),
        launcher_source=launcher,launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest(),launch_check=check)
    script='\n'.join(n+'='+repr(v) for n,v in values.items())+'\n'+REMOTE
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    result=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes',
        '-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu','python3 -B -'],
        input=script,text=True,capture_output=True,timeout=120)
    evidence=dict(returncode=result.returncode,stdout=result.stdout,stderr=result.stderr)
    with (HERE/('live_submission_attempt_'+stamp+'.json')).open('x') as f:json.dump(evidence,f,indent=2)
    if result.returncode:print(json.dumps(evidence));raise SystemExit('Inspect before retry')
    receipt=json.loads(result.stdout)
    with (HERE/'live_submission.json').open('x') as f:json.dump(receipt,f,indent=2)
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()

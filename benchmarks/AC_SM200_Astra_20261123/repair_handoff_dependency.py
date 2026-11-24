"""Reconcile the rejected Slurm dependency without changing the staged release."""
import json
import subprocess
from dispatch import HERE, SSH


REMOTE = r'''
import datetime,hashlib,json,os,re,subprocess
from pathlib import Path
os.umask(0o077)
os.environ['TZ']='UTC'
campaign=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/context_budget_campaign_Astra_20261123')
d=campaign/'maintenance/handoff'
def read(p):return json.loads(p.read_text())
def save(p,data):
    with p.open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2);f.write(chr(10));f.flush();os.fsync(f.fileno())
def ask(args):return subprocess.check_output(args,text=True,timeout=35).strip()
original=read(d/'submission_intent.json')
error=read(d/'submission_diagnostic.json')
if (original['stage']!='handoff' or original['model']!='gpt-6.2-astra' or original['target']!=str(campaign/'run_C')
        or original['preparation_job_id']!='9519028' or original['model_access_job_id']!='9519072'
        or error['returncode']!=1 or error['stdout'] or 'Batch job submission failed: Job dependency problem' not in error['stderr']):
    raise ValueError('Not the confirmed original dependency rejection')
if (d/'submission.json').exists():
    receipt=read(d/'submission.json')
    if receipt.get('stage')!='handoff' or receipt.get('paid_search') is not False:raise ValueError('Unexpected receipt')
    print(json.dumps(receipt));raise SystemExit
if ((d/'submission_intent_02.json').exists() or (campaign/'submission.json').exists() or (campaign/'maintenance/run').exists()):
    raise ValueError('Another handoff or live attempt requires inspection')
expected={'activate.py':'c7e22901cd3673de795fb7f1caaf194e4ff7e11c782bab8bac5030b6834428de',
          'handoff.sbatch':'6f09c47a0798afa7eff021e5eb8b38a3c2a384a3a8dd5db6e146f72b13355b1e'}
if read(d/'manifest.json')!=expected or original['files_sha256']!=expected:
    raise ValueError('Changed handoff release')
for name,h in expected.items():
    if hashlib.sha256((d/name).read_bytes()).hexdigest()!=h:raise ValueError('Staged handoff was modified')
acc=campaign/'maintenance/access_after_update_001'
if read(acc/'model_access.json')!={'status':'passed_model_lookup','offline':False,'model':'gpt-6.2-astra','generation_requests':0}:
    raise ValueError('Missing exact model access')
access=original['model_access_job_id']; prep=original['preparation_job_id']
lines=ask(['sacct','-j',access,'-nP','--format=JobIDRaw,State,ExitCode']).splitlines()
if not {access+'|COMPLETED|0:0',access+'.batch|COMPLETED|0:0'}.issubset(lines):
    raise ValueError('Access job is not successfully closed')
if read(campaign/'maintenance/prepare/manifest.json')!=original['run_files_sha256']:
    raise ValueError('Changed preparation files')
previous=ask(['sacct','-u','wsun47','-S','2026-11-23T09:30:00','--name=AImplitude-Astra-handoff','-nP','--format=JobIDRaw,State,ExitCode'])
queue=ask(['squeue','-h','-u','wsun47','-o','%i|%j|%T'])
if previous or not any(s.startswith(prep+'|') for s in queue.splitlines()):
    raise ValueError('An existing handoff or a finished preparation requires inspection')
for line in queue.splitlines():
    jid,name,state=line.split('|')
    if jid!=prep and (name.startswith('AImplitude-C-SM200') or str(campaign) in ask(['scontrol','show','job','-o',jid])):
        raise ValueError('An overlapping job already exists')
cmd=[v for v in original['command'] if v!='--dependency=afterok:'+prep+':'+access]
if len(cmd)+1!=len(original['command']):raise ValueError('Original dependency command differs')
cmd[1:1]=['--nodes=1','--dependency=afterok:'+prep]
now=lambda:datetime.datetime.now(datetime.timezone.utc).isoformat()
attempt=dict(original,command=cmd,previous_intent='submission_intent.json',previous_diagnostic=error,
             change='Depend on active preparation in Slurm; verify completed model access in accounting before and after.',
             prior_queue=queue,prior_handoff_accounting=previous,time_utc=now())
save(d/'submission_intent_02.json',attempt)
p=subprocess.run(cmd,text=True,capture_output=True,timeout=45)
match=re.fullmatch(r'([0-9]+)(?:;[A-Za-z0-9_.-]+)?',p.stdout.strip())
if p.returncode or not match:
    save(d/'submission_diagnostic_02.json',dict(returncode=p.returncode,stdout=p.stdout,stderr=p.stderr))
    raise ValueError('No confirmed receipt; reconcile before another action')
record=dict(attempt,job_id=match.group(1),jobs={},paid_search=False,status='submitted')
save(d/'submission.json',record)
print(json.dumps(record))
'''


if __name__=='__main__':
    p=subprocess.run([*SSH,'python3','-'],input=REMOTE,text=True,capture_output=True,timeout=90)
    if p.returncode:raise SystemExit(p.stderr)
    r=json.loads(p.stdout)
    path=HERE/'handoff_submission.json'
    if path.exists():
        if json.loads(path.read_text())!=r:raise ValueError('Existing local handoff receipt differs')
    else:
        with path.open('x') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({k:r[k] for k in ('stage','job_id','paid_search','preparation_job_id','model_access_job_id')}))

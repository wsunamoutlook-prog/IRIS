"""Read-only observation; never retries preparation or a paid request."""
import json,subprocess
from pathlib import Path
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
REMOTE=r'''
import json,subprocess,hashlib,os
from pathlib import Path
from datetime import datetime,timezone
e=Path(EVIDENCE)
job=JOB_ID
r=dict(at_utc=datetime.now(timezone.utc).isoformat(),read_only=True,records={},tails={})
for name,args in {
 'squeue':['squeue','-h','-u','wsun47','-o','%i|%j|%T|%M|%l|%R'],
 'sacct':['sacct','-j',job,'-P','--format=JobID,State,ExitCode,Start,End,ElapsedRaw,AllocCPUS,TotalCPU'],
 'sstat':['sstat','-j',job+'.batch','-P','--format=JobID,NTasks,AveCPU,AveRSS,MaxRSS']}.items():
 p=subprocess.run(args,capture_output=True,text=True,env={**os.environ,'TZ':'UTC'},timeout=25)
 r[name]=dict(returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)
for name in ('stage_manifest.json','submission.json','verification_01/verification.json','preparation_passed.json'):
 p=e/name
 if p.exists():
  data=p.read_bytes()
  try:value=json.loads(data)
  except json.JSONDecodeError:value={'status':'record_being_written'}
  r['records'][name]=dict(sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),data=value)
for name in ('prepare_'+job+'.out','prepare_'+job+'.err','verification_01/tests.log'):
 p=e/name
 if p.exists():
  with p.open('rb') as f:
   f.seek(max(0,p.stat().st_size-5000));tail=f.read().decode('utf8','replace')
  r['tails'][name]=dict(bytes=p.stat().st_size,text=tail)
print(json.dumps(r))
'''
def main():
 submission=json.loads((HERE/'preparation_submission_v2.json').read_text())
 remote='EVIDENCE='+repr(submission['evidence'])+'\nJOB_ID='+repr(submission['job_id'])+'\n'+REMOTE
 stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
 p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12',
  'wsun47@ssh.ccv.brown.edu','python3 -B -'],input=remote,capture_output=True,text=True,timeout=100)
 record=dict(returncode=p.returncode,stderr=p.stderr,result=json.loads(p.stdout) if p.returncode==0 else p.stdout)
 path=HERE/('preparation_v2_observation_'+stamp+'.json')
 with path.open('x') as f:json.dump(record,f,indent=2)
 print(path)
 if p.returncode:print(json.dumps(record));raise SystemExit(p.returncode)
 r=record['result'];print(json.dumps({k:r[k] for k in ('at_utc','squeue','sacct','sstat','tails')},indent=2))
 for name,info in r['records'].items():
  x=info['data'];print(name,json.dumps({k:x[k] for k in ('status','tests','failed','skipped','next_round') if k in x}))
if __name__=='__main__':main()

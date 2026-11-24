"""One-time replacement of failed offline preparation; never starts paid work."""
import hashlib
import json
from pathlib import Path
import subprocess
from datetime import datetime, timezone

from stage_and_prepare import JOB

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHANGED = ('cluster/ac_sm200_c250.py', 'cluster/test_ac_sm200_c250.py')
REMOTE = r'''
import hashlib,json,os,subprocess
from pathlib import Path
from datetime import datetime,timezone
root=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_context_budget2')
base=root.parent/'context_budget_campaign2';parent=base/'run_C'
prior=base/'maintenance/c250_20261117';e=base/'maintenance/c250_known_history_20261117'
target=root.parent/'context_budget_campaign_C250_20261117/run_C'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):
 with p.open('x') as f:json.dump(x,f,indent=2,ensure_ascii=False);f.flush();os.fsync(f.fileno())
if e.exists() or target.exists() or (parent/'memory_continuation_claim.json').exists():
 raise ValueError('New evidence/target/claim exists; inspect rather than rerun')
q=subprocess.check_output(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],text=True)
if q.strip():raise ValueError('Active allocations need inspection: '+q)
account=subprocess.check_output(['sacct','-j','9232305','-Pn','--format=JobID,State,ExitCode'],text=True)
if '9232305|FAILED|1:0' not in account.splitlines():raise ValueError('Original failed preparation not confirmed')
old=json.loads((prior/'stage_manifest.json').read_text())
if sha(prior/'stage_manifest.json')!='5a7b0b03e7608817e6d654da501319320da17681a4be59293bbc87043d883a4a':
 raise ValueError('Prior staging evidence changed')
for name,h in {**old['runtime_manifest'],**old['new_files_sha256']}.items():
 if sha(root/name)!=h:raise ValueError('Prior deployed file changed: '+name)
for name,h in old['protected_files_sha256'].items():
 if sha(Path(name))!=h:raise ValueError('Frozen original evidence changed: '+name)
for name,source in payload.items():
 if hashlib.sha256(source.encode()).hexdigest()!=changed_hashes[name]:raise ValueError('New payload changed')
if sha(parent/'contract.json')!=authorization['parent_contract_sha256'] or sha(base/'STOP_AC.json')!=authorization['stop_sha256']:
 raise ValueError('Original authorization evidence changed')
e.mkdir(parents=True);(e/'cluster').mkdir();(e/'previous_runtime').mkdir()
for name,source in payload.items():
 p=root/name;backup=e/'previous_runtime'/p.name
 with backup.open('xb') as f:f.write(p.read_bytes())
 with (e/name).open('x') as f:f.write(source)
 temporary=p.with_name(p.name+'.c250-v2-new')
 with temporary.open('x') as f:f.write(source)
 os.replace(temporary,p)
for name,h in runtime.items():
 if sha(root/name)!=h:raise ValueError('Revised runtime hash mismatch: '+name)
 if name not in payload:
  with (e/name).open('xb') as f:f.write((root/name).read_bytes())
save(e/'authorization.json',authorization)
with (e/'prepare.sbatch').open('x') as f:f.write(job)
record=dict(version=version,at_utc=datetime.now(timezone.utc).isoformat(),project=str(root),parent=str(parent),target=str(target),
 runtime_manifest=runtime,new_files_sha256=changed_hashes,protected_files_sha256=old['protected_files_sha256'],
 authorization_sha256=sha(e/'authorization.json'),job_script_sha256=sha(e/'prepare.sbatch'),local_verification=local_release,
 previous_evidence=str(prior),previous_job_id='9232305',previous_job_accounting=account,
 repair='Retain hash-bound historical known rejections; reject all other unknown outcomes and new provider failures',
 search_submitted=False)
save(e/'stage_manifest.json',record)
cmd=['sbatch','--parsable','--output='+str(e/'prepare_%j.out'),'--error='+str(e/'prepare_%j.err'),
 str(e/'prepare.sbatch'),str(root),str(e),str(parent),str(target)]
save(e/'submission_started.json',dict(at_utc=datetime.now(timezone.utc).isoformat(),command=cmd,search_submitted=False))
p=subprocess.run(cmd,capture_output=True,text=True)
r=dict(at_utc=datetime.now(timezone.utc).isoformat(),command=cmd,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr,
 evidence=str(e),parent=str(parent),target=str(target),stage_manifest_sha256=sha(e/'stage_manifest.json'),search_submitted=False)
if p.returncode==0:
 jid=p.stdout.strip().split(';')[0]
 if not jid.isdecimal():raise ValueError('Unknown submission result; inspect before retry')
 r.update(job_id=jid,status='offline_preparation_submitted')
else:r['status']='submission_failed_inspect_before_retry'
save(e/'submission.json',r);print(json.dumps(r),flush=True)
if p.returncode:raise SystemExit(p.returncode)
'''


def main():
    from cluster.ac_sm200_c250 import VERSION,manifest
    proof=HERE/'local_verification_03/verification.json';release=json.loads(proof.read_text())
    if release['status']!='passed' or release['failed'] or release['skipped'] or release['driver_manifest']!=manifest(ROOT):
        raise ValueError('Revised local release is not verified')
    payload={name:(ROOT/name).read_text() for name in CHANGED}
    inputs=dict(payload=payload,changed_hashes={n:hashlib.sha256(s.encode()).hexdigest() for n,s in payload.items()},
        runtime=manifest(ROOT),authorization=json.loads((HERE/'authorization_v2.json').read_text()),job=JOB,version=VERSION,
        local_release=dict(path=str(proof),sha256=hashlib.sha256(proof.read_bytes()).hexdigest(),tests=release['tests']))
    script='\n'.join(n+'='+repr(v) for n,v in inputs.items())+'\n'+REMOTE
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12',
        'wsun47@ssh.ccv.brown.edu','python3 -B -'],input=script,text=True,capture_output=True,timeout=120)
    result=dict(returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)
    with (HERE/('known_history_stage_attempt_'+stamp+'.json')).open('x') as f:json.dump(result,f,indent=2)
    if p.returncode:print(json.dumps(result));raise SystemExit('Inspect before retry')
    receipt=json.loads(p.stdout)
    with (HERE/'preparation_submission_v2.json').open('x') as f:json.dump(receipt,f,indent=2)
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()

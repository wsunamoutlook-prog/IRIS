"""One-time staging and offline C250 preparation; never submits a paid search."""
import json
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime,timezone

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
NEW=('ac_sm200_c250.py','verify_ac_sm200_c250.py','test_ac_sm200_c250.py',
     'recent_rounds_ledger.py','ac_sm200_recent_startup.py','test_recent_rounds_ledger.py')
JOB=r'''#!/bin/bash
#SBATCH --job-name=AImplitude-C250-prepare
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=08:00:00
set -euo pipefail
umask 077
root=${1:?project}
evidence=${2:?maintenance}
parent=${3:?parent run}
target=${4:?new child run}
cd "$root"
module load python/3.13.5-dz6t
python="$root/.venv-cluster/bin/python"
export PYTHONPATH="$root:$root/src:$root/.validation-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 MPLBACKEND=Agg
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export MPLCONFIGDIR="${SLURM_TMPDIR:-/tmp}/aimplitude-c250-prepare-${SLURM_JOB_ID:?}"
unset OPENAI_API_KEY ANTHROPIC_API_KEY DM_OPENAI_ENV_FILE DM_ANTHROPIC_ENV_FILE
"$python" - "$root" "$evidence" <<'CHECK'
import json,hashlib,sys
from pathlib import Path
root,e=map(Path,sys.argv[1:])
m=json.loads((e/'stage_manifest.json').read_text())
for name,h in m['runtime_manifest'].items():
 if hashlib.sha256((root/name).read_bytes()).hexdigest()!=h:raise ValueError('Runtime hash changed: '+name)
for name,h in m['new_files_sha256'].items():
 if hashlib.sha256((root/name).read_bytes()).hexdigest()!=h:raise ValueError('New file changed: '+name)
if hashlib.sha256((e/'authorization.json').read_bytes()).hexdigest()!=m['authorization_sha256']:raise ValueError('Authorization changed')
CHECK
"$python" cluster/abc100_manifest.py --check deployment_manifest.json
"$python" cluster/verify_ac_sm200_c250.py --root "$root" --output "$evidence/verification_01"
"$python" -u - "$root" "$evidence" "$parent" "$target" <<'PREP'
import json,os,sys
from pathlib import Path
from datetime import datetime,timezone
from cluster import ac_sm200_c250 as c
from cluster.ac_sm200_memory_migration import load,sha
from dm_discovery.storage import write_json
root,e,parent,target=map(Path,sys.argv[1:])
ready=load(root/'logs/ac_sm200_preparation.json')
checks=root/ready['checks']
r=c.prepare(root,parent,target,auth=load(e/'authorization.json'),inventory=checks/'matching',poles=checks/'poles',
 certificate=e/'verification_01/verification.json',recovery=parent.parent/'maintenance/allocation_resume_fixture_20261112/verification_passed.json')
write_json(e/'preparation_passed.json',dict(status='passed',at_utc=datetime.now(timezone.utc).isoformat(),
 slurm_job_id=os.environ['SLURM_JOB_ID'],target=str(target),parent=str(parent),
 receipt_sha256=sha(target/c.RECEIPT),authorization_sha256=sha(e/'authorization.json'),
 release_sha256=sha(e/'verification_01/verification.json'),next_round=r['actual_context']['next_round'],
 boundary=r['boundary'],actual_context=r['actual_context'],proposal_cap_new=250,point_cap=200000,
 unknown_request_disposition='preserve C197 unknown record and charge; no retry/refund',
 real_api_calls=0,physical_scores=0,search_submitted=False,monitoring_resumed=False),exclusive=True)
print(json.dumps(dict(event='preparation_passed',next_round=r['actual_context']['next_round'],target=str(target))),flush=True)
PREP
'''
REMOTE=r'''
import json,hashlib,subprocess,os
from pathlib import Path
from datetime import datetime,timezone
root=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_context_budget2')
base=root.parent/'context_budget_campaign2';parent=base/'run_C'
e=base/'maintenance/c250_20261117'
target=root.parent/'context_budget_campaign_C250_20261117/run_C'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):
 with p.open('x') as f:json.dump(x,f,indent=2,ensure_ascii=False);f.flush();os.fsync(f.fileno())
if e.exists() or target.exists() or (parent/'memory_continuation_claim.json').exists():
 raise ValueError('Staging/target/claim exists; inspect before any retry')
q=subprocess.check_output(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],text=True)
if q.strip():raise ValueError('Review active allocations before migration: '+q)
for name,h in runtime.items():
 if name not in payload and sha(root/name)!=h:raise ValueError('Previously verified driver changed: '+name)
for name,source in payload.items():
 if (root/name).exists():raise ValueError('Refuse to overwrite existing file: '+name)
 if hashlib.sha256(source.encode()).hexdigest()!=new_hashes[name]:raise ValueError('New file hash changed')
if sha(parent/'contract.json')!=authorization['parent_contract_sha256'] or sha(base/'STOP_AC.json')!=authorization['stop_sha256']:
 raise ValueError('Original authorization evidence changed')
# Same previously tested recent-round algorithm; no alteration of that overlay.
prior=base/'maintenance/recent_rounds_startup_20261112'
pm=json.loads((prior/'overlay_manifest.json').read_text())
if sha(prior/'overlay_manifest.json')!='aff3d4dddedb81d1a28282821b3f644c98c2ca445bad650c48ec8eb6d3262be9':raise ValueError('Prior startup policy changed')
for name in ('cluster/recent_rounds_ledger.py','cluster/ac_sm200_recent_startup.py'):
 if pm['files'][name]!=new_hashes[name]:raise ValueError('Recent startup code differs from approved original')
e.mkdir(parents=True);(e/'cluster').mkdir()
for name,source in payload.items():
 with (e/name).open('x') as f:f.write(source)
 with (root/name).open('x') as f:f.write(source)
save(e/'authorization.json',authorization)
with (e/'prepare.sbatch').open('x') as f:f.write(job)
protected=[root/'deployment_manifest.json',base/'submission.json',base/'STOP_AC.json']
protected += [base/('run_'+arm)/n for arm in ('A','C') for n in ('contract.json','summary.json')]
m=dict(version='AC-C250-authorized-continuation-1',at_utc=datetime.now(timezone.utc).isoformat(),project=str(root),
 parent=str(parent),target=str(target),runtime_manifest=runtime,new_files_sha256=new_hashes,
 protected_files_sha256={str(p):sha(p) for p in protected},authorization_sha256=sha(e/'authorization.json'),
 job_script_sha256=sha(e/'prepare.sbatch'),local_verification=local_release,search_submitted=False)
save(e/'stage_manifest.json',m)
cmd=['sbatch','--parsable','--output='+str(e/'prepare_%j.out'),'--error='+str(e/'prepare_%j.err'),
 str(e/'prepare.sbatch'),str(root),str(e),str(parent),str(target)]
save(e/'submission_started.json',dict(at_utc=datetime.now(timezone.utc).isoformat(),command=cmd,search_submitted=False))
p=subprocess.run(cmd,capture_output=True,text=True)
r=dict(at_utc=datetime.now(timezone.utc).isoformat(),command=cmd,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr,
 evidence=str(e),parent=str(parent),target=str(target),stage_manifest_sha256=sha(e/'stage_manifest.json'),search_submitted=False)
if p.returncode==0:
 jid=p.stdout.strip().split(';')[0]
 if not jid.isdecimal():raise ValueError('Unknown submission result; inspect receipts before retry')
 r.update(job_id=jid,status='offline_preparation_submitted')
else:r['status']='submission_failed_inspect_before_retry'
save(e/'submission.json',r)
print(json.dumps(r),flush=True)
if p.returncode:raise SystemExit(p.returncode)
'''

def main():
    from cluster.ac_sm200_c250 import manifest
    proof=HERE/'local_verification_02/verification.json'
    release=json.loads(proof.read_text())
    if release['status']!='passed' or release['failed'] or release['skipped'] or release['driver_manifest']!=manifest(ROOT):
        raise ValueError('Local final release is not verified')
    payload={'cluster/'+name:(ROOT/'cluster'/name).read_text() for name in NEW}
    hashes={name:hashlib.sha256(source.encode()).hexdigest() for name,source in payload.items()}
    auth=json.loads((HERE/'authorization.json').read_text())
    script='\n'.join(name+'='+repr(value) for name,value in dict(payload=payload,new_hashes=hashes,runtime=manifest(ROOT),
        authorization=auth,job=JOB,local_release=dict(path=str(proof),sha256=hashlib.sha256(proof.read_bytes()).hexdigest(),tests=release['tests'])).items())+'\n'+REMOTE
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12',
        'wsun47@ssh.ccv.brown.edu','python3 -B -'],input=script,capture_output=True,text=True,timeout=120)
    result=dict(returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)
    with (HERE/('stage_attempt_'+stamp+'.json')).open('x') as f:json.dump(result,f,indent=2)
    if p.returncode:
        print(json.dumps(result));raise SystemExit('Inspect remote evidence before retry')
    submission=json.loads(p.stdout)
    with (HERE/'preparation_submission.json').open('x') as f:json.dump(submission,f,indent=2)
    print(json.dumps(submission,indent=2))

if __name__=='__main__':main()

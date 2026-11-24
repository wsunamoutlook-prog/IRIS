"""Retrieve allowlisted operational proofs only, never archived request contexts."""
import base64
import hashlib
import json
from datetime import datetime,timezone
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
REMOTE=r'''
import base64,hashlib,json,subprocess,os
from pathlib import Path
from datetime import datetime,timezone
root=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
records={}
for directory,job in [('c250_20261117','9232305'),('c250_known_history_20261117','9232566')]:
 e=root/'context_budget_campaign2/maintenance'/directory
 account=subprocess.check_output(['sacct','-j',job,'-Pn','--format=JobID,State,ExitCode,Start,End,AllocCPUS,TotalCPU'],text=True,env={**os.environ,'TZ':'UTC'})
 terminal=any(line.startswith(job+'|'+state+'|') for line in account.splitlines() for state in ('COMPLETED','FAILED','CANCELLED','TIMEOUT','OUT_OF_MEMORY'))
 names=['stage_manifest.json','submission.json','authorization.json','verification_01/verification.json',
        'verification_01/tests.log','verification_01/tests.xml']
 if terminal:names+=['prepare_'+job+'.out','prepare_'+job+'.err','preparation_passed.json']
 files={}
 for name in names:
  p=e/name
  if not p.exists():continue
  if name.startswith('verification_01/') and not (e/'verification_01/verification.json').exists():continue
  raw=p.read_bytes()
  files[name]=dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),base64=base64.b64encode(raw).decode())
 records[directory]=dict(job_id=job,terminal=terminal,accounting=account,files=files)
print(json.dumps(dict(at_utc=datetime.now(timezone.utc).isoformat(),read_only=True,records=records)))
'''

def main():
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    r=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12',
        'wsun47@ssh.ccv.brown.edu','python3 -B -'],input=REMOTE,text=True,capture_output=True,timeout=120)
    if r.returncode:raise SystemExit('Proof retrieval failed: '+r.stderr)
    response=json.loads(r.stdout);out=HERE/('retrieved_proofs_'+stamp);out.mkdir()
    for directory,record in response['records'].items():
        for name,item in record['files'].items():
            raw=base64.b64decode(item.pop('base64'),validate=True)
            if len(raw)!=item['bytes'] or hashlib.sha256(raw).hexdigest()!=item['sha256']:
                raise ValueError('Transferred proof hash differs')
            p=out/directory/name;p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(raw)
        certificate=out/directory/'verification_01/verification.json'
        if certificate.exists():
            c=json.loads(certificate.read_text())
            for name,h in c['evidence_sha256'].items():
                if hashlib.sha256((certificate.parent/name).read_bytes()).hexdigest()!=h:
                    raise ValueError('Certificate test proof differs')
    with (out/'retrieval.json').open('x') as f:json.dump(response,f,indent=2)
    print(json.dumps(dict(directory=str(out),files=sum(len(r['files']) for r in response['records'].values()),
        test_proof_hashes_verified=True,paid_api_calls=0)))

if __name__=='__main__':main()

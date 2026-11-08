"""Submit only the new D random baseline, never alter A/B/C jobs."""
import json
from pathlib import Path
import subprocess
from datetime import datetime,timezone
BASE=Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260')
root=BASE/'project_D';run=BASE/'run_D';receipt=BASE/'D100_submission.json'
if receipt.exists() or run.exists():raise RuntimeError('D already submitted or output exists; inspect before any new submission')
check=subprocess.run(['squeue','-u','wsun47','-h','-n','aimplitude-D-random','-o','%i %T'],check=True,capture_output=True,text=True)
if check.stdout.strip():raise RuntimeError('Existing D job: '+check.stdout.strip())
manifest=json.loads((root/'deployment_manifest.json').read_text())
preflight=json.loads((root/'logs/validation_summary.json').read_text())
if preflight['status']!='passed' or preflight['source_hash']!=manifest['source_hash']:
    raise RuntimeError('Validated source mismatch')
command=['sbatch','--parsable','--output',str(BASE/'scheduler_logs/D-%j.out'),
         '--error',str(BASE/'scheduler_logs/D-%j.err'),str(root/'cluster/random_D100.sbatch'),str(root),str(run)]
reply=subprocess.run(command,check=True,capture_output=True,text=True)
job_id=reply.stdout.strip().split(';')[0]
if not job_id.isdigit():raise RuntimeError('Unknown sbatch outcome; inspect scheduler, do not retry')
record=dict(job_id=job_id,arm='D',submitted_utc=datetime.now(timezone.utc).isoformat(),
    project=str(root),output=str(run),cpus=8,memory='32G',time_limit='72:00:00',
    proposal_slots=100,point_budget=10000,api_calls=0,memory_enabled=False,
    source_hash=manifest['source_hash'],command=command)
with receipt.open('x') as f:json.dump(record,f,indent=2);f.write('\n')
print(json.dumps(record),flush=True)

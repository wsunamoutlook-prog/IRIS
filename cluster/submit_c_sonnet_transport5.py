"""Continue only C under its existing 100-call cap; never resubmit completed A."""
from pathlib import Path
import json,subprocess
from cluster.joint_sonnet import SonnetProvider,load_private_key
from cluster.ac_sonnet_transport_resume import clone
from dm_discovery.search import source_fingerprint
BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
root=BASE/'project_transport5';record=BASE/'transport5_submission.json'
if record.exists():raise SystemExit('Submission already recorded; inspect it')
ready=json.loads((root/'logs/transport5_preparation.json').read_text())
assert ready['status']=='passed' and ready['source_hash']==source_fingerprint(root)
provider=SonnetProvider(load_private_key('/users/wsun47/.anthropic_env'),arm='C',allow_live=True)
provider.preflight()  # Read-only model lookup, not an extra proposal.
out=BASE/'run_C_transport5'
receipt=clone(root,BASE/'run_C_transport4',out,revision='transport5',known_schema_failure=True)
assert receipt['provider_reservations_preserved']==6 and receipt['parameter_attempts_preserved']==1000
contract=json.loads((out/'contract.json').read_text())
assert contract['config']['api_budget']==100 and contract['config']['point_budget']==100000
cmd=['sbatch','--parsable','--job-name=AImplitude-C-S55-rows',
     f'--output={BASE}/scheduler_logs/C_transport5_%j.out',
     f'--error={BASE}/scheduler_logs/C_transport5_%j.err',
     str(root/'cluster/ac_sonnet_continue_20261028.sbatch'),str(root),str(out),'C',str(BASE/'run_C_transport4'),'transport5']
data=dict(status='submission_pending',arm='C',command=cmd,continuation=receipt,
          total_call_cap=100,remaining_calls_at_resume=94,preserved_calls=6,preserved_points=1000)
with record.open('x') as f:json.dump(data,f,indent=2)
job=subprocess.run(cmd,check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
if not job.isdigit():raise RuntimeError('Unknown submission outcome; inspect queue before any retry')
data.update(job_id=job,status='submitted');record.write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps(data,indent=2))

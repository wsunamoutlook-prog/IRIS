"""Continue both arms under their existing total budgets; no blind resubmission."""
from pathlib import Path
import json,subprocess
from cluster.joint_sonnet import SonnetProvider,load_private_key
from dm_discovery.search import source_fingerprint
BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
root=BASE/'project_transport2';record=BASE/'transport2_submission.json'
if record.exists():raise SystemExit('Submission already recorded; inspect it')
ready=json.loads((root/'logs/transport2_preparation.json').read_text())
assert ready['status']=='passed' and ready['source_hash']==source_fingerprint(root)
provider=SonnetProvider(load_private_key('/users/wsun47/.anthropic_env'),arm='A',allow_live=True)
provider.preflight()
data=dict(status='submitting',jobs={},preserve_all_prior_call_reservations=True)
with record.open('x') as f:json.dump(data,f,indent=2)
for arm in ('A','C'):
    cmd=['sbatch','--parsable',f'--job-name=AImplitude-{arm}-S55-fix',
         f'--output={BASE}/scheduler_logs/{arm}_transport2_%j.out',
         f'--error={BASE}/scheduler_logs/{arm}_transport2_%j.err']
    if arm=='C':cmd+=['--dependency=afterany:8044784']
    cmd += [str(root/'cluster/ac_sonnet_continue_20261028.sbatch'),str(root),str(BASE/f'run_{arm}_transport2'),arm,str(BASE/f'run_{arm}')]
    data['jobs'][arm]=dict(command=cmd,status='submission_pending')
    record.write_text(json.dumps(data,indent=2)+'\n')
    job=subprocess.run(cmd,check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not job.isdigit():raise RuntimeError('Unknown submission outcome; inspect queue')
    data['jobs'][arm].update(job_id=job,status='submitted')
    record.write_text(json.dumps(data,indent=2)+'\n');print(arm,job,flush=True)
data['status']='submitted';record.write_text(json.dumps(data,indent=2)+'\n')

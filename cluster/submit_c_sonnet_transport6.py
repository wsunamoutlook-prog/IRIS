"""Queue the count-flexible continuation AFTER the current C round closes.

No paid calls here. The batch job clones its parent's closed checkpoint only
after the parent exits; no unfinished points or reservations are replayed.
"""
from pathlib import Path
import json,subprocess
from cluster.joint_sonnet import SonnetProvider,load_private_key
from dm_discovery.search import source_fingerprint

BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
root=BASE/'project_transport6';record=BASE/'transport6_submission.json'
parent=BASE/'run_C_transport5';out=BASE/'run_C_transport6';parent_job='8065271'
if record.exists() or out.exists():raise SystemExit('Continuation already exists; inspect instead of duplicate submission')
ready=json.loads((root/'logs/transport6_preparation.json').read_text())
assert ready['status']=='passed' and ready['source_hash']==source_fingerprint(root)
contract=json.loads((parent/'contract.json').read_text())
assert contract['source_hash']==ready['source_hash']
assert contract['config']['api_budget']==100 and contract['config']['point_budget']==100000
assert contract['config']['batch_size']==1000 and contract['config']['arm']=='C'
info=subprocess.run(['scontrol','show','job',parent_job,'--oneliner'],check=True,capture_output=True,text=True).stdout
prior=json.loads((BASE/'transport5_submission.json').read_text())
assert prior['job_id']==parent_job and str(parent) in prior['command']
assert 'UserId=wsun47(' in info
assert f'StdOut={BASE}/scheduler_logs/C_transport5_{parent_job}.out' in info
assert f'Command={BASE}/project_transport5/cluster/ac_sonnet_continue_20261028.sbatch' in info
provider=SonnetProvider(load_private_key('/users/wsun47/.anthropic_env'),arm='C',allow_live=True)
provider.preflight()  # Read-only model lookup, no extra proposal.
cmd=['sbatch','--parsable','--dependency=afterany:'+parent_job,'--kill-on-invalid-dep=yes',
     '--job-name=AImplitude-C-S55-flex',
     f'--output={BASE}/scheduler_logs/C_transport6_%j.out',
     f'--error={BASE}/scheduler_logs/C_transport6_%j.err',
     str(root/'cluster/ac_sonnet_continue_20261028.sbatch'),str(root),str(out),'C',str(parent),'transport6']
data=dict(status='submission_pending',arm='C',command=cmd,parent_job=parent_job,
          total_call_cap=100,total_point_cap=100000,checkpoint_copy='at_clean_parent_boundary',
          old_results_preserved=True,A_restarted=False)
with record.open('x') as f:json.dump(data,f,indent=2)
job=subprocess.run(cmd,check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
if not job.isdigit():raise RuntimeError('Unknown submission outcome; inspect queue before retry')
data.update(job_id=job,status='submitted');record.write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps(data,indent=2))

"""Queue validation then its dependent continuation; no direct provider call."""
from pathlib import Path
import argparse,json,subprocess
BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')
p=argparse.ArgumentParser();p.add_argument('--revision',choices=['novelty1','novelty2'],default='novelty1');args=p.parse_args()
revision=args.revision
root=BASE/('project_'+revision);parent=BASE/'run_C_transport6';out=BASE/('run_C_'+revision)
record=BASE/(revision+'_submission.json')
if record.exists() or out.exists():raise SystemExit('Continuation already prepared/submitted; inspect rather than duplicate')
jobs=subprocess.run(['squeue','-h','-u','wsun47','-o','%i|%j'],check=True,text=True,capture_output=True).stdout
if any(name in jobs for name in ('AImplitude-C-novel','AImplitude-C-S55-flex')):
    raise SystemExit('Potential live C job exists; inspect before submission')
saved=json.loads((parent/'contract.json').read_text())['config']
assert saved['arm']=='C' and saved['batch_size']==1000 and saved['api_budget']==100 and saved['point_budget']==100000
data=dict(status='submission_pending',parent=str(parent),project=str(root),output=str(out),
          provider='anthropic:claude-sonnet-5-5',total_proposal_cap=100,total_point_cap=100000,
          CPUs_per_job=8,search_time_limit='72:00:00',A_restarted=False,old_results_preserved=True)
with record.open('x') as f:json.dump(data,f,indent=2)
def submit(args):
    value=subprocess.run(['sbatch','--parsable',*args],check=True,text=True,capture_output=True).stdout.strip().split(';')[0]
    if not value.isdigit():raise RuntimeError('Unknown submission outcome; inspect queue before retry')
    return value
prep=submit([f'--output={BASE}/scheduler_logs/C_novelty_check_%j.out',f'--error={BASE}/scheduler_logs/C_novelty_check_%j.err',
             str(root/'cluster/c_novelty_prepare_20261029.sbatch'),str(root),str(BASE/'project_transport6'),str(parent),str(out)])
data.update(preparation_job=prep,status='validation_submitted');record.write_text(json.dumps(data,indent=2)+'\n')
run=submit(['--dependency=afterok:'+prep,'--kill-on-invalid-dep=yes',
            f'--output={BASE}/scheduler_logs/C_novelty_%j.out',f'--error={BASE}/scheduler_logs/C_novelty_%j.err',
            str(root/'cluster/c_novelty_run_20261029.sbatch'),str(root),str(out)])
data.update(search_job=run,status='submitted_after_validation');record.write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps(data,indent=2))

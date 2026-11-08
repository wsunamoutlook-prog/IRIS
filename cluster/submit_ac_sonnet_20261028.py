"""Submit the authorized two 8-CPU runs once, only after all readiness gates."""
from pathlib import Path
import json,os,subprocess
from datetime import datetime,timezone
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from cluster.joint_sonnet import SonnetProvider,load_private_key
from cluster.ac_sonnet_runner_20261028 import config

BASE=Path('/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028')


def main():
    root=BASE/'project';target=BASE/'submission.json'
    if target.exists():
        print(target.read_text());raise SystemExit('Submission record exists; inspect it, never blindly resubmit')
    source=source_fingerprint(root)
    v=json.loads((root/'logs/validation_summary.json').read_text())
    prep=json.loads((root/'logs/AC_preparation.json').read_text())
    assert v['status']==prep['status']=='passed' and v['source_hash']==prep['source_hash']==source
    plan=json.loads((root/'ac_shared_schedule.json').read_text());assert digest(plan)==prep['schedule_hash']
    provider=SonnetProvider(load_private_key('/users/wsun47/.anthropic_env'),arm='C',allow_live=True)
    receipt=provider.preflight()  # Read-only GET; no paid proposal.
    result=dict(created_at=datetime.now(timezone.utc).isoformat(),source_hash=source,readiness=prep,
        provider=receipt,configs={a:config(a).model_dump(mode='json') for a in ('A','C')},jobs={},complete=False)
    with target.open('x') as f:json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
    for arm in ('A','C'):
        cmd=['sbatch','--parsable',f'--job-name=AImplitude-{arm}-Sonnet55',
            f'--output={BASE}/scheduler_logs/{arm}_%j.out',f'--error={BASE}/scheduler_logs/{arm}_%j.err',
            str(root/'cluster/ac_sonnet_20261028.sbatch'),str(root),str(BASE/f'run_{arm}'),arm]
        result['jobs'][arm]=dict(status='submission_pending',command=cmd)
        target.write_text(json.dumps(result,indent=2)+'\n')
        raw=subprocess.run(cmd,capture_output=True,text=True,check=True).stdout.strip();job=raw.split(';')[0]
        if not job.isdigit():raise RuntimeError('Unknown Slurm submission outcome; inspect queue before retry')
        result['jobs'][arm].update(status='submitted',job_id=job)
        target.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(arm=arm,job_id=job)),flush=True)
    result['complete']=True;target.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()

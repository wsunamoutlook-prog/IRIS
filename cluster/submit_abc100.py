"""Submit this single authorized comparison exactly once; persist each job id."""
import json
import os
from pathlib import Path
import subprocess
from datetime import datetime,timezone

BASE=Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260')

def main():
    plan=json.loads((BASE/'plan.json').read_text())
    for arm in 'ABC':
        root=BASE/f'project_{arm}'
        validation=json.loads((root/'logs/validation_summary.json').read_text())
        assert validation['status']=='passed' and validation['source_hash']==plan['source_hash']
        cfg=plan['arms'][arm]
        assert cfg['rounds']==cfg['api_budget']==100 and cfg['point_budget']==10000 and cfg['workers']==8
    target=BASE/'submission.json'
    result=dict(submitted_at=datetime.now(timezone.utc).isoformat(),plan=plan,jobs={},complete=False)
    with target.open('x') as f:
        json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
    for arm in 'ABC':
        root=BASE/f'project_{arm}'
        command=['sbatch','--parsable',f'--job-name=aimplitude-ABC-{arm}',
            f'--output={BASE}/scheduler_logs/{arm}_%j.out',
            f'--error={BASE}/scheduler_logs/{arm}_%j.err',
            str(root/'cluster/joint_abc100.sbatch'),str(root),str(BASE/f'run_{arm}'),arm]
        raw=subprocess.run(command,text=True,capture_output=True,check=True).stdout.strip()
        job=raw.split(';')[0]
        if not job.isdigit():raise RuntimeError('Unknown submission outcome; inspect queue before retry')
        result['jobs'][arm]=dict(job_id=job,command=command)
        with target.open('w') as f:
            json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())
        print(json.dumps(dict(arm=arm,job_id=job)),flush=True)
    result['complete']=True
    with target.open('w') as f:
        json.dump(result,f,indent=2);f.flush();os.fsync(f.fileno())

if __name__=='__main__':main()

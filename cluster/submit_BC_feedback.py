"""Submit one checked continuation per arm; no resets, A/D edits or retries."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess

BASE=Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260')


def main():
    p=argparse.ArgumentParser();p.add_argument('arm',choices=['B','C']);a=p.parse_args();arm=a.arm
    root=BASE/f'project_{arm}';run=BASE/f'run_{arm}_feedback_v1'
    receipt=BASE/f'{arm}_feedback_submission.json'
    if receipt.exists():raise ValueError('Submission already reserved; inspect scheduler, never blindly retry')
    audit=json.loads((root/'benchmarks/BC_feedback_checkpoint_audit/receipt.json').read_text())
    expected=15 if arm=='B' else 22
    if audit['pending_round']!=expected or audit['counters']['unresolved']:
        raise ValueError('Unexpected checkpoint or unresolved reservations')
    state=subprocess.run(['squeue','-h','-u','wsun47','-n',f'aimplitude-{arm}-feedback','-o','%i %T'],
                         check=True,capture_output=True,text=True)
    if state.stdout.strip():raise ValueError('Feedback job is already active')
    jobs=['7903738'] if arm=='B' else ['7903739','7904704']
    acct=subprocess.run(['sacct','-j',','.join(jobs),'-n','-P','--format=JobIDRaw,State,ElapsedRaw'],
                        check=True,capture_output=True,text=True)
    records={row.split('|')[0]:row.split('|')[1:] for row in acct.stdout.splitlines() if row}
    if any(j not in records or records[j][0] not in ('FAILED','COMPLETED','CANCELLED') for j in jobs):
        raise ValueError('Old jobs are not confirmed stopped')
    used=sum(int(records[j][1]) for j in jobs);minutes=(72*3600-used)//60
    if minutes<=0:raise ValueError('Original walltime allowance exhausted')
    command=['sbatch','--parsable','--job-name',f'aimplitude-{arm}-feedback','--time',str(minutes),
        '--output',str(BASE/f'scheduler_logs/{arm}_feedback_%j.out'),
        '--error',str(BASE/f'scheduler_logs/{arm}_feedback_%j.err'),
        str(root/'cluster/joint_BC_feedback.sbatch'),str(root),str(run)]
    record=dict(arm=arm,status='submission_reserved',submitted_utc=datetime.now(timezone.utc).isoformat(),
        command=command,project=str(root),output=str(run),cpus=8,
        prior_elapsed_seconds=used,remaining_walltime_minutes=minutes,
        proposal_limit=100,point_limit=10000,prior_counters=audit['counters'],pending_round=expected)
    with receipt.open('x') as f:json.dump(record,f,indent=2);f.write('\n')
    reply=subprocess.run(command,check=True,capture_output=True,text=True)
    job=reply.stdout.strip().split(';')[0]
    if not job.isdigit():raise ValueError('Unknown submission outcome; inspect, do not resubmit')
    record.update(status='submitted',job_id=job)
    result=BASE/f'{arm}_feedback_submission_result.json'
    with result.open('x') as f:json.dump(record,f,indent=2);f.write('\n')
    print(json.dumps(record),flush=True)


if __name__=='__main__':main()

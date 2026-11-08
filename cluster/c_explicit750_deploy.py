"""Narrow deployment guards for the user-requested explicit-point policy."""
import argparse,hashlib,json,subprocess,time
from pathlib import Path
from cluster.c_transition_repair_20261030 import verify_repair_files

TAG='explicit_points_20261031'
OLD_SOURCE='0d26ac0760ecc2e25725ed6b5aed26ca00885099315ad312dc487e936572a22c'
# Populated from the preserved local before/after files before deployment.
EXPECTED={'src/dm_discovery/joint_policy.py':('ee923fcaf3de146bd362d7af88762d197edf5e1131b8bd452a213a5eb0e20e74','ec4c459ece6adddbc8e91d59ba5f9a67fe23c308b1e2e830bbef70bbdb7b813b')}

def certificate(root,prior,old):
    from dm_discovery import EVALUATOR_VERSION
    from dm_discovery.search import source_fingerprint
    if old['source_hash']!=OLD_SOURCE or source_fingerprint(prior)!=OLD_SOURCE:
        raise ValueError('Explicit-point migration requires the verified context1 source')
    if old['evaluator_version']!=EVALUATOR_VERSION or EVALUATOR_VERSION!='deterministic-evaluator-0.28.2':
        raise ValueError('Physics evaluator must remain unchanged')
    if not EXPECTED:raise ValueError('Missing explicit source-change allowlist')
    changes=verify_repair_files(prior,root,EXPECTED)
    return dict(tag=TAG,changes=changes,evaluator_version=EVALUATOR_VERSION,
        parameter_point_policy='explicit_750_v1',required_agent_points=750,
        coordinator_exploration_points=250,experimental_inputs_changed=False,
        physical_thresholds_changed=False,api_budget_changed=False,point_budget_changed=False)

def verify_parent(details,parent,job,receipt,contract):
    parent=Path(parent).resolve();prior=parent.parent/'project_context1'
    command=next((line.strip() for line in details.splitlines() if 'Command=' in line),'')
    path=Path(command.removeprefix('Command=')).resolve() if command.startswith('Command=') else None
    if (str(job)!='8118704' or parent.name!='run_C_context1'
        or path!=(prior/'cluster/c_novelty_run_20261029.sbatch').resolve()
        or str(receipt.get('search_job'))!=str(job)
        or Path(str(receipt.get('project'))).resolve()!=prior
        or Path(str(receipt.get('output'))).resolve()!=parent
        or receipt.get('source_hash')!=OLD_SOURCE or contract.get('source_hash')!=OLD_SOURCE):
        raise ValueError('Parent job, receipt, source or checkpoint mismatch')

def pause(root,parent,job,timeout=10800):
    root,parent=Path(root).resolve(),Path(parent).resolve()
    from dm_discovery.search import source_fingerprint
    validation=json.loads((root/'logs/validation_summary.json').read_text())
    if validation.get('status')!='passed' or validation.get('source_hash')!=source_fingerprint(root):
        raise ValueError('Fresh complete validation required before parent pause')
    details=subprocess.run(['scontrol','show','job',job],check=True,text=True,capture_output=True).stdout
    receipt=json.loads((parent.parent/'context1_submission.json').read_text())
    old=json.loads((parent/'contract.json').read_text());verify_parent(details,parent,job,receipt,old)
    closed=sorted((parent/'rounds').glob('*.json'))
    if closed and int(closed[-1].stem)>=old['config']['rounds']:
        raise ValueError('Original campaign complete: do not start another campaign')
    record=root/'logs/explicit750_parent_pause.json'
    if record.exists():raise ValueError('Pause receipt exists: inspect, never send a duplicate signal')
    with record.open('x') as f:json.dump(dict(status='signal_intent_recorded',job=job,parent=str(parent)),f,indent=2)
    subprocess.run(['scancel','--signal=USR1','--batch',job],check=True)
    record.write_text(json.dumps(dict(status='boundary_pause_requested',job=job,parent=str(parent)),indent=2))
    start=time.monotonic()
    while time.monotonic()-start<timeout:
        text=subprocess.run(['sacct','-j',job,'--noheader','--parsable2','--format=JobIDRaw,State,ExitCode'],check=True,text=True,capture_output=True).stdout
        row=next((s.split('|') for s in text.splitlines() if s.split('|')[0]==job),None)
        if row and row[1] not in ('RUNNING','COMPLETING','PENDING'):
            if row[1]!='FAILED' or row[2]!='75:0':raise ValueError('Parent did not reach expected boundary pause: '+str(row))
            record.write_text(json.dumps(dict(status='boundary_paused',job=job,parent=str(parent),slurm_state=row[1],exit_code=row[2],wait_seconds=time.monotonic()-start),indent=2))
            return
        time.sleep(15)
    raise TimeoutError('Parent still finishing; preserve it and inspect instead of canceling')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--job',required=True)
    a=p.parse_args();pause(a.root,a.parent,a.job)

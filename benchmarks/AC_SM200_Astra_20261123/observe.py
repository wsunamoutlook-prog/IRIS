"""Read Slurm and the Astra child receipts without opening the run database or credentials."""
from datetime import datetime, timezone
import json
import subprocess

from dispatch import HERE, SSH


READ = r'''
from datetime import datetime, timezone
import hashlib, json, os, re, subprocess
from pathlib import Path
base=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
campaign=base/'context_budget_campaign_Astra_20261123'
parent=base/'context_budget_campaign_C250_20261117/run_C'
target=campaign/'run_C'
def read(path):
    return json.loads(path.read_text())
def pick(data,names):
    return {k:data[k] for k in names if k in data}
def digest(value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()
def command(args):
    return subprocess.check_output(args,text=True,timeout=25,env={**os.environ,'TZ':'UTC'}).strip()
def tail(path):
    if not path.is_file():return []
    with path.open('rb') as f:
        f.seek(max(0,path.stat().st_size-32768))
        return f.read().decode(errors='replace').splitlines()
def stage_status(stage):
    p=campaign/'maintenance'/stage
    sub=campaign/'submission.json' if stage=='run' else p/'submission.json'
    if not sub.is_file():
        return dict(submitted=False,submission_intent=(p/'submission_intent.json').exists())
    job=read(sub)['job_id']
    if not re.fullmatch('[0-9]+',job):raise ValueError('Invalid job ID')
    acct=command(['sacct','-nP','-j',job,'--format=JobIDRaw,State,ExitCode,Start,End,AllocCPUS,TotalCPU'])
    result=dict(submitted=True,job_id=job,accounting=acct.splitlines(),
                queue=command(['squeue','-h','-u','wsun47','-o','%i|%T|%l|%L|%e']).splitlines())
    if stage=='handoff':
        result['dependency_queue']=[line for line in command(['squeue','-h','-u','wsun47','-o','%i|%T|%R|%E']).splitlines()
                                    if line.startswith(job+'|')]
    for file,fields in [('model_access.json',('status','model','generation_requests','offline','reason','http_status','api_code','error_type')),
                        ('regressions.json',('tests','failed','skipped','xml_sha256')),
                        ('parent_context_proof.json',('next_round','context_hash','memory_hash','verified_points','explicit_rows','input_bytes'))]:
        if (p/file).exists():result[file]=pick(read(p/file),fields)
    events={}
    for line in tail(p/(job+'.out')):
        try:event=json.loads(line)
        except (ValueError,UnicodeError):continue
        if not isinstance(event,dict):continue
        if event.get('status')=='passed' and 'files_checked' in event:
            events['deployment']=pick(event,('status','source_hash','files_checked'))
        name=event.get('event')
        if name in ('checking_parent_ledger','parent_ledger_verified','source_C232_offline_context',
                    'independent_history_copy','verified_C232','starting_round','astra_driver_finished',
                    'astra_C240_boundary_verified','astra_C241_pre_provider_passed','astra_focused_input_verified'):
            events[name]=pick(event,('round','rounds','points','verified_files','next_round','context_hash',
                'verified_points','journal_rows','complete','status','stop_reason','logged_utc','utc'))
    result['observed_log_events']=events
    if (p/(job+'.err')).exists():result['stderr_bytes']=(p/(job+'.err')).stat().st_size
    return result
stages=['access','access_v2',*sorted(p.name for p in (campaign/'maintenance').glob('access_after_update_[0-9][0-9][0-9]')),'prepare','handoff','run']
recovery_names=('recovery_c241','recovery_c241_v2')
for name in ('runtime_c241_20261124',*recovery_names):
    if (campaign/'maintenance'/name).is_dir():stages.append(name)
out=dict(observed_utc=datetime.now(timezone.utc).isoformat(),stages={s:stage_status(s) for s in stages},
         parent=str(parent),target=str(target),parent_job_id=read(parent.parent/'submission.json')['jobs']['C']['job_id'],
         child_exists=target.is_dir(),parent_claim_exists=(parent/'memory_continuation_claim.json').is_file())
out['parent_summary']=pick(read(parent/'summary.json'),('status','stop_reason','rounds_completed','point_evaluations','unresolved_work'))
if (target/'astra_preparation.json').is_file():
    p=read(target/'astra_preparation.json')
    out['preparation']=pick(p,('status','copied_files','parent_journal_tail','child_contract_hash','starting_counts','actual_context','new_paid_calls','new_physics_points'))
if out['stages']['run']['submitted']:
    out['live_submission']=read(campaign/'submission.json')
    rows=sorted((target/'rounds').glob('[0-9][0-9][0-9][0-9].json'))
    out['last_closed']=pick(read(rows[-1]),('round','evaluations','provider_failure','validation_error')) if rows else None
    out['c232_context']=(target/'contexts/0232.json').is_file()
    for ext in ('request','wire','receipt'):
        out['c232_'+ext]=(target/('provider_transport/0232.'+ext+'.json')).is_file()
    out['stop_markers']=[str(x) for x in (target/'STOP',target/'STOP.json',target/'STOP_AFTER_ROUND',
        target/'boundary_pause.json',campaign/'STOP_AC.json',campaign/'STOP_CONTEXT_C.json') if x.exists()]
    out['active_submission_job_id']=out['stages']['run']['job_id']
    for stage in recovery_names:
        if not out['stages'].get(stage,{}).get('submitted'):continue
        recovery=campaign/'maintenance'/stage
        resumed=read(recovery/'submission.json')
        if (resumed['previous_job_id']!=out['active_submission_job_id'] or resumed['target']!=str(target)
                or resumed['model']!=out['live_submission']['model'] or resumed['files_sha256']!=read(recovery/'manifest.json')):
            raise ValueError('Recovery ownership or manifest changed')
        out['active_submission_job_id']=resumed['job_id']
        out['recovery_submission']=resumed
        out['recovery_stage']=stage
        out['c241_pre_provider_passed']=(recovery/'pre_provider_passed.json').is_file()
        if (recovery/'focused_input_passed.json').is_file():
            proof=read(recovery/'focused_input_passed.json')
            out['c241_focused_wire']=pick(proof,('returned_points','returned_measured_pairs','full_bins','verified_proposal_points','input_plus_instructions_bytes','context_hash','wire_hash'))
            request_path=target/'provider_transport/0241.request.json'
            receipt_path=target/'provider_transport/0241.receipt.json'
            if request_path.is_file():
                request=read(request_path)
                if (request.get('round')!=241 or request.get('model')!=resumed['model']
                        or request['context_hash']!=proof['context_hash'] or digest(read(target/'contexts/0241.json'))!=proof['context_hash']
                        or request['wire_hash']!=proof['wire_hash'] or digest(request['context'])!=proof['wire_hash']
                        or request['context'].get('sm_history_selection')!=proof['selection']):
                    raise ValueError('C241 actual request differs from the verified focused wire')
                out['c241_request_matches_proof']=True
                if receipt_path.is_file():
                    receipt=read(receipt_path)
                    if any(receipt.get(k)!=request[k] for k in ('round','model','wire_hash','context_hash','request_hash','schema_hash')):
                        raise ValueError('C241 model receipt differs from the verified request')
                    out['c241_response']=pick(receipt,('model','format_error','provider_failure','usage','response_id'))
        out['c241_request']=(target/'provider_transport/0241.request.json').is_file()
        out['c241_receipt']=(target/'provider_transport/0241.receipt.json').is_file()
print(json.dumps(out,allow_nan=False))
'''


def main():
    result=subprocess.run([*SSH,'python3','-'],input=READ,check=True,capture_output=True,text=True,timeout=100)
    record=json.loads(result.stdout)
    if 'recovery_submission' in record:
        resumed=record['recovery_submission']
        mirror=HERE/record['recovery_stage']/'submission.json'
        if json.loads(mirror.read_text())!=resumed:
            raise ValueError('Recovery submission differs from the local receipt')
    if 'live_submission' in record:
        live=record['live_submission']
        prep=json.loads((HERE/'prepare_submission.json').read_text())
        if (live['files_sha256']!=prep['files_sha256'] or live['target']!=prep['target']
                or live['jobs']['C']['job_id']!=record['stages']['run']['job_id'] or not live['paid_search']):
            raise ValueError('Live receipt differs from the verified Astra target')
        mirror=HERE/'run_submission.json'
        if mirror.exists():
            if json.loads(mirror.read_text())!=live:raise ValueError('Local live receipt changed')
        else:
            with mirror.open('x') as f:
                json.dump(live,f,indent=2,sort_keys=True)
                f.write('\n')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    filename=HERE/f'observation_{stamp}.json'
    with filename.open('x') as f:
        json.dump(record,f,indent=2)
        f.write('\n')
    print(filename.name)
    print(json.dumps(record,ensure_ascii=False))


if __name__=='__main__':
    main()

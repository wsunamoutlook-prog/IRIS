"""Submit one account lookup or one verified C231 continuation and keep both receipts."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-S',
       '/tmp/aimplitude-wsun47-ccv.sock', 'wsun47@ssh.ccv.brown.edu']
RUN_FILES = ('astra_provider.py', 'warm_start.py', 'test_astra.py', 'run_astra.sbatch', 'authorization.json')
STAGES = {
    'access': ('astra_provider.py', 'check_access.sbatch'),
    'access_v2': ('astra_provider.py', 'check_access.sbatch'),
    'access_after_update': ('astra_provider.py', 'check_access.sbatch'),
    'handoff': (),
    'prepare': RUN_FILES,
    'run': RUN_FILES,
}
REMOTE = """
import base64, datetime, hashlib, json, os, re, subprocess, sys
from pathlib import Path
os.umask(0o077)
source = json.load(sys.stdin)
stage = source['stage']
base = Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
project = base/'project_context_budget2'
campaign = base/'context_budget_campaign_Astra_20261123'
parent = base/'context_budget_campaign_C250_20261117'/'run_C'
evidence = campaign/'maintenance'/stage
receipt = (campaign/'submission.json') if stage=='run' else (evidence/'submission.json')
def read(p):
    return json.loads(p.read_text())
def create(p, v):
    with p.open('x') as f:
        json.dump(v,f,indent=2,sort_keys=True);f.write(chr(10));f.flush();os.fsync(f.fileno())
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
if receipt.is_file():
    saved=read(receipt)
    if saved['files_sha256']!=source['hashes']:
        raise ValueError('Existing submission uses different artifacts')
    print(json.dumps(saved));sys.exit()
if evidence.exists():
    raise ValueError('Existing stage or submission intent without receipt; inspect it before any retry')
if stage=='access_v2':
    previous=read(campaign/'maintenance/access/model_access.json')
    previous_job=read(campaign/'maintenance/access/submission.json')['job_id']
    ended=subprocess.check_output(['sacct','-j',previous_job,'-nP','--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
    if previous.get('status')!='failed' or previous.get('generation_requests')!=0 or previous_job+'|FAILED|1:0' not in ended:
        raise ValueError('Previous non-generating lookup is not closed')
if stage.startswith('access_after_update_'):
    number=int(stage.rsplit('_',1)[1])
    previous_stage='access_v2' if number==1 else 'access_after_update_'+str(number-1).zfill(3)
    directory=campaign/'maintenance'/previous_stage
    previous=read(directory/'model_access.json')
    previous_job=read(directory/'submission.json')['job_id']
    ended=subprocess.check_output(['sacct','-j',previous_job,'-nP','--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
    if previous.get('status')!='failed' or previous.get('generation_requests')!=0 or previous_job+'|FAILED|1:0' not in ended:
        raise ValueError('A new credential check requires a closed failed lookup')
if stage in ('run','handoff'):
    attempts=sorted((campaign/'maintenance').glob('access_after_update_[0-9][0-9][0-9]'))
    last_access=attempts[-1] if attempts else campaign/'maintenance/access_v2'
    result=read(last_access/'model_access.json')
    access_job=read(last_access/'submission.json')['job_id']
    ended=subprocess.check_output(['sacct','-j',access_job,'-nP','--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
    if access_job+'|COMPLETED|0:0' not in ended:
        raise ValueError('Exact model lookup allocation did not complete successfully')
    if result!={'model':'gpt-6.2-astra','status':'passed_model_lookup','offline':False,'generation_requests':0}:
        raise ValueError('Exact model access has not been verified')
    prep=campaign/'maintenance/prepare'
    preparation_job=read(prep/'submission.json')['job_id']
if stage=='handoff':
    if ((campaign/'submission.json').exists() or (campaign/'maintenance/run').exists()
            or read(prep/'manifest.json')!=source['run_files_sha256']):
        raise ValueError('Live launch already exists or preparation sources differ')
    accounting=subprocess.check_output(['sacct','-j',preparation_job,'-nP','--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
    states={row.split('|')[1] for row in accounting if row.startswith(preparation_job+'|')}
    if not states or not states.issubset({'RUNNING','PENDING','COMPLETING','COMPLETED'}):
        raise ValueError('Preparation is not running, pending, or successfully finishing')
    regress=read(prep/'regressions.json')
    if (regress['tests']<1 or regress['failed'] or regress['skipped'] or sha(prep/'tests.xml')!=regress['xml_sha256']):
        raise ValueError('Preparation regression evidence differs')
if stage=='run':
    ended=subprocess.check_output(['sacct','-j',preparation_job,'-nP','--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
    if (preparation_job+'|COMPLETED|0:0' not in ended or preparation_job+'.batch|COMPLETED|0:0' not in ended
            or read(prep/'manifest.json')!=source['hashes']
            or read(campaign/'run_C/astra_preparation.json')['status']!='prepared'
            or read(parent/'memory_continuation_claim.json')['target']!=str(campaign/'run_C')):
        raise ValueError('Verified completed preparation and bound child are required')
    child=campaign/'run_C'
    proof=read(child/'astra_preparation.json')
    claim=read(parent/'memory_continuation_claim.json')
    ctx=proof['actual_context']
    def digest(v):
        return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    if (claim['receipt_hash']!=digest(proof) or proof['authorization']!=read(prep/'authorization.json')
            or digest(read(child/'contract.json'))!=proof['child_contract_hash']
            or proof['new_paid_calls']!=0 or proof['new_physics_points']!=0
            or (ctx['next_round'],ctx['verified_points'],ctx['explicit_rows'],ctx['paid_requests'])!=(232,200000,750,0)
            or any(p.exists() for p in (child/'contexts/0232.json',child/'provider_transport/0232.request.json',
                 child/'STOP',child/'STOP.json',child/'STOP_AFTER_ROUND',child/'boundary_pause.json',
                 campaign/'STOP_AC.json',campaign/'STOP_CONTEXT_C.json'))):
        raise ValueError('Live ownership, real C232 verification, or clean boundary differs')
if stage=='prepare' and ((campaign/'run_C').exists() or (parent/'memory_continuation_claim.json').exists()):
    raise ValueError('Existing child or parent claim requires inspection')
if stage in ('prepare','run','handoff'):
    if sha(parent/'contract.json')!='c6db21a88097a8f42c1878fed3656254d163716fba065e574dca3e45c08f60e8':
        raise ValueError('Parent contract changed')
    if read(parent.parent/'submission.json')['jobs']['C']['job_id']!='9242720':
        raise ValueError('Unexpected parent job')
    accounting=subprocess.check_output(['sacct','-j','9242720','-nP','--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
    if not {'9242720|COMPLETED|0:0','9242720.batch|COMPLETED|0:0'}.issubset(accounting):
        raise ValueError('Parent did not complete')
    queue=subprocess.check_output(['squeue','-h','-u','wsun47','-o','%i|%j'],text=True)
    for job in queue.splitlines():
        jid,name=job.split('|',1)
        if stage=='handoff' and jid in (preparation_job,access_job):
            continue
        if stage=='run' and jid==os.environ.get('SLURM_JOB_ID'):
            bridge=campaign/'maintenance/handoff/submission.json'
            if bridge.is_file() and read(bridge)['job_id']==jid:
                continue  # This one-core dispatcher cannot send provider requests.
        info=subprocess.check_output(['scontrol','show','job','-o',jid],text=True)
        if str(campaign) in info or str(parent.parent) in info or name.startswith('AImplitude-C-SM200'):
            raise ValueError('Active duplicate allocation')
evidence.mkdir(parents=True,exist_ok=False)
for name,encoded in source['files'].items():
    if Path(name).name!=name:raise ValueError('Invalid source filename')
    content=base64.b64decode(encoded,validate=True)
    if hashlib.sha256(content).hexdigest()!=source['hashes'][name]:raise ValueError('Payload changed')
    with (evidence/name).open('xb') as f:f.write(content)
create(evidence/'manifest.json',source['hashes'])
script='handoff.sbatch' if stage=='handoff' else 'run_astra.sbatch' if stage in ('prepare','run') else 'check_access.sbatch'
argv=['sbatch','--parsable','--export=NONE','--output='+str(evidence/'%j.out'),
      '--error='+str(evidence/'%j.err'),str(evidence/script),str(project),str(evidence)]
if stage in ('prepare','run'):
    argv.insert(1,'--job-name=AImplitude-C-SM200-Astra-'+stage)
    if stage=='prepare':argv.insert(1,'--time=12:00:00')
    argv.append(stage)
if stage=='handoff':
    # The completed access job is verified in sacct here and at activation. It can already be
    # absent from slurmctld's active job table and is unsuitable as a new scheduler dependency.
    argv[1:1]=['--nodes=1','--dependency=afterok:'+preparation_job,'--kill-on-invalid-dep=yes']
intent=dict(stage=stage,model='gpt-6.2-astra',parent=str(parent),target=str(campaign/'run_C'),
            files_sha256=source['hashes'],time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),command=argv)
if stage=='handoff':
    intent.update(preparation_job_id=preparation_job,model_access_job_id=access_job,run_files_sha256=source['run_files_sha256'])
create(evidence/'submission_intent.json',intent)
done=subprocess.run(argv,text=True,capture_output=True,timeout=45)
match=re.fullmatch(r'([0-9]+)(?:;[A-Za-z0-9_.-]+)?',done.stdout.strip())
if done.returncode or not match:
    create(evidence/'submission_diagnostic.json',dict(returncode=done.returncode,stdout=done.stdout,stderr=done.stderr))
    raise ValueError('No confirmed job receipt; reconcile intent before any new submission')
job=match.group(1)
record=dict(intent,job_id=job,jobs={'C':{'job_id':job,'cpus':8}} if stage=='run' else {},
            status='submitted',paid_search=stage=='run')
create(receipt,record)
print(json.dumps(record))
"""


def packed(stage,items):
    return dict(stage=stage,files={n:base64.b64encode(v).decode() for n,v in items.items()},
                hashes={n:hashlib.sha256(v).hexdigest() for n,v in items.items()})


def render(payload):
    encoded = base64.b64encode(json.dumps(payload).encode()).decode('ascii')
    return REMOTE.replace("source = json.load(sys.stdin)", f"source = json.loads(base64.b64decode('{encoded}'))")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=STAGES)
    parser.add_argument('--attempt',type=int,default=1,help='One unique non-generating check after a credential update')
    args=parser.parse_args()
    if not 1 <= args.attempt <= 999 or (args.attempt!=1 and args.stage!='access_after_update'):
        parser.error('Use --attempt only for numbered credential-update checks')
    stage = args.stage
    items = {name: (HERE/name).read_bytes() for name in STAGES[stage]}
    if stage=='access_after_update':
        stage += '_'+str(args.attempt).zfill(3)
    if stage=='handoff':
        live=packed('run',{name:(HERE/name).read_bytes() for name in RUN_FILES})
        items={'activate.py':render(live).encode(),'handoff.sbatch':(HERE/'handoff.sbatch').read_bytes()}
        payload=dict(packed(stage,items),run_files_sha256=live['hashes'])
    else:
        payload=packed(stage,items)
    script=render(payload)
    completed = subprocess.run([*SSH, 'python3', '-'], input=script,
                               check=True, text=True, stdout=subprocess.PIPE, timeout=80)
    receipt = json.loads(completed.stdout)
    path = HERE / (stage+'_submission.json')
    if path.exists():
        if json.loads(path.read_text()) != receipt:
            raise ValueError('Local submission receipt differs')
    else:
        with path.open('x') as fh:
            json.dump(receipt, fh, indent=2, sort_keys=True)
            fh.write('\n')
    print(json.dumps({k:receipt[k] for k in ('stage','job_id','status','paid_search')}))


if __name__ == '__main__':
    main()

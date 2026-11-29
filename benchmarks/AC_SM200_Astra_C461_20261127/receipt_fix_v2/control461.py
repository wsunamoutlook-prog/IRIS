"""OSCAR receipts and scheduling for the C461 extension. Uses only the standard library."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from xml.etree import ElementTree


TOP = Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
PROJECT = TOP/'project_context_budget2'
PARENT = TOP/'context_budget_campaign_Astra_C311_20261126/run_C'
CAMPAIGN = TOP/'context_budget_campaign_Astra_C461_20261127'
STAGE = CAMPAIGN/'maintenance/extension_v2'
TARGET = CAMPAIGN/'run_C'
AUTH_SHA = 'dbf6c865521c22e66558eebb9b6ed5816189c0121179a62eefdfc918f4ee6acc'
FILES = {'authorization.json','budget461.py','context461.py','control461.py','extension.py','stage.sbatch','test_extension.py','test_receipts.py'}
RESOURCES = {
    'verify': ('AImplitude-Astra-C461-verify',8,'16G','00:45:00'),
    'prepare': ('AImplitude-Astra-C461-prepare',8,'128G','1-00:00:00'),
    'live': ('AImplitude-C-SM200-Astra-C461',8,'128G','7-00:00:00'),
}


def now():
    return datetime.now(timezone.utc).isoformat()


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def save(path,value):
    with path.open('x') as f:
        json.dump(value,f,indent=2,sort_keys=True,allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def query(*args):
    return subprocess.run(list(args),capture_output=True,text=True,timeout=60,check=True,
                          env=dict(os.environ,TZ='UTC')).stdout.strip()


@contextmanager
def scheduling_lock():
    with (STAGE/'.scheduling.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def check_hashes(folder,values):
    if not values or any(Path(name).name!=name or sha(folder/name)!=value for name,value in values.items()):
        raise ValueError('Changed release in '+str(folder))


def release_evidence():
    auth=load(STAGE/'authorization.json')
    if sha(STAGE/'authorization.json')!=AUTH_SHA:
        raise ValueError('Changed 200-round authorization')
    registration=load(STAGE/'registration.json')
    files=load(STAGE/'manifest.json')
    if (set(files)!=FILES or sha(STAGE/'manifest.json')!=registration['manifest_sha256']
            or registration['authorization_sha256']!=AUTH_SHA
            or TOP/auth['parent']!=PARENT or TOP/auth['target']!=TARGET):
        raise ValueError('Unexpected C461 release or lineage')
    check_hashes(STAGE,files)
    owner=load(PARENT.parent/'submission.json')
    old_stage=PARENT.parent/'maintenance/continuation'
    if (sha(PARENT.parent/'submission.json')!=auth['parent_submission_sha256'] or owner['job_id']!=auth['parent_job']
            or owner['target']!=str(PARENT) or owner['model']!=auth['model']
            or sha(old_stage/'manifest.json')!=owner['manifest_sha256'] or owner['manifest_sha256']!=auth['parent_release_sha256']
            or sha(old_stage/'authorization.json')!=auth['parent_authorization_sha256']
            or sha(PROJECT/'deployment_manifest.json')!=auth['base_manifest_sha256']
            or sha(PROJECT/'logs/validation_summary.json')!=auth['validation_sha256']):
        raise ValueError('Changed C311 owner, release, or scientific identity')
    check_hashes(old_stage,load(old_stage/'manifest.json'))
    return auth,registration


def verify_runtime():
    import importlib.metadata
    import platform
    auth,_=release_evidence()
    chain=load(PARENT.parent/'maintenance/continuation/authorization.json')
    old=TOP/'context_budget_campaign_Astra_20261123/maintenance'
    focus=old/'recovery_c241_v2'
    owner=load(focus/'submission.json')
    if (sha(focus/'submission.json')!=chain['parent_submission_sha256']
            or sha(old/'run/manifest.json')!=chain['original_astra_manifest_sha256']
            or sha(focus/'manifest.json')!=chain['focus_manifest_sha256'] or load(focus/'manifest.json')!=owner['files_sha256']):
        raise ValueError('Prior Astra deployment changed')
    for path,manifest in [(old/'run',load(old/'run/manifest.json')),(old/'recovery_c241',owner['previous_manifest']),
                          (focus,owner['files_sha256'])]:
        check_hashes(path,manifest)
    runtime=old/'runtime_c241_20261124'
    env=load(runtime/'environment.json')
    restored=list(runtime.glob('restoration_*.json'))
    if (len(restored)!=1 or sha(restored[0])!=owner['runtime']['restoration_sha256']
            or load(restored[0])['still_missing'] or sha(runtime/'environment.json')!=owner['runtime']['environment_sha256']
            or sys.executable!=env['python_path'] or platform.python_version()!=env['python']
            or any(importlib.metadata.version(n)!=v for n,v in env['packages'].items())):
        raise ValueError('Restored compute environment no longer matches')
    validation=load(PROJECT/'logs/validation_summary.json')
    if (validation['status']!='passed' or validation['source_hash']!=auth['science']['source_hash']
            or not validation['coverage_complete'] or not validation['source_unchanged']
            or (validation['passed'],validation['failed'],validation['skipped'])!=(1976,0,0)):
        raise ValueError('Original physics validation no longer matches this release')


def regression_result(xml):
    cases=ElementTree.parse(xml).findall('.//testcase')
    names=sorted((v.get('classname','').split('.')[-1],v.get('name')) for v in cases)
    if (not cases or len(names)!=len(set(names)) or not any(c=='test_extension' for c,_ in names)
            or any(t.find(s) is not None for t in cases for s in ('failure','error','skipped'))):
        raise ValueError('Incomplete continuation regression suite')
    return dict(tests=len(names),failed=0,skipped=0,xml_sha256=sha(xml),
                case_list_sha256=hashlib.sha256(json.dumps(names,separators=(',',':')).encode()).hexdigest())


def receipt_path(role):
    return CAMPAIGN/'submission.json' if role=='live' else STAGE/(role+'_submission.json')


def owner_for(role):
    receipt=load(receipt_path(role))
    if (receipt['role']!=role or receipt['job_id']!=os.environ.get('SLURM_JOB_ID')
            or receipt['manifest_sha256']!=sha(STAGE/'manifest.json') or receipt['authorization_sha256']!=AUTH_SHA):
        raise ValueError('Slurm job does not own this stage: '+role)
    return receipt


def accounting(job):
    return query('sacct','-nP','-j',job,'--format=JobIDRaw,State,ExitCode').splitlines()


def completed(rows,job):
    return all(j+'|COMPLETED|0:0' in rows for j in (job,job+'.batch'))


def require_completed(job):
    for attempt in range(13):
        rows=accounting(job)
        if completed(rows,job):
            return rows
        if any(row.startswith(job+'|') and row.split('|')[1].split()[0] in
               ('FAILED','TIMEOUT','CANCELLED','OUT_OF_MEMORY','NODE_FAIL','PREEMPTED') for row in rows):
            break
        if attempt<12:
            time.sleep(5)
    raise ValueError('Missing successful Slurm job and batch accounting for '+job)


def after_success(jobs,queued,read_accounting):
    pending=[]
    for j in jobs:
        if j in queued:
            pending.append(j)
        elif not completed(read_accounting(j),j):
            raise ValueError('Dependency is neither queued nor successfully terminal: '+j)
    return pending


def queue():
    return dict(r.split('|',1) for r in query('squeue','-h','-u',str(os.getuid()),'-o','%i|%j').splitlines())


def no_conflicts(queued,allowed):
    for jid,name in queued.items():
        if jid in allowed:
            continue
        desc=query('scontrol','show','job','-o',jid)
        if (name.startswith('AImplitude-C-SM200') or str(PARENT.parent) in desc or str(CAMPAIGN) in desc):
            raise ValueError('Conflicting cluster allocation: '+jid)


def submission_command(role,deps):
    name,cpus,mem,wall=RESOURCES[role]
    args=['sbatch','--parsable','--hold','--export=NONE','--partition=batch','--nodes=1','--ntasks=1',
          '--cpus-per-task='+str(cpus),'--mem='+mem,'--time='+wall,'--job-name='+name,
          '--chdir='+str(STAGE),'--output='+str(STAGE/'%j.out'),'--error='+str(STAGE/'%j.err')]
    if deps:
        args.extend(['--dependency=afterok:'+':'.join(deps),'--kill-on-invalid-dep=yes'])
    if role=='live':
        args.append('--signal=B:USR1@3600')
    return [*args,str(STAGE/'stage.sbatch'),str(STAGE),role]


def submit(role,deps):
    path=receipt_path(role)
    if path.exists():
        r=load(path)
        if (r['role']!=role or r['manifest_sha256']!=sha(STAGE/'manifest.json')
                or r['authorization_sha256']!=AUTH_SHA):
            raise ValueError('Conflicting prior receipt')
    else:
        args=submission_command(role,deps)
        intent=dict(role=role,paid_search=role=='live',command=args,afterok=deps,
                    manifest_sha256=sha(STAGE/'manifest.json'),authorization_sha256=AUTH_SHA,
                    model='gpt-6.2-astra',parent=str(PARENT),target=str(TARGET),first_round=312,last_round=461)
        if role=='live':
            intent.update(preparation_sha256=sha(TARGET/'astra_c461_preparation.json'),
                          terminal_boundary_sha256=sha(STAGE/'C311_boundary.json'))
        # An ambiguous sbatch response leaves an exclusive intent for reconciliation.
        save(STAGE/(role+'_intent.json'),dict(intent,created_utc=now()))
        submitted=query(*args)
        match=re.fullmatch(r'([0-9]+)(?:;[A-Za-z0-9_.-]+)?',submitted)
        if not match:
            raise ValueError('Ambiguous sbatch response; reconcile '+role+' intent')
        r=dict(intent,job_id=match.group(1),submitted_utc=now())
        save(path,r)
    released=STAGE/(role+'_released.json')
    if not released.exists():
        jid=r['job_id']
        # Newly submitted jobs are held even if Dependency is the first displayed reason.
        proc=subprocess.run(['scontrol','release',jid],capture_output=True,text=True,timeout=40)
        if proc.returncode:
            state=query('scontrol','show','job','-o',jid)
            if ('JobState=RUNNING' not in state and 'JobState=COMPLETED' not in state and
                    ('JobState=PENDING' not in state or 'Priority=0 ' in state or 'JobHeld' in state)):
                raise ValueError('Could not confirm release of '+jid)
        save(released,dict(job_id=jid,checked_utc=now()))
    return r


def register():
    auth,_=release_evidence()
    with scheduling_lock():
        if (STAGE/'registered.json').is_file():
            return load(STAGE/'registered.json')
        if receipt_path('live').exists() or TARGET.exists():
            raise ValueError('Previously started C461: reconcile first')
        allowed={auth['parent_job']}
        for role in ('verify','prepare'):
            if receipt_path(role).exists():
                allowed.add(load(receipt_path(role))['job_id'])
        q=queue()
        no_conflicts(q,allowed)
        after_success([auth['parent_job']],q,accounting)
        verifier=submit('verify',[])
        jobs=[auth['parent_job'],verifier['job_id']]
        prep=submit('prepare',after_success(jobs,queue(),accounting))
        record=dict(registered_utc=now(),parent_job=jobs[0],verification_job=jobs[1],preparation_job=prep['job_id'],
                    preparation_dependencies=prep['afterok'],first_round=262,last_round=461,total_proposals=200,
                    additional_after_C311=150,cumulative_points_max=421003,live_generations_on_registration=0,
                    manifest_sha256=sha(STAGE/'manifest.json'),authorization_sha256=AUTH_SHA)
        save(STAGE/'registered.json',record)
        return record


def finish_verification():
    owner_for('verify')
    proof=regression_result(STAGE/'tests.xml')
    expected=load(STAGE/'registration.json')['local_regressions']
    if (proof['tests'],proof['case_list_sha256'])!=(expected['tests'],expected['case_list_sha256']):
        raise ValueError('Local and cluster regression case sets differ')
    save(STAGE/'cluster_regressions.json',dict(proof,completed_utc=now(),job_id=os.environ['SLURM_JOB_ID']))


def checks_before(role):
    auth,_=release_evidence()
    owner=owner_for(role)
    if role=='verify':
        return
    verifier=load(receipt_path('verify'))
    require_completed(auth['parent_job'])
    require_completed(verifier['job_id'])
    saved=load(STAGE/'cluster_regressions.json')
    if saved['job_id']!=verifier['job_id'] or any(saved[k]!=v for k,v in regression_result(STAGE/'tests.xml').items()):
        raise ValueError('Cluster regression evidence changed')
    if role=='live':
        preparation=load(receipt_path('prepare'))
        require_completed(preparation['job_id'])
        if (owner['afterok']!=[preparation['job_id']]
                or sha(TARGET/'astra_c461_preparation.json')!=owner['preparation_sha256']
                or sha(STAGE/'C311_boundary.json')!=owner['terminal_boundary_sha256']):
            raise ValueError('Production owner does not bind the verified C311 boundary')
    no_conflicts(queue(),{owner['job_id']})


def activate():
    auth,_=release_evidence()
    prep=owner_for('prepare')
    proof=load(TARGET/'astra_c461_preparation.json')
    if (proof['status']!='prepared' or proof['job_id']!=prep['job_id'] or proof['authorization_sha256']!=AUTH_SHA
            or proof['actual_context']['round']!=312 or proof['actual_context']['archive_rounds']!=311
            or proof['actual_context']['paid_requests']!=0 or proof['actual_context']['physics_points']!=0
            or proof['actual_context']['budget']['provider_limit']!=461
            or proof['closed_counts']['provider']!=311 or proof['actual_context']['budget']['points_limit']>auth['cumulative_point_cap']):
        raise ValueError('Actual C312 preparation and commitment required before submitting live search')
    with scheduling_lock():
        # Slurm afterok prevents a live owner until this preparation allocation exits cleanly.
        allowed={prep['job_id']}
        if receipt_path('live').exists():
            allowed.add(load(receipt_path('live'))['job_id'])
        no_conflicts(queue(),allowed)
        return submit('live',[prep['job_id']])


if __name__=='__main__':
    os.umask(0o077)
    action=sys.argv[1]
    if action=='register':
        print(json.dumps(register()))
    elif action=='check':
        checks_before(sys.argv[2])
    elif action=='runtime':
        verify_runtime()
    elif action=='tested':
        finish_verification()
    elif action=='activate':
        print(json.dumps(activate()))
    else:
        raise SystemExit('Unknown operational action')

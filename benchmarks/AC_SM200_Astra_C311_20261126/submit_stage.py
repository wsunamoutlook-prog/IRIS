"""Submit one held job, persist its owner, then release precisely that job."""
import base64
from datetime import datetime, timezone
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
from xml.etree import ElementTree


FILES = ('authorization.json','phase_budget.py','phase_history.py','continue_astra.py','test_phase.py','run.sbatch')


def on_cluster(payload):
    import base64, fcntl, hashlib, json, os, subprocess
    from datetime import datetime, timezone
    from pathlib import Path
    os.umask(0o077)
    root = Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
    project = root/'project_context_budget2'
    parent = root/'context_budget_campaign_Astra_20261123/run_C'
    campaign = root/'context_budget_campaign_Astra_C311_20261126'
    target = campaign/'run_C'
    stage = campaign/'maintenance/continuation'
    def command(*args):
        return subprocess.check_output(list(args), text=True, timeout=45).strip()
    def sha(data): return hashlib.sha256(data).hexdigest()
    def document(obj): return (json.dumps(obj, indent=2, sort_keys=True)+'\n').encode()
    def save(path, data):
        with path.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    def now(): return datetime.now(timezone.utc).isoformat()
    files = {k:base64.b64decode(v, validate=True) for k,v in payload['files'].items()}
    if set(files) != {'authorization.json','phase_budget.py','phase_history.py','continue_astra.py','test_phase.py','run.sbatch'}:
        raise ValueError('Invalid release files')
    hashes = {n:sha(v) for n,v in files.items()}
    auth = json.loads(files['authorization.json'])
    manifest = document(hashes)
    if (hashes != payload['hashes'] or auth['model'] != 'gpt-6.2-astra'
            or (auth['parent_rounds'],auth['first_round'],auth['last_round'],auth['additional_proposals'],
                auth['parent_points'],auth['additional_point_cap'],auth['cumulative_point_cap'])
                   != (261,262,311,50,221003,50000,271003)
            or not auth['inherit_memory'] or (auth['explicit_points'],auth['exploration_points'])!=(750,250)
            or root/auth['parent'] != parent or root/auth['target'] != target):
        raise ValueError('Authorization or release mismatch')
    def release(receipt):
        released = stage/'released.json'
        job = receipt['job_id']
        if not job.isdecimal():
            raise ValueError('Invalid saved Slurm job')
        if not released.exists():
            queued = command('squeue','-h','-j',job,'-o','%T|%r')
            if queued == 'PENDING|JobHeldUser':
                command('scontrol','release',job)
            elif queued.startswith('PENDING|JobHeld'):
                raise ValueError('Unexpected hold on '+job)
            save(released,document(dict(job_id=job,checked_utc=now(),queue=queued)))
        return receipt
    if (campaign/'submission.json').exists():
        receipt=json.loads((campaign/'submission.json').read_bytes())
        if (receipt['manifest_sha256']!=sha(manifest) or receipt['target']!=str(target)
                or receipt['parent_job']!=auth['parent_job']):
            raise ValueError('Existing child belongs to another submission')
        return release(receipt)
    # The original parent lock also serializes concurrent operators. No parent work is changed here.
    with (parent/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if campaign.exists() or (parent/'memory_continuation_claim.json').exists():
            raise ValueError('Existing target or continuation intent; reconcile before submitting')
        for name, expected in auth['parent_files'].items():
            if sha((parent/name).read_bytes())!=expected:
                raise ValueError('Parent evidence differs: '+name)
        previous=parent.parent/'maintenance/recovery_c241_v2/submission.json'
        job=str(json.loads(previous.read_bytes())['job_id'])
        accounting=command('sacct','-nP','-j',job,'--format=JobIDRaw,State,ExitCode').splitlines()
        if (sha(previous.read_bytes())!=auth['parent_submission_sha256'] or job!=auth['parent_job']
                or any(j+'|COMPLETED|0:0' not in accounting for j in (job,job+'.batch'))):
            raise ValueError('Prior parent and batch must be completed')
        for line in command('squeue','-h','-u',str(os.getuid()),'-o','%i|%j').splitlines():
            jid,name=line.split('|',1)
            desc=command('scontrol','show','job','-o',jid)
            if name.startswith('AImplitude-C-SM200') or str(parent.parent) in desc or str(campaign) in desc:
                raise ValueError('Conflicting job: '+jid)
        campaign.mkdir()
        stage.mkdir(parents=True)
        for name,data in files.items():
            save(stage/name,data)
            if sha((stage/name).read_bytes())!=hashes[name]:
                raise ValueError('Staged file mismatch: '+name)
        save(stage/'manifest.json',manifest)
        args=['sbatch','--parsable','--hold','--export=NONE','--output='+str(stage/'%j.out'),
              '--error='+str(stage/'%j.err'),str(stage/'run.sbatch'),str(project),str(stage)]
        intent=dict(parent=str(parent),target=str(target),model=auth['model'],parent_job=job,
                first_round=262,last_round=311,new_proposals=50,new_points_max=50000,cumulative_points_max=271003,
                cpus=8,mem='64G',wall_hours=72,local_regressions=payload['regressions'],
                manifest_sha256=sha(manifest),authorization_sha256=hashes['authorization.json'],command=args)
        save(stage/'submission_intent.json',document(dict(intent,created_utc=now())))
        child=command(*args).split(';')[0]
        if not child.isdecimal():
            raise ValueError('Ambiguous sbatch response. Reconcile existing intent.')
        receipt=dict(intent, job_id=child,jobs={'C':{'job_id':child,'cpus':8}},submitted_utc=now())
        save(campaign/'submission.json',document(receipt))
    return release(receipt)


def main():
    stage=Path(__file__).resolve().parent
    xml=stage/'local_regressions_01.xml'
    cases=ElementTree.parse(xml).findall('.//testcase')
    if (len(cases)<=185 or any(c.find(t) is not None for c in cases for t in ('skipped','error','failure'))
            or xml.stat().st_mtime_ns<max((stage/n).stat().st_mtime_ns for n in FILES if n.endswith('.py'))):
        raise ValueError('Expected current and complete local Phase C311 regression evidence')
    data={n:(stage/n).read_bytes() for n in FILES}
    sha=lambda raw:hashlib.sha256(raw).hexdigest()
    payload=dict(files={n:base64.b64encode(v).decode() for n,v in data.items()},hashes={n:sha(v) for n,v in data.items()},
                 regressions=dict(tests=len(cases),skipped=0,failed=0,xml_sha256=sha(xml.read_bytes())))
    script=inspect.getsource(on_cluster)+'\nimport json\nprint(json.dumps(on_cluster('+repr(payload)+')))\n'
    args=['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=15',
          'wsun47@ssh.ccv.brown.edu','python3 -']
    result=subprocess.run(args,input=script,text=True,check=True,stdout=subprocess.PIPE,timeout=120)
    receipt=json.loads(result.stdout)
    path=stage/'submission.json'
    if path.exists():
        if json.loads(path.read_bytes())!=receipt: raise ValueError('Local and remote owners differ')
    else:
        with path.open('x') as f:
            json.dump(receipt,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
    print(json.dumps({n:receipt[n] for n in ('job_id','parent_job','first_round','last_round','submitted_utc','local_regressions')}))


if __name__=='__main__':
    main()

"""Stage the tested fix once. An ambiguous Slurm intent is never resubmitted."""
import base64
import inspect
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree

DIR = Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
from dispatch import SSH, packed

FILES = ('focused_history.py','resume_focused.py','resume.sbatch','test_focus.py')


def cluster_submit(payload):
    import base64, hashlib, json, os, re, subprocess
    from datetime import datetime,timezone
    from pathlib import Path
    os.umask(0o077)
    root=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
    project=root/'project_context_budget2'
    campaign=root/'context_budget_campaign_Astra_20261123'
    stage=campaign/'maintenance/recovery_c241_v2'
    prior=stage.parent/'recovery_c241'
    runtime=stage.parent/'runtime_c241_20261124'
    original=json.loads((campaign/'submission.json').read_text())
    previous=json.loads((prior/'submission.json').read_bytes())
    job=previous['job_id']
    if (original['job_id']!='9519664' or job!='9533834' or previous['previous_job_id']!=original['job_id']
            or previous!=payload['previous'] or original['target']!=str(campaign/'run_C') or original['model']!='gpt-6.2-astra'):
        raise ValueError('Unexpected preceding Astra job')
    if (stage/'submission.json').is_file():
        record=json.loads((stage/'submission.json').read_text())
        if record['files_sha256']!=payload['hashes'] or record['previous_job_id']!=job or record['runtime']!=payload['runtime']:
            raise ValueError('Existing Astra recovery uses a different release')
        return record
    if stage.exists():
        raise ValueError('Existing directory or ambiguous intent; reconcile before submission')
    def slurm(*args):
        return subprocess.check_output(list(args),text=True,timeout=30).strip().splitlines()
    if job+'.batch|FAILED|1:0' not in slurm('sacct','-nP','-j',job,'--format=JobIDRaw,State,ExitCode'):
        raise ValueError('Old batch is not confirmed failed')
    first=original['job_id']
    if first+'.batch|FAILED|1:0' not in slurm('sacct','-nP','-j',first,'--format=JobIDRaw,State,ExitCode'):
        raise ValueError('Original Astra batch is not confirmed failed')
    env=payload['runtime']
    runtime_job=json.loads((runtime/'submission.json').read_bytes())['job_id']
    if (runtime_job!=env['job_id'] or runtime_job+'.batch|COMPLETED|0:0' not in slurm('sacct','-nP','-j',runtime_job,'--format=JobIDRaw,State,ExitCode')
            or hashlib.sha256((runtime/'environment.json').read_bytes()).hexdigest()!=env['environment_sha256']
            or hashlib.sha256((prior/(job+'.err')).read_bytes()).hexdigest()!='5d149cef85b511dd729446d6d9f43d951dabfd50b6629f49088c63e80608d462'
            or (prior/'pre_provider_passed.json').exists()
            or previous['files_sha256']!=json.loads((prior/'manifest.json').read_bytes())
            or any(hashlib.sha256((prior/n).read_bytes()).hexdigest()!=h for n,h in previous['files_sha256'].items())):
        raise ValueError('Prior recovery or runtime evidence changed')
    for line in slurm('squeue','-h','-u','wsun47','-o','%i|%j'):
        jid,name=line.split('|',1)
        if name.startswith('AImplitude-C-SM200') or str(campaign) in ' '.join(slurm('scontrol','show','job','-o',jid)):
            raise ValueError('Another job targets the campaign')
    trace=campaign/'maintenance/run'/(first+'.err')
    if hashlib.sha256(trace.read_bytes()).hexdigest()!='ce9498a2607d87de63b31d8b76a31f702fc349d959d446e90a083e92eb118af2':
        raise ValueError('Original failure signature changed')
    out=campaign/'run_C'
    if not (out/'rounds/0240.json').is_file() or any((out/p).exists() for p in ('contexts/0241.json','rounds/0241.json',
            'provider_transport/0241.request.json','provider_transport/0241.receipt.json','summary.json','boundary_pause.json')):
        raise ValueError('The pre-request boundary is no longer current')
    files={name:base64.b64decode(value,validate=True) for name,value in payload['files'].items()}
    if (set(files)!={'focused_history.py','resume_focused.py','resume.sbatch','test_focus.py'}
            or {n:hashlib.sha256(v).hexdigest() for n,v in files.items()}!=payload['hashes']):
        raise ValueError('Staging manifest mismatch')
    def create_json(name,record):
        with (stage/name).open('x') as f:
            json.dump(record,f,indent=2,sort_keys=True);f.write(chr(10));f.flush();os.fsync(f.fileno())
    stage.mkdir()
    for n,v in files.items():
        with (stage/n).open('xb') as f:f.write(v)
    create_json('manifest.json',payload['hashes'])
    argv=['sbatch','--parsable','--export=NONE','--output='+str(stage/'%j.out'),'--error='+str(stage/'%j.err'),
          str(stage/'resume.sbatch'),str(project),str(stage)]
    intent=dict(phase='verify_focused_context_then_resume',previous_job_id=job,original_job_id=first,
                previous_manifest=previous['files_sha256'],runtime=env,model=original['model'],target=str(out),
                next_round=241,files_sha256=payload['hashes'],local_regressions=payload['local_regressions'],
                submitted_utc=datetime.now(timezone.utc).isoformat(),command=argv)
    create_json('submission_intent.json',intent)
    result=subprocess.run(argv,text=True,capture_output=True,timeout=45)
    match=re.fullmatch(r'([0-9]+)(?:;[A-Za-z0-9_.-]+)?',result.stdout.strip())
    if result.returncode or not match:
        create_json('submission_diagnostic.json',dict(returncode=result.returncode,stdout=result.stdout,stderr=result.stderr))
        raise ValueError('Recovery submission unresolved; inspect before retrying')
    record=dict(intent,job_id=match.group(1),cpus=8)
    create_json('submission.json',record)
    return record


def main():
    import hashlib
    xml=Path(sys.argv[1])
    tests=ElementTree.parse(xml).findall('.//testcase')
    if not tests or any(c.find(t) is not None for c in tests for t in ('failure','error','skipped')):
        raise ValueError('Incomplete local tests')
    bundle=packed('recovery_c241_v2',{n:(DIR/n).read_bytes() for n in FILES})
    restored=json.loads((DIR.parent/'runtime_c241_20261124/verified.json').read_bytes())
    bundle['runtime']={k:restored[k] for k in ('job_id','environment_sha256','restoration_sha256')}
    bundle['previous']=json.loads((DIR.parent/'recovery_c241/submission.json').read_bytes())
    bundle['local_regressions']=dict(tests=len(tests),xml_sha256=hashlib.sha256(xml.read_bytes()).hexdigest())
    source=inspect.getsource(cluster_submit)+'\nimport json\nprint(json.dumps(cluster_submit('+repr(bundle)+')))\n'
    result=subprocess.run([*SSH,'python3','-B','-'],input=source,text=True,capture_output=True,timeout=90)
    if result.returncode:
        raise SystemExit(result.stderr.strip())
    receipt=json.loads(result.stdout)
    if receipt['files_sha256']!=bundle['hashes']:raise ValueError('Retrieved recovery manifest differs')
    mirror=DIR/'submission.json'
    if mirror.exists():
        if json.loads(mirror.read_text())!=receipt:raise ValueError('Local submission differs')
    else:
        with mirror.open('x') as f:
            json.dump(receipt,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps({k:receipt[k] for k in ('job_id','previous_job_id','next_round','submitted_utc')}))


if __name__=='__main__':
    main()

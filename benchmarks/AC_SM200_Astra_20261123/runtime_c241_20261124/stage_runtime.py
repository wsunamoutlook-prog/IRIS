"""Stage one isolated, offline science-runtime repair and save its Slurm receipt."""
import base64
from hashlib import sha256
import inspect
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from dispatch import SSH

def submit(payload):
    import base64,hashlib,json,os,re,subprocess
    from datetime import datetime,timezone
    from pathlib import Path
    os.umask(0o077)
    top=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
    root=top/'project_context_budget2'
    stage=top/'context_budget_campaign_Astra_20261123/maintenance/runtime_c241_20261124'
    files={n:base64.b64decode(data,validate=True) for n,data in payload['content'].items()}
    hashes={n:hashlib.sha256(v).hexdigest() for n,v in files.items()}
    if set(files)!={'requirements.lock','missing.json','restore_deployment.py','restore.sbatch'} or hashes!=payload['hashes']:
        raise ValueError('Unexpected runtime package')
    frozen=json.loads((root/'deployment_manifest.json').read_bytes())
    if hashes['requirements.lock']!=frozen['files']['requirements.lock'] or any(frozen['files'].get(n)!=s for n,s in json.loads(files['missing.json']).items()):
        raise ValueError('Different frozen deployment')
    if stage.exists():
        receipt=json.loads((stage/'submission.json').read_bytes())
        if receipt['files']!=hashes: raise ValueError('Prior runtime attempt differs')
        return receipt
    stage.mkdir()
    for n,v in files.items():
        with (stage/n).open('xb') as f:f.write(v)
    (stage/'stage.sha256').write_text(''.join(h+'  '+n+'\n' for n,h in sorted(hashes.items())))
    argv=['sbatch','--parsable','--export=NONE','--output='+str(stage/'%j.out'),'--error='+str(stage/'%j.err'),str(stage/'restore.sbatch'),str(root),str(stage)]
    def save(n,v):
        with (stage/n).open('x') as f:
            json.dump(v,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    intent=dict(utc=datetime.now(timezone.utc).isoformat(),files=hashes,command=argv,phase='isolated_runtime_restoration')
    save('submission_intent.json',intent)
    result=subprocess.check_output(argv,text=True,timeout=45).strip()
    if not re.fullmatch(r'[0-9]+(?:;[\w.-]+)?',result): raise ValueError('Uncertain submission')
    receipt=dict(intent,job_id=result.split(';')[0])
    save('submission.json',receipt)
    return receipt

if __name__=='__main__':
    files={n:p.read_bytes() for n,p in {'requirements.lock':HERE.parents[2]/'requirements.lock','missing.json':HERE/'missing.json',
           'restore.sbatch':HERE/'restore.sbatch','restore_deployment.py':HERE.parent/'recovery_c241/restore_deployment.py'}.items()}
    bundle=dict(content={k:base64.b64encode(v).decode() for k,v in files.items()},hashes={k:sha256(v).hexdigest() for k,v in files.items()})
    source=inspect.getsource(submit)+'\nimport json\nprint(json.dumps(submit('+repr(bundle)+')))\n'
    receipt=json.loads(subprocess.check_output([*SSH,'python3','-B','-'],text=True,input=source,timeout=90))
    path=HERE/'submission.json'
    if path.exists():
        if json.loads(path.read_bytes())!=receipt: raise ValueError('Conflicting mirror')
    else:
        with path.open('x') as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write('\n')
    print(receipt['job_id'])

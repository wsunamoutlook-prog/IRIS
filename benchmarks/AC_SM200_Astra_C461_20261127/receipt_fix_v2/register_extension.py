"""Install this release beside the active campaign and register its two non-generating jobs."""
import base64
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess

import control461 as ctl


def install(payload):
    import base64, fcntl, hashlib, json, os, subprocess
    from pathlib import Path
    os.umask(0o077)
    top=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
    campaign=top/'context_budget_campaign_Astra_C461_20261127'
    stage=campaign/'maintenance/extension_v2'
    files={name:base64.b64decode(value,validate=True) for name,value in payload['data'].items()}
    allowed={'authorization.json','budget461.py','context461.py','control461.py','extension.py','stage.sbatch','test_extension.py','test_receipts.py'}
    if set(files)!=allowed or {k:hashlib.sha256(v).hexdigest() for k,v in files.items()}!=payload['hashes']:
        raise ValueError('Unexpected C461 release contents')
    auth=json.loads(files['authorization.json'])
    if (payload['hashes']['authorization.json']!='dbf6c865521c22e66558eebb9b6ed5816189c0121179a62eefdfc918f4ee6acc'
            or top/auth['target']!=campaign/'run_C' or (auth['first_round'],auth['next_round'],auth['last_round'])!=(262,312,461)):
        raise ValueError('Changed C461 authorization')
    def document(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    def put(path,raw):
        if path.exists():
            if path.is_symlink() or path.read_bytes()!=raw:
                raise ValueError('Existing release differs: '+str(path))
        else:
            with path.open('xb') as f:
                f.write(raw);f.flush();os.fsync(f.fileno())
    previous=campaign/'maintenance/extension'
    def checksum(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    if (checksum(previous/'registered.json')!='d6645e3a75000176758e8f61776bbd43ebbca5feabcf46854883a1519aa26b00'
            or checksum(previous/'tests.xml')!='0d7d73f9b4653a59fa68576a90a28539857d53fc3abe52be305a7ce9c62ac1b6'
            or (previous/'cluster_regressions.json').exists() or (previous/'live_intent.json').exists()):
        raise ValueError('Prior failed verification evidence differs')
    old_jobs=['9648241','9648242']
    if not (stage/'registered.json').exists():
        accounting=subprocess.check_output(['sacct','-nP','-j',','.join(old_jobs),'--format=JobIDRaw,State,ExitCode'],text=True).splitlines()
        if ('9648241|FAILED|1:0' not in accounting or '9648241.batch|FAILED|1:0' not in accounting
                or not any(row.startswith('9648242|CANCELLED') for row in accounting)
                or any(row.startswith('9648242.batch|') for row in accounting)
                or (campaign/'run_C').exists() or (campaign/'submission.json').exists()):
            raise ValueError('Earlier jobs or child require reconciliation')
    stage.mkdir(parents=True,exist_ok=True)
    with (stage/'.install.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (stage/'registration.json').exists() and ((campaign/'run_C').exists() or (campaign/'submission.json').exists()):
            raise ValueError('Existing search without registration; reconcile its owner')
        for k,data in files.items():put(stage/k,data)
        manifest=document(payload['hashes'])
        put(stage/'manifest.json',manifest)
        put(stage/'registration.json',document(dict(authorization_sha256=payload['hashes']['authorization.json'],
            manifest_sha256=hashlib.sha256(manifest).hexdigest(),local_regressions=payload['local_regressions'])))
        result=subprocess.run(['python3','-I',str(stage/'control461.py'),'register'],check=True,text=True,
                              stdout=subprocess.PIPE,timeout=180)
        return json.loads(result.stdout)


def ssh(script,timeout=200):
    return subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=15',
        'wsun47@ssh.ccv.brown.edu','python3 -'],input=script,text=True,stdout=subprocess.PIPE,check=True,timeout=timeout).stdout


def main():
    here=Path(__file__).resolve().parent
    xml=here/'local_regressions_01.xml'
    proof=ctl.regression_result(xml)
    if proof['tests']<=201 or xml.stat().st_mtime_ns<max((here/n).stat().st_mtime_ns for n in ctl.FILES):
        raise ValueError('Run the local regression suite against this exact release')
    data={n:(here/n).read_bytes() for n in ctl.FILES}
    payload=dict(data={n:base64.b64encode(v).decode() for n,v in data.items()},
        hashes={n:hashlib.sha256(v).hexdigest() for n,v in data.items()},local_regressions=proof)
    result=json.loads(ssh(inspect.getsource(install)+'\nimport json\nprint(json.dumps(install('+repr(payload)+')))\n'))
    path=here/'registered.json'
    if path.exists():
        if ctl.load(path)!=result:raise ValueError('Local and remote registration differ')
    else:
        ctl.save(path,result)
    print(json.dumps(result))


if __name__=='__main__':
    main()

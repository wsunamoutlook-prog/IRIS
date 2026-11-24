"""Capture one read-only child snapshot; no standing monitoring or paid requests."""
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent

def main():
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12',
        'wsun47@ssh.ccv.brown.edu','python3 -B -'],input=(HERE/'read_c250_status.py').read_text(),
        capture_output=True,text=True,timeout=240)
    path=HERE/('c250_snapshot_'+stamp+'.json')
    value=json.loads(p.stdout) if p.returncode==0 else dict(returncode=p.returncode,stderr=p.stderr,at_utc=stamp)
    with path.open('x') as f:json.dump(value,f,indent=2)
    print(path)
    if p.returncode:print(p.stderr);raise SystemExit(p.returncode)
    print(json.dumps({k:value[k] for k in ('at_utc','job_by_arm','queue','allocation','A') if k in value},indent=2))
    c=value['C'];print('C',json.dumps({k:v for k,v in c.items() if k not in ('summary',)},indent=2))
    print('cpu',json.dumps(value['search_cpu_stats']))

if __name__=='__main__':main()

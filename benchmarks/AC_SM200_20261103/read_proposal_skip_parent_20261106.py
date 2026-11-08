"""Read the closed parent without changing results, checkpoints or reservations."""
import hashlib
import json
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

TOP=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
BASE=TOP/'numerical_skip_campaign1'
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def read(p):return json.loads(p.read_text())
def command(args):return subprocess.run(args,check=True,capture_output=True,text=True).stdout.strip()
acct=command(['sacct','-X','-j','8408004,8408005,8408006','-n','-P','--format=JobID,State,ExitCode'])
jobs={p[0]:p[1:] for line in acct.splitlines() if len(p:=line.split('|'))==3}
if jobs!={'8408004':['COMPLETED','0:0'],'8408005':['FAILED','75:0'],'8408006':['FAILED','75:0']}:
    raise ValueError('Parent has not closed at its guarded boundary')
stop=read(BASE/'STOP_AC.json')
x=dict(at_utc=datetime.now(timezone.utc).isoformat(),parent=str(BASE),stop_hash=digest(stop),stop=stop,
    jobs=jobs,arms={},real_api_calls_in_this_check=0,physical_scores_in_this_check=0,
    full_work_result_verification='required again in isolated preparation; not claimed by this lightweight capture')
for arm,n in [('A',19),('C',12)]:
    out=BASE/f'run_{arm}';raw=(out/'work.jsonl').read_bytes()
    if not raw.endswith(b'\n'):raise ValueError('Unclosed journal tail')
    journal=[json.loads(s) for s in raw.splitlines()];reserved={};completed={};previous='0'*64
    for r in journal:
        if r['previous']!=previous or digest({k:v for k,v in r.items() if k!='hash'})!=r['hash']:
            raise ValueError('Changed journal chain')
        previous=r['hash'];key=(r['kind'],r['key'])
        if r['event']=='reserved':
            if key in reserved:raise ValueError('Duplicate reservation')
            reserved[key]=r
        elif r['event']=='completed':
            if key not in reserved or key in completed:raise ValueError('Unpaired completion')
            completed[key]=r
        else:raise ValueError('Unknown journal event')
    if set(reserved)!=set(completed):raise ValueError('Pending work remains')
    history=[read(p) for p in sorted((out/'rounds').glob('*.json'))]
    if [r['round'] for r in history]!=list(range(1,n+1)):raise ValueError('Round boundary differs')
    providers=sorted([r for r in reserved.values() if r['kind']=='provider'],key=lambda r:r['identity']['round'])
    if [r['identity']['round'] for r in providers]!=list(range(1,n+1)):raise ValueError('Provider boundary differs')
    latest=providers[-1];wrapped=read(out/'work/provider'/(latest['key']+'.json'))
    if digest(wrapped)!=completed[('provider',latest['key'])]['result_hash']:raise ValueError('Provider hash changed')
    last=history[-1];ref=last.get('points_ref');points=read(out/ref['path']) if ref else []
    if ref and digest(points)!=ref['hash']:raise ValueError('Point artifact hash changed')
    if dict(Counter(p['status'] for p in points))!=(last.get('outcome_counts') or {}):raise ValueError('Point outcomes changed')
    contract=read(out/'contract.json')
    counts={k:sum(key[0]==k for key in reserved) for k in ('provider','de','physics','profile','point')}
    x['arms'][arm]=dict(history_hash=digest(history),last_round_hash=digest(last),contract_hash=digest(contract),
        journal_hash=journal[-1]['hash'],counts=counts,provider_key=latest['key'],provider_hash=digest(wrapped),
        last_round=last['round'],closed_batches=sum(bool(r.get('points_ref')) for r in history),
        outcome_counts=last.get('outcome_counts'),points_ref=ref,point_artifact_bytes=(out/ref['path']).stat().st_size if ref else 0,
        numerical_results=[p for p in points if p['status']=='numerical_unresolved'],protocol=contract['protocol'],
        source_hash=contract['source_hash'])
print(json.dumps(x,indent=2))

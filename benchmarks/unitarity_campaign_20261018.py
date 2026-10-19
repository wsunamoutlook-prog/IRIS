"""Transport assistant-authored proposals; never chooses candidates itself."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'benchmarks/unitarity_hard_campaign_20261018'
SPINS=('s0','s05','s1')


def latest_context(spin):
    files=(BASE/spin/'contexts').glob('round_*.json')
    return json.loads(max(files,key=lambda p:int(p.stem.split('_')[1])).read_text())


def emit(spin,candidates,strategy):
    from dm_discovery.unified_schema import UnifiedConfig,parse_proposal
    ctx=latest_context(spin)
    data=dict(round=ctx['round'],memory_hash=ctx['memory_hash'],strategy=strategy,
              candidates=[x.model_dump(mode='json') for x in candidates])
    cfg=UnifiedConfig.model_validate_json((ROOT/f'configs/unitarity_hard_{spin}_20261018.json').read_text())
    parse_proposal(json.dumps(data),ctx,cfg)
    p=BASE/'proposals'/spin/f'round_{ctx["round"]}.json';p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():raise ValueError('Preserve previous proposal: '+str(p))
    p.write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps(dict(spin=spin,round=ctx['round'],strategy=strategy,ids=[x.id for x in candidates])))


def show(spin):
    summary=json.loads((BASE/spin/'summary.json').read_text())
    rows=[]
    for p in sorted((BASE/spin/'rounds').glob('*.json')):
        r=json.loads(p.read_text());b=r.get('best')
        rows.append(dict(candidate=r['candidate_id'],evaluations=r['evaluations'],outcomes=r['outcome_counts'],
            q=b['q'] if b else None,reward=b['reward'] if b else None,
            mass=b['card']['mass_GeV'] if b else None,delta=b['card']['delta_keV'] if b else None,
            partial_wave=b.get('fitted_partial_wave') if b else None,normalization_cap=b.get('normalization_cap') if b else None,
            failures=[x.get('failure',x.get('reason')) for x in r['failures'][:2]]))
    print(json.dumps(dict(spin=spin,status=summary['status'],rows=rows,counters=summary['counters']),allow_nan=False),flush=True)


def execute(spin,initialize=False):
    n=0 if initialize else latest_context(spin)['round']
    cmd=[str(ROOT/'.venv/bin/python'),'-m','dm_discovery','unified-agent',
         '--config',str(ROOT/f'configs/unitarity_hard_{spin}_20261018.json'),'--output',str(BASE/spin)]
    if not initialize:cmd+=['--resume','--proposal',str(BASE/'proposals'/spin/f'round_{n}.json')]
    log=BASE/'logs'/f'{spin}_round{n}.log';log.parent.mkdir(parents=True,exist_ok=True)
    if log.exists():raise ValueError('Execution log already exists; inspect before explicit resume')
    started=time.monotonic()
    with log.open('w') as f:
        p=subprocess.run(cmd,cwd=ROOT,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT)
    print(json.dumps(dict(spin=spin,round=n,returncode=p.returncode,seconds=time.monotonic()-started)),flush=True)
    if p.returncode:raise RuntimeError(log.read_text()[-3500:])
    if not initialize:show(spin)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--initialize',action='store_true');p.add_argument('--show',action='store_true')
    p.add_argument('--spins',nargs='+',choices=SPINS,default=SPINS);args=p.parse_args()
    if args.show:
        for s in args.spins:show(s)
    else:
        with ThreadPoolExecutor(max_workers=len(args.spins)) as pool:
            futures=[pool.submit(execute,s,args.initialize) for s in args.spins]
            for f in futures:f.result()

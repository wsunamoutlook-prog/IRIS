"""Fixed three-spin evaluator replay and cold eight-point throughput; no API.

Run in a fresh output directory, on an idle allocated compute node. This is
an execution benchmark, not a new parameter search or independent physics test.
Scientific outputs must be exactly equal; tolerances are not fitted afterwards.
"""
import argparse
import json
import math
import os
from pathlib import Path
import time

# Set before numpy/scipy imports, for the serial reference as well as workers.
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key]='1'

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.parallel_de import ParallelDEPool,VERSION
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_schema import UnifiedCandidate,UnifiedConfig,Coordinate


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--config',type=Path,default=Path('configs/unified_live500_de500_parallel8_sol61_20261019.json'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv);root=args.root.resolve();out=args.output.resolve()
    cfg=UnifiedConfig.model_validate_json(args.config.read_text())
    if cfg.de_workers!=8 or cfg.de_updating!='deferred':raise ValueError('Eight-worker deferred config required')
    out.mkdir(parents=True,exist_ok=False)
    saved=json.loads((root/'benchmarks/mass_profile_20261018/delivery/summary.json').read_text())['best']
    groups=[]
    # Cold and warm eight-point batches, followed by scalar/vector controls.
    # Distinct masses avoid physics-cache hits masquerading as warm throughput.
    for label,spin,masses in (
        ('s05','s05',(725.,750.,775.,800.,825.,850.,875.,900.)),
        ('s05_warm','s05',(727.,752.,777.,802.,827.,852.,877.,902.)),
        ('s0','s0',(750.,)),('s1','s1',(750.,))):
        record=saved[spin]
        candidate=UnifiedCandidate(id='fixed_parallel_'+label,family=record['family'],
            amplitude_json=json.dumps(record['card']),rationale='Fixed execution-equivalence replay',
            coordinates=(Coordinate(path='mass_GeV',lower=500.,upper=1000.,scale='log10'),))
        groups.append((label,candidate,[[math.log10(m)] for m in masses]))
    fixture=[dict(label=s,proposal=p.model_dump(mode='json'),coordinates=v) for s,p,v in groups]
    (out/'fixtures.json').write_text(json.dumps(fixture,indent=2)+'\n')
    report=dict(status='running',source_hash=source_fingerprint(root),evaluator_version=EVALUATOR_VERSION,
                execution_version=VERSION,config_hash=digest(cfg.model_dump(mode='json')),fixture_hash=digest(fixture),
                inference_tier='approximate_recast',global_pvalue=None,api_calls=0,
                interpretation='Fixed evaluator replay, not a search or independent physical/experimental validation',
                exact_tolerance='Exact equality of returned scientific values; timing excluded',
                group_seconds={},setup_seconds={},results={},counters={})
    contracts=[];pids=set()
    for mode in ('serial','parallel'):
        directory=out/mode;directory.mkdir()
        ledger=WorkLedger(directory,cfg);started=time.monotonic()
        evaluator=UnifiedEvaluator(root,cfg,ledger);evaluator.ensure_null()
        report['setup_seconds'][mode]=time.monotonic()-started;contracts.append(evaluator.contract)
        report['results'][mode]={}
        with ParallelDEPool(root,cfg,ledger,evaluator) as pool:
            for round_index,(label,candidate,values) in enumerate(groups,1):
                started=time.monotonic()
                if mode=='parallel':
                    result=pool.evaluate(candidate,values,round_index)
                else:
                    result=[]
                    for index,x in enumerate(values):
                        identity=dict(round=round_index,candidate=candidate.identity,index=index,x=x)
                        result.append(ledger.perform('de',identity,lambda x=x:evaluator.evaluate(candidate,candidate.at(x))))
                elapsed=time.monotonic()-started
                returned=[r['value'] if r['status']=='returned' else r for r in result]
                report['results'][mode][label]=returned
                report['group_seconds'][mode+'_'+label]=elapsed
                print(json.dumps(dict(mode=mode,label=label,points=len(values),seconds=elapsed,
                    statuses=[r.get('status') for r in returned],q=[r.get('q') for r in returned])),flush=True)
            for batch in pool.batches:pids.update(batch['worker_pids'])
        report['counters'][mode]=ledger.counters()
    report.update(dataset_hash=contracts[0]['dataset_hash'],background_hash=contracts[0]['background_hash'],
        frozen_contract_equal=contracts[0]==contracts[1],worker_pids=sorted(pids),
        exact_scientific_equality={s:report['results']['serial'][s]==report['results']['parallel'][s] for s,_,_ in groups},
        exact_counter_equality=report['counters']['serial']==report['counters']['parallel'],
        cold_eight_point_speedup=report['group_seconds']['serial_s05']/report['group_seconds']['parallel_s05'],
        warm_eight_point_speedup=report['group_seconds']['serial_s05_warm']/report['group_seconds']['parallel_s05_warm'])
    report['all_scored']=all(r.get('status')=='scored' for mode in report['results'] for rows in report['results'][mode].values() for r in rows)
    report['status']='passed' if (report['frozen_contract_equal'] and report['exact_counter_equality']
        and all(report['exact_scientific_equality'].values()) and report['all_scored'] and len(pids)==8) else 'failed'
    # Full rows are retained separately; the certificate stays easy to inspect.
    (out/'scientific_results.json').write_text(json.dumps(report.pop('results'),indent=2)+'\n')
    (out/'certificate.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
    return 0 if report['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())

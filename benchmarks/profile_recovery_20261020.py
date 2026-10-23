"""Fixed-point profile regression, independent starts and frozen-input checks."""
import argparse
import json
import math
import os
from pathlib import Path
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_evaluator import UnifiedEvaluator, audits
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig, Coordinate
from dm_discovery.unified_ledger import WorkLedger


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve();out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    config=UnifiedConfig.model_validate_json((root/'configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json').read_text())
    evaluator=UnifiedEvaluator(root,config,WorkLedger(out,config))
    null=evaluator.ensure_null();evaluator.load_forward()
    record=json.loads((root/'benchmarks/mass_profile_20261018/delivery/summary.json').read_text())['best']['s05']
    item=UnifiedCandidate(id='profile900_regression',family=record['family'],
        amplitude_json=json.dumps(record['card']),rationale='Fixed convergence regression, not a search',
        coordinates=(Coordinate(path='mass_GeV',lower=500.,upper=1000.,scale='log10'),))
    card=item.at([math.log10(900.)])
    tensor,audit,_=evaluator.forwards[item.family](card)
    _,wave=audits(item.family,card,config.unitarity)
    engine=evaluator.exp.make(tensor,config.background)
    cap=min(100.,audit['reference_selected_count']*(.5/wave['largest'])**2)
    engine.upper[engine.index['signal_strength']]=cap
    engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,upper=cap,normalization=item.normalization))
    old_path=root/'logs/profile_recovery_20261020/old_cluster/serial/work/profile/0d9f3a8137ded0f669f338371044c5412eeb00c2f86aed79f70b8bfdc84146da.json'
    old=json.loads(old_path.read_text())['value']
    oldcert=json.loads((root/'logs/profile_recovery_20261020/old_cluster/certificate.json').read_text())
    report=dict(evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(root),
        contract=evaluator.contract,inference_tier='approximate_recast',global_pvalue=None,api_calls=0,
        tolerance=dict(kkt=5e-5,independent_nll_agreement=1e-6,input_hashes='exact'),
        old_kkt=old['kkt'],old_nll=old['evaluation']['nll'],fits={})
    oldx=np.array([old['evaluation']['parameters'][n] for n in engine.names])
    val,grad,_,_=engine._compute(oldx)
    report['old_point_recomputed_nll']=val
    # Check the stiff partition nuisance gradient with an independent central difference.
    i=engine.index['lambda_PN'];h=1e-6;xp=oldx.copy();xm=oldx.copy();xp[i]+=h;xm[i]-=h
    report['old_partition_gradient']=dict(name='lambda_PN',analytic=float(grad[i]),
        finite_difference=float((engine._compute(xp)[0]-engine._compute(xm)[0])/(2*h)),step=h)
    starts={
        'null_warm':dict(null['evaluation']['parameters'],signal_strength=min(.8,cap)),
        'old_cluster_point':old['evaluation']['parameters'],
        'nominal_independent':dict(zip(engine.names,map(float,engine.initial))),
    }
    starts['nominal_independent']['signal_strength']=min(.2,cap)
    for name,warm in starts.items():
        fit=evaluator.profile(engine,None,warm,'900_'+name)
        report['fits'][name]=fit
        print(json.dumps(dict(start=name,nll=fit['evaluation']['nll'],kkt=fit['kkt'],
            attempts=fit['profile_diagnostics']['attempts'])),flush=True)
        (out/'diagnostics.json').write_text(json.dumps(report,indent=2)+'\n')
    nlls=[f['evaluation']['nll'] for f in report['fits'].values()]
    report['nll_spread']=max(nlls)-min(nlls)
    report['input_hashes_unchanged']=all(evaluator.contract[k]==oldcert[k] for k in ('dataset_hash','background_hash'))
    report['status']='passed' if report['input_hashes_unchanged'] and report['nll_spread']<=1e-6 else 'failed'
    report['counters']=evaluator.ledger.counters()
    (out/'diagnostics.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','nll_spread','input_hashes_unchanged','old_partition_gradient')}),flush=True)
    return 0 if report['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())

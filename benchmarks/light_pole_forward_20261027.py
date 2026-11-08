"""Light-pole numerical recovery through the unchanged LZ likelihood; fixed controls only."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import argparse,json
import numpy as np
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import JointLedger,runtime_config
from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
from dm_discovery.three_spin_poles import load_certificate
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json
from dm_discovery import EVALUATOR_VERSION
from benchmarks.three_spin_pole_checks_20261027 import control
from benchmarks.three_spin_fixed_response_20261025 import cards as old_controls
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--certificate',type=Path,required=True)
    p.add_argument('--pending-validation-fixed-controls',action='store_true',help='Allow only these fixed, non-search diagnostics alongside full validation; never authorizes a search')
    a=p.parse_args()
    source=source_fingerprint(ROOT);v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    validation_current=v['status']=='passed' and v['source_hash']==source
    if not validation_current and not a.pending_validation_fixed_controls:raise ValueError('Full current-source validation required')
    proof=load_certificate(a.certificate,source)
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'serial').mkdir();(a.output/'parallel').mkdir()
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,detector_response='eft2024_moments',point_budget=1000)
    rt=runtime_config(cfg);ledger=JointLedger(a.output/'serial',rt);ev=ThreeSpinEvaluator(ROOT,rt,ledger)
    oldroot=ROOT/'benchmarks/ABCD_three_spin_20261025/fixed_response_v1/eft2024_moments'
    prior=json.loads((oldroot/'contract.json').read_text());old=json.loads((oldroot/'summary.json').read_text())['rows']
    keys=['event_hash','dataset_hash','background_hash','kernel_hash','auxiliary_and_template_hash','unitarity_policy']
    equality={k:ev.contract[k]==prior[k] for k in keys}
    equality['nuclear_density_hash']=ev.contract['contact_nuclear_response']['bank_hash']==prior['contact_nuclear_response']['bank_hash']
    assert all(equality.values()),equality
    write_json(a.output/'contract.json',dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,experiment=ev.contract,
        unchanged=equality,pole_certificate_hash=digest(proof),inference_tier='approximate_recast',global_pvalue=None))
    baseline,_=old_controls();items={};results={}
    for family in ('scalar','fermion','vector'):
        items[family+'_C']=baseline[family+'_endo']
        for kind,mediator in [('P',10.),('CP',10.),('P',1.),('P',.1),('P',.01)]:
            items[f'{family}_{kind}_{mediator}']=control(family,kind,mediator,delta=300.)[0]
        for delta in (0.,-300.):
            items[f'{family}_CP_0.1_delta{delta}']=control(family,'CP',.1,delta=delta,count=2)[0]
    for label,item in items.items():
        row=ev.evaluate(item,item.card());results[label]=row
        write_json(a.output/(label+'.json'),row)
        print(label,row['status'],row.get('q'),row.get('reason',''),flush=True)
    checks=[]
    for family in ('scalar','fermion','vector'):
        row=results[family+'_C'];difference=None if row['q'] is None else abs(row['q']-old[family+'_endo']['q'])
        checks.append(dict(check='unchanged_contact_q',family=family,error=difference,tolerance=2e-5,passed=difference is not None and difference<2e-5))
    previous=json.loads((ROOT/'benchmarks/three_spin_pole_20261027/forward_v2/summary.json').read_text())['rows']
    for label in results:
        row=results[label]
        if label in previous and previous[label]['status']=='scored':
            error=None if row.get('q') is None else abs(row['q']-previous[label]['q'])
            checks.append(dict(check='old_scored_q_preserved',label=label,error=error,tolerance=2e-5,passed=error is not None and error<2e-5))
        if label in previous and previous[label]['status']=='numerical_unresolved':
            checks.append(dict(check='previously_unresolved_recovered',label=label,passed=row['status']=='scored',q=row.get('q')))
    # Recalculate selected points on fresh worker ledgers; no serial-score cache.
    prt=rt.model_copy(update={'de_workers':2});pledger=JointLedger(a.output/'parallel',prt)
    pev=ThreeSpinEvaluator(ROOT,prt,pledger);pev.null=ev.null
    with ParallelDEPool(ROOT,prt,pledger,pev) as pool:
        for i,label in enumerate(('scalar_P_0.01','fermion_P_0.1','vector_P_0.01'),1):
            item=items[label];x,_=item.optimizer_coordinates()
            replies=pool.evaluate(item,[x],i,work_kind='point')
            wrapped=replies[0];row=wrapped.get('value',{})
            reference=results[label]
            error=None if row.get('q') is None or reference.get('q') is None else abs(row['q']-reference['q'])
            checks.append(dict(check='fresh_worker_equivalence',label=label,status=row.get('status'),q_error=error,
                tolerance=2e-5,passed=row.get('status')==reference['status']=='scored' and error<2e-5))
    summary=dict(status='passed' if all(c['passed'] for c in checks) and all(row['status']=='scored' for row in results.values()) else 'failed',
        source_hash=source,evaluator_version=EVALUATOR_VERSION,unchanged=equality,checks=checks,
        rows={k:{x:r.get(x) for x in ('status','q','reward','reason','selected_signal_count','reference_selected_count','amplitude_scale','failure')} for k,r in results.items()},
        dataset_hash=ev.contract['dataset_hash'],inference_tier='approximate_recast',global_pvalue=None,
        scope='Fixed illustrative models, no optimization of mediator/DM parameters, no new ranking or official likelihood reproduction',api_calls=0)
    v=json.loads((ROOT/'logs/validation_summary.json').read_text())
    summary['full_validation_current_at_completion']=v['status']=='passed' and v['source_hash']==source
    summary['full_validation_snapshot']=v
    write_json(a.output/'summary.json',summary);print(json.dumps(summary,indent=2),flush=True)
    if summary['status']!='passed':raise SystemExit(1)


if __name__=='__main__':main()

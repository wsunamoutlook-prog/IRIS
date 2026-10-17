"""Independent arithmetic, restart and historical comparison; no new hypotheses."""
from pathlib import Path
import argparse,csv,json
import numpy as np
from dm_discovery.explanation_evaluator import ExplanationEvaluator
from dm_discovery.explanation_grammar import Explanation,ExplanationConfig
from dm_discovery.amplitude_agent import Ledger,immutable
from dm_discovery.f_nuclear import sha
from dm_discovery.search import source_fingerprint

def review(root,run,out,resume=False):
    if resume:
        if not (out/'journal.jsonl').exists() or (out/'checks.json').exists():
            raise ValueError('Resume only an incomplete review with preserved work ledger')
    else:out.mkdir(parents=True,exist_ok=False)
    summary=json.loads((run/'summary.json').read_text())
    contract=json.loads((run/'contract.json').read_text())
    if summary['status']!='completed' or summary['source_hash']!=source_fingerprint(root):raise ValueError('Need completed current-source run')
    cfg=ExplanationConfig.model_validate(contract['config'])
    ledger=Ledger(out,cfg)
    evaluator=ExplanationEvaluator(root,run)
    memory=json.loads((run/'memory.json').read_text())['memory']
    rows=[];checks=[];restart_count=0;recoveries=[]
    for record in memory['candidates']:
        h=Explanation.model_validate(record['hypothesis']);r=record['result']
        row=dict(name=h.name,mechanism=h.mechanism,scenario=h.scenario,status=r['status'],
            nll=r.get('best_nll'),improvement=r.get('likelihood_improvement'),paired_dm_q=r.get('paired_dm_improvement'),
            reward=r.get('reward'),selected_DM=r.get('fitted_signal_count'),
            known_window_improvement=r.get('improvement_by_sample',{}).get('science_known_window'))
        if r['status']!='lz_conditional_scored':
            rows.append(row)
            if r['status']=='numerical_unresolved' and h.name=='MSSI_control_with_DM':
                # Separate, predeclared alternate-start verification stage.
                # Never replace the failed loop result or feed an invented score
                # back into its historical memory/ranking.
                dm=evaluator.dm_forward(h.amplitude,ledger);e=evaluator.engine(h.scenario,dm)
                old=json.loads((run/'round_02/candidate_02/profile/attempt_3.json').read_text())
                warm={n:.8*old['evaluation']['parameters'][n]+.2*float(e.initial[i]) for i,n in enumerate(e.names)}
                fit=evaluator.fit(e,out/'recovery_MSSI_control_with_DM',ledger,warm=warm)
                diag=evaluator.diagnostics(e,fit['evaluation']['parameters'])
                null=json.loads((run/'shared/null_control_contamination/fit.json').read_text())
                q=2*(null['evaluation']['nll']-fit['evaluation']['nll'])
                recoveries.append(dict(name=h.name,status='converged_independent_verification_only',
                    original_loop_status=r['status'],nll=fit['evaluation']['nll'],paired_q=q,
                    selected_DM=fit['evaluation']['parameters']['signal_strength'],kkt=fit['kkt'],
                    independent_nll_error=diag['independent_nll_error'],loop_memory_changed=False))
                checks.append(dict(name=h.name,kind='failed_endpoint_verification',
                    error=abs(fit['evaluation']['nll']-old['evaluation']['nll']),
                    passed=abs(fit['evaluation']['nll']-old['evaluation']['nll'])<=1e-3 and q>=-1e-6))
            continue
        dm=evaluator.dm_forward(h.amplitude,ledger) if h.amplitude else None
        e=evaluator.engine(h.scenario,dm)
        diag=evaluator.diagnostics(e,r['diagnostics']['parameters'])
        error=abs(sum(diag['parts'].values())-r['best_nll'])
        checks.append(dict(name=h.name,kind='independent_nll',error=error,passed=error<=1e-8))
        if h.amplitude:
            row['XENON_status']=r['external_checks']['XENON1T']['status']
            row['XENON_table_nll']=r['external_checks']['XENON1T'].get('nll')
            row['XENON_full_nll']=r['external_checks']['XENON1T'].get('full_response_nll')
            row['mass_GeV']=h.amplitude.mass_GeV;row['delta_keV']=h.amplitude.delta_keV
            row['amplitude_scale']=r['physics']['amplitude_scale']
        rows.append(row)
        # Three deliberately different endpoints: baseline DM, flexible control
        # background and shifted-response DM. Perturb all feasible coordinates.
        if h.name in ('DM_A14_reference','MSSI_control_background','EC_low_charge_with_DM'):
            if summary['counters']['profile_attempts']+ledger.counters()['profile_attempts']+3>80:
                raise RuntimeError('Combined production/review profile budget exceeded')
            warm={n:.8*r['diagnostics']['parameters'][n]+.2*float(e.initial[i]) for i,n in enumerate(e.names)}
            fit=evaluator.fit(e,out/('restart_'+h.name),ledger,None if h.amplitude else {'signal_strength':0.},warm)
            error=abs(fit['evaluation']['nll']-r['best_nll'])
            checks.append(dict(name=h.name,kind='alternate_start',error=error,kkt=fit['kkt'],passed=error<=1e-3))
            restart_count+=1
            x=.9*np.array([r['diagnostics']['parameters'][n] for n in e.names])+.1*e.initial
            gradient=e._compute(x)[1];errors=[]
            for j,n in enumerate(e.names):
                step=1e-5*max(1.,abs(x[j]));a=x.copy();b=x.copy();a[j]+=step;b[j]-=step
                num=(sum(evaluator.diagnostics(e,dict(zip(e.names,a)))['parts'].values())-
                     sum(evaluator.diagnostics(e,dict(zip(e.names,b)))['parts'].values()))/(2*step)
                errors.append(abs(num-gradient[j])/max(1.,abs(num),abs(gradient[j])))
            checks.append(dict(name=h.name,kind='gradient',error=float(max(errors)),passed=bool(max(errors)<=2e-4)))
    old=json.loads((root/'benchmarks/lz_background_only_v2_20261014/rows.json').read_text())
    # The historical reference contains both common-reference and paired tests.
    reference=next(r for r in rows if r['name']=='DM_A14_reference')
    checks.append(dict(name='historical_A14',kind='reference_reproduction',
        q_error=abs(reference['paired_dm_q']-8.618906933218113),
        yield_error=abs(reference['selected_DM']-.9710733605887121),
        passed=abs(reference['paired_dm_q']-8.618906933218113)<1e-3 and abs(reference['selected_DM']-.9710733605887121)<1e-3))
    if restart_count!=3:raise ValueError('Three prescribed restart endpoints missing')
    evaluator.verify_inputs()
    evidence=dict(status='passed' if all(c['passed'] for c in checks) else 'failed',checks=checks,
        production_counters=summary['counters'],review_counters=ledger.counters(),
        source_hash=summary['source_hash'],dataset_hash=summary['dataset_hash'],
        evaluator_version=summary['evaluator_version'],inference_tier='approximate_recast',
        local_pvalue=None,global_pvalue=None,all_constraints_satisfied=None)
    immutable(out/'checks.json',evidence);immutable(out/'rows.json',rows)
    immutable(out/'recoveries.json',recoveries)
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with (out/'comparison.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    print(json.dumps(evidence,indent=2))
    if evidence['status']!='passed':raise ArithmeticError('Review failed')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--resume',action='store_true')
    a=p.parse_args();review(Path(__file__).resolve().parents[1],a.run.resolve(),a.output.resolve(),a.resume)

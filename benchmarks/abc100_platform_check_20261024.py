"""Separate cross-platform forward equality from nuisance-optimum equality.

Preserve the failed stricter fitted-count check. Do not change the evaluator,
profile tolerance, data or reward. Test fixed-parameter physics at 2e-8 and the
profiled objective at its original 1e-5 tolerance; audit optimized counts rather
than interpreting their last digits as a deterministic physical prediction.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from dm_discovery.contact_adapter import ContactNuclearEvaluator
from dm_discovery.contact_search import DATA,BG
from dm_discovery.f_grammar import FCandidate
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import JointLedger,runtime_config
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json

ROOT=Path(__file__).resolve().parents[1]
RTOL=2e-8
Q_ATOL=1e-5

def compare(current,reference,fit,old_fit,foreign_nll):
    errors={}
    for key in ('weights','probabilities','expected'):
        a,b=current[key],reference[key]
        assert a.shape==b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        error=float(np.sum(abs(a-b))/max(float(np.sum(abs(b))),1e-300))
        errors[key+'_relative_l1']=error
        assert error<=RTOL,(key,error)
    errors['reference_count_relative_error']=abs(float(current['count']/reference['count'])-1)
    assert errors['reference_count_relative_error']<=RTOL
    errors['fixed_parameter_nll_absolute_error']=abs(float(current['nll']-reference['nll']))
    errors['q_absolute_error']=abs(fit['q']-old_fit['q'])
    assert errors['fixed_parameter_nll_absolute_error']<=Q_ATOL and errors['q_absolute_error']<=Q_ATOL
    assert fit['status']==old_fit['status']=='scored'
    assert fit['fit']['converged'] and old_fit['fit']['converged']
    for r in (fit,old_fit):
        d=r['fit']['profile_diagnostics'];assert d['kkt_tolerance']==5e-5
        assert d['attempts'][-1]['kkt']<=5e-5
    errors['two_parameter_solutions_nll_difference']=abs(float(foreign_nll-current['nll']))
    errors['recomputed_fit_nll_error']=abs(float(foreign_nll-fit['fit']['nll']))
    assert errors['two_parameter_solutions_nll_difference']<=Q_ATOL
    assert errors['recomputed_fit_nll_error']<=Q_ATOL
    errors['profiled_signal_strength_relative_difference']=abs(fit['selected_signal_count']/old_fit['selected_signal_count']-1)
    return errors

def snapshot(evaluator,card,fit):
    tensor,audit,weights=evaluator.forwards['fermion'](card)
    nodes=4*np.cos(np.pi*np.arange(7)/6)
    probabilities=np.array([tensor.evaluate([a,b])[0] for a in nodes for b in nodes])
    engine=evaluator.exp.make(tensor,'neutron_tagged')
    v=engine.evaluate([fit['fit']['parameters'][n] for n in engine.names])
    return dict(weights=weights,probabilities=probabilities,expected=np.array(v['expected']),
                count=np.array(audit['reference_selected_count']),nll=np.array(v['nll'])),engine

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reference',type=Path)
    p.add_argument('--failed-forward',type=Path)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    protocol=dict(source_hash=source_fingerprint(ROOT),fixed_forward_rtol=RTOL,q_nll_atol=Q_ATOL,
        kkt_tolerance=5e-5,inference_tier='approximate_recast',global_pvalue=None,real_api_calls=0,
        original_fitted_count_failure_retained=True,
        rule='Same fixed-parameter spectra, all 49 gain-node bin arrays, expected counts and NLL; same original q/KKT bounds. Optimized signal-strength difference is reported, not used as a forward-physics tolerance.')
    write_json(args.output/'protocol.json',protocol)
    cfg=runtime_config(JointConfig(arm='C',rounds=1,point_budget=8))
    evaluator=ContactNuclearEvaluator(ROOT,cfg,JointLedger(args.output,cfg))
    assert evaluator.contract['dataset_hash']==DATA and evaluator.contract['background_hash']==BG
    evaluator.load_forward();rows=[]
    cards=json.loads((ROOT/'benchmarks/nuclear_closure_20261024/forward_cards.json').read_text())
    for k in ('3','12'):
        source=args.reference or ROOT/'benchmarks/joint_search_20261024/validated_fixed_forward'
        old=json.loads((source/f'O{k}.json').read_text())
        card=FCandidate.model_validate(cards[k]);current,engine=snapshot(evaluator,card,old)
        np.savez_compressed(args.output/f'O{k}.npz',**current)
        if args.reference is None:
            write_json(args.output/f'O{k}.json',old)
            rows.append(dict(operator='O'+k,count=float(current['count']),nll=float(current['nll'])))
        else:
            actual=json.loads((args.failed_forward/f'O{k}.json').read_text())
            nll=engine.evaluate([actual['fit']['parameters'][n] for n in engine.names])['nll']
            with np.load(args.reference/f'O{k}.npz') as reference:
                rows.append(dict(operator='O'+k,**compare(current,reference,actual,old,nll)))
        print(json.dumps(rows[-1]),flush=True)
    write_json(args.output/'summary.json',dict(protocol,status='reference_saved' if args.reference is None else 'passed',
        dataset_hash=DATA,background_hash=BG,rows=rows,experiment_contract=evaluator.contract))

if __name__=='__main__':main()

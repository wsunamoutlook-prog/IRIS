"""EC selection/normalization audit and six fixed-activity sensitivity profiles."""
from pathlib import Path
import argparse,json,copy
import numpy as np
from amplitude_lz_campaign import ROOT,write,validate_current
from lz_public_conditional import fit
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.lz_2d_approx import MomentResponse,gaussian_bins,X_EDGES,Y_EDGES
from dm_discovery.lz_ec_background import ec_distribution
from dm_discovery.search import source_fingerprint

def run(analysis,out):
    validate_current();out.mkdir(parents=True,exist_ok=False)
    cfg=json.loads((analysis/'config.json').read_text());inputs=json.loads((ROOT/cfg['inputs']).read_text())
    reference=json.loads((analysis/'EC_q0p9/EC_response.json').read_text())
    acceptance=lambda d,n:float(sum(z['branch_fraction']*p for z,p in zip(inputs['ec_lines'][n],d[n]['branch_ROI_probability'])))
    audits={}
    for condition in ['EC_q1p0','EC_q0p9','EC_q0p8','EC_tail_1pct','EC_energy64p3']:
        d=json.loads((analysis/condition/'EC_response.json').read_text());audits[condition]={}
        for n in ['Xe124','I125']:
            a=acceptance(d,n);ar=acceptance(reference,n);missing=d[n]['omitted_branch_probability']
            audits[condition][n]=dict(listed_branch_ROI_acceptance=a,relative_activity_count_scale=a/ar,
                omitted_selected_fraction_upper_bound=missing/(a+missing),
                bound_scope='Only 0<=unknown selection probability<=1; NOT a measured missing fraction',
                selected_broad_fraction=(a-.99*ar)/a if condition=='EC_tail_1pct' else None)
    # A tighter, explicitly model-conditional remainder estimate for full-energy
    # I125 N/higher-shell decays: 35.5-keV transition plus binding below M shell.
    response=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    e=np.linspace(35.5,36.5,21);m,c=ec_distribution(response,e,.9)
    probs=gaussian_bins(m,c,X_EDGES,Y_EDGES,96).sum((1,2))
    a=acceptance(reference,'I125');b=reference['I125']['omitted_branch_probability']
    remainder=dict(energy_interval=[35.5,36.5],charge_ratio=.9,
        selected_fraction_min=float(b*min(probs)/(a+b*min(probs))),
        selected_fraction_max=float(b*max(probs)/(a+b*max(probs))),
        assumptions='Full nuclear transition containment, same response ratio and non-ROI selection; not a rigorous detector bound')
    write(out/'selection_audit.json',dict(conditions=audits,I125_higher_shell_proxy=remainder,
        source_hash=source_fingerprint(ROOT),
        normalization='Main comparison fixes selected counts. Follow-up fixes relative source activity anchored to EC_q0p9 proxy, not official acceptance.'))
    rows=[]
    for condition in ['EC_q0p8','EC_tail_1pct']:
        cd=out/condition;cd.mkdir();null=None
        for cid in ['r1_constant_delta350','r2_q2_elastic']:
            src=analysis/condition/cid;d=json.loads((src/'spec.json').read_text())
            for comp in d['components']:
                if comp['name'] in audits[condition]:
                    factor=audits[condition][comp['name']]['relative_activity_count_scale']
                    comp['expected_counts']={s:(np.array(v)*factor).tolist() for s,v in comp['expected_counts'].items()}
            d['analysis_id']+='-relative-fixed-activity'
            d['assumptions']+=['Individual EC nuisances now scale source activity relative to EC_q0p9 proxy; prior means are not remeasured.']
            spec=ExperimentSpec.model_validate(d);dest=cd/cid;dest.mkdir();write(dest/'spec.json',d)
            if null is None:
                nd=copy.deepcopy(d)
                for comp in nd['components']:
                    if comp['normalization']=='signal_strength':comp['expected_counts']={s:[0.]*len(v) for s,v in comp['expected_counts'].items()}
                ns=ExperimentSpec.model_validate(nd);write(cd/'null_spec.json',nd)
                null=fit(ns,{'signal_strength':0.},cd/'null',cfg)
            best=fit(spec,{},dest/'fit',cfg,null['evaluation']['parameter_values'])
            delta=null['evaluation']['nll']-best['evaluation']['nll']
            if delta< -1e-6:raise ArithmeticError('Nested profile')
            rows.append(dict(condition=condition,candidate=cid,q0=2*max(0.,delta),
                selected_signal=best['evaluation']['parameter_values']['signal_strength'],
                null_nll=null['evaluation']['nll'],best_nll=best['evaluation']['nll']))
            write(out/'activity_comparison.json',dict(results=rows,inference_tier='approximate_recast',local_pvalue=None,global_pvalue=None))
            print('activity',condition,cid,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--analysis',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.analysis,a.output)


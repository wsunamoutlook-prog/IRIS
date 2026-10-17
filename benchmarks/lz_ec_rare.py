"""Bounded EC and rare-background comparison with the theory held fixed."""
from pathlib import Path
import argparse
import csv
import json
import time
import numpy as np
from amplitude_lz_campaign import ROOT,sha,write,load_prepared,signal_template,validate_current
from lz_public_conditional import verify_old,fit,background_condition
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.experiment_likelihood import ExperimentSpec,ExperimentLikelihood
from dm_discovery.lz_2d_approx import MomentResponse,make_spec
from dm_discovery.lz_conditional import constrain_er_total,component_bin_counts
from dm_discovery.lz_ec_background import ec_templates,separated_ec_spec,rare_control_spec,tib_electrons,VERSION

CONFIG=ROOT/'configs/lz_ec_rare_20261012.json'


def build_spec(data,t,bg,inputs,condition,shapes):
    t=background_condition(t,condition,None)
    spec=constrain_er_total(make_spec(data,t,bg),bg)
    if shapes is not None:spec=separated_ec_spec(spec,shapes,bg)
    if condition['controls']!='none':
        spec=rare_control_spec(spec,inputs,mode=condition['controls'],
            transfer_scale=condition.get('transfer_scale',1.),
            free_control_contamination=condition.get('free_control_contamination',False))
    return spec


def summarize(out,rows):
    fields=['candidate','condition','status','q0_uncalibrated','selected_signal','amplitude_scale',
            'coupling_GeV_minus2','g_chi','candidate_signal','candidate_EC_null',
            'candidate_ER_null','candidate_AC_null','candidate_MSSI_null','best_kkt']
    with (out/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
    attempts=[json.loads(p.read_text()) for p in out.rglob('attempt_*.json')]
    write(out/'summary.json',dict(status='completed' if len(rows)==48 and all(r['status']=='converged' for r in rows) else 'in_progress_or_failed',
        results=rows,source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        model_version=VERSION,inference_tier='approximate_recast',official_reproduction=False,
        local_pvalue=None,global_pvalue=None,provider_calls=0,significance_toys=0,
        profile_attempts=len(attempts),converged_attempts=sum(a['converged'] for a in attempts),
        optimizer_objective_calls=sum(a['optimizer_evaluations'] for a in attempts),
        notes='Mass/splitting/spin/form fixed. High-energy EC and control transfer scenarios are not equally supported or a confidence set.'))


def run(out,resume=False):
    validation=validate_current();cfg=json.loads(CONFIG.read_text());campaign=ROOT/cfg['campaign']
    old=verify_old(campaign);inputs=json.loads((ROOT/cfg['inputs']).read_text())
    if len(cfg['conditions'])>12 or len(cfg['candidates'])>4:raise ValueError('Finite budget exceeded')
    cards={cid:next(campaign.rglob(cid+'/amplitude_card.json')) for cid in cfg['candidates']}
    files=[CONFIG,Path(__file__),Path(__file__).with_name('lz_public_conditional.py'),ROOT/cfg['inputs'],
           ROOT/'configs/lz_count_prefit_inputs.json',ROOT/DEFAULT_ARCHIVE,*cards.values()]
    files += list((ROOT/'data/lz_ec_rare_sources_20261012').glob('*.html'))
    files += [ROOT/'data/lz_ec_rare_sources_20261012/hepdata_record.json']
    contract=dict(source_hash=source_fingerprint(ROOT),files={str(p.relative_to(ROOT)):sha(p) for p in files},
                  historical_response_contract=old,evaluator_version=EVALUATOR_VERSION)
    if out.exists():
        if not resume or json.loads((out/'input_contract.json').read_text())!=contract:raise ValueError('Existing/changed run')
    else:
        out.mkdir(parents=True);write(out/'input_contract.json',contract);snapshot_sources(ROOT,out)
        write(out/'validation.json',validation);write(out/'config.json',cfg)
    data=load_observations(ROOT/DEFAULT_ARCHIVE);bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    base=load_prepared(campaign,'moment_baseline');x,y=base['x_edges'],base['y_edges'];nb=(len(x)-1)*(len(y)-1)
    index=(np.searchsorted(x,540.07916)-1)*(len(y)-1)+np.searchsorted(y,3.966964)-1
    response=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    signals={};checks=[]
    for cid,path in cards.items():
        card=DensityAmplitude.model_validate_json(path.read_text());t=signal_template(card,base,.5)
        with np.load(path.parent/'moment_baseline/signal.npz') as z:err=float(abs(z['signal']-t['signal']).sum())
        if err>1e-12:raise ArithmeticError('Historical signal changed')
        signals[cid]=(card,t);checks.append(dict(candidate=cid,signal_L1=err,reference_count=t['reference_selected_count']))
    write(out/'frozen_signal_checks.json',checks)
    calibration=[]
    for name,z in inputs['calibration_checks'].items():
        pred=float(tib_electrons(z['ions'],z['coefficient'])/z['energy_keV'])
        calibration.append(dict(shell=name,predicted_Qy=pred,measured_Qy=z['Qy'],
            residual_sigma=(pred-z['Qy'])/np.hypot(z['stat'],z['sys']),
            independent_validation=False,reason='TIB parameter derived from this same measurement; transcription/unit check only'))
    write(out/'calibration_audit.json',calibration)
    rows=[];start=time.time()
    for condition in cfg['conditions']:
        cd=out/condition['name'];cd.mkdir(exist_ok=True);shapes=None
        if 'ec_ratio' in condition:
            kw=dict(high_charge_ratio=condition['ec_ratio'],tail_fraction=condition.get('ec_tail',0.),
                    energy_convention=condition.get('energy_convention','paper2025'))
            shapes,diag=ec_templates(response,inputs,x,y,order=48,**kw)
            fine,_=ec_templates(response,inputs,x,y,order=96,**kw)
            for isotope in shapes:
                a,b=shapes[isotope],fine[isotope]
                error=float(abs(a-b).sum());tail=float(abs(a.ravel()[index]/b.ravel()[index]-1))
                diag[isotope].update(quadrature_L1=error,candidate_bin_relative_error=tail)
                if error>cfg['numerical_L1_tolerance'] or tail>cfg['numerical_tail_relative_tolerance']:
                    write(cd/'template_failure.json',diag);raise ArithmeticError('EC quadrature not converged')
            np.savez_compressed(cd/'EC_shapes.npz',**shapes);write(cd/'EC_response.json',diag)
        null=None
        for cid in cfg['candidates']:
            dest=cd/cid;dest.mkdir(exist_ok=True)
            if (dest/'result.json').exists():rows.append(json.loads((dest/'result.json').read_text()));continue
            print(json.dumps(dict(condition=condition['name'],candidate=cid,elapsed=round(time.time()-start,1))),flush=True)
            card,t=signals[cid];spec=build_spec(data,t,bg,inputs,condition,shapes)
            write(dest/'spec.json',spec.model_dump(mode='json'));write(dest/'card.json',card.model_dump(mode='json'))
            if null is None:
                nd=spec.model_dump(mode='json');nd['analysis_id']='lz-ec-null-'+condition['name']
                for c in nd['components']:
                    if c['normalization']=='signal_strength':c['expected_counts']={k:[0.]*len(v) for k,v in c['expected_counts'].items()}
                ns=ExperimentSpec.model_validate(nd);write(cd/'null_spec.json',ns.model_dump(mode='json'))
                null=fit(ns,{'signal_strength':0.},cd/'null',cfg)
            try:
                best=fit(spec,{},dest/'fit',cfg,null['evaluation']['parameter_values'])
                dn=null['evaluation']['nll']-best['evaluation']['nll']
                if dn < -1e-6:raise ArithmeticError('Free fit worse than null')
                q0=2*max(0.,dn)  # exact nested-statistic nonnegative convention, never a rate clipping
                p=best['evaluation']['parameter_values'];mu=p['signal_strength'];scale=float(np.sqrt(mu/t['reference_selected_count']))
                bn=component_bin_counts(spec,null['evaluation']['parameter_values'],'science',int(index))
                bs=component_bin_counts(spec,p,'science',int(index))
                row=dict(candidate=cid,condition=condition['name'],status='converged',q0_uncalibrated=q0,
                    selected_signal=mu,amplitude_scale=scale,coupling_GeV_minus2=None if card.elementary else card.coefficient_GeV_minus2*scale,
                    g_chi=card.elementary.g_chi*scale if card.elementary else None,candidate_signal=bs['signal'],
                    candidate_EC_null=sum(bn.get(n,0.) for n in ('Xe124','I125')),candidate_ER_null=bn['ER'],
                    candidate_AC_null=bn['accidentals'],candidate_MSSI_null=sum(v for n,v in bn.items() if n.startswith('MSSI')),
                    best_kkt=best['kkt_residual'],null_nll=null['evaluation']['nll'],best_nll=best['evaluation']['nll'],
                    null_parameters=null['evaluation']['parameter_values'],best_parameters=p,null_bin_components=bn,best_bin_components=bs,
                    main_sample_poisson_nll={s:best['evaluation']['samples'][s]['poisson_nll'] for s in ('science','prompt','delayed')},
                    null_main_poisson_nll={s:null['evaluation']['samples'][s]['poisson_nll'] for s in ('science','prompt','delayed')},
                    expected_controls={s:v['expected'] for s,v in best['evaluation']['samples'].items() if s not in ('science','prompt','delayed')})
            except ArithmeticError as exc:row=dict(candidate=cid,condition=condition['name'],status='numerical_failure',error=str(exc))
            write(dest/'result.json',row);rows.append(row);summarize(out,rows)
    summarize(out,rows)
    print(json.dumps(dict(status='completed',cases=len(rows),output=str(out))),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--resume',action='store_true')
    a=p.parse_args();run(a.output,a.resume)

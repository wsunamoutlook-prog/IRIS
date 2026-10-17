"""Bounded public-input conditional LZ analysis; no new theory or search.

Outputs may be resumed only with identical source, runner and input hashes.
Old response integrals are reused only after checking generating dependencies;
new signal templates are compared to the preserved previous calculation.
"""
from pathlib import Path
import argparse
import csv
import json
import shutil
import time
import numpy as np

from amplitude_lz_campaign import ROOT, sha, write, load_prepared, signal_template, validate_current
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood, EXPERIMENT_VERSION
from dm_discovery.lz_2d_approx import MomentResponse, make_spec, normalize_template, exponential_bins
from dm_discovery.lz_conditional import constrain_er_total, published_er_total, component_bin_counts, VERSION
from dm_discovery.lz_experiment import load_observations, DEFAULT_ARCHIVE
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.schemas import digest

CONFIG = ROOT/'configs/lz_public_conditional_20261011.json'
CANDIDATE = [540.07916, 3.966964]


def verify_old(campaign):
    contract=json.loads((campaign/'input_contract.json').read_text())
    for file,expected in contract['files'].items():
        if sha(ROOT/file)!=expected: raise ValueError('Historical input changed: '+file)
    for file,expected in contract['response_products'].items():
        if sha(campaign/file)!=expected: raise ValueError('Historical response changed: '+file)
    previous=json.loads((campaign/'source_snapshot_manifest.json').read_text())['files']
    for name in ['lz_2d_approx.py','lz_response_latent.py','physics.py','lz_recast.py','amplitude_observables.py']:
        relative='src/dm_discovery/'+name
        if sha(ROOT/relative)!=previous[relative]: raise ValueError('Response/amplitude dependency changed: '+name)
    if sha(Path(__file__).with_name('amplitude_lz_campaign.py'))!=contract['script_sha256']:
        raise ValueError('Historical signal helper changed')
    return contract


def mssi_shape(er, x, scale):
    result=np.zeros_like(er); centers=(x[:-1]+x[1:])/2
    for j,c in enumerate(centers):
        lo=np.maximum(x[:-1]-c,0);hi=np.maximum(x[1:]-c,0)
        transfer=np.exp(-lo/scale)*(-np.expm1(-(hi-lo)/scale))
        result+=transfer[:,None]*er[j][None,:]
    return normalize_template(result)


def background_condition(base, condition, broad_er):
    t=dict(base);t['settings']=dict(base['settings']);t['scenario']=condition['name']
    x,y=t['x_edges'],t['y_edges']
    if 'er_tail_fraction' in condition:
        f=condition['er_tail_fraction'];t['er']=(1-f)*t['er']+f*broad_er
        # MSSI follows the changed ER kernel in the declared surrogate.
        t['mssi']=mssi_shape(t['er'],x,150.)
    if 'ac_scale' in condition:
        t['ac']=np.outer(exponential_bins(x,condition['ac_scale']),exponential_bins(y,.25))
    if 'mssi_scale' in condition: t['mssi']=mssi_shape(t['er'],x,condition['mssi_scale'])
    if 'mssi_rate_scale' in condition: t['settings']['mssi_rate_scale']=condition['mssi_rate_scale']
    return t


def fit(spec, fixed, directory, config, warm=None):
    directory.mkdir(exist_ok=True)
    contract=dict(likelihood_hash=digest(spec.model_dump(mode='json')),fixed=fixed,
                  source_hash=source_fingerprint(ROOT),max_attempts=config['max_profile_attempts'])
    cp=directory/'fit_contract.json'
    if cp.exists():
        if json.loads(cp.read_text())!=contract: raise ValueError('Cannot resume changed fit contract')
    else: write(cp,contract)
    initial=warm;last=None
    for i in range(config['max_profile_attempts']):
        path=directory/f'attempt_{i+1}.json'
        if path.exists(): last=json.loads(path.read_text())
        else:
            d=spec.model_dump(mode='python')
            if initial:
                for p in d['parameters']: p['initial']=float(np.clip(initial[p['name']],p['lower'],p['upper']))
            e=ExperimentLikelihood(ExperimentSpec.model_validate(d))
            last=e.profile(fixed,max_evaluations=config['max_profile_evaluations'],
                max_iterations=config['max_profile_iterations'],gradient_tolerance=config['kkt_tolerance'])
            write(path,last)
        if last['converged']:return last
        if last.get('evaluation'): initial=last['evaluation']['parameter_values']
    raise ArithmeticError(f"Bounded profile failed: {last['status']}; KKT={last.get('kkt_residual')}")


def diagnostics(spec, result, bin_index):
    e=ExperimentLikelihood(spec);p=result['evaluation']['parameter_values']
    _,_,mu,_=e._compute(e._vector(p))
    poisson=sum(s['poisson_nll'] for s in result['evaluation']['samples'].values())
    aux_constants=e.aux_constant+e.linear_constant
    return dict(parameter_values=p,science_ER_total=sum(v for n,v in p.items() if n.startswith('er_science_')),
        science_expected=result['evaluation']['samples']['science']['expected'],
        poisson_nll=poisson,auxiliary_penalty=result['evaluation']['auxiliary_nll']-aux_constants,
        conditional_objective_without_aux_density_constants=result['evaluation']['nll']-aux_constants,
        candidate_bin=component_bin_counts(spec,p,'science',bin_index),
        kkt_residual=result['kkt_residual'],active_bounds=result.get('active_bounds',[]))


def output_summary(out, config, rows):
    fields=['candidate','condition','status','best_selected_signal','q0_uncalibrated','fixed_one_delta_nll',
        'null_poisson_nll','null_aux_penalty','null_ER_total','candidate_bin_signal',
        'candidate_bin_ER_null','candidate_bin_rare_null','best_kkt','null_kkt']
    with (out/'sensitivity.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
    attempts=[]
    for path in out.rglob('attempt_*.json'):attempts.append(json.loads(path.read_text()))
    failures=[r for r in rows if r['status']!='conditional_fit_completed']
    write(out/'summary.json',dict(status='completed' if not failures else 'completed_with_numerical_failures',
        inference_tier='approximate_recast',source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        experiment_version=EXPERIMENT_VERSION,conditional_analysis_version=VERSION,
        dataset_archive_sha256=sha(ROOT/DEFAULT_ARCHIVE),cases=len(rows),independent_candidate_cards=4,
        profiles=sum(r['converged'] for r in attempts),profile_attempts=len(attempts),
        rejected_attempts=sum(not r['converged'] for r in attempts),
        optimizer_objective_calls=sum(r['optimizer_evaluations'] for r in attempts),
        local_pvalue=None,global_pvalue=None,official_reproduction=False,provider_calls=0,toys=0,
        public_ER_total=published_er_total(json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())),
        failures=failures,results=rows))
    if len(rows)==len(config['conditions'])*len(config['candidates']) and not failures:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        names=[r['name'] for r in config['conditions']]
        fig,ax=plt.subplots(figsize=(10,4.8),layout='constrained')
        for candidate in config['candidates']:
            selected={r['condition']:r for r in rows if r['candidate']==candidate}
            ax.plot(range(len(names)),[selected[n]['q0_uncalibrated'] for n in names],marker='o',label=candidate)
        ax.set_xticks(range(len(names)),names,rotation=32,ha='right')
        ax.set_ylabel('Uncalibrated profile improvement q0');ax.set_ylim(bottom=0)
        ax.set_title('LZ public-input conditional sensitivity (not discovery significance)')
        ax.grid(axis='y',alpha=.25);ax.legend(fontsize=8)
        fig.savefig(out/'sensitivity.png',dpi=170);fig.savefig(out/'sensitivity.pdf');plt.close(fig)


def run(out, resume=False):
    validation=validate_current();config=json.loads(CONFIG.read_text());campaign=ROOT/config['campaign']
    old=verify_old(campaign);data=load_observations(ROOT/DEFAULT_ARCHIVE)
    bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    memory=json.loads((campaign/'memory.json').read_text())
    cards={r['id']:r for r in memory['candidates'] if r['id'] in config['candidates']}
    if set(cards)!=set(config['candidates']):raise ValueError('Frozen candidate missing')
    files=[CONFIG,Path(__file__),campaign/'memory.json',campaign/'input_contract.json',
        ROOT/DEFAULT_ARCHIVE,ROOT/'configs/lz_count_prefit_inputs.json',
        ROOT/'benchmarks/lz_2d_response_v1_20261010/moments.csv',
        ROOT/'LZ_PUBLIC_CONDITIONAL_ANALYSIS_GOALS_20261011.md']
    for name in ('moment_baseline','latent_both'):files.extend([campaign/(name+'.npz'),campaign/(name+'.json')])
    for row in cards.values():
        for name in ('moment_baseline','latent_both'):
            files.extend([campaign/f"round_{row['round']:02d}"/row['id']/name/f for f in ['signal.npz','summary.json']])
    contract=dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        files={str(f.relative_to(ROOT)):sha(f) for f in files},
        response_dependencies=old['response_dependencies'],
        candidate_binning=dict(point=CANDIDATE,meaning='histogram-cell diagnostic, not event attribution'),
        model_scope='Four selected density/O1 amplitude cards, fixed m=1000 GeV and isoscalar SHM')
    if resume:
        if json.loads((out/'input_contract.json').read_text())!=contract:raise ValueError('Changed source, runner or inputs')
    else:
        out.mkdir(parents=True,exist_ok=False);write(out/'input_contract.json',contract)
        snapshot_sources(ROOT,out);write(out/'protocol.json',config)
        write(out/'validation_summary.json',validation)
        shutil.copy2(__file__,out/Path(__file__).name)
        shutil.copy2(ROOT/'LZ_PUBLIC_CONDITIONAL_ANALYSIS_GOALS_20261011.md',out/'goals.md')
    bases={name:load_prepared(campaign,name) for name in ('moment_baseline','latent_both')}
    signals={}
    for cid,row in cards.items():
        card=DensityAmplitude.model_validate(row['card'])
        for name,base in bases.items():
            t=signal_template(card,base,.5);previous=campaign/f"round_{row['round']:02d}"/cid/name
            with np.load(previous/'signal.npz') as z:error=float(np.abs(t['signal']-z['signal']).sum())
            if error>1e-12:raise ArithmeticError('Preserved signal calculation no longer reproduced')
            signals[cid,name]=t
    response=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    x,y=bases['moment_baseline']['x_edges'],bases['moment_baseline']['y_edges']
    er_energy=np.arange(1.,200.25,.5)
    broad=response.kernel('ER',er_energy,x,y,width=3.,order=24).sum(axis=0)
    broad_ref=response.kernel('ER',er_energy,x,y,width=3.,order=48).sum(axis=0)
    numerical=float(np.abs(broad-broad_ref).sum()/broad_ref.sum())
    if numerical>2e-4:raise ArithmeticError('Broad ER integration not resolved')
    # Check the reused nominal MSSI constructor against the preserved surrogate.
    mssi_error=float(abs(mssi_shape(bases['moment_baseline']['er'],x,150.)-bases['moment_baseline']['mssi']).sum())
    if mssi_error>1e-12:raise ArithmeticError('MSSI baseline changed')
    write(out/'template_checks.json',dict(frozen_signal_L1_tolerance=1e-12,broad_ER_quadrature_relative_L1=numerical,
        MSSI_constructor_L1=mssi_error,amplitude_forward_calls=8,broad_ER_kernel_calls=2,
        response_integrals_reused=True,physical_response_validation=False))
    index=(np.searchsorted(x,CANDIDATE[0],side='right')-1)*len(y[:-1])+np.searchsorted(y,CANDIDATE[1],side='right')-1
    rows=[];started=time.time()
    for condition in config['conditions']:
        cname=condition['name'];cd=out/cname;cd.mkdir(exist_ok=True);null=None
        for cid in config['candidates']:
            path=cd/cid;path.mkdir(exist_ok=True)
            if (path/'summary.json').exists():
                rows.append(json.loads((path/'summary.json').read_text()));continue
            print(json.dumps(dict(stage='conditional_fit',condition=cname,candidate=cid,elapsed_seconds=round(time.time()-started,1))),flush=True)
            t=background_condition(signals[cid,condition['response']],condition,broad)
            spec=make_spec(data,t,bg,condition.get('er_partition_edges'))
            if condition['er_sigma_multiplier'] is not None:
                spec=constrain_er_total(spec,bg,condition['er_sigma_multiplier'])
            d=spec.model_dump(mode='python');d['analysis_id']=config['analysis_id']+'-'+cname+'-'+cid
            d['assumptions']+=tuple(config['notes'])+(f"Fixed amplitude card: {cid}; {cards[cid]['card']}",)
            spec=ExperimentSpec.model_validate(d)
            write(path/'likelihood_spec.json',spec.model_dump(mode='json'))
            write(path/'amplitude_card.json',cards[cid]['card'])
            try:
                if null is None:
                    # The null is shared across cards; remove unused signal
                    # directions from its semantic hash while keeping the same
                    # input parameter/bounds for the optimizer.
                    nd=spec.model_dump(mode='python');nd['analysis_id']=config['analysis_id']+'-'+cname+'-null'
                    nd['assumptions']=nd['assumptions'][:-1]
                    for comp in nd['components']:
                        if comp['normalization']=='signal_strength':
                            comp['expected_counts']={k:[0.]*len(v) for k,v in comp['expected_counts'].items()}
                    ns=ExperimentSpec.model_validate(nd)
                    write(cd/'null_spec.json',ns.model_dump(mode='json'))
                    null=fit(ns,{'signal_strength':0.},cd/'null',config)
                free=fit(spec,{},path/'free',config,null['evaluation']['parameter_values'])
                if free['evaluation']['nll']>null['evaluation']['nll']+1e-6:
                    raise ArithmeticError('Free profile worse than feasible no-signal fit')
                if free['evaluation']['nll']>null['evaluation']['nll']:free=null
                one=fit(spec,{'signal_strength':1.},path/'one_signal',config,free['evaluation']['parameter_values'])
                a,b,c=[diagnostics(spec,r,index) for r in (null,free,one)]
                q=2*(null['evaluation']['nll']-free['evaluation']['nll'])
                write(path/'diagnostics.json',dict(null=a,best=b,fixed_one=c,
                    candidate_bin_description=dict(x=[float(x[index//len(y[:-1])]),float(x[index//len(y[:-1])+1])],
                        y=[float(y[index%len(y[:-1])]),float(y[index%len(y[:-1])+1])],
                        observed=data['samples']['science']['events'][1076]),
                    local_pvalue=None,global_pvalue=None,official_reproduction=False))
                row=dict(candidate=cid,condition=cname,status='conditional_fit_completed',
                    best_selected_signal=free['evaluation']['parameter_values']['signal_strength'],q0_uncalibrated=q,
                    fixed_one_delta_nll=one['evaluation']['nll']-null['evaluation']['nll'],
                    null_poisson_nll=a['poisson_nll'],null_aux_penalty=a['auxiliary_penalty'],null_ER_total=a['science_ER_total'],
                    candidate_bin_signal=b['candidate_bin']['signal'],candidate_bin_ER_null=a['candidate_bin']['ER'],
                    candidate_bin_rare_null=sum(v for k,v in a['candidate_bin'].items() if k not in ('ER','signal')),
                    best_kkt=free['kkt_residual'],null_kkt=null['kkt_residual'],
                    amplitude_hash=DensityAmplitude.model_validate(cards[cid]['card']).identity,
                    likelihood_hash=ExperimentLikelihood(spec).likelihood_hash,dataset_hash=ExperimentLikelihood(spec).dataset_hash,
                    source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',
                    local_pvalue=None,global_pvalue=None,official_reproduction=False)
            except (ValueError,ArithmeticError) as exc:
                row=dict(candidate=cid,condition=cname,status='numerical_or_input_failure',reason=str(exc),
                    q0_uncalibrated=None,source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
                    inference_tier='approximate_recast',global_pvalue=None)
            write(path/'summary.json',row);rows.append(row);output_summary(out,config,rows)
    output_summary(out,config,rows)
    print(json.dumps({k:v for k,v in json.loads((out/'summary.json').read_text()).items() if k!='results'},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--resume',action='store_true')
    a=p.parse_args();run(ROOT/a.output,a.resume)

"""Fixed O1 LZ 2-D conditional recast and background sensitivity; no AI search.

No tuning to published limits. Wilks threshold crossings are explicitly proxies,
not calibrated intervals; all p-values stay null. A failed reproduction is saved.
"""
from pathlib import Path
import argparse
import json
import shutil
import time
import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr,ndtri

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.lz_2d_approx import *
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.lz_published_results import load_published_results,lookup_result
from dm_discovery.experiment_likelihood import ExperimentLikelihood
from dm_discovery.search import source_fingerprint,snapshot_sources

ROOT=Path(__file__).resolve().parents[1]
PROTOCOL={
    'primary':{'table':'O01s','mass_GeV':1000.,'delta_keV':300.},
    'heldout_model_points_keV':[200.,350.],
    'response_checks':{'efficiency_at_269p9_target':.5,'absolute_tolerance':.10,
        'candidate_NR_z_target':-1.5,'candidate_ER_z_target':-6.7,'z_absolute_tolerance':.5},
    'engineering':{'kkt_tolerance':5e-5,'quadrature_signal_L1_tolerance':.002,
        'energy_signal_L1_tolerance':.002,'binning_delta_q0_tolerance':.5},
    'official_comparison':{'coupling_upper_relative_tolerance':.30,
        'comparison_is_only_diagnostic':True,
        'native_table_interpretation':'c1s*vH^2 (UNSQUARED), inferred from independent Fig6 axis/curve cross-check',
        'native_ambiguity':'Table header does not state power; author confirmation remains desirable.',
        'evidence':'Fig6 at delta0,300,350: plotted squared upper ~1.8e-9,2.6e-4,2e-2; table upper 4.2e-5,.016,.14.',
        'threshold':2.705543454095404,'threshold_kind':'uncalibrated Wilks 90pct proxy, not official construction'},
    'background_scenarios':SCENARIOS,'forbidden':['tuning to official intervals','using postfit as auxiliary',
        'fitting candidate to set response','assigning significance without calibration'],
    'global_pvalue':None,'local_pvalue':None,'calibration_toys':0,'llm_calls':0,
}

def write(path,value):
    def default(x):
        if isinstance(x,np.generic):return x.item()
        if isinstance(x,np.ndarray):return x.tolist()
        raise TypeError(type(x).__name__)
    Path(path).write_text(json.dumps(value,indent=2,allow_nan=False,default=default))

def fit_case(data,bg,response,path,*,scenario='nominal',delta=300.,interval=True,er_partition_edges=None,
             prepared_templates=None,initial_values=None,**options):
    path.mkdir(exist_ok=False)
    t=templates(response,scenario=scenario,delta=delta,**options) if prepared_templates is None else prepared_templates
    spec=make_spec(data,t,bg,er_partition_edges)
    if initial_values is not None:
        if set(initial_values)!={p.name for p in spec.parameters}:raise ValueError('Provide all warm-start parameters')
        sd=spec.model_dump(mode='python')
        for p in sd['parameters']:p['initial']=initial_values[p['name']]
        spec=ExperimentSpec.model_validate(sd)
    write(path/'likelihood_spec.json',spec.model_dump(mode='json'))
    np.savez_compressed(path/'templates.npz',**{k:t[k] for k in ['signal','er','neutron','atmo','solar','ac','mssi',
        'x_edges','y_edges','nr_energy','nr_efficiency']})
    e=ExperimentLikelihood(spec);fits=[];warm=None
    def profile(strength=None):
        nonlocal warm
        initial=warm
        for attempt in range(3):
            sd=spec.model_dump(mode='python')
            if initial is not None:
                for p in sd['parameters']:p['initial']=initial[p['name']]
            local=ExperimentLikelihood(ExperimentSpec.model_validate(sd))
            f=local.profile({} if strength is None else {'signal_strength':float(strength)},
                        max_evaluations=2400,max_iterations=700,gradient_tolerance=PROTOCOL['engineering']['kkt_tolerance'])
            f['warm_start_polish_attempt']=attempt
            fits.append(f);write(path/f'fit_{len(fits):03d}.json',f)
            if f['converged']:
                if strength is None:warm=f['evaluation']['parameter_values']
                return f
            if f.get('evaluation'):initial=f['evaluation']['parameter_values']
        raise ArithmeticError(f"Profile failed: {f['status']} KKT={f.get('kkt_residual')}")
    best=profile();null=profile(0)
    best_nll=best['evaluation']['nll'];null_nll=null['evaluation']['nll']
    if best_nll>null_nll+1e-7:raise ArithmeticError('Free optimum above null optimum')
    # The null optimum is also a feasible full-model point. Retain the better
    # feasible point when a tiny optimizer rounding difference favors it.
    best_from_null=null_nll<best_nll
    if best_from_null:best=null;best_nll=null_nll
    mu=best['evaluation']['parameter_values']['signal_strength']
    q0=2*(null_nll-best_nll)
    upper=None;lower=None;profile_rows=[]
    if interval:
        target=PROTOCOL['official_comparison']['threshold']/2
        cache={0.:null_nll,mu:best_nll}
        def crossing(v):
            if v not in cache:cache[v]=profile(v)['evaluation']['nll']
            return cache[v]-best_nll-target
        hi=max(4.,mu+3)
        while crossing(hi)<0:
            hi*=2
            if hi>100:raise ArithmeticError('Unbracketed profile threshold')
        upper=float(brentq(crossing,mu,hi,xtol=.001,rtol=1e-5,maxiter=20))
        lower=float(brentq(crossing,0,mu,xtol=.001,rtol=1e-5,maxiter=20)) if crossing(0)>0 and mu>.001 else 0.
        profile_rows=[{'selected_science_yield':x,'delta_nll':v-best_nll} for x,v in sorted(cache.items())]
        write(path/'profile.json',profile_rows)
    # Conditional conversion uses Eq.(6), never the limit to calibrate signal.
    s0=t['selected_signal_at_lambda_0p01'];factor=.01/s0
    obs=np.concatenate([s.counts for s in spec.samples])
    _,_,pred,_=e._compute(e._vector(best['evaluation']['parameter_values']))
    _,_,pred0,_=e._compute(e._vector(null['evaluation']['parameter_values']))
    nx,ny=t['signal'].shape
    np.savez_compressed(path/'fit_predictions.npz',observed=obs,best=pred,null=pred0,
        x_edges=t['x_edges'],y_edges=t['y_edges'])
    # Predict expected background in a FIXED diagnostic neighborhood, without
    # treating that neighborhood as a second independent measurement.
    xmid=(t['x_edges'][1:]+t['x_edges'][:-1])/2;ymid=(t['y_edges'][1:]+t['y_edges'][:-1])/2
    region=(xmid[:,None]>=400)&(ymid[None,:]<4.05)
    q=pred[:nx*ny].reshape(nx,ny)-mu*t['signal']
    if np.min(q)<-1e-10:raise ArithmeticError('Negative fitted background')
    summary=dict(status='fit_completed',scenario=scenario,mass_GeV=1000.,delta_keV=delta,
        selected_science_signal=mu,conditional_c1s_vH2=np.sqrt(mu*factor),
        q0=q0,local_pvalue=None,global_pvalue=None,
        best_from_null=best_from_null,
        efficiency_model=t['efficiency_model'],high_efficiency_width=t['high_efficiency_width'],
        wilks90_proxy_yield=[lower,upper] if interval else None,
        conditional_c1s_vH2_interval=[np.sqrt(lower*factor),np.sqrt(upper*factor)] if interval else None,
        native_coupling_power_inferred_not_explicitly_labeled=True,
        expected_science_background_fixed_region=float(q[region].sum()),
        selected_signal_at_c1s_vH2_0p1=s0,
        response_extrapolated_above_330_fraction=t['selected_extrapolated_nr_fraction'],
        response_last_20keV_fraction=t['selected_last_20keV_fraction'],
        fits=len(fits),optimizer_evaluations=sum(f['optimizer_evaluations'] for f in fits),
        best_nll=best_nll,null_nll=null_nll,max_kkt_residual=max(f['kkt_residual'] or 0 for f in fits if f['converged']),
        rejected_optimizer_attempts=sum(not f['converged'] for f in fits),
        poisson_deviance=float(2*np.sum(np.where(obs>0,np.where(obs>0,obs,1)*np.log(np.where(obs>0,obs,1)/pred)-obs+pred,pred))),
        deviance_pvalue=None,goodness_of_fit_calibrated=False,
        n_parameters=len(e.names),n_bins=len(obs),dataset_hash=e.dataset_hash,likelihood_hash=e.likelihood_hash)
    write(path/'summary.json',summary);print(json.dumps({k:summary[k] for k in ['scenario','delta_keV','selected_science_signal','q0','conditional_c1s_vH2_interval','fits']}),flush=True)
    return summary,t

def response_checks(response,t):
    rows=[]
    for kind,ref in [('NR',-1.5),('ER',-6.7)]:
        energy=np.linspace(1,700 if kind=='NR' else 200,4000)
        mean,cov=response.distribution(kind,energy);x=540.07916;y=3.966964
        sx=np.sqrt(cov[:,0,0]);z=(x-mean[:,0])/sx
        density=np.exp(-z*z/2)/sx
        cy=mean[:,1]+cov[:,1,0]/sx*z
        sy=np.sqrt(cov[:,1,1]-cov[:,1,0]**2/cov[:,0,0])
        cdf=np.sum(density*ndtr((y-cy)/sy))/density.sum()
        actual=float(ndtri(cdf));err=abs(actual-ref)
        rows.append(dict(check=kind+'_candidate_band_z',actual=actual,reference=ref,absolute_error=err,
                         tolerance=.5,passed=err<=.5))
    eff=float(np.interp(269.9,t['nr_energy'],t['nr_efficiency']))
    rows.append(dict(check='NR_efficiency_at_269p9',actual=eff,reference=.5,absolute_error=abs(eff-.5),
                     tolerance=.1,passed=abs(eff-.5)<=.1))
    return rows

def plots(out,rows):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    d=np.load(out/'nominal/fit_predictions.npz');x=d['x_edges'];y=d['y_edges'];nx=len(x)-1;ny=len(y)-1
    fig,axes=plt.subplots(1,3,figsize=(13,3.8),constrained_layout=True)
    from matplotlib.colors import LogNorm
    vmax=max(50.,*(d[k][:nx*ny].max() for k in ['observed','best','null']))
    for i,(key,title) in enumerate([('observed','Released science events'),('best','Conditional best-fit counts'),('null','Background-only counts')]):
        a=d[key][:nx*ny].reshape(nx,ny)
        im=axes[i].pcolormesh(x,y,np.ma.masked_less_equal(a.T,0),norm=LogNorm(vmin=1e-4,vmax=vmax),cmap='viridis',shading='flat')
        axes[i].set(xlabel='S1c [phd]',ylabel='log10 S2c [phd]',title=title)
        axes[i].plot(540.07916,3.966964,'*',ms=9,color='tomato')
    fig.colorbar(im,ax=axes,label='Expected / observed counts per bin');fig.savefig(out/'two_dimensional_fit.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,5),constrained_layout=True,sharey=True)
    labels=[r['scenario'] for r in rows];q=[r['q0'] for r in rows]
    axes[0].barh(labels,q,color='#207b8e');axes[0].invert_yaxis()
    axes[0].set(xlabel='q0 = 2 (NLL background - NLL best)',title='Signal preference within each scenario')
    costs=[r['best_nll']-rows[0]['best_nll'] for r in rows]
    axes[1].barh(labels,costs,color='#ad6a33')
    axes[1].axvline(0,color='black',lw=.7)
    axes[1].set(xlabel='Best NLL minus nominal best NLL',title='Cost of changing the background model')
    fig.suptitle('Fixed O1: background assumptions are not equally supported\nUncalibrated diagnostics; neither panel is a significance or confidence interval')
    fig.savefig(out/'background_sensitivity.png',dpi=170);plt.close(fig)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--response',default='benchmarks/lz_2d_response_v1_20261010')
    p.add_argument('--nominal-only',action='store_true');a=p.parse_args()
    source=source_fingerprint(ROOT);validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation.get('status')!='passed' or validation.get('source_hash')!=source:raise ValueError('Validate current source first')
    out=ROOT/a.output;out.mkdir(exist_ok=False,parents=True);start=time.monotonic()
    write(out/'predeclared_protocol.json',PROTOCOL);snapshot_sources(ROOT,out)
    shutil.copy2(__file__,out/Path(__file__).name)
    data=load_observations(ROOT/DEFAULT_ARCHIVE);write(out/'observations.json',data)
    bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    write(out/'prefit_background_inputs.json',bg)
    response=MomentResponse(ROOT/a.response);write(out/'response_manifest.json',response.manifest)
    rows=[]
    for scenario in (['nominal'] if a.nominal_only else SCENARIOS):
        s,t=fit_case(data,bg,response,out/scenario,scenario=scenario);rows.append(s)
        if scenario=='nominal':nominal=t;checks=response_checks(response,t);write(out/'response_checks.json',checks)
    catalog=load_published_results(ROOT/DEFAULT_ARCHIVE)
    reference=lookup_result(catalog,'O01s',1000.,300.);write(out/'official_fixed_reference.json',reference)
    comparisons=[]
    for row in rows:
        actual=row['conditional_c1s_vH2_interval'][1];ref=reference['row']['values']['Upper Limit']
        comparisons.append(dict(scenario=row['scenario'],actual_upper_proxy=actual,official_upper=ref,
            relative_error=abs(actual/ref-1),diagnostic_within_30pct=abs(actual/ref-1)<=.3,
            same_statistical_construction=False))
    write(out/'official_comparisons.json',comparisons)
    numerics=[];heldout=[]
    if not a.nominal_only:
        for name,kwargs in [('quadrature48',dict(order=48)),('energy_step_half',dict(energy_step=.5))]:
            test=templates(response,**kwargs);err=float(abs(test['signal']-nominal['signal']).sum())
            numerics.append(dict(check=name,signal_L1_error=err,tolerance=.002,passed=err<=.002))
        s,_=fit_case(data,bg,response,out/'finer_binning',interval=False,er_partition_edges=X_EDGES,
                     x_edges=np.sort(np.r_[X_EDGES,(X_EDGES[:-1]+X_EDGES[1:])/2]),y_edges=np.linspace(2.75,4.15,113))
        numerics.append(dict(check='finer_binning_q0',absolute_difference=abs(s['q0']-rows[0]['q0']),
            tolerance=.5,passed=abs(s['q0']-rows[0]['q0'])<=.5))
        for delta in PROTOCOL['heldout_model_points_keV']:
            s,_=fit_case(data,bg,response,out/f'heldout_delta_{int(delta)}',delta=delta)
            r=lookup_result(catalog,'O01s',1000.,delta)
            s['official_reference']=r;s['upper_proxy_relative_error']=abs(s['conditional_c1s_vH2_interval'][1]/r['row']['values']['Upper Limit']-1)
            heldout.append(s)
        # A detector-width sensitivity is separate from the background ensemble.
        s,_=fit_case(data,bg,response,out/'nr_width_1p2',interval=False,nr_width=1.2)
        write(out/'nr_response_sensitivity.json',s)
    write(out/'numerical_checks.json',numerics);write(out/'heldout_comparisons.json',heldout)
    plots(out,rows)
    summary=dict(status='conditional_2d_analysis_completed',inference_tier='approximate_recast',
        evaluator_version=EVALUATOR_VERSION,likelihood_version=VERSION,source_hash=source,
        observations_hash=data['dataset_hash'],release_hash=data['archive_sha256'],response_hash=response.sha256,
        official_reproduction=False,response_benchmarks_passed=all(r['passed'] for r in checks),
        numerical_checks_passed=all(r['passed'] for r in numerics) if numerics else None,
        nominal=rows[0],background_sensitivity=rows,official_comparisons=comparisons,
        local_pvalue=None,global_pvalue=None,calibration_toys=0,llm_calls=0,
        theory_expanded=False,elapsed_seconds=time.monotonic()-start,
        restrictions=['No precision coupling exclusion before response/nuclear/statistical validation.',
            'Background scenario spread is not a confidence interval.',
            'ER EC-specific recombination and spectral lines not independently modeled; per-S1 yields only absorb spectra.',
            'HEPData native coupling power inferred via Figure6, not explicit in table header.'])
    write(out/'summary.json',summary);print(json.dumps({k:summary[k] for k in ['status','official_reproduction','response_benchmarks_passed','numerical_checks_passed','elapsed_seconds']}))

if __name__=='__main__':main()

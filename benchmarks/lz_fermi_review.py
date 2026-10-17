"""Independent endpoint/rate/data checks, paired table and bounded restarts.

Predeclared tolerances: full NLL 1e-8, flux relative 1e-12, independent J
profile 1e-7, different-start objective 5e-5. These validate the stated
approximation, not official LZ/Fermi event likelihoods or nuclear physics.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import numpy as np
from scipy.stats import poisson, multivariate_normal
from dm_discovery.amplitude_agent import immutable
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.cross_scale import DwarfJointSED,PhotonYields,QUARK_MASSES,GEV2_TO_CM2,C_CM_S
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.lz_fermi_joint import SharedVectorGamma,LZFermiJoint
from dm_discovery.search import source_fingerprint

ROOT=Path(__file__).resolve().parents[1]


def independent_lz(spec,values):
    means={s.name:np.zeros(len(s.counts)) for s in spec.samples}
    for c in spec.components:
        for s in spec.samples:
            f=c.fractions.get(s.name)
            factor=1. if f is None else f.offset+sum(a*values[n] for n,a in f.coefficients.items())
            means[s.name]+=values[c.normalization]*factor*np.array(c.expected_counts[s.name])
    value=-sum(poisson.logpmf(s.counts,means[s.name]).sum() for s in spec.samples)
    for aux,linear in ((spec.auxiliary,False),(spec.linear_auxiliary,True)):
        if aux is None:continue
        prediction=([sum(a*values[n] for n,a in row.items()) for row in aux.parameter_coefficients]
                    if linear else [values[n] for n in aux.names])
        value-=multivariate_normal.logpdf(prediction,mean=aux.observation,cov=aux.covariance)
    return float(value)


def independent_rates(q):
    # Lorentz-trace threshold amplitude and two-body phase space, not the
    # production sigma_v formula. Same declared tree masses/width convention.
    m,M=q.m_chi_GeV,q.mediator_GeV;metric=np.diag([1.,-1.,-1.,-1.]);p=np.array([m,0,0,0])
    initial=2*np.outer(p,p)-2*m*m*metric
    width=0.
    for mass,g,color in [(m,q.g_chi,1)]+[(mass,q.g_quark,3) for mass in QUARK_MASSES.values()]:
        if 2*mass<M:
            r=(mass/M)**2;width+=color*g*g*M/(12*np.pi)*(1+2*r)*np.sqrt(1-4*r)
    denominator=(M*M-4*m*m)**2+(M*width)**2
    rates={}
    for name,mf in QUARK_MASSES.items():
        k=np.sqrt(m*m-mf*mf);f=np.array([m,k,0,0]);fb=np.array([m,-k,0,0])
        final=4*(np.outer(f,fb)+np.outer(fb,f)-metric*(f@metric@fb+mf*mf))
        squared=3*q.g_chi**2*q.g_quark**2*np.sum(initial*(metric@final@metric))/denominator
        rates[name]=k/m*squared/(32*np.pi*m*m)*GEV2_TO_CM2*C_CM_S
    return rates


def review(run,out,restarts=True):
    run,out=Path(run),Path(out);out.mkdir(exist_ok=False)
    contract=json.loads((run/'input_contract.json').read_text());summary=json.loads((run/'summary.json').read_text())
    if summary['status']!='completed' or source_fingerprint(ROOT)!=contract['source_hash']:
        raise ValueError('Run is incomplete or source changed')
    for name,h in contract['files'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:raise ValueError('Changed input '+name)
    data=ROOT/'data/cross_scale_v1_20261009'
    d=DwarfJointSED(data,contract['config']['dwarfs'],accept_conditional_independence=True);y=PhotonYields(data)
    checks=[];table=[];restart_results=[];max_rate=0.;max_flux=0.;max_j=0.
    for row in summary['comparisons']:
        if row['status']!='paired_fit_completed':continue
        cd=run/row['candidate'];rd=cd/row['condition']
        card=DensityAmplitude.model_validate_json((cd/'amplitude_card.json').read_text())
        forward=json.loads((cd/'forward.json').read_text())
        gamma=SharedVectorGamma(card,forward['reference_selected_count'],d,y,contract['config']['max_selected_signal'])
        spec=ExperimentSpec.model_validate_json((rd/'likelihood_spec.json').read_text());engine=LZFermiJoint(spec,gamma)
        fs={name:json.loads((rd/(name+'_fit.json')).read_text()) for name in ('null','lz_only','joint')}
        refs={}
        for name,fit in fs.items():
            if not fit['converged'] or fit['kkt_residual']>5e-5:raise ArithmeticError('Unconverged endpoint')
            e=fit['evaluation'];values=e['parameter_values'];lzvalues={n:values[n] for n in engine.lz.names}
            value=independent_lz(spec,lzvalues)
            if name=='joint':
                q=gamma.fitted_card(lzvalues['signal_strength']);rates=independent_rates(q)
                expected=q.sigma_v_by_flavour()
                max_rate=max(max_rate,max(abs(rates[k]-expected[k])/max(abs(expected[k]),1e-300) for k in rates))
                for s in d.seds:
                    shift=values['delta_log10J_'+s.name]
                    spectral=sum(rate*y.dnde(q.m_chi_GeV,s.energy_GeV,'q' if k in ('u','d','s') else k) for k,rate in rates.items())
                    nominal=10**s.log10j/(4*q.m_chi_GeV**2)/(4*np.pi)*spectral/1000
                    flux=nominal*10**shift
                    stored=np.array(e['per_dwarf'][s.name]['differential_flux_per_MeV'])
                    max_flux=max(max_flux,float(np.max(abs(flux-stored)/np.maximum(abs(flux),1e-300))))
                    scan=flux/s.ref_dnde
                    if np.any(scan>s.norm[:,-1]):raise ValueError('Unsupported flux')
                    delta=-sum(np.interp(v,x,z)-z[0] for v,x,z in zip(scan,s.norm,s.loglike))+.5*(shift/s.j_sigma)**2
                    value+=delta
                    independent=s.profile_j(nominal)
                    max_j=max(max_j,abs(independent['delta_nll_vs_null']-e['per_dwarf'][s.name]['delta_nll_vs_null']))
            error=abs(value-e['nll'])
            if error>1e-8:raise ArithmeticError('Independent endpoint NLL mismatch')
            checks.append(dict(candidate=row['candidate'],condition=row['condition'],endpoint=name,absolute_error=error));refs[name]=value
        if abs(2*(refs['null']-refs['joint'])-row['joint_q0_uncalibrated'])>1e-8:raise ArithmeticError('Joint score mismatch')
        table.append(dict(candidate=row['candidate'],condition=row['condition'],mass_GeV=card.mass_GeV,
            mediator_GeV=card.elementary.mediator_GeV,g_quark=card.elementary.g_quark,
            g_chi_before=row['particle_before']['g_chi'],g_chi_after=row['particle_after']['g_chi'],
            selected_before=row['selected_signal_before'],selected_after=row['selected_signal_after'],
            q0_before=row['lz_q0_uncalibrated'],q0_after=row['joint_q0_uncalibrated'],
            gamma_delta_nll=row['joint_fermi_delta_nll'],sigma_v=row['sigma_v_after'],
            candidate_cell_signal=row['candidate_cell_signal_after'],
            Draco_log10J=row['fitted_J']['Draco'],Sculptor_log10J=row['fitted_J']['Sculptor'],
            xenon_status=row['xenon_diagnostic']['status']))
        # Three independently restarted candidates across all three conditions.
        if restarts and row['candidate'] in ('vector_1000_3000','vector_500_750','vector_2000_6000'):
            warm=engine.initial.copy()
            for i,p in enumerate(spec.parameters):
                if p.role!='tagging':warm[i]=min(engine.upper[i],max(engine.lower[i],.6*warm[i]+.03))
            fit=engine.profile(warm=warm,max_evaluations=2400,max_iterations=700)
            if not fit['converged']:raise ArithmeticError('Different-start joint fit failed')
            error=abs(fit['evaluation']['nll']-fs['joint']['evaluation']['nll'])
            if error>5e-5:raise ArithmeticError('Different-start minimum discrepancy')
            r=dict(candidate=row['candidate'],condition=row['condition'],absolute_nll_difference=error,fit=fit)
            immutable(out/(row['candidate']+'_'+row['condition']+'_restart.json'),r);restart_results.append(r)
    if max_rate>1e-12 or max_flux>1e-12 or max_j>1e-7:raise ArithmeticError('Rate/flux/J independent check failed')
    with (out/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
    result=dict(status='passed',endpoint_comparisons=len(checks),max_absolute_nll_error=max(r['absolute_error'] for r in checks),
        max_relative_trace_rate_error=max_rate,max_relative_flux_error=max_flux,max_independent_J_profile_error=max_j,
        restarts=len(restart_results),max_restart_nll_difference=max((r['absolute_nll_difference'] for r in restart_results),default=0),
        restart_objective_calls=sum(r['fit']['optimizer_evaluations'] for r in restart_results),
        source_hash=contract['source_hash'],combined_input_hash=contract['combined_input_hash'],
        tolerance=dict(nll=1e-8,flux_and_rate_relative=1e-12,J_profile=1e-7,restart=5e-5),
        inference_tier='approximate_recast',experimental_calibration_verified=False,
        checks=checks,global_pvalue=None)
    immutable(out/'checks.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--analysis',required=True);p.add_argument('--output',required=True)
    p.add_argument('--no-restarts',action='store_true');a=p.parse_args()
    print(json.dumps({k:v for k,v in review(a.analysis,a.output,not a.no_restarts).items() if k!='checks'},indent=2))

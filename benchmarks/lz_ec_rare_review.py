"""Independent endpoint, restart, masked-region, and gamma checks."""
from pathlib import Path
import argparse,json
import numpy as np
from scipy.special import xlogy,gammaln,ndtr
from scipy.integrate import quad
from scipy.stats import multivariate_normal
from amplitude_lz_campaign import ROOT,write,validate_current,sha,load_prepared,signal_template
from lz_public_conditional import fit
from dm_discovery.experiment_likelihood import ExperimentSpec,ExperimentLikelihood
from dm_discovery.lz_ec_background import masked_spec,ec_distribution
from dm_discovery.lz_2d_approx import MomentResponse,gaussian_bins
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.cross_scale import DwarfJointSED,PhotonYields
from dm_discovery.lz_fermi_joint import SharedVectorGamma,LZFermiJoint
from dm_discovery.search import source_fingerprint

def independent_nll(spec,values):
    """Assemble component counts without ExperimentLikelihood._compute."""
    arrays={s.name:np.zeros(len(s.counts)) for s in spec.samples}
    for c in spec.components:
        for s in spec.samples:
            f=c.fractions.get(s.name)
            frac=1. if f is None else f.offset+sum(v*values[k] for k,v in f.coefficients.items())
            arrays[s.name]+=values[c.normalization]*frac*np.array(c.expected_counts[s.name])
    nll=0.
    for s in spec.samples:
        mu=arrays[s.name];n=np.array(s.counts)
        nll+=float(np.sum(mu-xlogy(n,mu)+gammaln(n+1)))
    for a,linear in [(spec.auxiliary,False),(spec.linear_auxiliary,True)]:
        if not a:continue
        pred=np.array([sum(v*values[k] for k,v in row.items()) for row in a.parameter_coefficients]) if linear else np.array([values[k] for k in a.names])
        r=pred-a.observation;cov=np.array(a.covariance)
        nll+=float(r@np.linalg.solve(cov,r)/2+(len(r)*np.log(2*np.pi)+np.linalg.slogdet(cov)[1])/2)
    return nll,arrays

def review(analysis,out,resume=False):
    validate_current()
    contract=json.loads((analysis/'input_contract.json').read_text())
    if contract['source_hash']!=source_fingerprint(ROOT):raise ValueError('Changed source')
    for p,h in contract['files'].items():
        if sha(ROOT/p)!=h:raise ValueError('Changed input '+p)
    out.mkdir(parents=True,exist_ok=resume)
    cfg=json.loads((analysis/'config.json').read_text());summary=json.loads((analysis/'summary.json').read_text())
    if summary['status']!='completed':raise ValueError('Incomplete main comparison')
    endpoints=[]
    for path in analysis.rglob('attempt_*.json'):
        if path.parent.name=='null':specpath=path.parent.parent/'null_spec.json'
        else:specpath=path.parent.parent/'spec.json'
        r=json.loads(path.read_text())
        if not r.get('evaluation'):continue
        spec=ExperimentSpec.model_validate_json(specpath.read_text())
        v,_=independent_nll(spec,r['evaluation']['parameter_values'])
        error=abs(v-r['evaluation']['nll']);endpoints.append(dict(path=str(path),error=error))
        if error>1e-8:raise ArithmeticError('Independent NLL')
    write(out/'endpoint_checks.json',endpoints)
    # Independent adaptive quadrature of candidate-bin probability.
    response=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    quadrature=[]
    for energy in [10.04,64.62,67.3]:
        for ratio in [.8,.9,1.]:
            mean,cov=ec_distribution(response,[energy],ratio);m=mean[0];c=cov[0]
            sx=np.sqrt(c[0,0]);sy=np.sqrt(c[1,1]-c[0,1]**2/c[0,0])
            # High-energy candidate bin, low energy central S1 region.
            lo,hi=(500.,550.) if energy>60 else (max(3,m[0]-sx),m[0]+sx)
            yl,yh=(3.95,3.975) if energy>60 else (m[1]-.1,m[1]+.1)
            def integrand(z):
                cy=m[1]+c[1,0]/sx*z
                return np.exp(-z*z/2)/np.sqrt(2*np.pi)*(ndtr((yh-cy)/sy)-ndtr((yl-cy)/sy))
            val,err=quad(integrand,(lo-m[0])/sx,(hi-m[0])/sx,epsabs=1e-24,epsrel=1e-9,limit=200)
            got=float(gaussian_bins(mean,cov,[lo,hi],[yl,yh],96)[0,0,0])
            relative=abs(got/val-1) if val else None
            quadrature.append(dict(energy=energy,ratio=ratio,production=got,independent=val,relative_error=relative,quad_error=err))
            if val>1e-20 and relative>1e-5:raise ArithmeticError('Independent EC bin integration')
    write(out/'independent_quadrature.json',quadrature)
    # Three physically distinct conditions, two signal spectra; alternative starts.
    restarts=[]
    for condition in ['control_replacement','EC_q0p9','EC_tail_1pct']:
        for cid in ['r1_constant_delta350','r2_q2_elastic']:
            dest=analysis/condition/cid;spec=ExperimentSpec.model_validate_json((dest/'spec.json').read_text())
            row=json.loads((dest/'result.json').read_text());values=row['best_parameters'].copy()
            for p in spec.parameters:
                if p.role!='tagging':values[p.name]=min(p.upper,max(p.lower,values[p.name]*.55+.2))
            r=fit(spec,{},out/(condition+'_'+cid+'_restart'),cfg,values)
            delta=r['evaluation']['nll']-row['best_nll']
            restarts.append(dict(condition=condition,candidate=cid,delta_nll=delta,converged=r['converged']))
            if abs(delta)>1e-3:raise ArithmeticError('Different-start optimum mismatch')
            print('restart',condition,cid,flush=True)
    write(out/'restart_checks.json',restarts)
    masked=[]
    base=load_prepared(ROOT/cfg['campaign'],'moment_baseline');x,y=base['x_edges'],base['y_edges']
    omit=((x[:-1,None]>=450)&(y[None,1:]<=4.)).ravel()
    for condition in ['baseline','control_replacement','EC_q0p9','EC_tail_1pct']:
        spec=ExperimentSpec.model_validate_json((analysis/condition/'null_spec.json').read_text())
        reduced=masked_spec(spec,'science',~omit)
        initial=json.loads((analysis/condition/'null/attempt_1.json').read_text())['evaluation']['parameter_values']
        r=fit(reduced,{'signal_strength':0.},out/(condition+'_masked'),cfg,initial)
        _,arr=independent_nll(spec,r['evaluation']['parameter_values'])
        masked.append(dict(condition=condition,removed_observed=int(np.array(spec.samples[0].counts)[omit].sum()),
            predicted_masked_background=float(arr['science'][omit].sum()),parameters=r['evaluation']['parameter_values'],
            warning='Known-event diagnostic; no independent validation p-value'))
    write(out/'masked_checks.json',masked)
    # Same previously implemented common vector amplitude and Fermi likelihood.
    gamma_results=[];cid='r3_vector_3TeV'
    data_dir=ROOT/'data/cross_scale_v1_20261009'
    seds=DwarfJointSED(data_dir,['Draco','Sculptor'],accept_conditional_independence=True)
    yields=PhotonYields(data_dir)
    for condition in ['baseline','control_replacement','EC_q0p9','EC_tail_1pct']:
        dest=analysis/condition/cid
        spec=ExperimentSpec.model_validate_json((dest/'spec.json').read_text())
        card=DensityAmplitude.model_validate_json((dest/'card.json').read_text())
        t=signal_template(card,base,.5);gamma=SharedVectorGamma(card,t['reference_selected_count'],seds,yields)
        if gamma.upper!=100.:raise ValueError('Unexpected bounds in fixed vector benchmark')
        joint=LZFermiJoint(spec,gamma)
        row=json.loads((dest/'result.json').read_text())
        warm=row['best_parameters']|{'delta_log10J_'+s.name:0. for s in gamma.seds}
        r=joint.profile(warm=np.array([warm[n] for n in joint.names]))
        write(out/(condition+'_fermi_fit.json'),r)
        if not r['converged']:raise ArithmeticError('Joint gamma profile failed')
        gamma_results.append(dict(condition=condition,LZ_mu=row['selected_signal'],
            joint_mu=r['evaluation']['parameter_values']['signal_strength'],
            fermi_delta_nll=r['evaluation']['fermi_delta_nll_vs_null'],
            joint_gchi=r['evaluation']['fitted_particle_card']['g_chi']))
    write(out/'gamma_checks.json',gamma_results)
    write(out/'summary.json',dict(status='passed',source_hash=source_fingerprint(ROOT),endpoints=len(endpoints),
        max_endpoint_error=max(z['error'] for z in endpoints),max_restart_nll_difference=max(abs(z['delta_nll']) for z in restarts),
        restarts=len(restarts),masked_fits=len(masked),gamma_profiles=len(gamma_results),
        inference_tier='approximate_recast',local_pvalue=None,global_pvalue=None))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--analysis',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--resume',action='store_true')
    a=p.parse_args();review(a.analysis,a.output,a.resume)


"""Conditional LZ evaluator for the existing amplitude-density grammar.

Forward/audit helpers below are unchanged copies from the hash-pinned historical
campaign, regression-checked against that source. No new matching or response.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
from . import EVALUATOR_VERSION
from .schemas import digest
from .amplitude_observables import recoil_rate, xenon_prediction, xenon_score, DensityAmplitude
from .amplitude_space import ElasticPoint, chart
from .amplitude_extensions import TransitionPoint
from .partial_waves import tree_elastic_check
from .external_o1 import quadrature
from .lz_2d_approx import (MomentResponse, anchor_efficiency, normalize_template,
                           exponential_bins, make_spec)
from .lz_conditional import constrain_er_total, component_bin_counts
from .lz_experiment import load_observations, DEFAULT_ARCHIVE
from .experiment_likelihood import ExperimentSpec, ExperimentLikelihood
from .xenon_likelihood import Xenon1TLikelihood
from .search import source_fingerprint
from .amplitude_agent import immutable, BudgetExceeded, IncompleteWork

VERSION='amplitude-conditional-evaluator-1.0.2'
CAMPAIGN='benchmarks/amplitude_campaign_20261011'
HELPER_SHA='0737088a8592952c363dc160ab0c77671042973705d14aff74ad241c15e71d3d'
# Explicit reviewed compatibility pins; the historical source manifest and
# response files remain immutable. These revisions change pole diagnostics only
# in helpers unused by the legacy scalar-density forward formula. The full
# source fingerprint still invalidates old score/resume caches.
NUMERICAL_REVISION_20261018={
 'amplitude_space.py':'be10a794bfcd86e8921822ce01c71382d896e39d05f31a358896828c116820b9',
 'amplitude_extensions.py':'be914729233a59170888a4bd634cfd2df88140924614fcddf88d2bcfbf39f0e9',
 'amplitude_numerics.py':'1af7994d19521aa257350413fd4780fe7e05fc6ebf0a2f2c7eb393ebff79af4c',
}
CONDITIONS={
 'public_rates': {},
 'ER_broad_tail_1pct': {'er_tail_fraction':.01},
 'rare_shapes_broad': {'ac_scale':150.,'mssi_scale':350.}
}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def interpolate_kernel(energy, kernel, points):
    if min(points)<energy[0] or max(points)>energy[-1]:
        raise ValueError('No response extrapolation')
    indices = np.searchsorted(energy, points, side='right')-1
    indices = np.minimum(indices, len(energy)-2)
    weight = (points-energy[indices])/(energy[indices+1]-energy[indices])
    return kernel[indices]*(1-weight[:,None,None])+kernel[indices+1]*weight[:,None,None]

def load_prepared(out, name):
    d = json.loads((out/(name+'.json')).read_text())
    with np.load(out/(name+'.npz')) as z: d.update({k:z[k] for k in z.files})
    return d

def signal_template(card, base, step):
    energy = np.arange(1., 700.+step/2, step)
    kernel = interpolate_kernel(base['nr_energy'], base['kernel'], energy)
    weights = np.full(len(energy), step); weights[[0,-1]] *= .5
    rates = recoil_rate(card, energy)
    raw = np.einsum('e,eij->ij', weights*rates, kernel)*(220*4710)
    total = float(raw.sum())
    if total<=0: raise ArithmeticError('No resolved selected signal; cannot fabricate a normalized template')
    t = {k:v for k,v in base.items() if k!='kernel'}
    t.update(signal=raw/total, reference_selected_count=total, response_hash=base['response_hash'])
    t['extrapolated_above330_fraction'] = float(np.dot(weights*rates*(energy>330), kernel.sum((1,2)))*(220*4710)/total)
    # Bounds outside the tabulated response use only the explicitly assumed
    # monotonic anchor efficiency, not an assertion about the real experiment.
    e, w = quadrature('Xe', card.mass_GeV, card.delta_keV, card.halo, 32, extra=[1,700])
    r = recoil_rate(card,e); mask=(e<1)|(e>700)
    eps = np.where(e<1, anchor_efficiency([1.])[0], anchor_efficiency([700.])[0])
    t['omitted_count_bound_at_reference'] = float(np.dot(w[mask]*r[mask],eps[mask])*(220*4710))
    return t

def amplitude_audit(card):
    mn=.939
    if card.delta_keV:
        point = TransitionPoint(m_chi=card.mass_GeV, m_chi_out=card.mass_GeV+card.delta_keV*1e-6,
                                m_target=mn, sqrt_s=card.mass_GeV+mn+.02, cos_theta=.21)
    else: point=ElasticPoint(m_chi=card.mass_GeV,m_target=mn,momentum=.1,cos_theta=.21)
    matrix=card.matrix(point); f=card.f_vector(point)
    trace_error=None
    if not card.elementary:
        mb=getattr(point,'m_chi_out',point.m_chi)
        exact=card.f(point.t)**2*((point.m_chi+mb)**2-point.t)*(4*mn**2-point.t)
        trace_error=float(abs(np.sum(abs(matrix)**2)/4-exact)/max(abs(exact),1e-300))
        if trace_error>1e-10: raise ArithmeticError('Independent Lorentz trace disagrees')
    reconstruction=None
    if f['F'] is not None:
        reconstruction=float(np.linalg.norm(chart(point)@f['F']-matrix.ravel())/np.linalg.norm(matrix))
        if reconstruction>1e-8: raise ArithmeticError('Full-spin F reconstruction failed')
    # Conservative partial-wave norm envelope for scalar currents. For every J,
    # |d^J_mm'|<=1 and ||a_J|| <= sqrt(beta_i beta_f)/(16pi)*sup||M||_F.
    # It is finite-energy, fixed external-channel perturbativity only.
    envelopes=[]
    if not card.elementary:
        for kinetic in [.001,.01,.1]:
            w=card.mass_GeV+mn+kinetic; mb=card.mass_GeV+card.delta_keV*1e-6
            k=TransitionPoint(m_chi=card.mass_GeV,m_chi_out=mb,m_target=mn,sqrt_s=w,cos_theta=-1)
            qmax2=-k.t
            fmax=(max(abs(card.f(0)),abs(card.f(-qmax2))) if card.form=='polynomial'
                  else card.coefficient_GeV_minus2*(1.1 if card.form=='scalar_loop' else 1))
            bound=np.sqrt(4*k.momentum*k.momentum_out/w**2)/(16*np.pi)*2*fmax*np.sqrt(
                ((card.mass_GeV+mb)**2+qmax2)*(4*mn**2+qmax2))
            envelopes.append(dict(sqrt_s_GeV=w, partial_wave_norm_upper_bound=float(bound)))
        tree=dict(status='finite_energy_scalar_norm_envelope', points=envelopes,
                  all_channels_unitarity=False, includes_declared_inverse_transition=True)
    else:
        tree=tree_elastic_check(lambda p:card.matrix(p),card.mass_GeV,mn,[.01,.1],j_max=3,quadrature=24)
    cuts=[]
    if card.form=='scalar_loop':
        for t in [0,3*card.intermediate_GeV**2,5*card.intermediate_GeV**2]:
            row=card.loop().cut_check(t)
            if abs(row['twice_imaginary_self_energy']-row['phase_space_cut'])>1e-12:
                raise ArithmeticError('Loop discontinuity check failed')
            cuts.append(dict(t_GeV2=t,**row))
    return dict(metadata=card.metadata(), independent_trace_relative_error=trace_error,
                coordinate_status=f['status'], reconstruction_relative_error=reconstruction,
                regular_matrix_finite=bool(np.isfinite(matrix).all()), tree_check=tree, loop_cuts=cuts,
                scope='Finite-channel algebra/perturbativity checks, not an arbitrary UV/unitarity certificate')


def verified_inputs(root):
    campaign=root/CAMPAIGN
    old=json.loads((campaign/'input_contract.json').read_text())
    for name,h in old['files'].items():
        if sha(root/name)!=h:raise ValueError('Historical data changed: '+name)
    for name,h in old['response_products'].items():
        if sha(campaign/name)!=h:raise ValueError('Historical response changed: '+name)
    if sha(root/'benchmarks/amplitude_lz_campaign.py')!=HELPER_SHA:
        raise ValueError('Preserved forward helper changed')
    manifest=json.loads((campaign/'source_snapshot_manifest.json').read_text())['files']
    dependencies=['amplitude_observables.py','amplitude_space.py','amplitude_extensions.py',
                  'partial_waves.py','external_o1.py','lz_2d_approx.py','lz_response_latent.py','physics.py','lz_recast.py']
    numerical_revision=False
    for name in dependencies:
        relative='src/dm_discovery/'+name
        actual=sha(root/relative)
        if actual!=manifest[relative]:
            if actual!=NUMERICAL_REVISION_20261018.get(name):
                raise ValueError('Response/amplitude dependency changed: '+name)
            numerical_revision=True
    if numerical_revision:
        # Do not allow a pinned wrapper to import an unreviewed numerical helper.
        for name,expected in NUMERICAL_REVISION_20261018.items():
            if sha(root/'src/dm_discovery'/name)!=expected:
                raise ValueError('Numerical compatibility dependency changed: '+name)
        dependencies.append('amplitude_numerics.py')
    xenon=Xenon1TLikelihood(root)
    from .xenon_likelihood import FILES
    files={name:sha(root/name) for name in old['files']}
    for name in ('moment_baseline.json','moment_baseline.npz','input_contract.json','source_snapshot_manifest.json'):
        path=campaign/name;files[str(path.relative_to(root))]=sha(path)
    for name in FILES:files[str((xenon.directory/name).relative_to(root))]=sha(xenon.directory/name)
    return dict(version=VERSION,files=files,dataset_hash=old['dataset_hash'],
        response_dependencies={name:sha(root/'src/dm_discovery'/name) for name in dependencies},
        numerical_compatibility_revision='20261018' if numerical_revision else None,
        inference_tier='approximate_recast',official_reproduction=False,
        baseline_response='moment_baseline; preserved selected-response anchors/proxy',
        external='XENON1T released table and explicit omitted-response bound; diagnostic only')


def mssi_shape(er,x,scale):
    result=np.zeros_like(er);centers=(x[:-1]+x[1:])/2
    for j,c in enumerate(centers):
        lo=np.maximum(x[:-1]-c,0);hi=np.maximum(x[1:]-c,0)
        transfer=np.exp(-lo/scale)*(-np.expm1(-(hi-lo)/scale))
        result+=transfer[:,None]*er[j][None,:]
    return normalize_template(result)


def checked_amplitude_audit(card):
    """Extend preserved diagnostics to both DECLARED nucleon couplings.

    The scalar matrix scales linearly by r_n. For the subtracted bubble,
    Pi_R(-x)/(M^2+x) is nonnegative and increases with x>=0: each integrand
    [-log(1+a*x)+a*x]/x increases, as does x/(M^2+x). Checking the backward
    endpoint therefore bounds the loop ratio at all angles at that energy.
    This still does not check a complete coupled-channel S matrix.
    """
    if card.elementary is not None:raise ValueError('This agent evaluator supports the scalar-density grammar only')
    audit=amplitude_audit(card);multiplier=max(1.,abs(card.neutron_ratio))
    for p in audit['tree_check']['points']:
        p['max_proton_neutron_norm_upper_bound']=multiplier*p['partial_wave_norm_upper_bound']
        if p['max_proton_neutron_norm_upper_bound']>.5:
            raise ValueError('Declared p/n coupling fails finite-energy perturbativity envelope')
        if card.form=='scalar_loop':
            point=TransitionPoint(m_chi=card.mass_GeV,m_chi_out=card.mass_GeV+card.delta_keV*1e-6,
                m_target=.939,sqrt_s=p['sqrt_s_GeV'],cos_theta=-1.)
            # coefficients() rejects expansion ratios >0.1. The old envelope
            # used a 1.1 multiplier but did not explicitly enforce it here.
            card.f(point.t)
    audit['tree_check']['nucleon_envelope_multiplier']=multiplier
    return audit


class ConditionalLZEvaluator:
    def __init__(self,root,config):
        self.root=Path(root);self.config=config;self.contract=verified_inputs(self.root)
        self.source_hash=source_fingerprint(self.root)
        self.base=load_prepared(self.root/CAMPAIGN,'moment_baseline')
        self.observations=load_observations(self.root/DEFAULT_ARCHIVE)
        self.background=json.loads((self.root/'configs/lz_count_prefit_inputs.json').read_text())
        self.xenon=Xenon1TLikelihood(self.root)
        x,y=self.base['x_edges'],self.base['y_edges'];point=[540.07916,3.966964]
        self.candidate_bin=int((np.searchsorted(x,point[0],side='right')-1)*(len(y)-1)
                               +np.searchsorted(y,point[1],side='right')-1)

    def metadata(self):
        return dict(source_hash=self.source_hash,dataset_hash=self.contract['dataset_hash'],
                    evaluator_version=EVALUATOR_VERSION,conditional_evaluator_version=VERSION,
                    inference_tier='approximate_recast',local_pvalue=None,global_pvalue=None,
                    official_reproduction=False)

    def broad_er(self,ledger):
        def work():
            response=MomentResponse(self.root/'benchmarks/lz_2d_response_v1_20261010')
            x,y=self.base['x_edges'],self.base['y_edges'];energy=np.arange(1.,200.25,.5)
            a=response.kernel('ER',energy,x,y,width=3.,order=24).sum(axis=0)
            b=response.kernel('ER',energy,x,y,width=3.,order=48).sum(axis=0)
            err=float(abs(a-b).sum()/b.sum())
            if err>2e-4:raise ArithmeticError('Broad ER quadrature failed')
            return dict(template=a.tolist(),relative_L1_error=err,kernel_calls=2,
                        independent_calibration_validation=False)
        r=ledger.perform('physics',dict(work='broad_ER',inputs=digest(self.contract)),work)
        if r['status']!='returned':raise ArithmeticError('ER stress construction failed')
        return np.array(r['value']['template'])

    def forward(self,card,ledger):
        def work():
            audit=checked_amplitude_audit(card)
            coarse=signal_template(card,self.base,1.);fine=signal_template(card,self.base,.5)
            shape=float(abs(coarse['signal']-fine['signal']).sum())
            count=float(abs(coarse['reference_selected_count']/fine['reference_selected_count']-1))
            if max(shape,count)>.003:raise ArithmeticError('Signal energy quadrature failed')
            xp=xenon_prediction(card,self.xenon)
            return dict(audit=audit,shape=fine['signal'].tolist(),reference_selected_count=fine['reference_selected_count'],
                extrapolated_above330_fraction=fine['extrapolated_above330_fraction'],
                omitted_count_bound_at_reference=fine['omitted_count_bound_at_reference'],
                checks=dict(shape_L1_error=shape,count_relative_error=count,tolerance=.003),
                xenon_prediction={k:(v.tolist() if isinstance(v,np.ndarray) else v) for k,v in xp.items()},
                forward_calls=2,xenon_forward_calls=1,amplitude_audit_calls=1)
        r=ledger.perform('physics',dict(work='amplitude_forward',card=card.identity,inputs=digest(self.contract)),work)
        if r['status']!='returned':return None,r
        return r['value'],r

    def profile(self,spec,fixed,ledger,warm=None):
        semantic=spec.model_dump(mode='json');initial=warm
        for attempt in range(1,self.config.max_profile_attempts+1):
            identity=dict(work='profile',spec_hash=digest(semantic),fixed=fixed,attempt=attempt)
            def work():
                d=spec.model_dump(mode='python')
                if initial:
                    for p in d['parameters']:p['initial']=float(np.clip(initial[p['name']],p['lower'],p['upper']))
                return ExperimentLikelihood(ExperimentSpec.model_validate(d)).profile(fixed,
                    max_evaluations=self.config.max_profile_evaluations,
                    max_iterations=self.config.max_profile_iterations,gradient_tolerance=self.config.kkt_tolerance)
            r=ledger.perform('profile',identity,work,units=self.config.max_profile_evaluations)
            if r['status']!='returned':raise ArithmeticError('Profile engine failed')
            result=r['value']
            if result['converged']:return result
            if result.get('evaluation'):initial=result['evaluation']['parameter_values']
        raise ArithmeticError('Profile did not converge within declared attempts')

    def evaluate(self,card,directory,ledger):
        forward,_=self.forward(card,ledger)
        if forward is None:
            return dict(status='amplitude_or_forward_failure',reason='See reserved physics job; not a physical exclusion',**self.metadata())
        immutable(directory/'amplitude_card.json',card.model_dump(mode='json'))
        immutable(directory/'forward.json',forward)
        rows=[]
        for name in self.config.conditions:
            path=directory/name;path.mkdir(exist_ok=True);completed=path/'result.json'
            if completed.exists():rows.append(json.loads(completed.read_text()));continue
            print(json.dumps(dict(stage='conditional_profile',condition=name,card=card.identity[:12])),flush=True)
            t={k:v for k,v in self.base.items() if k!='kernel'};t['settings']=dict(t['settings'])
            t['signal']=np.array(forward['shape']);t['scenario']=name
            condition=CONDITIONS[name]
            try:
                if 'er_tail_fraction' in condition:
                    f=condition['er_tail_fraction'];t['er']=(1-f)*t['er']+f*self.broad_er(ledger)
                    t['mssi']=mssi_shape(t['er'],t['x_edges'],150.)
                if 'ac_scale' in condition:t['ac']=np.outer(exponential_bins(t['x_edges'],condition['ac_scale']),exponential_bins(t['y_edges'],.25))
                if 'mssi_scale' in condition:t['mssi']=mssi_shape(t['er'],t['x_edges'],condition['mssi_scale'])
                spec=constrain_er_total(make_spec(self.observations,t,self.background),self.background)
                d=spec.model_dump(mode='python');d['analysis_id']='amplitude-agent-'+name
                # All cards share the same null. Normalize its signal domain to
                # the baseline 0..100 bound before eliminating its template.
                nd=json.loads(json.dumps(spec.model_dump(mode='json')));nd['analysis_id']='amplitude-agent-null-'+name
                for c in nd['components']:
                    if c['normalization']=='signal_strength':c['expected_counts']={k:[0.]*len(v) for k,v in c['expected_counts'].items()}
                null_spec=ExperimentSpec.model_validate(nd)
                sref=forward['reference_selected_count']
                upper=min(100.,sref*(1e-3/card.coefficient_GeV_minus2)**2)
                if upper<=0:raise ArithmeticError('No usable coupling domain')
                for p in d['parameters']:
                    if p['name']=='signal_strength':p.update(upper=upper,initial=min(1.,upper/2))
                d['assumptions']+=('Fixed amplitude '+card.identity+'; full t-dependent leading density matching.',)
                spec=ExperimentSpec.model_validate(d)
                immutable(path/'likelihood_spec.json',spec.model_dump(mode='json'))
                immutable(path/'null_spec.json',null_spec.model_dump(mode='json'))
                null=self.profile(null_spec,{'signal_strength':0.},ledger)
                best=self.profile(spec,{},ledger,null['evaluation']['parameter_values'])
                n0=null['evaluation']['nll'];n1=best['evaluation']['nll']
                if n1>n0+1e-6:raise ArithmeticError('Free profile worse than feasible null')
                if n1>n0:best=null;n1=n0
                mu=best['evaluation']['parameter_values']['signal_strength'];scale=mu/sref
                # Test the actual fitted amplitude, not only its arbitrary
                # reference normalization. Zero signal remains the null.
                fitted_audit=None
                if mu>0:
                    fitted=card.model_dump(mode='json');fitted['coefficient_GeV_minus2']*=np.sqrt(scale)
                    fc=DensityAmplitude.model_validate(fitted)
                    fr=ledger.perform('physics',dict(work='fitted_amplitude_audit',card=fc.identity),lambda:checked_amplitude_audit(fc))
                    if fr['status']!='returned':raise ValueError('Fitted coupling lies outside amplitude validation')
                    fitted_audit=fr['value']
                bins=component_bin_counts(spec,best['evaluation']['parameter_values'],'science',self.candidate_bin)
                xp=forward['xenon_prediction'];xp['selected_bins']=np.array(xp['selected_bins'])
                external=xenon_score(xp,self.xenon,scale)
                row=dict(condition=name,status='conditional_fit_completed',q0_uncalibrated=2*(n0-n1),
                    best_selected_signal=mu,candidate_cell_signal=bins['signal'],
                    other_cell_signal=mu-bins['signal'],reference_coefficient_at_best=card.reference_coupling*np.sqrt(scale),
                    fitted_amplitude_check=fitted_audit,xenon=external,
                    high_energy_constraint=dict(status='not_predicted',reason='Nucleon scalar F-card does not specify elementary production/annihilation'),
                    lz_missing_selected_count_bound=scale*forward['omitted_count_bound_at_reference'],
                    above330_selected_fraction=forward['extrapolated_above330_fraction'],
                    null_nll=n0,best_nll=n1,null_kkt=null['kkt_residual'],best_kkt=best['kkt_residual'],
                    background_only_candidate_cell=component_bin_counts(spec,null['evaluation']['parameter_values'],'science',self.candidate_bin),
                    all_constraints_satisfied=None,**self.metadata())
                immutable(path/'null_fit.json',null);immutable(path/'best_fit.json',best)
            except (BudgetExceeded,IncompleteWork):raise
            except (ArithmeticError,ValueError):
                row=dict(condition=name,status='numerical_or_domain_failure',q0_uncalibrated=None,
                    reason='Inspect preserved likelihood/physics/profile jobs; no physical exclusion',**self.metadata())
            immutable(completed,row);rows.append(row)
        good=[r for r in rows if r['status']=='conditional_fit_completed']
        if len(good)!=len(rows):return dict(status='conditional_incomplete',conditions=rows,ranking_eligible=False,**self.metadata())
        qs={r['condition']:r['q0_uncalibrated'] for r in good}
        baseline=next(r for r in good if r['condition']=='public_rates')
        return dict(status='conditional_completed',conditions=rows,feedback=dict(baseline_q0=qs['public_rates'],
            stress_min_q0=min(qs.values()),stress_range_q0=max(qs.values())-min(qs.values()),q0_by_condition=qs,
            baseline_selected_signal=baseline['best_selected_signal'],
            baseline_candidate_cell_signal=baseline['candidate_cell_signal'],
            baseline_other_cell_signal=baseline['other_cell_signal'],
            xenon_status=baseline['xenon']['status'],xenon_missing_response_bound=baseline['xenon'].get('omitted_nll_absolute_bound'),
            score_interpretation='Selected stress minimum is a sensitivity diagnostic, not statistical coverage/significance',
            remaining_data_gap='Extreme ER tail, selected high-energy NR response and component background PDFs are uncalibrated'),
            ranking_eligible=True,all_constraints_satisfied=None,**self.metadata())

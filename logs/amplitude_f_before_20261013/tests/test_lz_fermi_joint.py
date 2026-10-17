"""Independent SED gradients, physical common-coupling flux and joint MLE checks."""
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
import pytest
from scipy.stats import poisson
from dm_discovery.cross_scale import DwarfJointSED, PhotonYields, VectorBenchmark, photon_flux, UnsupportedInput
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood
from dm_discovery.lz_fermi_joint import SharedVectorGamma, LZFermiJoint, sed_value_gradient
from dm_discovery.lz_fermi_runner import FermiComparisonConfig, work_budget, forward_card

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def released():
    data = ROOT/'data/cross_scale_v1_20261009'
    return DwarfJointSED(data,['Draco','Sculptor'],accept_conditional_independence=True), PhotonYields(data)


@pytest.mark.parametrize('mediator',[1500.,3000.,6000.])
@pytest.mark.parametrize('mu',[0.,.5,5.,20.])
def test_common_coupling_recomputes_width_and_matches_direct_flux(released,mediator,mu):
    d,y = released
    q = VectorBenchmark(m_chi_GeV=1000,mediator_GeV=mediator,g_chi=.2,g_quark=.05)
    card = DensityAmplitude(form='vector_quark',elementary=q)
    gamma = SharedVectorGamma(card,1.,d,y,max_selected=20.)
    flux, derivative = gamma.flux(mu)
    fitted = gamma.fitted_card(mu)
    assert fitted.g_chi == pytest.approx(.2*np.sqrt(mu))
    for s, f, df in zip(d.seds,flux,derivative):
        np.testing.assert_allclose(f,photon_flux(fitted,y,s),rtol=4e-14,atol=1e-100)
        if mu>0:
            h=mu*1e-5
            a=photon_flux(VectorBenchmark.model_validate(q.model_dump()|{'g_chi':.2*np.sqrt(mu+h)}),y,s)
            b=photon_flux(VectorBenchmark.model_validate(q.model_dump()|{'g_chi':.2*np.sqrt(mu-h)}),y,s)
            np.testing.assert_allclose(df,(a-b)/(2*h),rtol=2e-9,atol=1e-100)
    # Correct zero-amplitude null, including the J observation once at its mean.
    if mu==0: assert gamma.compute(0,np.zeros(2))[0] == 0


@pytest.mark.parametrize('knot',[0,1,3,10,19])
def test_sed_value_matches_stored_knots_and_existing_adapter(released,knot):
    d,_ = released
    for s in d.seds:
        flux = s.norm[:,knot]*s.ref_dnde
        # Avoid roundoff beyond the literal last grid point: use the supported neighbor.
        if knot==19: flux=np.nextafter(flux,np.zeros_like(flux))
        v,_=sed_value_gradient(s,flux)
        assert v == pytest.approx(-s.log_likelihood(flux)+s.log_likelihood(np.zeros_like(flux)),abs=1e-11)
        if knot<19: assert v == pytest.approx(-(s.loglike[:,knot]-s.loglike[:,0]).sum(),abs=1e-11)
        with pytest.raises(UnsupportedInput):sed_value_gradient(s,s.norm[:,-1]*s.ref_dnde*1.001)


def test_gamma_derivatives_and_J_auxiliary_counted_once(released):
    d,y=released
    card=DensityAmplitude(form='vector_quark',elementary=VectorBenchmark(
        m_chi_GeV=1000,mediator_GeV=3000,g_chi=.2,g_quark=.05))
    gamma=SharedVectorGamma(card,1.,d,y,max_selected=20.)
    mu=3.123;shifts=np.array([.017,-.013])
    v,dm,dj,parts=gamma.compute(mu,shifts)
    assert v == pytest.approx(sum(-s.log_likelihood(np.array(parts[s.name]['differential_flux_per_MeV']))+
        s.log_likelihood(np.zeros(26))+.5*(z/s.j_sigma)**2 for s,z in zip(d.seds,shifts)),abs=1e-12)
    h=1e-5
    assert dm == pytest.approx((gamma.compute(mu+h,shifts)[0]-gamma.compute(mu-h,shifts)[0])/(2*h),rel=2e-7,abs=1e-9)
    for i in range(2):
        e=np.eye(2)[i]*h
        assert dj[i] == pytest.approx((gamma.compute(mu,shifts+e)[0]-gamma.compute(mu,shifts-e)[0])/(2*h),rel=2e-7,abs=1e-9)
    assert gamma.compute(0,shifts)[0] == pytest.approx(.5*np.sum((shifts/gamma.sigmas)**2))


def test_nucleon_card_and_undeclared_gamma_normalization_are_rejected(released):
    d,y=released
    with pytest.raises(UnsupportedInput,match='annihilation'):
        SharedVectorGamma(DensityAmplitude(form='polynomial',delta_keV=350),1,d,y)
    config=json.loads((ROOT/'configs/lz_fermi_joint_20261012.json').read_text())
    config['gamma_strength']=1
    with pytest.raises(ValueError):FermiComparisonConfig.model_validate(config)
    config.pop('gamma_strength');config['accept_conditional_independence']=False
    with pytest.raises(ValueError,match='independence'):FermiComparisonConfig.model_validate(config)


def test_real_forward_can_be_reserved_and_reloaded_without_numpy_or_config_loss(tmp_path,released):
    from dm_discovery.amplitude_agent import Ledger
    from dm_discovery.amplitude_lz_evaluator import ConditionalLZEvaluator
    config=FermiComparisonConfig.model_validate_json((ROOT/'configs/lz_fermi_joint_20261012.json').read_text())
    budget=work_budget(config);assert budget.analysis_id==config.analysis_id
    helper=ConditionalLZEvaluator(ROOT,budget);ledger=Ledger(tmp_path,budget)
    card=config.candidates[0].card
    result=ledger.perform('physics',{'work':'real-forward-regression','card':card.identity},lambda:forward_card(card,helper))
    assert result['status']=='returned'
    assert result['value']['reference_selected_count']>0
    assert result['value']['shape_L1_error']<.003
    assert result['value']['amplitude_audit']['tree_check']['status']=='within_tested_tree_bound'
    json.dumps(result,allow_nan=False)
    reloaded=Ledger(tmp_path,budget).perform('physics',{'work':'real-forward-regression','card':card.identity},lambda:pytest.fail('Must not repeat physics'))
    assert reloaded==result


def simple_spec():
    return ExperimentSpec.model_validate(dict(analysis_id='analytic-joint-test',inference_tier='synthetic_test',
        observations_kind='synthetic',representation='sample_totals',data_source_hash='synthetic-analytic',
        samples=[dict(name='science',event_sample_id='synthetic',counts=[20],selection_id='all',binning_id='one')],
        parameters=[dict(name='signal_strength',lower=0,upper=30,initial=1,role='signal'),
                    dict(name='fixed_background',lower=5,upper=5.00000001,initial=5,role='background')],
        components=[dict(name=n,normalization=n,expected_counts={'science':[1]},source='synthetic') for n in
                    ('signal_strength','fixed_background')],
        sample_independence='conditionally_independent_disjoint_event_samples',
        count_convention='bin_integrated_counts_exposure_and_selection_applied_once',assumptions=[]))


class AnalyticGamma:
    # Synthetic auxiliary experiment NLL=k*mu; exact MLE mu=20/(1+k)-5.
    upper=30.;sigmas=np.array([.2,.3]);seds=[SimpleNamespace(name='one'),SimpleNamespace(name='two')]
    def __init__(self,k):self.k=k
    def compute(self,mu,z):
        z=np.asarray(z);return self.k*mu+.5*np.sum((z/self.sigmas)**2),self.k,z/self.sigmas**2,{}
    def fitted_card(self,mu):return SimpleNamespace(model_dump=lambda:{'synthetic_common_strength':float(mu)})


@pytest.mark.parametrize('k',[0.,.1,1.,4.])
def test_continuous_joint_fit_against_analytic_MLE(k):
    engine=LZFermiJoint(simple_spec(),AnalyticGamma(k))
    fit=engine.profile()
    assert fit['converged'],fit
    # The schema requires a nonzero-width background domain. Its upper endpoint
    # is the analytic optimum for k>0; use that literal value, not rounded 5.
    background=5.00000001
    mu=max(0,20/(1+k)-background)
    assert fit['evaluation']['parameter_values']['signal_strength'] == pytest.approx(mu,abs=3e-5)
    assert fit['evaluation']['nll'] == pytest.approx(-poisson.logpmf(20,mu+background)+k*mu,abs=1e-9)
    assert fit['evaluation']['inference_tier']=='synthetic_test'
    assert fit['evaluation']['global_pvalue'] is None
    if k==0:
        old=ExperimentLikelihood(simple_spec()).profile()
        assert fit['evaluation']['nll'] == pytest.approx(old['evaluation']['nll'],abs=1e-9)


def test_joint_additivity_gradient_and_finite_budget():
    engine=LZFermiJoint(simple_spec(),AnalyticGamma(.1))
    x=np.array([3.,5.,.03,-.02]);v,g=engine.compute(x)
    assert v == pytest.approx(-poisson.logpmf(20,8)+.3+.5*((.03/.2)**2+(-.02/.3)**2),abs=1e-12)
    for i in (0,2,3):
        h=np.eye(4)[i]*1e-5
        assert g[i] == pytest.approx((engine.compute(x+h)[0]-engine.compute(x-h)[0])/2e-5,abs=1e-8)
    fit=engine.profile(max_evaluations=3)
    assert not fit['converged'] and fit['status']=='budget_exhausted'
    with pytest.raises(ValueError):engine.compute(np.array([-1,5,0,0]))

"""Independent distribution, analytic MLE, gradient and public-rate checks."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import norm, poisson, multivariate_normal

from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood
from dm_discovery.lz_conditional import published_er_total, constrain_er_total, component_bin_counts


def fixture():
    return dict(analysis_id='linear-external-reference', inference_tier='synthetic_test',
        observations_kind='synthetic', representation='sample_totals', data_source_hash='analytic',
        samples=[dict(name='science',event_sample_id='synthetic-independent',counts=[5,7],selection_id='all',binning_id='two')],
        parameters=[dict(name=n,lower=0,upper=100,initial=v,role='background') for n,v in [('er_science_0',4.),('er_science_1',6.)]],
        components=[dict(name=n,normalization=n,expected_counts={'science':s},source='synthetic') for n,s in
                    [('er_science_0',[1.,0.]),('er_science_1',[0.,1.])]],
        linear_auxiliary=dict(names=['sum'],parameter_coefficients=[{'er_science_0':1.,'er_science_1':1.}],
                              observation=[10.],covariance=[[4.]],independence='independent_of_event_samples',source='independent synthetic auxiliary'),
        sample_independence='conditionally_independent_disjoint_event_samples',
        count_convention='bin_integrated_counts_exposure_and_selection_applied_once',assumptions=[])


def test_sum_constraint_analytic_profile_and_direct_distribution():
    e=ExperimentLikelihood(ExperimentSpec.model_validate(fixture()))
    x=np.array([4.,6.]); v,g,_,_=e._compute(x)
    assert v == pytest.approx(-poisson.logpmf([5,7],x).sum()-norm.logpdf(x.sum(),10.,2.),abs=1e-12)
    for i in range(2):
        h=np.eye(2)[i]*1e-5
        assert g[i] == pytest.approx((e._compute(x+h)[0]-e._compute(x-h)[0])/2e-5,abs=1e-9)
    # Given T, the MLE proportions are (5,7)/12. dNLL/dT=1-12/T+(T-10)/4.
    # Therefore T^2-6T-48=0, with its positive root.
    T=3+np.sqrt(57.)
    fit=e.profile(); assert fit['converged'],fit
    p=fit['evaluation']['parameter_values']
    assert [p[n] for n in e.names] == pytest.approx(np.array([5,7])/12*T,abs=2e-5)
    assert fit['evaluation']['linear_auxiliary_prediction']['sum'] == pytest.approx(T,abs=2e-5)


def test_correlated_linear_observables_signed_coefficients_and_existing_aux():
    d=fixture();d['linear_auxiliary'].update(names=['sum','difference'],
        parameter_coefficients=[{'er_science_0':1.,'er_science_1':1.},{'er_science_0':1.,'er_science_1':-1.}],
        observation=[10.,-3.],covariance=[[4.,.5],[.5,2.]])
    d['auxiliary']=dict(names=['er_science_0'],observation=[3.],covariance=[[1.]],independence='independent_of_event_samples')
    e=ExperimentLikelihood(ExperimentSpec.model_validate(d));x=np.array([4.,6.])
    v,g,_,_=e._compute(x)
    ref=-poisson.logpmf([5,7],x).sum()-norm.logpdf(4.,3.,1.)
    ref-=multivariate_normal.logpdf([10.,-2.],mean=[10.,-3.],cov=[[4.,.5],[.5,2.]])
    assert v == pytest.approx(ref,abs=1e-12)
    for i in range(2):
        h=np.eye(2)[i]*1e-5
        assert g[i] == pytest.approx((e._compute(x+h)[0]-e._compute(x-h)[0])/2e-5,abs=1e-8)


@pytest.mark.parametrize('bad',['nan','bool','unknown','zero','shape','covariance','missing_source'])
def test_reject_invalid_linear_auxiliary(bad):
    d=fixture();a=d['linear_auxiliary']
    if bad=='nan':a['parameter_coefficients'][0]['er_science_0']=float('nan')
    if bad=='bool':a['parameter_coefficients'][0]['er_science_0']=True
    if bad=='unknown':a['parameter_coefficients'][0]['missing']=1.
    if bad=='zero':a['parameter_coefficients']=[{'er_science_0':0.}]
    if bad=='shape':a['parameter_coefficients']=[]
    if bad=='covariance':a['covariance']=[[-1.]]
    if bad=='missing_source':del a['source']
    with pytest.raises(ValueError):ExperimentSpec.model_validate(d)


def test_published_rate_sum_once_and_schema_copy_revalidated():
    root=Path(__file__).resolve().parents[1]
    bg=json.loads((root/'configs/lz_count_prefit_inputs.json').read_text())
    rate=published_er_total(bg)
    assert rate['mean'] == pytest.approx(1703.9)
    assert rate['sigma'] == pytest.approx(np.sqrt(26037.06))
    d=fixture();d['linear_auxiliary']=None;s=ExperimentSpec.model_validate(d)
    new=constrain_er_total(s,bg)
    assert new.linear_auxiliary.parameter_coefficients == ({'er_science_0':1.,'er_science_1':1.},)
    assert new.linear_auxiliary.observation == pytest.approx((1703.9,))
    with pytest.raises(ValueError):constrain_er_total(new,bg)
    d['components'][0]['expected_counts']['science']=[2.,0.]
    with pytest.raises(ValueError):constrain_er_total(ExperimentSpec.model_validate(d),bg)
    with pytest.raises(ValueError):ExperimentLikelihood(new.model_copy(update={'observations_kind':'real'}))
    assert component_bin_counts(s,dict(er_science_0=2.,er_science_1=3.),'science',0)=={'ER':2.}

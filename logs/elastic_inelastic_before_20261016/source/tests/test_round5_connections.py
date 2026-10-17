"""Scientific connection regressions, with analytic references and strict model relations."""
import copy,json
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pytest
from scipy.optimize import minimize
from scipy.special import gammaln
from dm_discovery.schemas import digest
from dm_discovery.physics import MN_GEV
from dm_discovery.sm_portal import HiggsPortalSpec,compile_portal,portal_amplitude,evaluate_portal,verify_portal
from dm_discovery.detector import synthetic_dataset,response_matrix
from dm_discovery import joint_physics as jp


def test_portal_fields_dimension_mass_and_heavy_quark_matching():
    spec=HiggsPortalSpec();n,nr,a=compile_portal(spec)
    k=.2/1000
    assert a['symmetry_checks']['portal_mass_dimension']==5
    assert nr.mass_GeV==pytest.approx(50+k*246**2/2)
    assert a['derived']['chi_chi_h_yukawa']==pytest.approx(k*246)
    assert a['derived']['fN_one_body_LO']==pytest.approx(2/9+7/9*(.052+.043))
    assert set(a['derived']['heavy_quarks_integrated'])=={'c','b','t'}
    assert a['derived']['scalar_gluon_alphas_over_pi_GeV_minus3']==pytest.approx(-k/(4*125.1**2))
    assert nr.terms[0].proton==nr.terms[0].neutron
    assert compile_portal(spec)==compile_portal(spec)
    assert a['amplitude']['scalar_mq_weighted_contact_GeV_minus3']==a['derived']['scalar_quark_mq_weighted_GeV_minus3']
    with pytest.raises(ValueError):HiggsPortalSpec(hadronic={'fud':.1})


@pytest.mark.parametrize('bad',[{'c1p':1.},{'mass_GeV':50.},{'splitting_keV':20.},{'fit_parameterization':'independent_pn'},
    {'cp':'odd'},{'wilson':1j},{'cutoff_GeV':200.},{'bare_mass_GeV':1.,'wilson':-1.}])
def test_portal_derived_overrides_and_unsupported_branches_rejected(bad):
    with pytest.raises(ValueError):HiggsPortalSpec.model_validate({**HiggsPortalSpec().model_dump(),**bad})


def test_portal_representation_and_unvalidated_copy_rejected():
    d=HiggsPortalSpec().model_dump();d['fields'][0]['hypercharge']=.5
    with pytest.raises(ValueError):HiggsPortalSpec.model_validate(d)
    with pytest.raises(ValueError):compile_portal(HiggsPortalSpec().model_copy(update={'wilson':float('nan')}))


@pytest.mark.parametrize('C',[0.,.1,.4])
def test_portal_exact_trace_and_published_SI_limit(C):
    spec=HiggsPortalSpec(wilson=C);_,nr,a=compile_portal(spec)
    p=.0001;theta=.83;q2=2*p*p*(1-np.cos(theta));mass=nr.mass_GeV
    actual=np.sum(np.abs(portal_amplitude(spec,p,theta))**2)/4
    # Trace[(slash p'+m)(slash p+m)]/2 = 4m^2+q^2 for each fermion.
    c=C/1000*MN_GEV*(2/9+7/9*.095)/(125.1**2+q2)
    expected=c*c*(4*mass*mass+q2)*(4*MN_GEV*MN_GEV+q2)
    assert actual==pytest.approx(expected,rel=1e-13,abs=1e-40)
    mu=mass*MN_GEV/(mass+MN_GEV)
    sigma=mu**2*nr.terms[0].proton**2/np.pi
    # Fedderke et al Eq 6.4 scalar limit: fN there carries one GeV mass factor.
    reference=(mu/125.1**2)**2*(MN_GEV*(2/9+7/9*.095)*C/1000)**2/np.pi
    assert sigma==pytest.approx(reference,rel=1e-14,abs=1e-40)


def test_portal_complete_source_to_counts_and_binding():
    data=synthetic_dataset(3,10000)
    zero=evaluate_portal(HiggsPortalSpec(wilson=0),data)
    first=evaluate_portal(HiggsPortalSpec(wilson=.1),data)
    second=evaluate_portal(HiggsPortalSpec(wilson=.2),data)
    assert zero['forward']['signal_total']==0
    assert second['forward']['signal_total']>first['forward']['signal_total']>0
    assert second['matching']['derived']['physical_mass_GeV']!=first['matching']['derived']['physical_mass_GeV']
    assert verify_portal(first,data)==first['result_hash']
    bad=copy.deepcopy(first);bad['matching']['derived']['c1p_GeV_minus2']*=2
    bad['result_hash']=digest({k:v for k,v in bad.items() if k!='result_hash'})
    with pytest.raises(ValueError):verify_portal(bad,data)


def test_exclusive_selection_and_counts_preserve_exposure_once():
    config=jp.JointPhysicalConfig();data=jp.generate_dataset(config)
    energy,edges,kernels=jp.selection_kernels()
    np.testing.assert_allclose(kernels.sum(axis=0),response_matrix(energy,edges,.7),rtol=1e-14)
    counts=np.asarray(data['injection']['signal_counts'])
    assert np.all(counts[1]>0)  # computed control leakage, never manually zeroed
    rate=data['injection']['rate_events_kg_day_keV']
    np.testing.assert_allclose(counts.sum(axis=0),config.exposure_kg_day*np.trapezoid(response_matrix(energy,edges)*rate,energy,axis=1),rtol=1e-13)
    jp.validate_dataset(data,config)
    bad=copy.deepcopy(data);bad['events'].append(bad['events'][0]);bad['dataset_hash']=digest({k:v for k,v in bad.items() if k!='dataset_hash'})
    with pytest.raises(ValueError,match='Repeated'):jp.validate_dataset(bad,config)


def test_joint_physical_profile_matches_direct_probability_minimization():
    config=jp.JointPhysicalConfig();data=jp.generate_dataset(config);C=.25
    result=jp.evaluate_joint(config,data,C)
    signal=np.asarray(result['physics']['signal_counts']).ravel();counts=np.asarray(data['counts']).ravel()
    beta=np.asarray(data['background_beta']).ravel();gamma=np.asarray(data['background_gamma']).ravel()
    cov=np.asarray(data['aux_covariance']);obs=np.asarray(data['aux_observation'])
    def nll(x):
        mu=signal+x[0]*beta+x[1]*gamma;delta=x-obs
        return float(np.sum(mu-counts*np.log(mu)+gammaln(counts+1))+.5*delta@np.linalg.solve(cov,delta)+np.log(2*np.pi)+.5*np.linalg.slogdet(cov)[1])
    ref=minimize(nll,[1,1],method='Nelder-Mead',bounds=[(0,5),(0,5)],options={'xatol':1e-10,'fatol':1e-10})
    assert ref.success and result['profile']['converged']
    assert result['profile']['evaluation']['nll']==pytest.approx(ref.fun,abs=1e-7)
    assert result['global_pvalue'] is None


def test_continuous_upstream_fit_and_resume_keep_relations(tmp_path):
    config=jp.JointPhysicalConfig();data=jp.generate_dataset(config)
    actual=jp.evaluate_joint;number=0
    def interrupt(*a,**kw):
        nonlocal number
        number+=1
        if number==10:raise KeyboardInterrupt('intentional reserved-call fault')
        return actual(*a,**kw)
    with patch.object(jp,'evaluate_joint',interrupt):
        with pytest.raises(KeyboardInterrupt):jp.optimize_joint(config,data,tmp_path,'fixture')
    before=jp.read_jsonl(tmp_path/'parameter_evaluations.jsonl')
    result=jp.optimize_joint(config,data,tmp_path,'fixture')
    assert result['nll_best']<=min(row['nll'] for row in before)+1e-9
    assert result['physics_calls']<=config.max_physics_calls
    assert result['physics_calls']==result['parameter_samples']+1
    assert result['resume_state']['prior_reserved_calls']==10
    rows=jp.read_jsonl(tmp_path/'parameter_evaluations.jsonl')
    assert rows[:len(before)]==before and rows[-1]['final_recheck']
    assert all(row['c1p']==row['c1n'] for row in rows)
    assert len(set(row['physical_mass_GeV'] for row in rows))>3
    assert len(set(row['signal_totals'][0] for row in rows))>3
    assert result['global_pvalue'] is None
    ev=json.loads((tmp_path/result['evaluator_artifact']['path']).read_text())
    assert ev['profile']['evaluation']['nll']==result['nll_best']


def test_joint_physical_only_allows_upstream_parameter():
    with pytest.raises(ValueError):jp.JointPhysicalConfig(fit_parameter='c1p')


def test_positive_archive_cancellation_is_not_precision_certification():
    from dm_discovery.nuclear_backend import ArchivedResponse
    from dm_discovery.schemas import ModelSpec,Term
    # Rank-one M response with an exactly positive, highly suppressed full sum;
    # no spin components. This checks disclosure without depending on vendor IO.
    backend=object.__new__(ArchivedResponse)
    backend.q=np.array([.01,.02]);backend.spin=.5
    backend.W=np.zeros((2,3,2,2));backend.W[:,0]=np.array([[1.,1.],[1.,1.]])
    model=ModelSpec(terms=(Term(operator='O1',proton=1e-10,neutron=1e-7),))
    r=backend.reliability(model)
    assert r['numerical_status']=='nonnegative' and r['minimum_cancellation_ratio']<1e-5
    assert r['status']=='accuracy_unverified' and r['coefficient_error_bound'] is None
    assert r['precision_inference_eligible'] is False

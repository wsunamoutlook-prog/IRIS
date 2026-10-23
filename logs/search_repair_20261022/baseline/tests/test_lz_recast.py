"""Research-path checks; no claim of experimental or nuclear validation."""
from pathlib import Path
import math

import numpy as np
import pytest
from scipy.integrate import quad

from dm_discovery.lz_recast import (EventAssumptions, RecastConfig, OneAttributedSignal,
    XenonPublishedCurve, GF_GEV_MINUS2, Z_RATIO, gaussian_window_probability,
    observation_backend, o1_research_rate, solar_higgsino_constraint, maximum_splitting)
from dm_discovery.physics import recoil_rate
from dm_discovery.schemas import Halo, ModelSpec, Term

ROOT = Path(__file__).resolve().parents[1]


def test_common_domain_matches_previously_verified_rate():
    e=np.array([1.,3.,10.,25.,38.])
    for delta in [0.,50.]:
        model=ModelSpec(mass_GeV=100.,splitting_keV=delta,
                        terms=(Term(operator='O1',proton=-.2e-7,neutron=1e-7),))
        assert np.allclose(o1_research_rate(e,100,delta,-.2e-7,1e-7,Halo()),
                           recoil_rate(e,model),rtol=1e-13,atol=0)


def test_gaussian_roi_normalization_and_tail():
    for true_e in [1.,248.,300.,1000.]:
        s=23.
        expected=quad(lambda x: math.exp(-.5*((x-true_e)/s)**2)/(math.sqrt(2*math.pi)*s),
                      5.4,269.9,epsabs=1e-240,epsrel=1e-10)[0]
        actual=float(gaussian_window_probability(np.array([true_e]),5.4,269.9,s)[0])
        assert actual==pytest.approx(expected,rel=1e-9,abs=1e-240)


def test_one_event_fit_has_correct_extremum_and_acceptance_scaling():
    fit=OneAttributedSignal.fit(10.,.2,True)
    assert fit['strength']==.1 and fit['expected']==1
    for multiplier in [.5,2.]:
        a=fit['strength']*multiplier
        assert a*10-math.log(a*.2)>fit['nll']
    assert OneAttributedSignal.fit(5.,.1,True)['nll']==pytest.approx(fit['nll'])
    assert OneAttributedSignal.fit(10.,0.,True)['nll'] is None
    assert OneAttributedSignal.fit(0.,0.,False)['strength'] is None


def test_official_backend_fails_closed(tmp_path):
    with pytest.raises(ValueError,match='missing_data'):
        observation_backend(EventAssumptions(backend='official_bundle'))
    payload=tmp_path/'payload.json';payload.write_text('{}')
    with pytest.raises(ValueError,match='unsupported'):
        observation_backend(EventAssumptions(backend='official_bundle',official_bundle_path=str(payload)))
    with pytest.raises(ValueError,match='silently ignore'):
        EventAssumptions(official_bundle_path=str(payload))


def test_solar_bound_scope_and_earth_vs_solar_velocity():
    f=solar_higgsino_constraint
    assert f('phenomenological_O1',1080,350,Halo())['status']=='not_applicable'
    assert f('fixed_thermal_higgsino',1000,350,Halo())['status']=='unsupported'
    assert f('fixed_thermal_higgsino',1080,350,Halo(vesc_kms=610))['status']=='unsupported'
    assert f('fixed_thermal_higgsino',1080,350,Halo(vlab_kms=276))['status']=='excluded_under_published_assumptions'
    assert f('fixed_thermal_higgsino',1080,600,Halo())['status']=='not_excluded_by_this_bound'
    assert maximum_splitting(1080,Halo(vlab_kms=276)) < 566


def test_xenon_curve_scope_and_known_published_limit():
    curve=XenonPublishedCurve(ROOT)
    r=curve.evaluate(50,0,1,1e-7,Halo())
    assert r['limit_cm2']==pytest.approx(5.26e-47)
    assert r['status']=='excluded_under_published_assumptions'
    assert curve.evaluate(50,0,1,1e-12,Halo())['status']=='not_excluded_by_this_bound'
    assert curve.evaluate(50,300,1,1e-7,Halo())['status']=='not_applicable'
    assert curve.evaluate(50,0,Z_RATIO,1e-7,Halo())['status']=='not_applicable'
    assert curve.evaluate(50,0,1,1e-7,Halo(vlab_kms=276))['status']=='unsupported'
    assert curve.evaluate(50,0,1,None,Halo())['status']=='not_evaluated'


def test_recast_budget_domains_and_zero_support():
    assert RecastConfig().max_forward_calls==650
    with pytest.raises(ValueError,match='budget'):
        RecastConfig(max_forward_calls=1)
    with pytest.raises(ValueError):
        RecastConfig(splittings_keV=(-1.,))
    with pytest.raises(ValueError):
        RecastConfig(inference_tier='official_reproduction')
    with pytest.raises(ValueError):
        o1_research_rate(np.array([0.]),1000,300,1e-7,1e-7,Halo())
    assert np.all(o1_research_rate(np.array([10.,248.,500.]),1080,566,0,GF_GEV_MINUS2/math.sqrt(2),Halo())==0)

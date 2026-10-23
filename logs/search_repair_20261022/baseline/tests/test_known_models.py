from types import SimpleNamespace
import numpy as np
import pytest
from dm_discovery.amplitude_numerics import (
    PhysicalPole, NumericalAmplitudeError, t_denominator,
    fermion_denominator, coherent_sum)
from dm_discovery.amplitude_space import ElasticPoint
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.known_models import higgsino_transition,portal_benchmarks
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_matching import compile_nr,matching_audit
from dm_discovery.physics import MN_GEV
from dm_discovery.lz_recast import GF_GEV_MINUS2
from dm_discovery.derivative_born import DerivativeScalarBorn


def reverse(p):
    v=p.vectors()
    return SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,
        s=p.s,t=p.t,vectors=lambda:v[[2,3,0,1]])


@pytest.mark.parametrize('scale',[1e-6,1.,1e6])
def test_soft_propagator_is_not_a_physical_pole_and_units_are_covariant(scale):
    a=5.7e-15*scale;n=MN_GEV*scale;p=a*1e-3
    k=ElasticPoint(m_chi=a,m_target=n,momentum=p,cos_theta=.2)
    expected=-a*a-2*(np.hypot(a,p)*np.hypot(n,p)+p*p)
    assert fermion_denominator(k,n,'s')==pytest.approx(expected,rel=1e-14,abs=0)
    assert t_denominator(1e-8*scale,-1e-20*scale**2)==pytest.approx((1e-16+1e-20)*scale**2,rel=1e-15,abs=0)


def test_physical_pole_and_unresolved_nearby_inputs_have_distinct_status():
    with pytest.raises(PhysicalPole):t_denominator(2.,4.)
    with pytest.raises(NumericalAmplitudeError):t_denominator(2.,np.nextafter(4.,0.))
    k=TransitionPoint(m_chi=1.,m_chi_out=1.,m_target=1.,sqrt_s=3.,cos_theta=.2)
    with pytest.raises(PhysicalPole):fermion_denominator(k,3.,'s')
    # Underflow in M² must not turn a positive mediator mass into a massless pole.
    for mass in (1e-200,1e200):
        with pytest.raises(NumericalAmplitudeError):t_denominator(mass,0.)


def test_unregistered_cancellation_never_becomes_zero_or_physical_exclusion():
    with pytest.raises(NumericalAmplitudeError):coherent_sum([np.eye(2),-np.eye(2)],(2,2))
    with pytest.raises(NumericalAmplitudeError):coherent_sum([np.eye(2),-(1-1e-12)*np.eye(2)],(2,2))
    np.testing.assert_array_equal(coherent_sum([np.zeros((2,2))],(2,2)),np.zeros((2,2)))


@pytest.mark.parametrize('delta',[350.,-350.])
@pytest.mark.parametrize('axial',[None,(1.36,-1.18)])
def test_higgsino_majorana_transition_inverse_and_matching(delta,axial):
    c=higgsino_transition(delta_keV=delta,axial_charges=axial)
    p=TransitionPoint(m_chi=c.mass_GeV,m_chi_out=c.mass_GeV+delta*1e-6,
        m_target=MN_GEV,sqrt_s=1081.1,cos_theta=.23)
    for N in ('proton','neutron'):
        np.testing.assert_allclose(c.matrix(reverse(p),N),c.matrix(p,N).conj().T,rtol=1e-12,atol=1e-18)
    fn,_=compile_nr(c)
    assert matching_audit(c,fn)['maximum_relative_error']<.1
    if axial is None:
        expected=1j*np.sign(delta)*GF_GEV_MINUS2/np.sqrt(2)*91.1876**2/(91.1876**2+.01)
        np.testing.assert_allclose(fn([-.01])[0,0,1],expected,rtol=2e-7,atol=0.)


def test_majorana_species_constraints_cannot_be_bypassed_by_relabeled_dirac_card():
    card=higgsino_transition().model_dump()
    for updates in ({'species':'Majorana'},{'delta_keV':0.}):
        with pytest.raises(ValueError):FCandidate.model_validate(dict(card,**updates))
    e=dict(card['exchanges'][0],chi=(.3,.1))
    with pytest.raises(ValueError):FCandidate.model_validate(dict(card,exchanges=[e]))


@pytest.mark.parametrize('p,z',[(.01,-1.),(.03,1.),(.1,-1.),(5.7e-18,.2)])
def test_derivative_born_resolves_extreme_cancellation_with_precision_refinement(p,z):
    a=DerivativeScalarBorn(proton_GeV_inv=-.47/2e12,neutron_GeV_inv=-.02/2e12)
    k=ElasticPoint(m_chi=5.7e-15,m_target=MN_GEV,momentum=p,cos_theta=z)
    mat,check=a.matrix_with_audit(k)
    assert check['relative_precision_change']<1e-20
    assert np.max(abs(mat))>0
    # True result at collinear relativistic points is far below float subtraction
    # noise (~1e-40), not a value clipped to that floor.
    if abs(z)==1:assert np.max(abs(mat))<1e-70
    zero=a.model_copy(update={'proton_GeV_inv':0.})
    assert np.count_nonzero(zero.matrix(k))==0


def test_three_benchmark_cards_roundtrip_and_forward_cross_sections():
    from dm_discovery.scalar_space import ScalarSpace
    from dm_discovery.spin_one import VectorSpace
    for c,cls in zip(portal_benchmarks(),(ScalarSpace,FCandidate,VectorSpace)):
        assert cls.model_validate_json(c.model_dump_json()).identity==c.identity
        k=ElasticPoint(m_chi=c.mass_GeV,m_target=MN_GEV,momentum=0.,cos_theta=1.)
        mat=c.matrix(k)
        assert np.isfinite(mat).all() and np.linalg.norm(mat)>0


@pytest.mark.parametrize('spin',[0,1])
def test_correlated_portal_poles_remain_resolved_near_degenerate_mediators(spin):
    from dm_discovery.scalar_space import compile_space
    from dm_discovery.spin_one import compile_space_vector
    scalar,_,vector=portal_benchmarks()
    c=scalar if spin==0 else vector
    e=c.exchanges[0];m2=np.nextafter(e.mass_GeV,np.inf)
    pair=e.model_copy(update={'mass_GeV':m2,'dark':-e.dark})
    c=c.model_copy(update={'exchanges':(e,pair)})
    p=ElasticPoint(m_chi=c.mass_GeV,m_target=MN_GEV,momentum=.1,cos_theta=.2)
    got=c.matrix(p)
    assert np.any(got) # Identical floating-point M² is not used to erase a resolvable splitting.
    single=c.model_copy(update={'exchanges':(e,)})
    expected=single.matrix(p)*(m2-e.mass_GeV)*(m2+e.mass_GeV)/(m2*m2-p.t)
    np.testing.assert_allclose(got,expected,rtol=2e-15,atol=0.)
    fn=compile_space(c) if spin==0 else compile_space_vector(c)
    assert np.any(fn([p.t]))
    zero=c.model_copy(update={'exchanges':(e,pair.model_copy(update={'mass_GeV':e.mass_GeV}))})
    np.testing.assert_array_equal(zero.matrix(p),np.zeros_like(got))


@pytest.mark.parametrize('changed',['amplitude_numerics.py','amplitude_space.py','lz_response_latent.py'])
def test_legacy_compatibility_does_not_disable_source_integrity(monkeypatch,changed):
    from pathlib import Path
    from dm_discovery import amplitude_lz_evaluator as ev
    root=Path(__file__).resolve().parents[1]
    contract=ev.verified_inputs(root)
    assert contract['numerical_compatibility_revision']=='20261018'
    original=ev.sha
    monkeypatch.setattr(ev,'sha',lambda p:'unreviewed' if Path(p).name==changed else original(p))
    with pytest.raises(ValueError,match='dependency changed'):
        ev.verified_inputs(root)

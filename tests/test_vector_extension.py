from pathlib import Path
import numpy as np
import pytest
from dm_discovery.spin_one import (VectorSpace,VectorTerm,VectorExchange,VectorContact,
    matching_check,unitarity_check,compile_irreducible,rate,reverse_point,ONE,ZERO)
from dm_discovery.scalar_space import ScalarSpace,ScalarExchange,rate as scalar_rate
from dm_discovery.f_grammar import Expression
from dm_discovery.f_nuclear import SpinBank
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.physics import MN_GEV

ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('name,delta',[(x,d) for x in ('TA','TV') for d in (0,350,-100)])
def test_symmetric_polarization_currents_full_matrix(name,delta):
    c=VectorSpace(name='symmetric',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',terms=(VectorTerm(tensor=name,proton_imag=ONE if delta else ZERO),))
    assert matching_check(c,True)['maximum_relative_error']<1e-4
    assert matching_check(c)['maximum_relative_error']<.1
    p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=MN_GEV,sqrt_s=1001.,cos_theta=.37)
    np.testing.assert_allclose(c.matrix(reverse_point(p),inverse=True),c.matrix(p).conj().T,rtol=2e-11,atol=1e-13)
    assert max(r['reconstruction'] for r in unitarity_check(c)['points'])<2e-7

@pytest.mark.parametrize('kind',['scalar_t','scalar_pair_loop_t'])
@pytest.mark.parametrize('delta',[0,350,-100])
def test_factorized_vector_pole_loop_and_scalar_control(kind,delta):
    kw=dict(kind=kind,mass_GeV=.8,proton=(.7,.3),neutron=(-.4,.8))
    if 'loop' in kind:kw.update(intermediate_GeV=(.2,.3),kappa_GeV=.4)
    e=VectorExchange(**kw);species='complex_transition' if delta else 'complex_elastic'
    c=VectorSpace(name='exchange',species=species,mass_GeV=1000,delta_keV=delta,exchanges=(e,))
    s=ScalarSpace(name='exchange',species=species,mass_GeV=1000,delta_keV=delta,exchanges=(ScalarExchange(**kw),))
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');en=np.array([5.,40.,150.,246.,500.])
    np.testing.assert_allclose(rate(c,en,bank),scalar_rate(s,en,bank),rtol=3e-12,atol=1e-40)
    assert matching_check(c)['maximum_relative_error']<.1
    if 'loop' in kind:
        L=e.loop()
        for t in (-.01,-.2,-1.):np.testing.assert_allclose(L.self_energy(t),L.spacelike_dispersion(t),rtol=1e-9)
        for t in (.1,.4,2.):
            check=L.cut_check(t);np.testing.assert_allclose(check['twice_imaginary_self_energy'],check['phase_space_cut'],rtol=1e-11)

def test_real_vector_species_constraints_not_real_coefficients_only():
    def make(t,species='real_elastic',delta=0):return VectorSpace(name='real',species=species,mass_GeV=1000,delta_keV=delta,terms=(t,))
    for tensor in ('I','R','Q','JA','JV','TA','TV'):make(VectorTerm(tensor=tensor))
    with pytest.raises(ValueError):make(VectorTerm(direction='V'))
    with pytest.raises(ValueError):make(VectorTerm(direction='A'),species='real_transition',delta=350)
    make(VectorTerm(direction='A',proton=ZERO,neutron=ZERO,proton_imag=ONE),species='real_transition',delta=350)
    with pytest.raises(ValueError):make(VectorTerm(direction='S',proton_imag=ONE),species='real_transition',delta=350)
    # k.l is crossing odd: an odd covariant times y can be even, but remains
    # unscored until the required intrinsic nuclear currents are supplied.
    c=make(VectorTerm(direction='V',proton=Expression(op='y'),neutron=ZERO))
    with pytest.raises(NotImplementedError):compile_irreducible(c)

def test_regular_contact_matching_extends_beyond_named_menu():
    t=VectorContact(nucleon='V',momenta=('k',),pairs=((0,2),(1,3)),component='hermitian')
    c=VectorSpace(name='regular',mass_GeV=1000,terms=(VectorTerm(contact=t),))
    a=compile_irreducible(c)(np.array([-.01,-.04]))
    assert np.any(a['D',1,1]) and np.any(a['S',1,2]) and np.any(a['M',2,2])
    assert matching_check(c,True)['maximum_relative_error']<1e-4
    assert matching_check(c)['maximum_relative_error']<.1
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013')
    assert np.isfinite(rate(c,np.array([20.,246.]),bank)).all()

def test_higher_velocity_and_s_dependence_are_not_silently_scored():
    c=VectorSpace(name='s',mass_GeV=1000,terms=(VectorTerm(tensor='TA',proton=Expression(op='y')),))
    with pytest.raises(NotImplementedError):compile_irreducible(c)
    with pytest.raises(ValueError):VectorExchange(kind='vector_t',mass_GeV=1)

def test_real_contact_crossing_projector_is_idempotent_and_inverse_consistent():
    p=TransitionPoint(m_chi=1000,m_chi_out=1000,m_target=MN_GEV,sqrt_s=1001.,cos_theta=.29)
    for parity in ('even','odd'):
        t=VectorContact(nucleon='V',momenta=('q',),pairs=((0,2),(1,3)),component='antihermitian',crossing=parity)
        sign,cross=t.crossed();projected=t.projected_raw(p,.25)
        twice_sign,twice=cross.crossed()
        np.testing.assert_allclose(sign*twice_sign*twice.raw(p,.25),t.raw(p,.25),rtol=1e-13)
        # Projecting the crossed tensor equals parity times the projection.
        cross=cross.model_copy(update={'crossing':parity})
        np.testing.assert_allclose(sign*cross.projected_raw(p,.25),(1 if parity=='even' else -1)*projected,rtol=1e-13,atol=1e-14)
        np.testing.assert_allclose(t.matrix(reverse_point(p),.25),t.matrix(p,.25).conj().T,rtol=1e-12,atol=1e-13)
    even=t.model_copy(update={'crossing':'even'})
    VectorSpace(name='real_contact',mass_GeV=1000,species='real_elastic',terms=(VectorTerm(contact=even),))
    with pytest.raises(ValueError):VectorSpace(name='real_contact',mass_GeV=1000,species='real_elastic',terms=(VectorTerm(contact=t),))

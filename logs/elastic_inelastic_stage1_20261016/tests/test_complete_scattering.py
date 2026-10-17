from types import SimpleNamespace
import numpy as np
import pytest
from dm_discovery.fermion_space import FermionSpace,ComplexBlock,compile_space,local_slots,slot_block
from dm_discovery.f_grammar import Expression,FCandidate,FBlock
from dm_discovery.f_matching import term,matching_audit
from dm_discovery.f_transitions import transition_qv
from dm_discovery.amplitude_space import ElasticPoint,ContactSpec,contact_matrix
from dm_discovery.amplitude_extensions import majorana_contact_matrix
from dm_discovery.complete_nuclear import response,isotope_domain
from dm_discovery.f_nuclear import response_amplitudes
from dm_discovery.physics import MN_GEV

C=lambda x:Expression(op='constant',value=x)

@pytest.mark.parametrize('delta',[0,350,-100])
@pytest.mark.parametrize('label',['SS','SP','PS','PP','VV','AA','VA','AV','TT'])
def test_transition_complex_couplings_full_spin_reverse_and_matching(delta,label):
    c=FermionSpace(name='test',delta_keV=delta,blocks=(ComplexBlock(contact=term(label),proton=C(.3),neutron=C(-.7),proton_imag=C(.4 if delta else 0),neutron_imag=C(-.2 if delta else 0)),))
    p=transition_qv(1000,.15,.002,delta*1e-6);v=p.vectors()
    rev=SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,s=p.s,t=p.t,vectors=lambda:v[[2,3,0,1]])
    np.testing.assert_allclose(c.matrix(rev),c.matrix(p).conj().T,rtol=1e-10,atol=1e-20)
    assert matching_audit(c,compile_space(c)[0])['maximum_relative_error']<.1

def test_complete_local_resource_and_dimension_scope():
    slots=local_slots();assert len(slots)==714
    assert set(t.operator_dimension for t in slots)=={6,7,8}
    p=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.3,cos_theta=.2)
    # Preserve all slots in one proposal; no hidden K or 64-block truncation.
    card=FermionSpace(name='all',blocks=tuple(slot_block(t,1000,1.) for t in slots))
    assert len(card.blocks)==714
    for t in slots[::31]:
        card=FermionSpace(name='slot',reference_GeV=.25,blocks=(slot_block(t,1000,.25),))
        expected=contact_matrix(ContactSpec(reference_GeV=.25,terms=(t,)),p)*.25**2*card.coefficient_GeV_minus2
        np.testing.assert_allclose(card.matrix(p),expected,rtol=2e-12,atol=1e-20)
    with pytest.raises(ValueError,match='dimension'):
        FermionSpace(name='over',blocks=(ComplexBlock(direction=15,proton=Expression(op='x')),))
    with pytest.raises(ValueError,match='real'):
        FermionSpace(name='complex_diagonal',blocks=(ComplexBlock(direction=0,proton_imag=C(1)),))

@pytest.mark.parametrize('label',['SS','SP','AA','AV','VV','TT'])
def test_majorana_t_only_projection_matches_existing_exact_rule(label):
    b=ComplexBlock(contact=term(label));c=FermionSpace(name='majorana',species='Majorana',blocks=(b,))
    p=ElasticPoint(m_chi=1000,m_target=MN_GEV,momentum=.3,cos_theta=.2)
    expected=majorana_contact_matrix(ContactSpec(reference_GeV=c.reference_GeV,terms=(b.contact,)),p)*c.reference_GeV**2*c.coefficient_GeV_minus2
    np.testing.assert_allclose(c.matrix(p),expected,rtol=1e-12,atol=1e-20)
    if label in ('VV','TT'):
        with pytest.raises(NotImplementedError,match='zero'):compile_space(c)
    else:assert matching_audit(c,compile_space(c)[0])['maximum_relative_error']<.1

def test_response_complex_phase_and_original_restricted_contraction():
    from pathlib import Path
    from dm_discovery.f_nuclear import SpinBank
    bank=SpinBank(Path(__file__).resolve().parents[1]/'benchmarks/f_spin_bank_20261013')
    q=np.array([.1,.2]);W=bank.tables(129,np.array([50.,150.])).copy();W[:,[3,6]]=0
    rng=np.random.default_rng(6);c=rng.normal(size=(2,15,2))+1j*rng.normal(size=(2,15,2));c[:,[1,2,11,14]]=0
    got=response(c,q,W,.5);old=response_amplitudes(c,q,W,.5)
    np.testing.assert_allclose(got,old,rtol=2e-13,atol=1e-20)
    np.testing.assert_allclose(response(c*np.exp(.7j),q,W,.5),got,rtol=2e-13,atol=1e-20)
    real=response(c.real,q,W,.5);imag=response(c.imag,q,W,.5)
    np.testing.assert_allclose(got,np.array(real)+np.array(imag),rtol=2e-13,atol=1e-20)

def test_missing_open_isotopes_never_zeroed():
    bank=SimpleNamespace(W={A:None for A in (128,129,130,131,132,134,136)})
    for delta in (0,-100,200):
        with pytest.raises(NotImplementedError,match='124, 126'):
            isotope_domain(FCandidate(name='test',delta_keV=delta,blocks=(FBlock(direction=0),)),bank)
    rows=isotope_domain(FCandidate(name='test',delta_keV=365,blocks=(FBlock(direction=0),)),bank)
    assert all(x['closed'] for x in rows if not x['available'])
    assert any(not x['closed'] for x in rows)

def test_s_dressing_is_not_halo_velocity_substitution():
    c=FermionSpace(name='s',blocks=(ComplexBlock(contact=term('SS'),proton=Expression(op='y')),))
    with pytest.raises(NotImplementedError,match='intrinsic'):compile_space(c)

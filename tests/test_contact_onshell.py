"""Independent full-spin identities; samples do not prove a minimal quotient."""
import numpy as np
import pytest
from dm_discovery.contact_onshell import reduce_tensor,regular_remainders
from dm_discovery.local_contact_space import catalog,tensor_id
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.amplitude_space import ContactTerm
from dm_discovery.contact_adapter import from_native,to_native,roundtrip_audit
from dm_discovery.bootstrap_adapter import REGISTERED,UnsupportedAdapter
from dm_discovery.f_grammar import FCandidate,FBlock,Expression
from dm_discovery.f_matching import term,compile_nr
from benchmarks.bootstrap_reference_20261023 import contact


@pytest.mark.parametrize('ma,mb,w,z',[(3.,3.,5.5,.27),(3.,3.2,5.5,.27),(3.2,3.,5.5,-.43),(3.,3.,4.,1.)])
def test_every_reduction_with_independent_weyl(ma,mb,w,z):
    p=TransitionPoint(m_chi=ma,m_chi_out=mb,m_target=1.,sqrt_s=w,cos_theta=z);ref=7.
    def value(t):return contact(t,p)/ref**len(t.momenta)*(p.s/ref**2)**t.s_power*(p.t/ref**2)**t.t_power
    for key,t in catalog():
        expected=value(t)
        actual=sum((l.coefficient(p,ref)*value(l.tensor) for l in reduce_tensor(t.model_dump_json())),np.zeros((4,4),complex))
        assert np.linalg.norm(expected-actual)<=2e-13+2e-10*np.linalg.norm(expected),key


def test_remainder_scope_and_nonzero_transition_not_eliminated():
    remaining=dict(regular_remainders());assert len(remaining)==48
    assert all(tensor_id(term(n)) in remaining for n in REGISTERED)
    t=ContactTerm(left='V',right='V',momenta=('k','l'),epsilon=(0,1,2,3))
    leaves=reduce_tensor(t.model_dump_json());assert leaves
    p=TransitionPoint(m_chi=3.,m_chi_out=3.2,m_target=1.,sqrt_s=5.5,cos_theta=.27)
    assert np.linalg.norm(contact(t,p))>1


@pytest.mark.parametrize('delta',[0.,100.,-350.])
@pytest.mark.parametrize('name',REGISTERED)
def test_old_nine_amplitudes_and_matching_preserved(name,delta):
    card=FCandidate(name='old_control',mass_GeV=1000.,delta_keV=delta,
        blocks=(FBlock(contact=term(name)),))
    assert roundtrip_audit(card)['status']=='passed_adapter_identity'
    back=to_native(from_native(card),delta,card.coefficient_GeV_minus2)
    a,_=compile_nr(card);b,_=compile_nr(back)
    np.testing.assert_allclose(a([-.01,-.09]),b([-.01,-.09]),rtol=2e-8,atol=1e-23)


def test_zero_and_unregistered_are_explicit():
    z=Expression(op='constant',value=-1.)
    card=FCandidate(name='cancel',blocks=(FBlock(contact=term('AA')),FBlock(contact=term('AA'),proton=z,neutron=z)))
    model=from_native(card);assert not model.contacts
    with pytest.raises(UnsupportedAdapter,match='null'):to_native(model,0.)
    with pytest.raises(UnsupportedAdapter,match='regular'):
        from_native(FCandidate(name='chart',blocks=(FBlock(direction=0),)))

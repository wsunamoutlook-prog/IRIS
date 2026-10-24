"""Coverage, exact tensor relations, and unchanged finite bootstrap gates."""
from itertools import permutations
from types import SimpleNamespace

import numpy as np
import pytest

from dm_discovery.amplitude_space import ContactTerm, ElasticPoint, regular_term, chart
from dm_discovery.bootstrap_adapter import REGISTERED, from_native, NuclearChannel, polynomial, UnsupportedAdapter
from dm_discovery.bootstrap_f import CorrelatedF, CoupledContact, HermitianTwoState
from dm_discovery.bootstrap_unitarity import tree_audit, coupled_partials, check_absorptive, required_absorptive
from dm_discovery.f_grammar import FCandidate, FBlock
from dm_discovery.f_matching import term, compile_nr
from dm_discovery.local_contact_space import (catalog, canonical_tensor, raw_relations, embed,
    legacy_embedding, LocalContactCandidate, ContactCoordinate, tensor_id, scope)
from dm_discovery.unitarity_gate import GateFailure
from dm_discovery.physics import MN_GEV
from benchmarks.bootstrap_reference_20261023 import contact, gamma, G5, ETA


def added_terms():
    return (
        ContactTerm(left='T',right='T',epsilon=(0,1,2,3)),
        ContactTerm(left='V',right='S',momenta=('l',),pairs=((0,1),)),
        ContactTerm(left='S',right='A',momenta=('k',),pairs=((0,1),)),
        ContactTerm(left='V',right='A',momenta=('k','l'),epsilon=(0,1,2,3)),
        ContactTerm(left='V',right='V',momenta=('l','k'),pairs=((0,2),(1,3))),
        ContactTerm(left='P',right='P',s_power=1),
    )


def expanded_model():
    return embed(CorrelatedF(masses_GeV=(3.,3.2),target_mass_GeV=1.,reference_GeV=7.,
        contacts=tuple(CoupledContact(tensor=t,
            proton=HermitianTwoState(diagonal_1=.02,diagonal_2=-.01,transition_real=.015,transition_imag=.003),
            neutron=HermitianTwoState(diagonal_1=-.01,diagonal_2=.02,transition_real=-.012,transition_imag=.002))
            for t in added_terms()))).compile()


def test_catalog_retains_every_raw_term_and_exact_nine_embedding():
    assert len(raw_relations())==714
    assert [len(catalog(d)) for d in (6,7,8)]==[10,58,240]
    assert sum(r['sign']==0 for r in raw_relations())==186
    mapping=legacy_embedding()
    assert len(mapping)==18 and len({r['generator_id'] for r in mapping})==18
    assert {r['name'] for r in mapping}==set(REGISTERED)
    assert all(r['coefficient_sign']==(-1)**r['t_power'] for r in mapping)
    for key,t in catalog():
        rep,sign=canonical_tensor(t)
        assert sign==1 and tensor_id(rep)==key
    assert not scope()['independent_on_shell_basis']
    assert not scope()['experimental_scoring_expanded']


@pytest.mark.parametrize('delta',[0.,150.,-700.])
@pytest.mark.parametrize('name',REGISTERED)
def test_old_constant_linear_t_independent_pn_full_spin_and_nr(name,delta):
    card=FCandidate(name='old_subspace',mass_GeV=1000,delta_keV=delta,reference_GeV=.25,max_degree=1,
        blocks=(FBlock(contact=term(name),proton=polynomial(.31,-.27),neutron=polynomial(-.41,.19)),))
    old=from_native(card)
    compiled=embed(old.construction).compile()
    for i,j in ((0,0),) if delta==0 else ((0,1),(1,0)):
        for z in (-1.,-.37,1.):
            p=compiled.point(max(compiled.masses_GeV)+compiled.target_mass_GeV+.06,z,i,j)
            for n in ('proton','neutron'):
                expected=sum(w*contact(t,p) for w,t in old.construction.pieces(p,n,i,j))
                np.testing.assert_allclose(compiled.matrix(p,n,i,j),expected,rtol=2e-10,atol=2e-13)
                np.testing.assert_allclose(compiled.matrix(p,n,i,j),old.construction.matrix(p,n,i,j),rtol=2e-10,atol=2e-13)
    back=NuclearChannel(construction=compiled,mode=old.mode,delta_keV=delta).native()
    old_nr,_=compile_nr(card);new_nr,_=compile_nr(back)
    np.testing.assert_allclose(new_nr(-np.array([.005,.05,.2,.45])**2),
                               old_nr(-np.array([.005,.05,.2,.45])**2),rtol=2e-8,atol=1e-23)


def test_every_raw_relation_with_independent_weyl_reference():
    p=ElasticPoint(m_chi=3,m_target=1,momentum=1.1,cos_theta=-.35)
    entries=dict(catalog())
    for r in raw_relations():
        t=ContactTerm.model_validate(r['tensor'])
        expected=contact(t,p)
        got=r['sign']*regular_term(entries[r['representative_id']],p) if r['sign'] else np.zeros((4,4))
        assert np.linalg.norm(got-expected)<=2e-11+2e-10*np.linalg.norm(expected)


def test_tensor_pseudotensor_clifford_identity_without_external_spinors():
    # Exact Gaussian-integer matrix arithmetic in Weyl convention: T5T = eps TT/2.
    eps=np.zeros((16,16),complex)
    for p in permutations(range(4)):
        sign=(-1)**sum(p[i]>p[j] for i in range(4) for j in range(i+1,4))
        eps+=sign*np.kron(gamma('T',p[:2]),gamma('T',p[2:]))
    direct=sum(ETA[i]*ETA[j]*np.kron(1j*gamma('T',(i,j))@G5,gamma('T',(i,j)))
               for i in range(4) for j in range(4))
    np.testing.assert_array_equal(direct,eps/2)
    rep,sign=canonical_tensor(added_terms()[0])
    assert sign==1 and tensor_id(rep) in dict(catalog(6))


def test_new_structures_generic_f_hermiticity_and_unit_rescaling():
    m=expanded_model();p=m.point(5.2,.23,0,1)
    for n in ('proton','neutron'):
        expected=sum(w*contact(t,p) for w,t in m.pieces(p,n,0,1))
        np.testing.assert_allclose(m.matrix(p,n,0,1),expected,rtol=2e-10,atol=2e-13)
        f=m.f_vector(p,n,0,1)
        np.testing.assert_allclose(chart(p)@f['F'],expected.ravel(),rtol=2e-8,atol=2e-13)
        rev=SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,s=p.s,t=p.t,
                            vectors=lambda:p.vectors()[[2,3,0,1]])
        np.testing.assert_allclose(m.matrix(rev,n,1,0),expected.conj().T,rtol=2e-10,atol=2e-13)
    unit=1000.
    scaled=m.model_copy(update={'masses_GeV':tuple(x*unit for x in m.masses_GeV),
        'target_mass_GeV':m.target_mass_GeV*unit,'reference_GeV':m.reference_GeV*unit})
    np.testing.assert_allclose(scaled.matrix(scaled.point(5.2*unit,.23,0,1),incoming=0,outgoing=1),
        m.matrix(p,incoming=0,outgoing=1),rtol=2e-10,atol=2e-13)


def test_new_structures_unchanged_unitarity_hard_gate_and_cut_obligation():
    m=expanded_model()
    assert tree_audit(m,[4.1,4.4,5.2],jmax=6,order=24)['status']=='passed_tested_tree_gate'
    a,_=coupled_partials(m,5.2,jmax=6,order=32)
    assert check_absorptive(a,required_absorptive(a))['status']=='passed_declared_two_body_cut'
    with pytest.raises(GateFailure) as exc:check_absorptive(a,np.zeros_like(a))
    assert exc.value.status=='physical_rejection'
    c=m.contacts[0]
    bad=m.model_copy(update={'contacts':(c.model_copy(update={'proton':HermitianTwoState(diagonal_1=1e8)}),)})
    with pytest.raises(GateFailure) as exc:tree_audit(bad,[5.2],jmax=6,order=24)
    assert exc.value.status=='physical_rejection'
    with pytest.raises(GateFailure) as exc:tree_audit(m,[5.2],jmax=0,order=24)
    assert exc.value.status=='numerical_unresolved'


def test_exact_redundancy_cancellation_and_one_ulp_not_clipped():
    a=ContactTerm(left='T',right='T',pairs=((0,2),(1,3)))
    b=ContactTerm(left='T',right='T',pairs=((0,3),(1,2)))
    assert canonical_tensor(a)[0]==canonical_tensor(b)[0]
    assert canonical_tensor(a)[1]==-canonical_tensor(b)[1]
    make=lambda x:CorrelatedF(masses_GeV=(3,3),contacts=(
        CoupledContact(tensor=a,proton=HermitianTwoState(diagonal_1=1)),
        CoupledContact(tensor=b,proton=HermitianTwoState(diagonal_1=x))))
    assert embed(make(1)).coordinates==()
    assert embed(make(np.nextafter(1.,0.))).coordinates[0].proton.diagonal_1!=0
    trace=ContactTerm(left='T',right='T',pairs=((0,1),(2,3)))
    assert canonical_tensor(trace)==(None,0)


def test_out_of_scope_inputs_and_new_structures_cannot_sneak_into_likelihood():
    with pytest.raises(ValueError):catalog(10)
    with pytest.raises(ValueError):catalog(True)
    with pytest.raises(ValueError):LocalContactCandidate(masses_GeV=(0,3))
    with pytest.raises(ValueError):LocalContactCandidate(masses_GeV=(3,3),coordinates=(ContactCoordinate(generator_id='made-up'),))
    c=embed(expanded_model())
    with pytest.raises(ValueError):c.model_copy(update={'max_dimension':6}).compile()
    with pytest.raises(ValueError):embed(expanded_model(),max_dimension=6)
    with pytest.raises(ValueError):canonical_tensor(added_terms()[0].model_copy(update={'h':2}))
    # Use the registered target mass: rejection must be the new tensor, not an
    # unrelated target-mass mismatch.
    candidate=expanded_model().model_copy(update={'target_mass_GeV':MN_GEV})
    with pytest.raises(UnsupportedAdapter) as exc:NuclearChannel(construction=candidate,mode='transition',delta_keV=200000.)
    assert exc.value.code=='unregistered_tensor'

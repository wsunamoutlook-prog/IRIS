"""Known amplitudes, independent spin reference, constraints and negative cases."""
from types import SimpleNamespace
import numpy as np
import pytest
from dm_discovery.bootstrap_f import (CorrelatedF,CoupledContact,HermitianTwoState,
    FactorizedScalar,PairCut,contact_inventory)
from dm_discovery.amplitude_space import (ContactTerm,ElasticPoint,regular_term,aa_f,chart,
                                         ScalarPole,ContactSpec,contact_matrix,SIGMA)
from dm_discovery.bootstrap_unitarity import (coupled_partials,tree_audit,required_absorptive,
    check_absorptive,forward_phase_space_cut,forward_cut_from_partials,open_states)
from dm_discovery.unitarity_gate import GateFailure
from dm_discovery.amplitude_numerics import PhysicalPole
from benchmarks.bootstrap_reference_20261023 import contact,scalar_born,dispersion_self_energy,spinor,G


def tensor(name):
    pairs=((0,1),) if name in ('VV','AA','VA','AV') else ((0,2),(1,3)) if name=='TT' else ()
    return ContactTerm(left=name[0],right=name[1],pairs=pairs)


def model(name='AA',mass2=3.2):
    return CorrelatedF(masses_GeV=(3.,mass2),target_mass_GeV=1.,reference_GeV=7.,
        contacts=(CoupledContact(tensor=tensor(name),proton=HermitianTwoState(
            diagonal_1=.2,diagonal_2=-.1,transition_real=.3,transition_imag=.07)),))


@pytest.mark.parametrize('name',['SS','SP','PS','PP','VV','AA','VA','AV','TT'])
@pytest.mark.parametrize('incoming,outgoing',[(0,0),(0,1),(1,0)])
def test_weyl_reference_and_correlated_f(name,incoming,outgoing):
    m=model(name);p=m.point(5.2,.23,incoming,outgoing)
    h=m.contacts[0].proton.array()[outgoing,incoming]/m.reference_GeV**2
    expected=h*contact(tensor(name),p)
    got=m.matrix(p,incoming=incoming,outgoing=outgoing)
    np.testing.assert_allclose(got,expected,rtol=2e-10,atol=2e-13)
    result=m.f_vector(p,incoming=incoming,outgoing=outgoing)
    assert result['status']=='ok' and result['relative_error']<2e-8
    np.testing.assert_allclose(chart(p)@result['F'],expected.ravel(),rtol=2e-10,atol=2e-13)


@pytest.mark.parametrize('name',['AA','SP','AV','TT'])
def test_lorentz_transport_and_inverse_channel(name):
    m=model(name);p=m.point(5.2,.13,0,1)
    np.testing.assert_allclose(contact(tensor(name),p,boost=.6),contact(tensor(name),p),rtol=2e-10,atol=2e-12)
    rev=SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,
        s=p.s,t=p.t,vectors=lambda:p.vectors()[[2,3,0,1]])
    np.testing.assert_allclose(m.matrix(rev,incoming=1,outgoing=0),m.matrix(p,incoming=0,outgoing=1).conj().T,
                               rtol=2e-10,atol=2e-13)
    eta=.6;v=p.vectors();boosted=v.copy()
    boosted[:,0]=np.cosh(eta)*v[:,0]+np.sinh(eta)*v[:,3]
    boosted[:,3]=np.sinh(eta)*v[:,0]+np.cosh(eta)*v[:,3]
    frame=SimpleNamespace(m_chi=p.m_chi,m_chi_out=p.m_chi_out,m_target=p.m_target,s=p.s,t=p.t,
                          vectors=lambda:boosted)
    s=np.cosh(eta/2)*np.eye(4)+np.sinh(eta/2)*G[0]@G[3]
    masses=(p.m_chi,p.m_target,p.m_chi_out,p.m_target)
    rotations=[spinor(b,mass).conj().T@G[0]@s@spinor(a,mass)/(2*mass)
               for a,b,mass in zip(v,boosted,masses)]
    initial=np.kron(rotations[0],rotations[1]);final=np.kron(rotations[2],rotations[3])
    transported=final.conj().T@m.matrix(frame,incoming=0,outgoing=1)@initial
    np.testing.assert_allclose(transported,m.matrix(p,incoming=0,outgoing=1),rtol=2e-10,atol=2e-13)


def test_aa_analytic_identity_and_stable_threshold():
    m=model('AA',3.);p=ElasticPoint(m_chi=3,m_target=1,momentum=1,cos_theta=.2)
    got=m.f_vector(p)['F'];expected=aa_f(p,.2/49)
    np.testing.assert_allclose(got,expected,rtol=2e-10,atol=1e-13)
    assert np.count_nonzero(abs(got)>1e-10)==6
    for momentum,z in [(0.,1.),(1e-10,.2),(1.,1.),(1.,-1.)]:
        k=p.model_copy(update={'momentum':momentum,'cos_theta':z})
        assert m.f_vector(k)['F'] is None
        np.testing.assert_allclose(m.matrix(k),.2/49*contact(tensor('AA'),k),rtol=2e-10,atol=2e-13)
        if momentum==0:
            np.testing.assert_allclose(m.matrix(k),-.2/49*12*sum(np.kron(s,s) for s in SIGMA),atol=1e-14)


def test_finite_inventory_and_legacy_matrix_match():
    inventory=contact_inventory()
    assert len(inventory)==714
    p=ElasticPoint(m_chi=3,m_target=1,momentum=1.1,cos_theta=-.35)
    # Every generator is retained, including redundant/zero contractions.
    m=CorrelatedF(masses_GeV=(3,3),target_mass_GeV=1,reference_GeV=5,
       contacts=tuple(CoupledContact(tensor=t,proton=HermitianTwoState(diagonal_1=1.)) for t in inventory))
    assert len(m.contacts)==714
    for t in inventory:
        single=m.model_copy(update={'contacts':(CoupledContact(tensor=t,proton=HermitianTwoState(diagonal_1=1.)),)})
        expected=contact_matrix(ContactSpec(reference_GeV=5,terms=(t,)),p)
        np.testing.assert_allclose(single.matrix(p),expected,rtol=2e-10,atol=2e-13)


def test_dimension_zero_with_dressing_and_epsilon():
    terms=[ContactTerm(left='V',right='A',pairs=((0,1),),s_power=1),
           ContactTerm(left='T',right='T',epsilon=(0,1,2,3)),
           ContactTerm(left='S',right='A',momenta=('q',),pairs=((0,1),))]
    for t in terms:
        m=model().model_copy(update={'contacts':(CoupledContact(tensor=t,proton=HermitianTwoState(diagonal_1=.2)),)})
        p=m.point(5.2,.3)
        np.testing.assert_allclose(regular_term(t,p),contact(t,p),rtol=2e-10,atol=1e-12)
        u=1000.;scaled=m.model_copy(update={'masses_GeV':tuple(v*u for v in m.masses_GeV),
                  'target_mass_GeV':m.target_mass_GeV*u,'reference_GeV':m.reference_GeV*u})
        np.testing.assert_allclose(m.matrix(p),scaled.matrix(scaled.point(5.2*u,.3)),rtol=2e-10,atol=2e-13)


def test_scalar_pole_factorization_reference_and_legacy():
    pole=FactorizedScalar(mass_GeV=10,dark_scalar=HermitianTwoState(diagonal_1=.2,transition_real=.3,transition_imag=.1),
        dark_pseudo=HermitianTwoState(diagonal_1=.4,transition_real=-.2),proton_scalar=.7,proton_pseudo=-.4)
    m=CorrelatedF(masses_GeV=(3,3.2),target_mass_GeV=1,poles=(pole,))
    for i,f in ((0,0),(0,1),(1,0)):
        p=m.point(5.2,.3,i,f)
        assert abs(np.linalg.det(pole.residue('proton',i,f)))<1e-15
        np.testing.assert_allclose(m.matrix(p,incoming=i,outgoing=f),scalar_born(pole,p,'proton',i,f),rtol=2e-10,atol=2e-13)
    p=m.point(5.2,.3)
    np.testing.assert_allclose(m.matrix(p),ScalarPole(mass_GeV=10,chi_scalar=.2,chi_pseudo=.4,
                               target_scalar=.7,target_pseudo=-.4).matrix(p),rtol=2e-10,atol=2e-13)
    with pytest.raises(PhysicalPole):pole.propagator(100.)


@pytest.mark.parametrize('mx,my',[(.4,.7),(.01,3.),(1.,1.)])
def test_declared_pair_loop_independent_dispersion_and_cut(mx,my):
    p=FactorizedScalar(mass_GeV=10,pair_cut=PairCut(mass_x_GeV=mx,mass_y_GeV=my,kappa_GeV=.2))
    loop=p.loop()
    for t in (-1e-6,-.2,-7.):
        np.testing.assert_allclose(loop.self_energy(t).real,dispersion_self_energy(t,mx,my,.2),rtol=2e-7,atol=0)
    for z in (.8,1.,1.1,4.):
        cut=loop.cut_check(z*(mx+my)**2)
        assert cut['twice_imaginary_self_energy']==pytest.approx(cut['phase_space_cut'],rel=2e-10,abs=1e-14)
    np.testing.assert_allclose(loop.self_energy((mx+my)**2).real,
        dispersion_self_energy((mx+my)**2,mx,my,.2),rtol=2e-7,atol=0)


def test_coupled_unitarity_and_independent_phase_space():
    m=model('AA')
    result=tree_audit(m,[4.1,4.4,5.2],jmax=6,order=24)
    assert result['status']=='passed_tested_tree_gate'
    assert result['points'][0]['open_states']==[0]
    a,states=coupled_partials(m,5.2,jmax=6,order=48)
    absorptive=required_absorptive(a)
    assert check_absorptive(a,absorptive)['status']=='passed_declared_two_body_cut'
    phase=forward_phase_space_cut(m,5.2,order=24,azimuths=8)
    wave=forward_cut_from_partials(m,5.2,a,states)
    for i in states:np.testing.assert_allclose(wave[i],phase[i],rtol=2e-7,atol=1e-14)


def test_transition_requires_diagonal_absorption_and_rejects_wrong_cut():
    c=CoupledContact(tensor=tensor('SP'),proton=HermitianTwoState(transition_real=.5,transition_imag=.2))
    m=model().model_copy(update={'contacts':(c,)})
    a,states=coupled_partials(m,5.2,jmax=6,order=32)
    assert np.linalg.norm(a[:,:4,:4])==0
    assert np.linalg.norm(required_absorptive(a)[:,:4,:4])>0
    with pytest.raises(GateFailure) as exc:check_absorptive(a,np.zeros_like(a))
    assert exc.value.status=='physical_rejection'
    with pytest.raises(GateFailure) as exc:check_absorptive(a,np.full_like(a,np.nan))
    assert exc.value.status=='numerical_unresolved'


def test_tree_bound_is_hard_and_truncation_is_numerical():
    m=model()
    c=m.contacts[0].model_copy(update={'proton':HermitianTwoState(diagonal_1=1e6)})
    with pytest.raises(GateFailure) as exc:tree_audit(m.model_copy(update={'contacts':(c,)}),[5.2],jmax=6,order=24)
    assert exc.value.status=='physical_rejection'
    with pytest.raises(GateFailure) as exc:tree_audit(m,[5.2],jmax=0,order=24)
    assert exc.value.status=='numerical_unresolved'


def test_scope_is_explicit_and_invalid_inputs_fail():
    m=model();assert not m.scope()['full_s_matrix_certificate']
    assert not m.scope()['data_scoring_integrated']
    with pytest.raises(ValueError):CorrelatedF(masses_GeV=(0.,3.))
    with pytest.raises(ValueError):CorrelatedF(masses_GeV=(3.,3.),species='Majorana')
    with pytest.raises(ValueError):HermitianTwoState(transition_real=float('nan'))
    with pytest.raises(ValueError):CoupledContact(tensor=tensor('SS').model_copy(update={'h':2}))
    with pytest.raises(ValueError):CorrelatedF(masses_GeV=(3.,3.),contacts=(m.contacts[0],m.contacts[0]))
    with pytest.raises(ValueError):m.matrix(m.point(5.2,.2),nucleon='bad')
    with pytest.raises(ValueError):m.matrix(m.point(5.2,.2,0,1))
    with pytest.raises(ValueError):open_states(m,3.)


def test_loop_dimension_and_independent_nucleon_coefficients():
    pole=FactorizedScalar(mass_GeV=10,dark_scalar=HermitianTwoState(transition_real=.2,transition_imag=.1),
        proton_scalar=.7,neutron_scalar=-.3,pair_cut=PairCut(mass_x_GeV=.01,mass_y_GeV=3,kappa_GeV=.2))
    m=CorrelatedF(masses_GeV=(3,3.2),target_mass_GeV=1,poles=(pole,));p=m.point(5.2,.3,0,1)
    x=m.matrix(p,incoming=0,outgoing=1)
    np.testing.assert_allclose(m.matrix(p,'neutron',0,1),(-.3/.7)*x,rtol=2e-10,atol=1e-14)
    scale=1000.
    cut=PairCut(mass_x_GeV=.01*scale,mass_y_GeV=3*scale,kappa_GeV=.2*scale)
    mp=m.model_copy(update={'masses_GeV':(3*scale,3.2*scale),'target_mass_GeV':scale,
        'poles':(pole.model_copy(update={'mass_GeV':10*scale,'pair_cut':cut}),)})
    np.testing.assert_allclose(mp.matrix(mp.point(5.2*scale,.3,0,1),incoming=0,outgoing=1),x,rtol=2e-10,atol=1e-14)


def test_factorized_pole_coupled_cut_and_residue_constraint():
    pole=FactorizedScalar(mass_GeV=10,dark_scalar=HermitianTwoState(transition_real=.3,transition_imag=.1),
        dark_pseudo=HermitianTwoState(diagonal_1=.4,transition_real=-.2),proton_scalar=.7,proton_pseudo=-.4)
    m=CorrelatedF(masses_GeV=(3,3.2),target_mass_GeV=1,poles=(pole,))
    assert tree_audit(m,[4.4,5.2],jmax=8,order=24)['status']=='passed_tested_tree_gate'
    a,states=coupled_partials(m,5.2,jmax=8,order=48)
    phase=forward_phase_space_cut(m,5.2,order=24,azimuths=8)
    wave=forward_cut_from_partials(m,5.2,a,states)
    for i in states:np.testing.assert_allclose(wave[i],phase[i],rtol=2e-7,atol=1e-14)
    # A full-rank S/P residue cannot be passed as four arbitrary coefficients.
    with pytest.raises(ValueError):FactorizedScalar(mass_GeV=10,residue=((1,0),(0,1)))


def test_zero_or_exactly_cancelled_residue_has_no_pole():
    empty=CorrelatedF(masses_GeV=(3,3),poles=(FactorizedScalar(mass_GeV=10),))
    p=SimpleNamespace(m_chi=3,m_chi_out=3,m_target=empty.target_mass_GeV,s=200,t=100.)
    assert list(empty.pieces(p))==[]
    a=FactorizedScalar(mass_GeV=10,dark_scalar=HermitianTwoState(diagonal_1=.3),proton_scalar=.7)
    b=a.model_copy(update={'proton_scalar':-.7})
    cancelled=empty.model_copy(update={'poles':(a,b)})
    assert list(cancelled.pieces(p))==[]
    # A one-ulp residue is genuinely nonzero, not an approximate zero to clip.
    nonzero=empty.model_copy(update={'poles':(a,b.model_copy(update={'proton_scalar':np.nextafter(-.7,0.)}),)})
    with pytest.raises(PhysicalPole):list(nonzero.pieces(p))
    # Equal masses with distinct loop functions must not cancel.
    different=empty.model_copy(update={'poles':(a,b.model_copy(update={'pair_cut':PairCut(mass_x_GeV=1,mass_y_GeV=2,kappa_GeV=.1)}))})
    with pytest.raises(PhysicalPole):list(different.pieces(p))
    assert list(different.pieces(p,tree=True))==[]

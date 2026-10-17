from types import SimpleNamespace
from pathlib import Path
import numpy as np
import pytest
from dm_discovery.scalar_space import (ScalarSpace,ScalarTerm,ScalarExchange,LABELS,CROSSING,
    regular_matrices,reduction,contact_slots,supports,compile_space,matching_check,nuclear_gate,
    unitarity_check,slash,invariants,rate)
from dm_discovery.f_grammar import Expression
from dm_discovery.amplitude_space import ElasticPoint,GAMMA,G5,spinors,current
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.spin_zero import scalar_chart,ScalarCandidate,ScalarBlock,scalar_recoil_rate
from dm_discovery.physics import MN_GEV
from dm_discovery.f_nuclear import SpinBank
ROOT=Path(__file__).resolve().parents[1]
C=lambda v:Expression(op='constant',value=v)

def card(label='S',delta=0,**kw):
    return ScalarSpace(name='check',mass_GeV=1000,delta_keV=delta,
       species='complex_transition' if delta else 'complex_elastic',terms=(ScalarTerm(direction=label),),**kw)

def point(delta=0):return TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=MN_GEV,sqrt_s=1001.04,cos_theta=.23)

def reverse(p):
    v=p.vectors()
    return SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,s=p.s,t=p.t,vectors=lambda:v[[2,3,0,1]])

@pytest.mark.parametrize('delta',[0,360,-100])
def test_seven_regular_structures_exact_four_coefficient_identity(delta):
    for z in (-1.,-.37,.23,.83,1.):
        p=point(delta).model_copy(update={'cos_theta':z});b=regular_matrices(p,.25);r=reduction(p,.25)
        mapped=scalar_chart(p)@r
        # At collinear points regular DV/DA/DT vanish, while the four-chart
        # expression subtracts O(m^2) terms. Check backward error there; the
        # physical evaluator always uses regular_matrices, never that difference.
        v=p.vectors();no,ni=spinors(v[3],p.m_target),spinors(v[1],p.m_target)
        matrices=((p.m_chi+p.m_chi_out)*np.eye(4),(p.m_chi+p.m_chi_out)*1j*G5,slash(v[0]+v[2]),slash(v[0]+v[2])@G5)
        # Include cancellation inside the individual P/current matrix too.
        absolute_chart=np.column_stack([(abs(no.conj().T@GAMMA[0])@abs(g)@abs(ni)).ravel() for g in matrices])
        scale=np.linalg.norm(absolute_chart@abs(r),axis=0)
        err=np.linalg.norm(b-mapped,axis=0)/np.maximum(scale,1.)
        assert max(err)<2e-12
        if abs(z)<1:
            assert np.linalg.matrix_rank(b/np.linalg.norm(b,axis=0),tol=1e-10)==4

@pytest.mark.parametrize('label',LABELS)
@pytest.mark.parametrize('delta',[0,360,-100])
def test_regular_dimension_hermitian_reverse_and_complex_transitions(label,delta):
    c=card(label,delta,max_dimension=9);p=point(delta);b=regular_matrices(p,.25);v=p.vectors();a=2.
    sp=SimpleNamespace(m_chi=a*p.m_chi,m_chi_out=a*p.m_chi_out,m_target=a*p.m_target,s=a*a*p.s,t=a*a*p.t,vectors=lambda:a*v)
    np.testing.assert_allclose(regular_matrices(sp,.25*a),a*a*b,rtol=3e-11,atol=1e-10)
    np.testing.assert_allclose(c.matrix(reverse(p),inverse=True),c.matrix(p).conj().T,rtol=3e-9,atol=1e-13)
    if delta:
        t=ScalarTerm(direction=label,proton=C(.4),proton_imag=C(.7));c=c.model_copy(update={'terms':(t,)})
        np.testing.assert_allclose(c.matrix(reverse(p),inverse=True),c.matrix(p).conj().T,rtol=3e-9,atol=1e-13)

@pytest.mark.parametrize('label',['S','P','V','A','DV','DA'])
@pytest.mark.parametrize('delta',[0,360,-100])
def test_full_scalar_NR_dictionary_all_four_NR_directions(label,delta):
    c=card(label,delta)
    assert matching_check(c,scaled=True)['maximum_relative_error']<1e-4
    assert matching_check(c)['maximum_relative_error']<.1
    co=compile_space(c)([-.04])[0,:,0]
    if label=='DA':assert co[2]!=0 and np.count_nonzero(co)==1
    if label=='DV':assert co[6]!=0 and np.count_nonzero(co)==1


def test_real_scalar_crossing_is_not_imposing_parity():
    slots=contact_slots(8,real=True)
    assert len(slots)==6
    for slot in slots:
        x=Expression(op='x') if slot['t_power'] else (Expression(op='y') if slot['crossing_power'] else C(1))
        c=ScalarSpace(name='real',species='real_elastic',mass_GeV=1000,terms=(ScalarTerm(direction=slot['direction'],proton=x,neutron=x),))
        p=point();v=p.vectors();cross=v.copy();cross[0]=-v[2];cross[2]=-v[0]
        cp=SimpleNamespace(m_chi=p.m_chi,m_chi_out=p.m_chi,m_target=p.m_target,s=2*p.m_chi**2+2*p.m_target**2-p.s-p.t,t=p.t,vectors=lambda:cross)
        np.testing.assert_allclose(c.matrix(cp),c.matrix(p),rtol=1e-10,atol=1e-12)
    with pytest.raises(ValueError,match='crossing'):ScalarSpace(name='bad',species='real_elastic',mass_GeV=1000,terms=(ScalarTerm(direction='V'),))
    with pytest.raises(ValueError,match='real'):card().model_validate(dict(card().model_dump(),terms=[dict(direction='S',proton_imag=C(1).model_dump())]))


def test_local_grammar_counts_and_blockers_are_explicit():
    assert len(contact_slots(8))==14 # redundant generators; quotient is 12, not 14
    assert len(supports())==15 and supports()[-1]==('S','P','V','A')
    with pytest.raises(ValueError,match='dimension'):card('DT')
    with pytest.raises(NotImplementedError,match='Phi'):nuclear_gate(card('DA'))
    with pytest.raises(NotImplementedError,match='velocity'):nuclear_gate(card('S').model_copy(update={'terms':(ScalarTerm(direction='S',proton=Expression(op='y')),)}))
    with pytest.raises(NotImplementedError,match='velocity'):nuclear_gate(card('DT',max_dimension=9))

@pytest.mark.parametrize('kind',['scalar_t','vector_t','scalar_pair_loop_t','fermion_s','fermion_u'])
def test_declared_poles_dimension_inverse_projection_and_cuts(kind):
    args=dict(kind=kind,mass_GeV=1500. if kind.startswith('fermion') else 1.2,proton=(.7,-.3),neutron=(-.2,.6))
    if kind.startswith('fermion'):args.update(proton_out=(.2,.8),neutron_out=(.3,-.5))
    if kind=='scalar_pair_loop_t':args.update(intermediate_GeV=(.4,.7),kappa_GeV=.2)
    e=ScalarExchange(**args);c=card(delta=300).model_copy(update={'terms':(),'exchanges':(e,)});p=point(300)
    for N in ('proton','neutron'):
        np.testing.assert_allclose(c.matrix(reverse(p),N,inverse=True),c.matrix(p,N).conj().T,rtol=3e-9,atol=1e-13)
        f=c.f_vector(p,N);assert f['relative_error']<1e-10
    if kind=='scalar_pair_loop_t':
        loop=e.loop()
        for z in (0.,.8*loop.threshold,1.2*loop.threshold,3*loop.threshold):
            r=loop.cut_check(z);assert r['twice_imaginary_self_energy']==pytest.approx(r['phase_space_cut'],rel=1e-10,abs=1e-12)
        assert loop.self_energy(-.2).real==pytest.approx(loop.spacelike_dispersion(-.2),rel=1e-9)
    if kind.startswith('fermion'):
        with pytest.raises(NotImplementedError,match='s/u'):nuclear_gate(c)
    else:assert matching_check(c)['maximum_relative_error']<.1


def test_fermion_s_residue_is_physical_spin_sum():
    c=card();M=1001.1;e=ScalarExchange(kind='fermion_s',mass_GeV=M,proton=(.7,.3),proton_out=(.2,-.4),neutron_out=(1.,0.))
    # Evaluate numerator at the pole independently; don't evaluate singular M.
    p=TransitionPoint(m_chi=1000,m_chi_out=1000,m_target=MN_GEV,sqrt_s=M,cos_theta=.31);v=p.vectors();r=v[0]+v[1]
    u=spinors(r,M);completeness=u@u.conj().T@GAMMA[0]
    np.testing.assert_allclose(completeness,slash(r)+M*np.eye(4),rtol=1e-12,atol=1e-10)
    Gi=.7*np.eye(4)+.3j*G5;Go=.2*np.eye(4)-.4j*G5
    ni,no=spinors(v[1],MN_GEV),spinors(v[3],MN_GEV)
    left=no.conj().T@GAMMA[0]@Go@u;right=u.conj().T@GAMMA[0]@Gi@ni
    np.testing.assert_allclose(left@right,current(no,Go@(slash(r)+M*np.eye(4))@Gi,ni),rtol=1e-11,atol=1e-10)
    with pytest.raises(ValueError,match='physical pole'):e.matrix(p,'proton',.25)

def test_diagonal_fermion_pole_cannot_hide_nonhermitian_vertices_in_inverse_card():
    args=dict(kind='fermion_s',mass_GeV=1500.,proton=(.4,.7),neutron=(.2,-.6),
              proton_out=(.4,.7),neutron_out=(.2,-.6))
    e=ScalarExchange(**args)
    c=ScalarSpace(name='diagonal',mass_GeV=1000,exchanges=(e,))
    p=point()
    np.testing.assert_allclose(c.matrix(reverse(p)),c.matrix(p).conj().T,rtol=1e-10,atol=1e-13)
    with pytest.raises(ValueError,match='endpoint'):
        ScalarSpace(name='bad',mass_GeV=1000,exchanges=(e.model_copy(update={'proton_out':(.3,.7)}),))
    with pytest.raises(ValueError,match='nonnegative'):
        ScalarSpace(name='bad',mass_GeV=1000,exchanges=(e.model_copy(update={'dark':-1.}),))


def test_complex_transition_phase_and_all_structure_interference_in_rate():
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');energies=np.linspace(1,700,31)
    c=card('A',350);t=c.terms[0];phase=ScalarTerm(direction='A',proton=C(.6),neutron=C(.6),proton_imag=C(.8),neutron_imag=C(.8))
    np.testing.assert_allclose(rate(c,energies,bank),rate(c.model_copy(update={'terms':(phase,)}),energies,bank),rtol=1e-12,atol=1e-26)
    legacy=ScalarCandidate(name='legacy',mass_GeV=1000,delta_keV=350,blocks=(ScalarBlock(direction='A'),))
    np.testing.assert_allclose(rate(c,energies,bank),scalar_recoil_rate(legacy,energies,bank),rtol=1e-12,atol=1e-26)
    cancelling=c.model_copy(update={'terms':(ScalarTerm(direction='S'),ScalarTerm(direction='V',proton=C(-1),neutron=C(-1)))})
    with pytest.raises(NotImplementedError,match='remainder'):matching_check(cancelling)


def test_scalar_unitarity_checks_complex_inverse_channel():
    c=card('P',350).model_copy(update={'terms':(ScalarTerm(direction='P',proton=C(.3),proton_imag=C(.7)),)})
    u=unitarity_check(c)
    assert len(u['points'])==6 and not u['full_s_matrix_certificate']
    assert max(r['reconstruction'] for r in u['points'])<2e-7


def test_search_all_supports_independent_pn_polynomials_and_complex_phases():
    from dm_discovery.scalar_search import make,bounds,BRANCHES,parameter_count
    rng=np.random.default_rng(71)
    for support in supports():
        for branch in BRANCHES:
            b=np.array(bounds(support,branch));x=rng.uniform(b[:,0],b[:,1]);c=make(support,branch,x)
            assert tuple(t.direction for t in c.terms)==support
            assert parameter_count(support,branch)>0
            assert c.terms[0].proton.polynomial()!=c.terms[0].neutron.polynomial()
            if branch!='elastic':assert c.terms[0].proton_imag.polynomial()
    assert len(supports())*len(BRANCHES)==45


def test_forward_space_bridge_matches_frozen_scalar_reference():
    from dm_discovery.scalar_search import weights
    from dm_discovery.spin_comparison import spin_weights
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');grid=np.arange(1.,701.);accept=np.exp(-grid/300.)
    a=card('P',350);b=ScalarCandidate(name='control',mass_GeV=1000,delta_keV=350,blocks=(ScalarBlock(direction='P'),))
    wa,_=weights(a,bank,grid,accept);wb,_=spin_weights(b,bank,grid,accept)
    np.testing.assert_allclose(wa,wb,rtol=3e-12,atol=1e-30)


@pytest.mark.parametrize('label',LABELS)
def test_two_distinct_real_scalars_crossing_plus_inverse_phase(label):
    parity=CROSSING[label];term=ScalarTerm(direction=label,proton=C(1 if parity==1 else 0),neutron=C(1 if parity==1 else 0),
        proton_imag=C(1 if parity==-1 else 0),neutron_imag=C(1 if parity==-1 else 0))
    c=ScalarSpace(name='real_pair',species='real_transition',mass_GeV=1000,delta_keV=350,max_dimension=9,terms=(term,))
    p=point(350);v=p.vectors();cross=v.copy();cross[0]=-v[2];cross[2]=-v[0]
    cp=SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,s=p.m_chi**2+p.m_chi_out**2+2*p.m_target**2-p.s-p.t,t=p.t,vectors=lambda:cross)
    np.testing.assert_allclose(c.matrix(cp,inverse=True),c.matrix(p),rtol=1e-10,atol=1e-12)
    np.testing.assert_allclose(c.matrix(reverse(p),inverse=True),c.matrix(p).conj().T,rtol=1e-10,atol=1e-12)
    if label!='DT':assert matching_check(c,True)['maximum_relative_error']<1e-4


def test_real_transition_vector_pole_needs_imaginary_flavor_coupling():
    e=ScalarExchange(kind='vector_t',mass_GeV=1.,dark=0.,dark_imag=.7,proton=(.3,.8),neutron=(.2,-.4))
    c=ScalarSpace(name='real_pair_pole',species='real_transition',mass_GeV=1000,delta_keV=350,exchanges=(e,))
    p=point(350)
    np.testing.assert_allclose(c.matrix(reverse(p),inverse=True),c.matrix(p).conj().T,rtol=1e-10,atol=1e-12)
    assert matching_check(c)['maximum_relative_error']<.1
    with pytest.raises(ValueError,match='phase'):ScalarSpace(name='bad',species='real_transition',mass_GeV=1000,delta_keV=350,exchanges=(e.model_copy(update={'dark':1.}),))

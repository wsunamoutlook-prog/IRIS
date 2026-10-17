"""Independent algebra/spin-trace checks, not synthetic data refits."""
from itertools import product
from types import SimpleNamespace
from pathlib import Path
import numpy as np
import pytest
from dm_discovery.spin_one import *
from dm_discovery.amplitude_space import ElasticPoint,SIGMA
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.scalar_space import rate as scalar_rate
from dm_discovery.f_nuclear import SpinBank
from dm_discovery.vector_search import Coordinates

ROOT=Path(__file__).resolve().parents[1]

def card(tensor='Q',direction='A',delta=0):
    return VectorSpace(name='test',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',terms=(VectorTerm(tensor=tensor,direction=direction),))


def test_polarization_norm_transversality_completeness_and_longitudinal():
    for m,v in ((2.,[.3,-.8,1.2]),(1000.,[.001,0,.4]),(.3,[0,0,50])):
        p=np.r_[np.hypot(m,np.linalg.norm(v)),v];e=polarizations(p,m)
        np.testing.assert_allclose(p@np.diag(METRIC)@e,0,atol=2e-12)
        np.testing.assert_allclose(e.T@np.diag(METRIC)@e,-np.eye(3),atol=2e-11)
        np.testing.assert_allclose(e@e.T,-np.diag(METRIC)+np.outer(p,p)/m**2,rtol=1e-12,atol=2e-11)
    with pytest.raises(ValueError):polarizations([1,0,0,0],0)


@pytest.mark.parametrize('delta',[0,.03,-.04])
def test_generic_chart_rank_and_regular_projection(delta):
    p=TransitionPoint(m_chi=3,m_chi_out=3+delta,m_target=.939,sqrt_s=4.9,cos_theta=.31)
    A=chart(p);assert np.linalg.matrix_rank(A)==36
    c=card();f=c.f_vector(p);assert f['relative_error']<1e-12
    for z in (-1.,1.):
        edge=p.model_copy(update={'cos_theta':z})
        assert c.f_vector(edge)['F'] is None
        assert np.isfinite(c.matrix(edge)).all()


@pytest.mark.parametrize('tensor,direction,delta',list(product('IRQ','SPVA',(0,350,-100))))
def test_exact_full_spin_inverse_and_nr_limit(tensor,direction,delta):
    c=card(tensor,direction,delta)
    p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=MN_GEV,sqrt_s=1001.,cos_theta=.31)
    np.testing.assert_allclose(c.matrix(reverse_point(p),inverse=True),c.matrix(p).conj().T,rtol=1e-11,atol=1e-14)
    assert matching_check(c)['maximum_relative_error']<.1
    assert matching_check(c,True)['maximum_relative_error']<1e-4


def test_regular_grammar_has_full_generic_rank_without_chart_inverse():
    p=ElasticPoint(m_chi=3,m_target=.939,momentum=.8,cos_theta=.3)
    # Incrementally retain independent columns. This is a rank certificate at
    # one generic point, explicitly NOT a minimal local-module proof.
    columns=[]
    for term in contact_generators():
        M=term.matrix(p,.25).ravel();norm=np.linalg.norm(M)
        if norm<1e-12:continue
        A=np.column_stack(columns+[M/norm])
        if np.linalg.matrix_rank(A,tol=1e-9)>len(columns):columns.append(M/norm)
        if len(columns)==36:break
    assert len(columns)==36
    for t in list(contact_generators(6))[::3]:
        np.testing.assert_allclose(t.matrix(reverse_point(p),.25),t.matrix(p,.25).conj().T,rtol=1e-11,atol=1e-10)


def test_unit_rescaling_for_all_regular_tensors():
    c=card('Q','P');p=TransitionPoint(m_chi=1000,m_chi_out=1000,m_target=MN_GEV,sqrt_s=1001.,cos_theta=.31)
    scale=7.;pp=SimpleNamespace(m_chi=p.m_chi*scale,m_chi_out=p.m_chi_out*scale,m_target=p.m_target*scale,s=p.s*scale**2,t=p.t*scale**2,vectors=lambda:p.vectors()*scale)
    cc=c.model_copy(update={'reference_GeV':c.reference_GeV*scale,'coefficient_GeV_minus2':c.coefficient_GeV_minus2/scale**2})
    np.testing.assert_allclose(cc.matrix(pp),c.matrix(p),rtol=1e-12,atol=1e-14)


def test_response_against_independent_six_by_six_spin_sum():
    rng=np.random.default_rng(20261017);q=np.array([.03,.11,.3,.45]);v=.0013
    c=np.zeros((len(q),3,15,2),complex)
    c[:,:,[0,6,9],0]=rng.normal(size=(len(q),3,3))+1j*rng.normal(size=(len(q),3,3))
    # Free proton: M and Sigma'' equal, Sigma' twice as large in AFH convention.
    W=np.zeros((len(q),8,2,2));W[:,0]=W[:,1]=2/(16*np.pi);W[:,2]=4/(16*np.pi)
    a0,a1=response(c,q,W,.5,.25)
    for i,qq in enumerate(q):
        D=nr_factors(qq,.25);M=np.zeros((6,6),complex)
        for a in range(3):
            N=c[i,a,0,0]*np.eye(2)+c[i,a,6,0]*v*SIGMA[0]/2+c[i,a,9,0]*1j*qq/MN_GEV*SIGMA[2]/2
            M+=np.kron(D[a],N)
        np.testing.assert_allclose(a0[i]+a1[i]*v*v,np.sum(abs(M)**2)/6,rtol=3e-14)


def test_quadrupole_interference_and_normalization():
    q=np.array([.03,.2,.45]);x=(q/.25)**2;c=np.zeros((3,3,15,2),complex)
    # Traceless Q - x I/3 gives 2*x^2/9, not x^2/3 or zero.
    c[:,2,0,0]=1;c[:,0,0,0]=-x/3
    W=np.zeros((3,8,2,2));W[:,0]=1/(16*np.pi)
    a,_=response(c,q,W,0,.25)
    np.testing.assert_allclose(a,2*x*x/9,rtol=2e-14)


def test_scalar_identity_equivalence_and_q4_density_spectrum():
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');e=np.array([2.,40.,200.,400.,650.])
    for delta in (0,350,-100):
        v=card('I','A',delta);s=ScalarSpace(**v.model_dump(exclude={'terms'}),terms=(ScalarTerm(direction='A'),))
        np.testing.assert_allclose(rate(v,e,bank),scalar_rate(s,e,bank),rtol=3e-14,atol=1e-40)
    # Q/I factor depends on isotope q: compare one isotope spin sums above,
    # not a false single effective xenon mass scaling of the full spectrum.


@pytest.mark.parametrize('delta',[0,350,-100])
def test_partial_wave_complex_transition_and_longitudinal(delta):
    c=card('R','A',delta)
    if delta:c=c.model_copy(update={'terms':(VectorTerm(tensor='R',direction='A',proton_imag=ONE,neutron_imag=Expression(op='constant',value=-.3)),VectorTerm(tensor='Q',direction='P'))})
    w=unitarity_check(c)
    assert max(r['reconstruction'] for r in w['points'])<2e-7
    assert not w['full_s_matrix_certificate']


def test_unsupported_physics_and_derivative_order_do_not_pass():
    with pytest.raises(ValueError):VectorSpace(**card().model_dump(exclude={'terms'}),terms=(VectorTerm(tensor='Q',direction='A',proton=Expression(op='x')),))
    with pytest.raises(ValueError):VectorSpace(**card().model_dump(exclude={'species'}),species='real_elastic')
    t=next(contact_generators());c=card().model_copy(update={'terms':(VectorTerm(contact=t),)})
    with pytest.raises(NotImplementedError):compile_space_vector(c)
    c=card('I','S').model_copy(update={'terms':(VectorTerm(proton=Expression(op='y')), )})
    with pytest.raises(NotImplementedError):compile_space_vector(c)
    for branch in ('elastic','endothermic','exothermic'):
        co=Coordinates(branch)
        for i in range(12):assert co.make(co.seed(i)).terms[0].tensor==co.labels[i][0]

"""Transverse spin-one currents and irreducible-rank interference."""
import numpy as np
import pytest
from dm_discovery.spin_one import *
from dm_discovery.complete_nuclear import response as standard
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.f_nuclear import SpinBank
from dm_discovery.vector_search import Coordinates

@pytest.mark.parametrize('tensor,delta',[(a,d) for a in ('JA','JV') for d in (0,350,-100)])
def test_vector_current_exact_inverse_matching_and_partial_waves(tensor,delta):
    t=VectorTerm(tensor=tensor,proton_imag=ONE if delta else ZERO)
    c=VectorSpace(name='current',mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',terms=(t,))
    p=TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=MN_GEV,sqrt_s=1001.,cos_theta=.3)
    np.testing.assert_allclose(c.matrix(reverse_point(p),inverse=True),c.matrix(p).conj().T,rtol=1e-10,atol=1e-13)
    assert matching_check(c)['maximum_relative_error']<.1
    assert matching_check(c,True)['maximum_relative_error']<1e-4
    assert max(x['reconstruction'] for x in unitarity_check(c)['points'])<2e-7
    assert t.operator_dimension==6


def free_response():
    q=np.array([.03,.1,.3,.45]);W=np.zeros((4,8,2,2))
    W[:,0]=W[:,1]=2/(16*np.pi);W[:,2]=4/(16*np.pi)
    return q,W


def test_all_standard_spin_one_operators_against_explicit_spin_sum():
    rng=np.random.default_rng(241017);q,W=free_response()
    c=rng.normal(size=(4,15,2))+1j*rng.normal(size=(4,15,2));c[:,:,1]=0;c[:,1]=0
    a,b=standard(c,q,W,.5,dm_spin=1)
    for i,qq in enumerate(q):
        v=.0013;M=sum(c[i,j-1,0]*mat for j,mat in nr_spin_matrices([0,0,qq],[v,0,0]).items())
        np.testing.assert_allclose(a[i]+v*v*b[i],np.sum(abs(M)**2)/6,rtol=2e-13)


def test_R_interferes_with_transverse_spin_current_before_trace():
    rng=np.random.default_rng(941017);q,W=free_response();c=np.zeros((4,4,15,2),complex)
    c[:,:3,[0,6,9],0]=rng.normal(size=(4,3,3))+1j*rng.normal(size=(4,3,3))
    c[:,3,[3,7,8,10],0]=rng.normal(size=(4,4))+1j*rng.normal(size=(4,4))
    a,b=response(c,q,W,.5,.25)
    for i,qq in enumerate(q):
        v=.0013;D=nr_factors(qq,.25)
        M=sum(np.kron(D[j],nr_matrix(c[i,j,:,0],qq,v)) for j in range(3))
        M+=sum(c[i,3,j-1,0]*mat for j,mat in nr_spin_matrices([0,0,qq],[v,0,0]).items())
        np.testing.assert_allclose(a[i]+v*v*b[i],np.sum(abs(M)**2)/6,rtol=2e-13)


def test_irreducible_response_reproduces_prior_factor_response():
    rng=np.random.default_rng(123);q,W=free_response();c=np.zeros((4,3,15,2),complex)
    c[:,:,[0,6,9],:]=rng.normal(size=(4,3,3,2))+1j*rng.normal(size=(4,3,3,2))
    new=response(c,q,W,.5,.25);old=factor_response(c,q,W,.5,.25)
    np.testing.assert_allclose(new,old,rtol=3e-13)


def test_new_current_coordinates_and_dimension_gate():
    for branch in ('elastic','endothermic','exothermic'):
        co=Coordinates(branch)
        for i in (12,13):assert co.make(co.seed(i)).terms[0].tensor in ('JA','JV')
    with pytest.raises(ValueError):VectorTerm(tensor='JA',direction='P')
    with pytest.raises(ValueError):VectorSpace(name='over_order',mass_GeV=1000,terms=(VectorTerm(tensor='JA',proton=Expression(op='power',power=2,args=(Expression(op='x'),))),))


def test_forward_audit_reports_new_standard_currents():
    from pathlib import Path
    bank=SpinBank(Path(__file__).resolve().parents[1]/'benchmarks/f_spin_bank_20261013')
    c=VectorSpace(name='mixed',mass_GeV=1000,terms=(VectorTerm(tensor='JA'),VectorTerm(tensor='JV'),VectorTerm(tensor='R',direction='P'),VectorTerm(tensor='Q')))
    r,a=rate(c,np.array([10.,150.,246.]),bank,True)
    assert a['standard_spin_current_operators']==[4,6,8,9]
    assert a['quadrupole_present'] and np.isfinite(r).all()

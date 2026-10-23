from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
from dm_discovery.spin_zero import (ScalarCandidate,ScalarBlock,scalar_chart,compile_scalar,
    scalar_matching_audit,scalar_unitarity,scalar_recoil_rate,wigner_half)
from dm_discovery.amplitude_space import ElasticPoint,GAMMA,G5,METRIC
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.f_grammar import Expression,FCandidate,FBlock
from dm_discovery.f_nuclear import SpinBank,recoil_rate
from dm_discovery.f_matching import compile_nr
from dm_discovery.spin_comparison import make_candidate,energy_knots,spin_weights,complexity_cost

ROOT=Path(__file__).resolve().parents[1]
def card(label,delta=0):return ScalarCandidate(name='test',mass_GeV=1000,delta_keV=delta,blocks=(ScalarBlock(direction=label),))
def point(delta=0):return TransitionPoint(m_chi=1000,m_chi_out=1000+delta*1e-6,m_target=.93891875434,sqrt_s=1001.04,cos_theta=.23)
def slash(p):return np.einsum('m,mij->ij',METRIC*p,GAMMA)

@pytest.mark.parametrize('label',list('SPVA'))
@pytest.mark.parametrize('delta',[0,360,-100])
def test_scalar_full_spin_independent_dirac_trace(label,delta):
    c=card(label,delta);p=point(delta);v=p.vectors();mass_sum=p.m_chi+p.m_chi_out
    mats=[mass_sum*np.eye(4),mass_sum*1j*G5,slash(v[0]+v[2]),slash(v[0]+v[2])@G5]
    g=mats['SPVA'.index(label)];bar=GAMMA[0]@g.conj().T@GAMMA[0]
    ref=np.trace((slash(v[3])+p.m_target*np.eye(4))@g@(slash(v[1])+p.m_target*np.eye(4))@bar).real/2*c.coefficient_GeV_minus2**2
    got=np.sum(abs(c.matrix(p))**2)/2
    assert got==pytest.approx(ref,rel=1e-10)
    rev=SimpleNamespace(m_chi=p.m_chi_out,m_chi_out=p.m_chi,m_target=p.m_target,s=p.s,t=p.t,vectors=lambda:v[[2,3,0,1]])
    np.testing.assert_allclose(c.matrix(rev),c.matrix(p).conj().T,rtol=1e-10,atol=1e-16)

def test_scalar_generic_rank_and_regular_forward():
    p=point(360);b=scalar_chart(p);bn=b/np.linalg.norm(b,axis=0)
    assert np.linalg.matrix_rank(bn,tol=1e-10)==4
    for z in (-1,1):assert np.isfinite(scalar_chart(p.model_copy(update={'cos_theta':z}))).all()
    threshold=ElasticPoint(m_chi=1000,m_target=1,momentum=0,cos_theta=1)
    assert np.linalg.matrix_rank(scalar_chart(threshold))==1

@pytest.mark.parametrize('label',list('SPVA'))
def test_scalar_mass_dimension_and_closed_scalar_trace(label):
    p=point(100);c=card(label,100);v=p.vectors()
    scaled=SimpleNamespace(m_chi=2*p.m_chi,m_chi_out=2*p.m_chi_out,m_target=2*p.m_target,s=4*p.s,t=4*p.t,vectors=lambda:2*v)
    c2=c.model_copy(update={'mass_GeV':2000,'delta_keV':200,'reference_GeV':.5,'coefficient_GeV_minus2':c.coefficient_GeV_minus2/4})
    np.testing.assert_allclose(scalar_chart(scaled),4*scalar_chart(p),rtol=1e-10,atol=1e-10)
    np.testing.assert_allclose(c2.matrix(scaled),c.matrix(p),rtol=1e-10,atol=1e-14)
    if label in ('S','P'):
        ref=(p.m_chi+p.m_chi_out)**2*((4*p.m_target**2-p.t) if label=='S' else -p.t)*c.coefficient_GeV_minus2**2
        assert np.sum(abs(c.matrix(p))**2)/2==pytest.approx(ref,rel=1e-10)

@pytest.mark.parametrize('label',list('SPVA'))
@pytest.mark.parametrize('delta',[0,360,-100])
def test_scalar_analytic_nr_vs_exact_transition(label,delta):
    c=card(label,delta)
    assert scalar_matching_audit(c,scaled=True)['maximum_relative_error']<1e-4
    assert scalar_matching_audit(c)['maximum_relative_error']<.1
    if label=='A' and delta:
        co=compile_scalar(c)([-.04])[0,:,0]
        assert co[9]==pytest.approx(2j*delta*1e-6*.93891875434/.04*c.coefficient_GeV_minus2)

def test_scalar_cancellation_and_s_current_do_not_get_score():
    minus=Expression(op='constant',value=-1)
    c=card('S').model_copy(update={'blocks':(ScalarBlock(direction='S'),ScalarBlock(direction='V',proton=minus,neutron=minus))})
    with pytest.raises(NotImplementedError,match='remainder'):scalar_matching_audit(c)
    c=card('S').model_copy(update={'blocks':(ScalarBlock(direction='S',proton=Expression(op='y')), )})
    with pytest.raises(NotImplementedError,match='s-dependent'):compile_scalar(c)

@pytest.mark.parametrize('delta',[0,360,-100])
def test_half_integer_unitarity_reconstruction_and_normalization(delta):
    c=card('A',delta);r=scalar_unitarity(c)
    assert all(x['reconstruction_relative_error']<2e-7 and x['hermiticity_relative_error']<2e-8 for x in r['points'])
    theta=.73
    assert wigner_half(.5,.5,.5,theta)==pytest.approx(np.cos(theta/2))
    assert abs(wigner_half(.5,.5,-.5,theta))==pytest.approx(np.sin(theta/2))

@pytest.mark.parametrize('label,index',[('S',0),('P',1),('V',2),('A',3)])
@pytest.mark.parametrize('delta',[0,360,-100])
def test_scalar_spin_average_gives_same_density_current_rate(label,index,delta):
    c=card(label,delta);f=FCandidate(name='control',mass_GeV=c.mass_GeV,delta_keV=delta,
        coefficient_GeV_minus2=c.coefficient_GeV_minus2,blocks=(FBlock(direction=index),))
    co=compile_scalar(c)([-.01,-.05]);cf=compile_nr(f)[0]([-.01,-.05])
    np.testing.assert_allclose(co,cf,rtol=1e-7,atol=1e-14)
    b=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');e=np.linspace(1,700,101)
    np.testing.assert_allclose(scalar_recoil_rate(c,e,b),recoil_rate(f,e,b),rtol=2e-7,atol=1e-28)

def test_equal_policy_and_endpoint_quadrature():
    x=[3.,360.,-1.,.2,.5]
    for spin in (0,.5):
        c=make_candidate(spin,'mixed',x)
        assert c.mass_GeV==1000 and c.delta_keV==360
        b=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');grid=np.arange(1.,701.);accept=np.ones(700)
        w,a=spin_weights(c,b,grid,accept)
        assert min(w)>=0 and sum(w)>0 and a['quadrature']['history'][-1]['relative_l1']<1e-5
        assert len(energy_knots(c,grid))>len(grid)
    assert complexity_cost('mixed')==.6

def test_scalar_boost_invariant_spin_sum():
    p=point(360);c=card('A',360);v=p.vectors();beta=.23;gamma=1/np.sqrt(1-beta**2)
    boosted=v.copy();boosted[:,0]=gamma*(v[:,0]-beta*v[:,1]);boosted[:,1]=gamma*(v[:,1]-beta*v[:,0])
    bp=SimpleNamespace(m_chi=p.m_chi,m_chi_out=p.m_chi_out,m_target=p.m_target,s=p.s,t=p.t,vectors=lambda:boosted)
    assert np.sum(abs(c.matrix(p))**2)==pytest.approx(np.sum(abs(c.matrix(bp))**2),rel=1e-10)

def test_null_toy_identity_does_not_relabel_real_observations():
    from dm_discovery.spin_comparison import FrozenExperiment
    from dm_discovery.lz_ec_measured import LogTensor
    with np.load(ROOT/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:t=LogTensor.from_coefficients(z['coefficients'],2)
    f=FrozenExperiment(ROOT);e=f.make(t);toy=f.make(t,counts=np.zeros_like(e.counts))
    assert toy.spec.inference_tier=='synthetic_test' and toy.spec.observations_kind=='synthetic'
    assert e.spec.observations_kind=='real' and e.dataset_hash!=toy.dataset_hash
    assert all(s.event_sample_id.startswith('synthetic-spin-pilot/') for s in toy.spec.samples)
    assert f.spec.samples[0].counts==e.spec.samples[0].counts
    assert sum(e.counts)==1859 and sum(toy.counts)==0

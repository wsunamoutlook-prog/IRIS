from pathlib import Path
import numpy as np
import pytest
from scipy.integrate import quad
from scipy.special import eval_legendre
from dm_discovery.neutron_elastic import (Elastic,load_natural,ABUNDANCE,
    interpolate,endf_float,response_weights,MN_MEV)
from dm_discovery.sm_alternatives import SMAlternativesLikelihood
from dm_discovery.experiment_likelihood import ExperimentSpec
from test_lz_ec_measured import fixture

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/sm_alternatives_20261015'

def test_endf_numbers_interpolation_and_no_extrapolation():
    assert endf_float(' 1.23456-10')==1.23456e-10
    assert endf_float('         23')==23
    x=np.array([1.,4.]);y=np.array([2.,8.])
    assert float(interpolate(2.,x,y,np.array([[2,5]])))==pytest.approx(4.)
    assert float(interpolate(2.,x,y,np.array([[2,3]])))==pytest.approx(5.)
    with pytest.raises(ValueError):interpolate(5.,x,y,np.array([[2,2]]))

@pytest.mark.parametrize('A',list(ABUNDANCE))
def test_angular_normalization_positivity_and_cross_section(A):
    e=Elastic.read(DATA/f'Xe{A}_endfb8.endf')
    # Independent scalar Legendre sum integrated adaptively, not production legval.
    for k in (.5,3.17,8.,14.,20.):
        c=e.angular_coefficients(k)
        integral=quad(lambda mu:sum(z*eval_legendre(l,mu) for l,z in enumerate(c)),-1,1,
                      epsabs=1e-11,epsrel=1e-11)[0]
        assert integral==pytest.approx(1.,abs=1e-11)
        assert e.angular_minimum(k)>0
        maximum=e.endpoint(k)
        total=quad(lambda t:float(e.differential(k,np.array(t))),0,maximum,
                   epsabs=1e-10,epsrel=1e-10)[0]
        assert total==pytest.approx(e.sigma(k),rel=1e-10)
        assert e.differential(k,np.array([maximum*1.001]))[0]==0
    with pytest.raises(ValueError):e.sigma(.49)
    with pytest.raises(ValueError):e.sigma(20.01)

def test_two_body_endpoint_from_invariant_and_low_energy_limit():
    e=Elastic.read(DATA/'Xe131_endfb8.endf');k=14.;m=e.awr*MN_MEV
    s=(MN_MEV+m)**2+2*m*k
    pcm2=((s-(m+MN_MEV)**2)*(s-(m-MN_MEV)**2))/(4*s)
    assert e.endpoint(k)==pytest.approx(2*pcm2/m*1e3,rel=1e-12)
    assert e.endpoint(.5)/e.endpoint(.5,False)==pytest.approx(1.,abs=3e-4)

def test_response_hat_integrals_and_natural_abundance():
    es=load_natural(DATA);grid=np.linspace(1,700,45);k=10.
    w=response_weights(es,k,grid,20)
    # Independent smooth detector response, exact for the linear interpolation.
    f=1+grid/700
    ref=sum(ABUNDANCE[e.A]*quad(lambda t:float(e.differential(k,np.array(t)))*(1+t/700),
         grid[0],min(grid[-1],e.endpoint(k)),epsabs=1e-10,epsrel=1e-10)[0] for e in es)
    assert sum(ABUNDANCE.values())==pytest.approx(1.,abs=1e-12)
    assert w@f==pytest.approx(ref,rel=1e-10)
    assert np.all(w>=0)

def sm_fixture(rate=None):
    old=fixture();d=old.spec.model_dump(mode='json')
    for name,value,upper in [('neutron_total',.2,200),('lambda_PN',.05,1),('lambda_DN',.87,1),('atmospheric_NR',1.,100)]:
        d['parameters'].append(dict(name=name,lower=0.,upper=upper,initial=value,
                                   role='tagging' if name.startswith('lambda') else 'background'))
    d['components'].append(dict(name='neutron',normalization='neutron_total',
        expected_counts={s:[.3,.7] for s in ('science','prompt','delayed')},source='synthetic',
        fractions=dict(science=dict(offset=1.,coefficients={'lambda_PN':-1.,'lambda_DN':-1.}),
                       prompt=dict(offset=0.,coefficients={'lambda_PN':1.}),
                       delayed=dict(offset=0.,coefficients={'lambda_DN':1.}))))
    d['components'].append(dict(name='atmospheric_NR',normalization='atmospheric_NR',
        expected_counts={s:[.03,.07] for s in ('science','prompt','delayed')},source='synthetic'))
    tensors=[z['tensor'] for z in old.bank['lines']['I125'][:2]]
    return SMAlternativesLikelihood(ExperimentSpec.model_validate(d),old.bank,old.inputs,old.config,'test_signal',
        atmospheric_tensors=tensors,raw_science_yields=[.1,.1],free_bands=True,
        neutron_tensors=tensors,neutron_labels=['one','two'],neutron_science_constraint=rate)

@pytest.mark.parametrize('rate',[None,(.02,.02)])
def test_neutron_mixture_joint_gradient_and_partition(rate):
    e=sm_fixture(rate);x=e.initial.copy();x[e.index['gain1_z']]=.23
    val,g,mu,aux=e._compute(x)
    for j,name in enumerate(e.names):
        h=1e-5;xp=x.copy();xm=x.copy();xp[j]+=h;xm[j]-=h
        num=(e._compute(xp)[0]-e._compute(xm)[0])/(2*h)
        assert g[j]==pytest.approx(num,rel=2e-4,abs=2e-4),name
    _,_,comp=e.prediction(x)
    assert 'neutron' not in comp
    assert np.allclose(sum(comp.values()),mu)
    for n in e.neutron_names:
        assert comp[n].sum()==pytest.approx(x[e.index[n]])
        assert comp[n][:2].sum()==pytest.approx(.08*x[e.index[n]])
    assert g[e.index['neutron_total']]==pytest.approx(0.,abs=1e-12)

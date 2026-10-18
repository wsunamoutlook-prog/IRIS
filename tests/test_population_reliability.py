from pathlib import Path
import itertools
import math
import numpy as np
import mpmath as mp
import pytest
from dm_discovery.f_grammar import Expression, FCandidate, FBlock
from dm_discovery.amplitude_numerics import NumericalAmplitudeError
from dm_discovery.incoming_population import IncomingPopulation, population_audit, higgsino_radiative_decay
from dm_discovery.known_models import higgsino_transition, portal_benchmarks

C=lambda v:Expression(op='constant',value=v)
X=Expression(op='x')
def add(*x):return Expression(op='add',args=x)
def mul(*x):return Expression(op='multiply',args=x)
def decay(**kw):return IncomingPopulation(mode='source_free_two_state',incoming_mass_fraction=None,**kw)


@pytest.mark.parametrize('order',list(itertools.permutations([1e16,1.,-1e16])))
def test_internal_cancellation_exact(order):
    e=add(*(C(v) for v in order))
    assert e.polynomial()=={(0,0):1.}
    assert e.evaluate(np.array([0.,2.])).tolist()==[1.,1.]


def test_coefficient_overflow_then_cancellation():
    big=mul(C(1e200),C(1e200))
    e=add(big,mul(C(-1),big),C(3))
    assert e.evaluate(0)==3
    assert e.polynomial()=={(0,0):3}


def test_near_root_independent_high_precision():
    e=add(Expression(op='power',args=(X,),power=2),mul(C(-2),X),C(1))
    with mp.workdps(100):
        for x in (1.,np.nextafter(1.,2.),1+1e-10,2.):
            ref=float((mp.mpf(float(x))-1)**2)
            assert e.evaluate(x)==pytest.approx(ref,rel=1e-12,abs=0)
    np.testing.assert_allclose(e.evaluate(np.array([1.,1+1e-8])),[0,(float(1+1e-8)-1)**2],rtol=1e-12)


def test_nonzero_underflow_and_overflow_refused():
    for e in (mul(C(1e-300),C(1e-300)),mul(C(1e300),C(1e300))):
        with pytest.raises(NumericalAmplitudeError):e.evaluate(0)
        with pytest.raises(NumericalAmplitudeError):e.polynomial()
    with pytest.raises(NumericalAmplitudeError):X.evaluate(float('inf'))


def test_subnormal_nonzero_is_not_automatically_precise():
    e=mul(C(1e-320),C(1.1))
    with pytest.raises(NumericalAmplitudeError,match='Subnormal'):e.evaluate(1.)
    assert C(1e-320).evaluate(0.)==1e-320  # exactly specified stored input


@pytest.mark.parametrize('scale',[1e-80,1,1e80])
def test_scale_and_exact_identity(scale):
    e=mul(C(scale),add(mul(X,X),mul(C(-1),Expression(op='power',args=(X,),power=2)),C(1)))
    assert e.evaluate(.4)==scale


@pytest.mark.parametrize('m',[500.,1080.,1100.,5000.])
def test_higgsino_loop_independent_parameter_integral(m):
    with mp.workdps(70):
        r=(mp.mpf('80.379')/m)**2
        integral=mp.quad(lambda u:1/(1+(4/r-1)*u*u),[0,.01,.1,1])
        ref=1+(1-r)*mp.log(r)/2+(r-3)*integral
        out=higgsino_radiative_decay(m,350)
        assert out['loop_function']==pytest.approx(float(ref),rel=1e-10)
    assert higgsino_radiative_decay(m,175)['lifetime_seconds']==pytest.approx(out['lifetime_seconds']*8)


def test_published_rounded_decay_normalization():
    assert higgsino_radiative_decay(1100,350)['ctau_km']==pytest.approx(8000,rel=.2)


@pytest.mark.parametrize('time',[0.,1e-15,1.,1e20])
def test_number_conservation_mass_weighting_and_inverse(time):
    pop=decay(age_seconds=time,lifetime_seconds=2.,total_mass_fraction=.7,initial_excited_number_fraction=.8)
    up=higgsino_transition().model_copy(update={'population':pop})
    down=higgsino_transition(mass_GeV=1080.00035,delta_keV=-350).model_copy(update={'population':pop})
    a,b=population_audit(up),population_audit(down)
    assert a['ground_number_fraction']+a['excited_number_fraction']==pytest.approx(1.)
    assert a['incoming_mass_fraction']+b['incoming_mass_fraction']==pytest.approx(.7)
    assert b['excited_number_fraction']==pytest.approx(.8*math.exp(-time/2))


def test_higgsino_depletion_not_free_rescaling():
    p=decay(age_seconds=4.35e17,decay_model='pure_higgsino_W_loop')
    c=higgsino_transition(delta_keV=-350).model_copy(update={'population':p})
    a=population_audit(c)
    assert a['status']=='below_float_range' and a['log_incoming_mass_fraction'] < -1e18
    assert a['fixed_particle_normalization']
    c=c.model_copy(update={'species':'Dirac'})
    with pytest.raises(NotImplementedError,match='registered'):population_audit(c)


def test_population_schema_rejects_ambiguous_inputs():
    for kw in ({'lifetime_seconds':1},{'age_seconds':1},{'total_mass_fraction':.5}):
        with pytest.raises(ValueError):IncomingPopulation(**kw)
    with pytest.raises(ValueError):decay(lifetime_seconds=1,decay_model='pure_higgsino_W_loop')
    with pytest.raises(ValueError):IncomingPopulation(incoming_mass_fraction=1.1)


@pytest.mark.parametrize('index',[0,1,2])
def test_population_enters_all_spin_rates_exactly_once(index):
    from dm_discovery.f_nuclear import SpinBank,recoil_rate
    from dm_discovery.scalar_space import rate as sr
    from dm_discovery.spin_one import rate as vr
    root=Path(__file__).resolve().parents[1]
    bank=SpinBank(root/'benchmarks/f_spin_bank_20261013')
    c=portal_benchmarks()[index];fun=(sr,recoil_rate,vr)[index];e=np.array([2.,100.,248.])
    before=fun(c,e,bank);cc=c.model_copy(update={'population':IncomingPopulation(incoming_mass_fraction=.2)})
    after=fun(cc,e,bank)
    np.testing.assert_allclose(after,.2*before,rtol=1e-12)
    # Population changes rates, never the invariant amplitude.
    from dm_discovery.amplitude_space import ElasticPoint
    p=ElasticPoint(m_chi=1000.,m_target=.93891875434,momentum=.2,cos_theta=.3)
    np.testing.assert_array_equal(c.matrix(p),cc.matrix(p))


def test_complexity_cannot_hide_canonical_constant():
    a=FCandidate(name='a',blocks=(FBlock(direction=0,proton=add(C(1e16),C(1),C(-1e16))),))
    b=FCandidate(name='b',blocks=(FBlock(direction=0),))
    assert a.complexity()==b.complexity()


def test_depleted_named_model_receives_no_reward(tmp_path):
    # Population gate runs before theory, nuclear physics or any fit/API call.
    from dm_discovery.f_lz_latest import LatestFEvaluator
    e=object.__new__(LatestFEvaluator);e.contract={'inference_tier':'approximate_recast'}
    c=higgsino_transition(delta_keV=-350).model_copy(update={'population':decay(age_seconds=4.35e17,decay_model='pure_higgsino_W_loop')})
    result=e.evaluate(c,tmp_path/'depleted')
    assert result['status']=='population_unavailable' and result['reward'] is None


def test_incoherent_signal_sum_and_nuisance_derivative():
    from dm_discovery.lz_ec_measured import LogTensor,normalized
    from dm_discovery.incoherent_signal import IncoherentSignalBank
    z=4*np.cos(np.pi*np.arange(7)/6)
    arrays=[np.array([[[a*x+b*y,-a*x+b*y] for y in z] for x in z]) for a,b in ((.8,.4),(-.3,.2))]
    ts=[LogTensor(a,2) for a in arrays]
    base=LogTensor(np.stack([arrays[0],arrays[1]],axis=2),2)
    mix=IncoherentSignalBank(base,1,ts,[2.,3.]);point=np.array([.21,-.37])
    v,dv=mix.evaluate(point);expected=sum(w*normalized(*t.evaluate(point))[0] for w,t in zip((.4,.6),ts))
    np.testing.assert_allclose(v[1],expected,rtol=1e-13)
    np.testing.assert_array_equal(v[0],base.evaluate(point)[0][0])
    for axis in range(2):
        h=np.eye(2)[axis]*1e-5
        np.testing.assert_allclose(dv[axis],(mix.evaluate(point+h)[0]-mix.evaluate(point-h)[0])/2e-5,rtol=1e-8,atol=1e-10)

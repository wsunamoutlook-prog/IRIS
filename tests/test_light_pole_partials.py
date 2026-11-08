"""Numerical and physical acceptance remain separate for resolved light poles."""
import math
import numpy as np
import pytest
import mpmath as mp
from scipy.integrate import quad
from benchmarks.three_spin_pole_checks_20261027 import control
from benchmarks.light_pole_checks_20261027 import generator_wigner,independent_partial
from dm_discovery import pole_partials as pp
from dm_discovery.unitarity_gate import UnitarityPolicy,GateFailure,audit,enforce
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.physics import MN_GEV


@pytest.mark.parametrize('J',[0.,1.,4.,.5,1.5,4.5])
def test_wigner_against_spin_generator(J):
    mu=np.arange(-min(J,1 if J%1==0 else 1.5),min(J,1 if J%1==0 else 1.5)+.1)
    for z in (-1.,-.8,.2,.999,1.):
        ref=generator_wigner(J,mu,z)
        actual=np.array([[pp.wigner_values([J],mi,mf,z)[0] for mi in mu] for mf in mu])
        assert np.max(abs(ref-actual))<2e-14


@pytest.mark.parametrize('J,row,col',[(250.,1.,-1.),(1000.5,1.5,.5),(4096.,0.,0.)])
def test_high_J_reference(J,row,col):
    a,b,phase=pp.indices(row,col);n=int(J-(a+b)/2)
    with mp.workdps(60):
        for z in (-.3,.9999):
            norm=mp.sqrt(mp.factorial(J+max(abs(row),abs(col)))*mp.factorial(J-max(abs(row),abs(col)))/
                (mp.factorial(J+(b-a)/2)*mp.factorial(J-(b-a)/2)))
            ref=phase*norm*((1-mp.mpf(z))/2)**(mp.mpf(a)/2)*((1+mp.mpf(z))/2)**(mp.mpf(b)/2)*mp.jacobi(n,a,b,z)
            assert pp.wigner_values([J],row,col,z)[0]==pytest.approx(float(ref),rel=3e-9,abs=3e-12)


@pytest.mark.parametrize('a,b',[(0,0),(0,1),(1,1),(3,0),(1,2)])
def test_cauchy_moments_independent_quadrature(a,b):
    d=.0001;B=2.;c=pp.cauchy(a,b,d,B,6,5000)
    for n in (0,1,4,6):
        # An independent high-precision Jacobi polynomial in the reference.
        from scipy.special import eval_jacobi,gammaln
        h=np.exp((a+b+1)*np.log(2)-np.log(2*n+a+b+1)+gammaln(n+a+1)+gammaln(n+b+1)-gammaln(n+1)-gammaln(n+a+b+1))
        ref=quad(lambda z:(1-z)**a*(1+z)**b*eval_jacobi(n,a,b,z)/np.sqrt(h)/(d+B*(1-z)), -1,1,epsabs=2e-12,epsrel=2e-12)[0]
        assert c[n]==pytest.approx(ref,rel=3e-9,abs=3e-13)


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
def test_exact_light_pole_projection_and_all_J_envelope(family):
    card,params=control(family,'P',.01,delta=300.);card=card.card()
    point=TransitionPoint(m_chi=card.mass_GeV,m_chi_out=card.mass_GeV+.0003,m_target=MN_GEV,sqrt_s=card.mass_GeV+.0003+MN_GEV+.5,cos_theta=0.)
    parts=pp.numerator_components(card,family,'proton',point);start=0. if family=='fermion' else .5
    fine,beta,js,tail,tailwave=pp.project_components(parts,point,family,32+start,2)
    ref,_=independent_partial(point,params,family,'proton',start)
    assert np.linalg.norm(fine[0]-ref)/np.linalg.norm(ref)<2e-9
    # Explicit later waves stay below the certified omitted-wave envelope.
    later,_,jlong,_,_=pp.project_components(parts,point,family,256+start,2)
    assert max(np.linalg.norm(m) for m in later[len(fine):])<=tailwave
    r=pp.resolved_point(card,family,'proton',.5,UnitarityPolicy())
    assert r['Jmax']>100 and r['reconstruction']<2e-7 and r['tail_relative']<2e-7


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('delta',[0.,300.,-300.])
def test_light_pole_hard_limit_and_inverse(family,delta):
    card=control(family,'CP',.1,delta=delta,count=2)[0].card()
    policy=UnitarityPolicy(energies_GeV=(.5,),geometric_midpoints=False)
    w=audit(card,family,policy)
    assert w['largest']>0 and len(w['points'])==2
    assert enforce(w,.499/w['largest'])['status']=='passed_tested_hard_gate'
    with pytest.raises(GateFailure) as e:enforce(w,.501/w['largest'])
    assert e.value.status=='physical_rejection'
    assert all(p['hermiticity']<2e-8 for p in w['points'])


def test_finite_budget_failure_is_not_exclusion(monkeypatch):
    card=control('scalar','P',.01,delta=300.)[0].card()
    monkeypatch.setattr(pp,'MAX_J',16)
    with pytest.raises(GateFailure) as e:audit(card,'scalar',UnitarityPolicy(energies_GeV=(.5,),geometric_midpoints=False))
    assert e.value.status=='numerical_unresolved' and e.value.feedback['code']=='pole_partial_wave_not_converged'
    assert e.value.feedback['attempts'][0]['tail_relative']>2e-7


def test_all_prescreen_routes_use_same_resolver():
    from dm_discovery.scalar_space import unitarity_check as scalar
    from dm_discovery.spin_one import unitarity_check as vector
    from dm_discovery.f_grammar import candidate_audit
    for family,check in [('scalar',scalar),('vector',vector),('fermion',candidate_audit)]:
        card=control(family,'P',.1,delta=300.)[0].card();result=check(card)
        rows=result.get('points') or [p for w in result['partial_waves'].values() for p in w['points']]
        assert all(r['method']==pp.VERSION for r in rows)


def test_policy_unchanged_and_loops_not_eligible():
    p=UnitarityPolicy()
    assert p.limit==.5 and p.quadrature_rtol==2e-8 and p.reconstruction_rtol==2e-7 and p.hermiticity_rtol==2e-8
    assert len(p.nodes)==21 and p.nodes[-1]==.5
    card=control('scalar','P',.1)[0].card()
    loop=card.exchanges[0].model_copy(update={'kind':'scalar_pair_loop_t'})
    assert not pp.eligible(card.model_copy(update={'exchanges':(loop,)}),'scalar')


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
def test_pseudoscalar_forward_symmetry_zero(family):
    card=control(family,'P',.1)[0].card();exchange=card.exchanges[0]
    card=card.model_copy(update={'exchanges':(exchange.model_copy(update={'proton':(0.,.2),'neutron':(0.,-.1)}),)})
    w=audit(card,family,UnitarityPolicy(energies_GeV=(.5,),geometric_midpoints=False))
    assert w['largest']>0 and all(p['reconstruction']<2e-7 for p in w['points'])


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('mass,delta',[(1.,-200000.),(100000.,-200000.),(100000.,1000.)])
def test_mass_and_splitting_edges(family,mass,delta):
    # Partial-wave-only diagnostic, not a claim that every edge yields halo events.
    card=control(family,'P',.01,mass=mass)[0].card().model_copy(update={'delta_keV':delta})
    row=pp.resolved_point(card,family,'proton',.5,UnitarityPolicy())
    assert row['reconstruction']<2e-7 and row['hermiticity']<2e-8


def test_wrong_inverse_is_still_physical_failure(monkeypatch):
    from dm_discovery.scalar_space import ScalarSpace
    original=ScalarSpace.matrix
    def wrong(self,*args,**kwargs):
        return original(self,*args,**kwargs)*(1.1 if kwargs.get('inverse') else 1.)
    monkeypatch.setattr(ScalarSpace,'matrix',wrong)
    card=control('scalar','P',.1,delta=300.)[0].card()
    with pytest.raises(GateFailure) as e:audit(card,'scalar',UnitarityPolicy(energies_GeV=(.5,),geometric_midpoints=False))
    assert e.value.status=='physical_rejection' and e.value.feedback['code']=='inverse_channel_relation'


def test_unresolved_numerator_is_not_silently_polynomialized(monkeypatch):
    from dm_discovery.scalar_space import ScalarSpace
    original=ScalarSpace.matrix
    def nonpolynomial(self,point,*args,**kwargs):return original(self,point,*args,**kwargs)*np.exp(8*point.cos_theta)
    monkeypatch.setattr(ScalarSpace,'matrix',nonpolynomial)
    card=control('scalar','P',.1)[0].card()
    with pytest.raises(GateFailure) as e:audit(card,'scalar',UnitarityPolicy(energies_GeV=(.5,),geometric_midpoints=False))
    assert e.value.status=='numerical_unresolved' and 'numerator reduction' in str(e.value)


@pytest.mark.parametrize('family',['scalar','vector'])
def test_exact_opposite_identical_poles_cancel_before_tail_bound(family):
    card=control(family,'P',.01,delta=300.)[0].card();e=card.exchanges[0]
    card=card.model_copy(update={'exchanges':(e,e.model_copy(update={'dark':-e.dark}))})
    row=pp.resolved_point(card,family,'proton',.5,UnitarityPolicy())
    assert row['bound']==0 and row['reconstruction']==0 and row['tail_relative']==0


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
def test_extreme_opposite_poles_fail_closed_without_physical_exclusion(family):
    card=control(family,'P',.01,delta=300.)[0].card();e=card.exchanges[0]
    changed={'mass_GeV':e.mass_GeV*(1+1e-12)}
    changed.update({'chi':tuple(-x for x in e.chi)} if family=='fermion' else {'dark':-e.dark})
    card=card.model_copy(update={'exchanges':(e,e.model_copy(update=changed))})
    with pytest.raises(GateFailure) as exc:audit(card,family,UnitarityPolicy(energies_GeV=(.5,),geometric_midpoints=False))
    assert exc.value.status=='numerical_unresolved'

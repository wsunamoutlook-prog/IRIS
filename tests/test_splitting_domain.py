"""Finite coordinate, exact-kinematic and offline-loop checks; no data fits."""
import json
import math
from decimal import Decimal, localcontext

import numpy as np
import pytest

from dm_discovery.physics import C_KMS, XE_NUCLEAR_GEV
from dm_discovery.schemas import Halo, digest
from dm_discovery.splitting_domain import (
    endothermic_limit_keV, recoil_support_keV, splitting_at_recoil, kinematic_screen)
from dm_discovery.unified_schema import (
    FAMILIES, Coordinate, UnifiedCandidate, UnifiedConfig, parse_proposal)
from dm_discovery.unified_provider import UnifiedMockProvider, grammar
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_agent import optimize, run
from dm_discovery.unified_ledger import WorkLedger
from test_mass_domain_log import make


def candidate(family='scalar', mass=1000., delta=-1000., coordinates=None):
    if coordinates is None:
        coordinates=[dict(path='delta_keV',lower=-200000.,upper=0.)] if delta<0 else [dict(path='delta_keV',lower=0.,upper=1000.)] if delta>0 else []
    return UnifiedCandidate(id='splitting_control',family=family,
        amplitude_json=make(family,mass,delta).model_dump_json(),
        rationale='Finite splitting control',coordinates=coordinates)


@pytest.mark.parametrize('family',FAMILIES)
@pytest.mark.parametrize('delta',[-200000.,-1000.,0.,1000.])
def test_native_envelope_not_a_claim_of_scoreability(family,delta):
    assert make(family,1.,delta).delta_keV==delta


@pytest.mark.parametrize('family',FAMILIES)
@pytest.mark.parametrize('delta',[-200001.,1001.,float('nan')])
def test_outside_envelope_rejected(family,delta):
    with pytest.raises(ValueError):make(family,1.,delta)


@pytest.mark.parametrize('family',FAMILIES)
def test_asinh_seed_endpoints_near_zero_and_separate_elastic(family):
    item=candidate(family);x,b=item.optimizer_coordinates()
    assert b==[(math.asinh(-200000.),0.)]
    assert item.at(x).identity==item.card().identity
    assert item.at([b[0][0]]).delta_keV==-200000.
    assert item.at([math.asinh(-1e-8)]).delta_keV==pytest.approx(-1e-8)
    with pytest.raises(ValueError,match='separate elastic'):item.at([0.])
    assert candidate(family,delta=0.).at([]).delta_keV==0.


@pytest.mark.parametrize('delta_first',[True,False])
def test_endo_fraction_follows_trial_mass_not_coordinate_order(delta_first):
    coords=[dict(path='delta_keV',lower=0.,upper=1000.),dict(path='mass_GeV',lower=1.,upper=1e5)]
    if not delta_first:coords.reverse()
    item=candidate(delta=300.,coordinates=coords)
    assert item.at(item.optimizer_coordinates()[0]).identity==item.card().identity
    for mass in (1.,50.,1e5):
        values=[.5,math.log10(mass)] if delta_first else [math.log10(mass),.5]
        c=item.at(values)
        assert c.delta_keV==pytest.approx(.5*endothermic_limit_keV(mass,c.halo))
    coords[0 if delta_first else 1].update(lower=200.)
    restricted=candidate(delta=300.,coordinates=coords)
    with pytest.raises(ValueError,match='closed'):
        restricted.at([.5,0.] if delta_first else [0.,.5])


def test_new_parser_policy_preserves_explicit_historical_linear_cards():
    old=candidate(coordinates=[dict(path='delta_keV',lower=-2000.,upper=-1.,scale='linear')])
    assert old.at([-500.]).delta_keV==-500.
    context=dict(round=1,memory_hash=digest([]));cfg=UnifiedConfig(analysis_id='split_policy')
    p=dict(**context,strategy='control',candidates=[old.model_dump(mode='json')])
    with pytest.raises(ValueError,match='requires scale=asinh'):
        parse_proposal(json.dumps(p),context,cfg)
    p['candidates']=[candidate().model_dump(mode='json')]
    assert parse_proposal(json.dumps(p),context,cfg).candidates[0].coordinates[0].scale=='asinh'
    for schema in grammar()['native_schemas'].values():
        assert schema['properties']['delta_keV']['minimum']==-200000.
        assert schema['properties']['delta_keV']['maximum']==1000.
    with pytest.raises(ValueError,match='branch'):
        Coordinate(path='delta_keV',lower=-1.,upper=1.)


@pytest.mark.parametrize('mass',[1.,50.,100000.])
def test_exact_threshold_against_high_precision_invariants(mass):
    with localcontext() as ctx:
        ctx.prec=55;m=Decimal(str(mass));v=Decimal(776)/Decimal(str(C_KMS))
        energy=m/(1-v*v).sqrt()
        reference=max(((m*m+Decimal(str(float(M)))**2+2*Decimal(str(float(M)))*energy).sqrt()-m-Decimal(str(float(M))))*Decimal(1000000) for M in XE_NUCLEAR_GEV)
    assert endothermic_limit_keV(mass,Halo())==pytest.approx(float(reference),rel=2e-15)


@pytest.mark.parametrize('mass,delta',[(1.,-31000.),(50.,-850.),(100000.,-1000.),(1000.,350.),(1000.,0.)])
def test_exact_recoil_endpoints_independent_mass_shell_and_speed_union(mass,delta):
    M=float(XE_NUCLEAR_GEV[-1]);speed=776/C_KMS
    low,high=recoil_support_keV(mass,delta,M,speed)
    # Independent quadratic equation from (p_in + P - P')^2 = m_out^2.
    with localcontext() as ctx:
        ctx.prec=60;m=Decimal(str(mass));target=Decimal(str(M));v=Decimal(str(speed))
        mb=m+Decimal(str(delta))*Decimal('0.000001');E=m/(1-v*v).sqrt();p=E*v
        D=m*m-mb*mb;A=(E+target)**2-p*p
        B=-(E+target)*D-2*p*p*target;C=D*D/4
        discriminant=(B*B-4*A*C).sqrt()
        reference=sorted(float((-B+sign*discriminant)/(2*A)*Decimal(1000000)) for sign in (-1,1))
    np.testing.assert_allclose([low,high],reference,rtol=1e-9,atol=1e-10)
    for slower in (.1*speed,.5*speed,.9*speed):
        interval=recoil_support_keV(mass,delta,M,slower)
        if interval:
            assert interval[0]>=low-1e-9 and interval[1]<=high+1e-9


def test_large_exothermic_reference_and_zero_velocity_energy_release():
    M=float(XE_NUCLEAR_GEV[-1])
    edge=splitting_at_recoil(1.,M,700.,776/C_KMS,-1.)
    assert edge/1000==pytest.approx(-94.89010024880851,rel=1e-12)
    for m in (1.,50.,1e5):
        d=splitting_at_recoil(m,M,248.,0.,0.)
        endpoints=recoil_support_keV(m,d,M,0.)
        assert endpoints==pytest.approx((248.,248.),rel=1e-12)


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('mass,delta,code',[(1.,-31000.,'outside_leading_NR_expansion_screen'),(1.,-200000.,'no_kinematic_support_in_response_window'),(1e5,1000.,'no_kinematic_support_in_response_window')])
def test_unsupported_points_never_reach_a_profile_or_get_reward(family,mass,delta,code,tmp_path):
    item=candidate(family,mass,delta,coordinates=[])
    evaluator=object.__new__(UnifiedEvaluator)
    evaluator.config=UnifiedConfig(analysis_id='kinematic_guard')
    evaluator.contract={}
    evaluator.ledger=WorkLedger(tmp_path,evaluator.config)
    # No experiment/forward/profile is attached: reaching it would fail.
    result=evaluator.evaluate(item,item.card())
    assert result['status']=='unsupported_physics' and result['reward'] is None and result['q'] is None
    assert result['failure']['code']==code
    assert result['failure']['witness']['physical_exclusion'] is False


def test_actual_de_in_asinh_coordinate_has_no_likelihood_jacobian(tmp_path):
    class Fixture:
        def __init__(self):self.deltas=[]
        def evaluate(self,item,card):
            self.deltas.append(card.delta_keV);q=-(math.asinh(card.delta_keV)-math.asinh(-1000.))**2
            return dict(status='scored',reward=q,q=q,card=card.model_dump(mode='json'))
    cfg=UnifiedConfig(analysis_id='split_de',de_population=10,de_generations=0)
    item=candidate();fixture=Fixture();ledger=WorkLedger(tmp_path,cfg)
    result=optimize(item,cfg,ledger,fixture,1)
    rng=np.random.default_rng(cfg.seed+100+int(item.identity[:8],16))
    expected=rng.uniform(math.asinh(-200000.),0.,(10,1));expected[0,0]=math.asinh(-1000.)
    np.testing.assert_allclose(np.arcsinh(fixture.deltas),expected[:,0],rtol=0,atol=2e-14)
    assert result['best']['q']==pytest.approx(0.,abs=1e-20)


def test_mixed_spin_transition_mock_feedback_and_resume(tmp_path):
    class Provider(UnifiedMockProvider):
        def propose(self,ctx):
            n=ctx['round'];family=('scalar','fermion','vector')[(n-1)%3]
            if n==2:
                assert ctx['memory'][0]['best'] is None
                assert ctx['memory'][0]['failures'][0]['failure']['code']=='outside_leading_NR_expansion_screen'
            item=candidate(family,1. if n==1 else 1000.,-31000. if n==1 else -1000. if n%2 else 300.,coordinates=[] if n==1 else None)
            p=dict(round=n,memory_hash=ctx['memory_hash'],strategy='offline transition fixture',candidates=[item.model_dump(mode='json')])
            return dict(text=json.dumps(p),source='mock',usage=None)
    class Fixture:
        def __init__(self,root,cfg,ledger):self.contract=dict(inference_tier='synthetic_test',dataset_hash='fixture-only')
        def evaluate(self,item,card):
            screen=kinematic_screen(card)
            if screen['status']!='passed_necessary_screen':
                return dict(status='unsupported_physics',reward=None,q=None,failure=dict(code=screen['code'],witness=screen))
            # Deliberately a mathematical fixture, never an experimental score.
            return dict(status='scored',reward=-abs(card.delta_keV)/1000,q=-abs(card.delta_keV)/1000,card=card.model_dump(mode='json'),family=item.family)
    root=tmp_path/'project';(root/'src').mkdir(parents=True);(root/'src/control.py').write_text('fixture=1\n')
    cfg=UnifiedConfig(analysis_id='split_loop',max_rounds=6,de_generations=0)
    kwargs=dict(evaluator_factory=Fixture,provider=Provider())
    paused=run(root,cfg,tmp_path/'resumed',pause_after_round=True,**kwargs)
    assert paused['rounds_completed']==1
    resumed=run(root,cfg,tmp_path/'resumed',resume=True,**kwargs)
    direct=run(root,cfg,tmp_path/'direct',**kwargs)
    assert resumed['status']=='completed' and resumed['rounds_completed']==6
    assert resumed['memory']==direct['memory'] and resumed['counters']==direct['counters']
    assert resumed['counters']['mock_calls']==6

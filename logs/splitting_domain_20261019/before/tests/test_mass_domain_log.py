"""New mass coordinates and finite controls, not all-amplitude certification."""
import json
import math

import numpy as np
import pytest

from dm_discovery.f_grammar import FCandidate, FBlock
from dm_discovery.f_matching import term
from dm_discovery.fermion_space import FermionSpace, ComplexBlock
from dm_discovery.scalar_space import ScalarSpace, ScalarTerm
from dm_discovery.spin_one import VectorSpace, VectorTerm
from dm_discovery.unified_schema import (
    FAMILIES, Coordinate, UnifiedCandidate, UnifiedConfig, parse_proposal)
from dm_discovery.unified_provider import grammar
from dm_discovery.schemas import digest
from dm_discovery.unified_agent import optimize
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.physics import MN_GEV


def make(family, mass, delta=0.):
    common=dict(name='mass_domain_control', mass_GeV=mass, delta_keV=delta,
                coefficient_GeV_minus2=1e-8)
    species='complex_transition' if delta else 'complex_elastic'
    if family == 'scalar':
        return ScalarSpace(**common, species=species, terms=(ScalarTerm(direction='S'),))
    if family == 'vector':
        return VectorSpace(**common, species=species,
                           terms=(VectorTerm(tensor='I', direction='S'),))
    if family == 'fermion_local':
        return FermionSpace(**common, blocks=(ComplexBlock(contact=term('SS')),))
    return FCandidate(**common, blocks=(FBlock(contact=term('SS')),))


def candidate(family='scalar', mass=1800., scale=None):
    coordinate=dict(path='mass_GeV', lower=1., upper=1e5)
    if scale is not None:
        coordinate['scale']=scale
    return UnifiedCandidate(id='mass_domain', family=family,
        amplitude_json=make(family,mass).model_dump_json(), rationale='finite control',
        coordinates=(coordinate,))


@pytest.mark.parametrize('family',FAMILIES)
@pytest.mark.parametrize('mass',[1.,10.,1800.,1e4,1e5])
def test_native_domain_and_exact_log_seed_roundtrip(family,mass):
    item=candidate(family,mass)
    x,bounds=item.optimizer_coordinates()
    assert bounds == [(0.,5.)]
    assert x == [math.log10(mass)]
    assert item.at(x).identity == item.card().identity
    assert item.at([0.]).mass_GeV == 1.
    assert item.at([5.]).mass_GeV == 1e5
    assert item.at([2.5]).mass_GeV == pytest.approx(math.sqrt(1e5))


@pytest.mark.parametrize('family',FAMILIES)
@pytest.mark.parametrize('mass',[.999,100001.,float('nan'),float('inf')])
def test_outside_incoming_mass_domain_rejected(family,mass):
    with pytest.raises(ValueError):
        make(family,mass)


def test_log_policy_is_enforced_at_proposal_boundary_not_historical_reader():
    cfg=UnifiedConfig(analysis_id='log_policy')
    context=dict(round=1,memory_hash=digest([]))
    old=candidate(scale='linear')
    assert old.optimizer_coordinates()[1] == [(1.,1e5)]
    proposal=dict(**context,strategy='control',candidates=[old.model_dump(mode='json')])
    with pytest.raises(ValueError,match='requires scale=log10'):
        parse_proposal(json.dumps(proposal),context,cfg)
    proposal['candidates']=[candidate().model_dump(mode='json')]
    assert parse_proposal(json.dumps(proposal),context,cfg).candidates[0].coordinates[0].scale == 'log10'
    proposal['candidates'][0]['coordinates']=[]
    assert not parse_proposal(json.dumps(proposal),context,cfg).candidates[0].coordinates
    assert Coordinate(path='delta_keV',lower=-400.,upper=-1.).scale == 'linear'
    assert grammar()['mass_search']['coordinate_bounds'] == [0.,5.]
    for schema in grammar()['native_schemas'].values():
        assert schema['properties']['mass_GeV']['minimum'] == 1.
        assert schema['properties']['mass_GeV']['maximum'] == 1e5


@pytest.mark.parametrize('x',[-1.,6.,float('inf'),float('nan'),1e300])
def test_log_trials_cannot_overflow_or_leave_domain(x):
    with pytest.raises(ValueError,match='coordinate bounds'):
        candidate().at([x])


def test_actual_de_uses_log_coordinates_and_no_likelihood_jacobian(tmp_path):
    class Fixture:
        def __init__(self): self.masses=[]
        def evaluate(self,item,card):
            self.masses.append(card.mass_GeV)
            q=-(math.log10(card.mass_GeV)-2.)**2
            return dict(status='scored',reward=q,q=q,card=card.model_dump(mode='json'))
    cfg=UnifiedConfig(analysis_id='mass_de',de_population=10,de_generations=0)
    item=candidate();fixture=Fixture();ledger=WorkLedger(tmp_path,cfg)
    result=optimize(item,cfg,ledger,fixture,1)
    rng=np.random.default_rng(cfg.seed+100+int(item.identity[:8],16))
    expected=rng.uniform(0.,5.,size=(cfg.de_population,1));expected[0,0]=math.log10(1800.)
    np.testing.assert_allclose(np.log10(fixture.masses),expected[:,0],rtol=0,atol=1e-14)
    assert result['best']['q'] == pytest.approx(max(-(expected[:,0]-2.)**2))
    assert len(fixture.masses) == 10


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('mass',[1.,1e5])
@pytest.mark.parametrize('delta',[-350.,0.,350.])
def test_full_spin_density_trace_at_new_endpoints(family,mass,delta):
    card=make(family,mass,delta)
    point=TransitionPoint(m_chi=mass,m_chi_out=mass+delta*1e-6,
        m_target=MN_GEV,sqrt_s=max(mass,mass+delta*1e-6)+MN_GEV+.02,cos_theta=.31)
    ma,mb=mass,point.m_chi_out
    # Independent covariant traces; no fitted data or matching functions.
    target_trace=4*MN_GEV**2-point.t
    if family == 'fermion':
        expected=((ma+mb)**2-point.t)*target_trace
        initial_states=4
    else:
        expected=(ma+mb)**2*target_trace
        initial_states=2
        if family == 'vector':
            polarization_trace=(2+((ma*ma+mb*mb-point.t)/(2*ma*mb))**2)/3
            expected*=polarization_trace
            initial_states=6
    actual=np.sum(abs(card.matrix(point))**2)/initial_states
    assert actual == pytest.approx(expected*card.coefficient_GeV_minus2**2,rel=1e-9,abs=0.)


def test_registered_higgsino_lifetime_not_silently_extrapolated():
    from dm_discovery.incoming_population import higgsino_radiative_decay
    for mass in (1.,1e5):
        with pytest.raises(NotImplementedError,match='registered'):
            higgsino_radiative_decay(mass,350.)

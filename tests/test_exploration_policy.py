"""Search-allocation fixtures, not experimental sensitivity or discovery tests."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dm_discovery.exploration_policy import (structure_id, parameter_cell, cell_bounds,
    select_context, check_candidate, report)
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig, Coordinate
from dm_discovery.unified_provider import UnifiedMockProvider
from dm_discovery.unified_agent import run
from dm_discovery.schemas import digest


def item(n=1):
    ctx=dict(round=n,memory=[],memory_hash=digest([]))
    p=json.loads(UnifiedMockProvider().propose(ctx)['text'])['candidates'][0]
    return UnifiedCandidate.model_validate(p)


def changed(p, **updates):
    d=p.card().model_dump(mode='json');d.update(updates)
    return UnifiedCandidate.model_validate(dict(p.model_dump(),amplitude_json=json.dumps(d)))


def entry(p, round_index=1, mode='explore', reward=1., cells=None):
    a=dict(mode=mode,admitted=True,novelty='new_structure',structure_id=structure_id(p),
        visited_cells=cells or [parameter_cell(p.card())],
        coordinates=[c.model_dump(mode='json') for c in p.coordinates],normalization=p.normalization)
    return dict(round=round_index,candidate_id=p.id,family=p.family,search_audit=a,
                best=dict(status='scored',q=reward,reward=reward,card=p.card().model_dump(mode='json')))


def cfg(**kw):return UnifiedConfig(analysis_id='exploration-fixture',search_policy='quarter_exploration',**kw)


class Fixture:
    def __init__(self,root,config,ledger):
        self.ledger=ledger;self.contract=dict(inference_tier='synthetic_test',dataset_hash='policy-fixture')
    def evaluate(self,item,card):
        def calc():
            q=10-(card.mass_GeV/1000-1.3)**2
            return dict(status='scored',reward=q,q=q,family=item.family,card=card.model_dump(mode='json'))
        return self.ledger.perform('physics',dict(card=card.identity),calc)['value']


@pytest.fixture
def root(tmp_path):
    p=tmp_path/'project';(p/'src').mkdir(parents=True);(p/'src/fixture.py').write_text('x=1\n');return p


def test_names_ast_order_and_coefficient_jitter_are_not_new_structure():
    p=item();d=p.card().model_dump(mode='json');d['name']='renamed'
    d['terms'][0]['proton']['args'].reverse()
    d['terms'][0]['proton']['args'][0]['value']=.123
    q=UnifiedCandidate.model_validate(dict(p.model_dump(),amplitude_json=json.dumps(d)))
    assert structure_id(p)==structure_id(q)
    d['terms'].reverse()
    q=UnifiedCandidate.model_validate(dict(q.model_dump(),amplitude_json=json.dumps(d),coordinates=[]))
    assert structure_id(p)==structure_id(q)


def test_fixed_cancellation_removed_but_free_zero_leaf_retained():
    p=item();d=p.card().model_dump(mode='json')
    extra=copy.deepcopy(d['terms'][0])
    extra['direction']='V'
    zero=dict(op='add',args=[dict(op='x'),dict(op='multiply',args=[dict(op='constant',value=-1),dict(op='x')])])
    extra.update(proton=zero,neutron=zero)
    d['terms'].append(extra)
    q=UnifiedCandidate.model_validate(dict(p.model_dump(),amplitude_json=json.dumps(d)))
    assert structure_id(q)==structure_id(p)
    coords=list(q.coordinates)+[Coordinate(path='terms.2.proton.args.1.args.0.value',lower=-2,upper=2)]
    q=UnifiedCandidate.model_validate(dict(q.model_dump(),coordinates=coords))
    assert structure_id(q)!=structure_id(p)


def test_repeated_cell_rejected_and_new_cell_requires_confinement():
    p=item();memory=[entry(p)];policy=dict(mode='explore')
    with pytest.raises(ValueError,match='duplicate'):check_candidate(changed(p,mass_GeV=1800.01),policy,memory)
    q=changed(p,mass_GeV=12.)
    with pytest.raises(ValueError,match='confine'):check_candidate(q,policy,memory)
    q=UnifiedCandidate.model_validate(dict(q.model_dump(),coordinates=[dict(path='mass_GeV',lower=10,upper=30)]))
    assert check_candidate(q,policy,memory)['novelty']=='new_mass_splitting_cell'
    assert cell_bounds(q.card())['mass_GeV'][0]==10


def test_small_F_change_not_parameter_novelty_and_branch_separate():
    p=item();d=p.card().model_dump(mode='json');d['terms'][1]['proton']['value']=.051
    q=UnifiedCandidate.model_validate(dict(p.model_dump(),amplitude_json=json.dumps(d)))
    with pytest.raises(ValueError,match='duplicate'):check_candidate(q,dict(mode='explore'),[entry(p)])
    assert parameter_cell(SimpleNamespace(mass_GeV=100,delta_keV=0)) != parameter_cell(SimpleNamespace(mass_GeV=100,delta_keV=.01))
    assert parameter_cell(SimpleNamespace(mass_GeV=100,delta_keV=-1)) != parameter_cell(SimpleNamespace(mass_GeV=100,delta_keV=1))
    assert parameter_cell(SimpleNamespace(mass_GeV=100000,delta_keV=0)).startswith('9:')


def test_scheduled_slots_debt_and_rank_weighting():
    p=item();m=[entry(p)]
    assert select_context([],1,cfg())['mode']=='explore'
    for n in (2,3,4):
        policy=select_context(m,n,cfg());assert policy['mode']=='exploit'
        m.append(entry(p,n,'exploit'))
    assert select_context(m,5,cfg())['mode']=='explore'
    m.append(dict(round=5,search_audit=dict(mode='explore',admitted=False),best=None))
    assert select_context(m,6,cfg())['mode']=='explore'
    assert report(m)['admitted_exploration_fraction']==.25
    p2=item(2);memory=[entry(p,reward=10),entry(p2,2,'exploit',reward=1)]
    counts={structure_id(p):0,structure_id(p2):0}
    for n in range(2,402):
        policy=select_context(memory,n,cfg())
        if policy['mode']=='exploit':counts[policy['selected_parent_structure_id']]+=1
    assert counts[structure_id(p)]>counts[structure_id(p2)]>0


def test_exploit_cannot_swap_structure_and_unscored_parent_not_selected():
    p=item();policy=select_context([entry(p)],2,cfg())
    with pytest.raises(ValueError,match='parent structure'):check_candidate(item(2),policy,[entry(p)])
    assert check_candidate(p,policy,[entry(p)])['mode']=='exploit'
    bad=entry(p);bad['best']=None
    assert select_context([bad],2,cfg())['mode']=='explore'
    with pytest.raises(ValueError,match='one candidate'):cfg(candidates_per_round=2)


def test_normalization_and_population_do_not_invent_new_spin_structures():
    p=item()
    q=UnifiedCandidate.model_validate(dict(p.model_dump(),normalization='fixed_particle'))
    assert structure_id(p)==structure_id(q)
    policy=select_context([entry(p)],2,cfg())
    with pytest.raises(ValueError,match='parent structure'):check_candidate(q,policy,[entry(p)])


def test_500_slot_allocation_and_mock_novelty_without_physics_calls():
    # Exercise proposal policy at requested campaign length. This is not 500
    # experimental fits and does not issue API or likelihood calls.
    config=cfg(max_rounds=500);memory=[]
    for n in range(1,501):
        policy=select_context(memory,n,config)
        ctx=dict(round=n,memory=memory,memory_hash=digest(memory),search_policy=policy)
        d=json.loads(UnifiedMockProvider().propose(ctx)['text'])['candidates'][0]
        p=UnifiedCandidate.model_validate(d)
        audit=check_candidate(p,policy,memory)
        row=entry(p,n,policy['mode'],reward=float(n%7))
        # Synthetic occupancy of all ten mass cells, deliberately exhausting
        # reuse before requiring additional mock structures.
        branch=parameter_cell(p.card()).split(':')[1]
        row['search_audit']=dict(audit,visited_cells=[f'{i}:{branch}' for i in range(10)])
        memory.append(row)
    allocation=report(memory)
    assert allocation['exploration_attempts']==allocation['admitted_exploration']==125
    assert allocation['admitted_proposals']==500


def test_rejected_exploration_does_not_buy_quota(root,tmp_path):
    class DuplicateOnce(UnifiedMockProvider):
        def propose(self,context):
            r=super().propose(context)
            if context['round']==5:
                p=json.loads(r['text']);p['candidates']=[item().model_dump(mode='json')]
                r['text']=json.dumps(p)
            return r
    config=cfg(max_rounds=8,de_population=5,de_generations=0,max_de_calls=40)
    a=run(root,config,tmp_path/'debt',evaluator_factory=Fixture,provider=DuplicateOnce())
    assert a['memory'][4]['search_audit']==dict(mode='explore',admitted=False)
    assert a['memory'][5]['search_audit']['mode']=='explore'
    assert a['search_allocation']['exploration_attempts']>a['search_allocation']['admitted_exploration']
    assert a['search_allocation']['admitted_exploration_fraction']>=.25


def test_mixed_20_round_mock_quota_and_exact_resume(root,tmp_path):
    config=cfg(max_rounds=20,de_population=5,de_generations=0,max_de_calls=100,max_physics_calls=100)
    a=run(root,config,tmp_path/'resume',pause_after_round=True,evaluator_factory=Fixture)
    assert a['status']=='paused'
    a=run(root,config,tmp_path/'resume',resume=True,evaluator_factory=Fixture)
    b=run(root,config,tmp_path/'direct',evaluator_factory=Fixture)
    assert a['status']=='completed' and a['rounds_completed']==20
    assert a['proposal_validation_failures']==0
    assert a['memory']==b['memory'] and a['counters']==b['counters']
    allocation=a['search_allocation']
    assert allocation['exploration_attempts']==allocation['admitted_exploration']==5
    assert allocation['exploration_de_evaluations']==25
    assert allocation['exploitation_de_evaluations']==75
    assert {r['family'] for r in a['memory']}=={'scalar','fermion_local','vector','fermion'}
    assert a['global_pvalue'] is None
    modes=[r['search_audit']['mode'] for r in a['memory']]
    assert all('explore' in modes[i:i+4] for i in range(17))
    assert run(root,config,tmp_path/'resume',resume=True,evaluator_factory=Fixture)['counters']==a['counters']


def test_dynamic_eight_worker_mock_quota_and_resume(root,tmp_path):
    from test_parallel_de import ParallelFixture
    (root/'fixture.json').write_text('{"mode":"normal"}')
    config=cfg(max_rounds=20,de_population=8,de_generations=0,max_de_calls=160,max_physics_calls=160,
               de_workers=8,de_updating='deferred')
    a=run(root,config,tmp_path/'eight',pause_after_round=True,evaluator_factory=ParallelFixture)
    assert a['status']=='paused'
    a=run(root,config,tmp_path/'eight',resume=True,evaluator_factory=ParallelFixture)
    assert a['status']=='completed' and a['proposal_validation_failures']==0
    assert a['search_allocation']['admitted_exploration']==5
    assert a['search_allocation']['exploration_de_evaluations']==40
    assert a['search_allocation']['exploitation_de_evaluations']==120
    serial=config.model_copy(update={'de_workers':1})
    b=run(root,serial,tmp_path/'serial',evaluator_factory=ParallelFixture)
    assert a['memory']==b['memory'] and a['counters']==b['counters']
    assert run(root,config,tmp_path/'eight',resume=True,evaluator_factory=ParallelFixture)['counters']==a['counters']


def test_novelty_bookkeeping_does_not_rethrow_failed_parameter_arithmetic(root,tmp_path,monkeypatch):
    from dm_discovery.unified_agent import optimize
    from dm_discovery.unified_ledger import WorkLedger
    from dm_discovery.amplitude_numerics import NumericalAmplitudeError
    p=item().model_copy(update={'coordinates':()})
    def unresolved(*args):raise NumericalAmplitudeError('unrepresentable trial polynomial')
    monkeypatch.setattr(UnifiedCandidate,'at',unresolved)
    out=tmp_path/'arithmetic';out.mkdir();config=cfg()
    ledger=WorkLedger(out,config)
    result=optimize(p,config,ledger,Fixture(root,config,ledger),1)
    assert result['best'] is None and result['outcome_counts']=={'unresolved':1}
    assert result['visited_parameter_cells']==[]
    assert ledger.counters()['reserved']['physics']==0

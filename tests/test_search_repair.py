"""Audited regressions; offline protocol tests are not discovery evidence."""
import copy
import json
from pathlib import Path
from unittest.mock import patch
import pytest

from dm_discovery.agent_physics_contract import physics_contract
from dm_discovery.exploration_policy import select_context,check_candidate,structure_id,parameter_cell
from dm_discovery.f_grammar import FCandidate,FBlock,Expression
from dm_discovery.f_matching import term
from dm_discovery.schemas import digest
from dm_discovery.search_semantics import coverage,describe,structural_cost
from dm_discovery.unified_agent import CampaignSession,run
from dm_discovery.unified_campaign import drive
from dm_discovery.unified_context import bounded_context,encode_context
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_provider import grammar
from dm_discovery.unified_schema import UnifiedCandidate,UnifiedConfig,FAMILIES
from test_unified_agent import FixtureEvaluator,root
from test_live500_campaign import OnePointProvider


def candidate(label='PP',seed=.4,free=True):
    e=Expression(op='add',args=(Expression(op='constant',value=seed),Expression(op='x')))
    card=FCandidate(name='probe',mass_GeV=1000,blocks=(FBlock(contact=term(label),neutron=e),))
    return UnifiedCandidate(id='probe',family='fermion',amplitude_json=card.model_dump_json(),
        rationale='offline test',coordinates=[dict(path='blocks.0.neutron.args.0.value',lower=-1,upper=1)] if free else [])


def entry(item,n,q):
    card=item.card()
    return dict(round=n,candidate_id=f'c{n}',family=item.family,evaluations=1,outcome_counts={'scored':1},
        best=dict(status='scored',q=q,reward=q,card=card.model_dump(mode='json')),
        search_audit=dict(admitted=True,mode='explore' if (n-1)%4==0 else 'exploit',
            structure_id=structure_id(item),coordinates=[p.model_dump(mode='json') for p in item.coordinates],
            visited_cells=[parameter_cell(card)],normalization=item.normalization,physics_coverage=describe(item.family,card)))


def test_physics_contract_documents_conventions_and_parses_examples():
    c=physics_contract()
    assert c['F']['y_by_family']['scalar']!=c['F']['y_by_family']['fermion']
    assert 'direction=4*i+j' in c['bases']['fermion']['zero_based_index']
    assert c['bases']['fermion']['examples']['VV']['pairs']==[[0,1]]
    for family,card in c['syntax_examples'].items():FAMILIES[family].model_validate(card)
    assert 'unsupported' in c['scoring_support']['fermion_local']
    assert 'complex_transition' in c['symmetry']
    assert 'mass_GeV' not in c['syntax_examples']['fermion_local'].get('historical_winner',{})


def test_evaluated_reward_equal_for_frozen_mass_and_zero_seed(tmp_path):
    a=candidate(seed=0);b=candidate(seed=.4);frozen=candidate(seed=.4,free=False)
    trial=a.at([.4]);assert trial.identity==b.card().identity==frozen.card().identity
    cfg=UnifiedConfig(analysis_id='cost')
    e=object.__new__(UnifiedEvaluator);e.config=cfg;e.ledger=WorkLedger(tmp_path,cfg);e.contract={}
    calls=[]
    def physical(item,card):
        calls.append(1);return dict(status='scored',q=8.,reward=None,card=card.model_dump(mode='json'))
    e._evaluate=physical
    rows=[e.evaluate(item,trial) for item in (a,b,frozen)]
    assert len(calls)==1  # identical physics cache identity
    assert len({r['reward'] for r in rows})==1
    assert len({r['complexity']['score'] for r in rows})==1
    assert all(not r['complexity']['optimizer_subset_dependent'] for r in rows)


def test_reward_exact_cancellation_duplicate_block_and_ast_order():
    a=candidate(free=False);d=a.card().model_dump(mode='json')
    half=copy.deepcopy(d['blocks'][0])
    for key in ('proton','neutron'):
        half[key]=dict(op='multiply',args=[dict(op='constant',value=.5),half[key]])
    d['blocks']=[half,copy.deepcopy(half)]
    b=UnifiedCandidate.model_validate(dict(a.model_dump(),amplitude_json=json.dumps(d)))
    assert structural_cost(a)['score']==structural_cost(b)['score']
    d['blocks'].reverse()
    for block in d['blocks']:
        for key in ('proton','neutron'):block[key]['args'].reverse()
    c=UnifiedCandidate.model_validate(dict(a.model_dump(),amplitude_json=json.dumps(d)))
    assert structural_cost(c)==structural_cost(b)


def test_collapsed_history_cannot_fill_exploration_with_another_PP_polynomial():
    cfg=UnifiedConfig(analysis_id='collapse',search_policy='quarter_exploration')
    history=[entry(candidate(),n,8.) for n in range(1,77)]
    p=select_context(history,77,cfg)
    assert p['mode']=='explore' and p['coverage_target']=='0/elastic'
    with pytest.raises(ValueError,match='Coverage target'):check_candidate(candidate(seed=.2),p,history)
    bad=copy.deepcopy(history[0]);bad['best']=None;bad['outcome_counts']={'unsupported_physics':1}
    c=coverage([bad]);assert c['sectors']['1/2/elastic']['scored']==0
    assert c['sectors']['1/2/elastic']['unsupported']==1


def test_parent_pool_and_memory_preserve_SP_against_many_PP_variants():
    cfg=UnifiedConfig(analysis_id='parents',search_policy='quarter_exploration')
    history=[entry(candidate('SP'),1,5.)]
    for n in range(2,40):
        item=candidate()
        d=item.card().model_dump(mode='json')
        d['blocks'][0]['proton']=dict(op='power',args=[dict(op='x')],power=n%8)
        item=UnifiedCandidate.model_validate(dict(item.model_dump(),amplitude_json=json.dumps(d)))
        history.append(entry(item,n,8.+n*.001))
    policy=select_context(history,40,cfg)
    assert 1 in [r['round'] for r in policy['parent_ranking']]
    for r in history:
        r['optimization_feedback']={'progress':[{'generation':i,'best_q_so_far':r['best']['q']} for i in range(200)]}
    bins={'all_bins':[float(i) for i in range(20000)]}
    ctx=dict(round=40,memory=history,memory_hash=digest(history),grammar=grammar(),fit_diagnostics=bins)
    result=bounded_context(ctx,210000)
    assert result['memory_selection']['compacted']
    assert any(r['round']==1 and r['best'].get('card') for r in result['memory'])
    assert result['fit_diagnostics']==bins and len(encode_context(result).encode())<=210000
    assert result['physics_coverage']['sectors']['1/2/elastic']['scored_mechanism_count']==2


def test_persistent_driver_initializes_once_and_matches_restart(root,tmp_path,monkeypatch):
    import dm_discovery.unified_agent as agent
    calls=[];old=agent.WorkLedger
    class CountingLedger(old):
        def __init__(self,*args):calls.append(1);super().__init__(*args)
    monkeypatch.setattr(agent,'WorkLedger',CountingLedger)
    cfg=UnifiedConfig(analysis_id='session',max_rounds=8,de_generations=0)
    options=dict(provider=OnePointProvider(),evaluator_factory=FixtureEvaluator)
    out=tmp_path/'persistent'
    report=drive(root,cfg,out,rounds_this_job=3,run_options=options)
    assert report['rounds_completed']==3 and len(calls)==1
    report=drive(root,cfg,out,rounds_this_job=8,run_options=options)
    assert report['rounds_completed']==8 and len(calls)==2
    actual=json.loads((out/'summary.json').read_text())
    direct=run(root,cfg,tmp_path/'direct',**options)
    assert actual['memory']==direct['memory'] and actual['counters']==direct['counters']
    # Full result-hash checking still happens on a real new session.
    path=next((out/'work/de').glob('*.json'));path.write_text('{}')
    with pytest.raises(RuntimeError,match='Changed immutable'):
        drive(root,cfg,out,run_options=options)


def test_persistent_session_rejects_external_journal_changes(root,tmp_path):
    cfg=UnifiedConfig(analysis_id='journal',max_rounds=4)
    out=tmp_path/'journal'
    with CampaignSession(provider=OnePointProvider(),evaluator_factory=FixtureEvaluator) as session:
        a=session.run(root,cfg,out,pause_after_round=True)
        assert a['rounds_completed']==1
        with (out/'work.jsonl').open('a') as f:f.write('\n')
        with pytest.raises(RuntimeError,match='outside the active session'):
            session.run(root,cfg,out,resume=True,pause_after_round=True)


def test_persistent_worker_pool_reused_and_stop_boundary(root,tmp_path):
    from test_parallel_de import ParallelFixture
    (root/'fixture.json').write_text('{"mode":"normal"}')
    cfg=UnifiedConfig(analysis_id='pool',max_rounds=8,de_population=5,de_generations=0,
        de_workers=2,de_updating='deferred')
    out=tmp_path/'pool'
    def stopped():
        p=out/'summary.json'
        return p.exists() and json.loads(p.read_text())['rounds_completed']>=4
    result=drive(root,cfg,out,stop_requested=stopped,
        run_options=dict(provider=OnePointProvider(),evaluator_factory=ParallelFixture))
    assert result['rounds_completed']==4 and result['reason']=='operator_or_scheduler_stop'
    batches=[json.loads(s) for s in (out/'parallel_execution.jsonl').read_text().splitlines()]
    assert len({pid for b in batches for pid in b['worker_pids']})<=2
    assert {b['round'] for b in batches}=={1,2,3,4}

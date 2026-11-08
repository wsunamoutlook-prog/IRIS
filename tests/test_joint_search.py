"""Synthetic search-control tests; no inference about experimental fit quality."""
import json
from pathlib import Path

import numpy as np
import pytest

from dm_discovery.amplitude_agent import IncompleteWork
from dm_discovery.joint_policy import (JointConfig, JointProposal, ParameterPoint, Relationship,
    joint_base_context, policy, validate_proposal, weight_update, Weight)
from dm_discovery.joint_search import (run, MockProvider, MockEvaluator, mock_inventory,
                                      runtime_config, JointLedger)
from dm_discovery.joint_memory import read_points, compare_relationships, retrieve
from dm_discovery.schemas import digest
from dm_discovery.unified_agent import optimize
from dm_discovery.parallel_de import ParallelDEPool

ROOT=Path(__file__).resolve().parents[1]


def cfg(arm='C',**changes):
    values=dict(arm=arm,rounds=4,population=8,generations=1,point_budget=100,api_budget=40)
    values.update(changes)
    return JointConfig(**values)


def context(tmp_path,c=None):
    c=c or cfg()
    return joint_base_context(c,1,mock_inventory(),[],tmp_path,dict(inference_tier='synthetic_test'))


def parsed(tmp_path,c=None):
    c=c or cfg();ctx=context(tmp_path,c)
    raw=json.loads(MockProvider().propose(ctx,{})['text'])
    return c,ctx,raw,validate_proposal(raw,ctx,c,set())


def test_singles_then_balanced_cardinality_and_quarter_exploration():
    c=cfg(rounds=90,point_budget=1000,structure_policy='legacy_sequential');inv=mock_inventory();memory=[]
    for r in range(1,91):
        p=policy(c,r,inv,memory)
        memory.append(dict(branch=p['branch'],policy=p,points_ref={'path':'fixture'},weights={}))
    for branch in ('elastic','endo','exo'):
        rows=[m['policy'] for m in memory if m['branch']==branch]
        assert len({tuple(p['forced_support']) for p in rows[:3]})==3
        assert all(p['K']==1 for p in rows[:3])
        assert [p['K'] for p in rows[3:6]]==[1,2,3]
        adaptive=rows[6:]
        assert all(sum(p['exploration'] for p in adaptive[i:i+4])==1 for i in range(0,len(adaptive),4))
        assert {p['K'] for p in adaptive if p['exploration']}=={1,2,3}


def test_invalid_attempt_does_not_claim_single_coverage():
    c=cfg(structure_policy='legacy_sequential');inv=mock_inventory();p=policy(c,1,inv,[])
    again=policy(c,4,inv,[dict(branch='elastic',policy=p,points_ref=None)])
    assert p['forced_support']==again['forced_support']


def test_budget_covers_one_allocation_before_any_provider_call():
    with pytest.raises(ValueError,match='fund at least one'):
        cfg(point_budget=1)


def test_weight_underflow_and_physical_feedback_budget_are_rejected(tmp_path):
    with pytest.raises(ValueError):Weight(key='1',value=1e-320)
    with pytest.raises(ValueError,match='bin feedback'):
        run(ROOT,cfg(context_bytes=10000),tmp_path/'small',physical=True)
    assert not (tmp_path/'small').exists()


def test_new_campaign_extends_round_envelope_without_changing_legacy_schema():
    from dm_discovery.contact_search import Proposal
    assert cfg('C',rounds=300,api_budget=300).api_budget==300
    assert cfg('A',rounds=300,api_budget=300).rounds==300
    assert Proposal.model_json_schema()['properties']['round']['maximum']==20
    with pytest.raises(ValueError):cfg('C',api_budget=501)


@pytest.mark.parametrize('kwargs,reason', [({'api_budget':1},'proposal_budget'),({'point_budget':8},'point_budget')])
def test_budget_stop_is_explained_and_does_not_call_again(tmp_path,kwargs,reason):
    summary=run(ROOT,cfg(**kwargs),tmp_path/'bounded')
    assert summary['stop_reason']==reason
    assert summary['rounds_completed']==summary['mock_calls']==1


def test_weights_persist_but_cannot_modify_forced_exploration():
    c=cfg(structure_policy='legacy_sequential');inv=mock_inventory();memory=[]
    for r in range(1,19):
        p=policy(c,r,inv,memory)
        memory.append(dict(branch=p['branch'],policy=p,points_ref={'path':'fixture'},
            weights={'K':{'1':1000.},'structures':{inv[0]['id']:1000.}} if r<=3 else {}))
    p=policy(c,19,inv,memory)
    assert p['exploration'] and p['K']==1 and p['applied_weights']['K']['1']==1000.


@pytest.mark.parametrize('mutation', ['stale','duplicate_label','duplicate_point','bounds','forced','degree','mismatch','weight','revisit'])
def test_invalid_joint_proposals(tmp_path,mutation):
    c,ctx,raw,_=parsed(tmp_path)
    if mutation=='stale':raw['memory_hash']='0'*64
    elif mutation=='duplicate_label':raw['points'][1]['label']=raw['points'][0]['label']
    elif mutation=='duplicate_point':
        raw['points'][1]=dict(raw['points'][0],label='different')
    elif mutation=='bounds':raw['points'][0]['selected'][0]['proton0']=5.
    elif mutation=='forced':
        wrong=next(r['id'] for r in ctx['policy']['allowed'] if r['id']!=raw['points'][0]['selected'][0]['tensor_id'])
        for p in raw['points']:p['selected'][0]['tensor_id']=wrong
    elif mutation=='degree':
        for p in raw['points']:p['selected'][0]['proton1']=1.
    elif mutation=='mismatch':raw['points'][1]['selected'][0]['degree']=1
    elif mutation=='weight':raw['k_weights']=[{'key':'99','value':1.}]
    elif mutation=='revisit':raw.update(mode='revisit',revisit_structure='absent')
    with pytest.raises((ValueError,KeyError)):
        validate_proposal(raw,ctx,c,set())


def test_B_initial_population_uses_all_agent_seeds_and_keeps_broad_quarter(tmp_path):
    c=cfg('B',rounds=1,point_budget=16)
    out=tmp_path/'b';s=run(ROOT,c,out)
    init=json.loads((out/'initial_points/0001.json').read_text())
    assert init['agent_points']==6 and init['broad_points']==2
    assert s['de_point_evaluations']==16 and s['direct_point_evaluations']==0
    pts=json.loads((out/'points/0001.json').read_text())
    assert np.allclose([p['coordinate_values'] for p in pts[:8]],init['population'])


def test_C_direct_points_never_call_DE_and_evaluate_declared_parameters(tmp_path,monkeypatch):
    import dm_discovery.joint_search as driver
    monkeypatch.setattr(driver,'optimize',lambda *a,**k:pytest.fail('C called DE'))
    out=tmp_path/'c';s=run(ROOT,cfg(rounds=1),out)
    assert s['de_point_evaluations']==0 and s['direct_point_evaluations']==8
    points=json.loads((out/'points/0001.json').read_text())
    ctx=json.loads((out/'contexts/0001.json').read_text())
    proposal=json.loads(MockProvider().propose(ctx,{})['text'])
    for actual,expected in zip(points,proposal['points']):
        assert actual['origin']=='agent'
        assert actual['parameters']['selected']==expected['selected']
        assert actual['parameters']['mass_GeV']==pytest.approx(expected['mass_GeV'],rel=1e-14)
    assert [p['origin'] for p in points].count('broad')==2


@pytest.mark.parametrize('arm',['A','B','C'])
def test_checkpoint_resume_and_finished_replay_have_no_duplicate_work(tmp_path,arm):
    c=cfg(arm);out=tmp_path/arm
    first=run(ROOT,c,out,pause_after_round=True)
    assert first['status']=='paused' and first['rounds_completed']==1
    done=run(ROOT,c,out,resume=True)
    assert done['status']=='completed' and done['rounds_completed']==4
    journal=(out/'work.jsonl').read_bytes()
    again=run(ROOT,c,out,resume=True)
    assert {k:v for k,v in again.items() if k!='timing'}=={k:v for k,v in done.items() if k!='timing'}
    assert journal==(out/'work.jsonl').read_bytes()
    assert done['mock_calls']==4 and done['api_calls_reserved']==0
    assert done['unresolved_work']==0


def test_feedback_is_retrievable_with_counterexamples_and_mock_uses_it(tmp_path):
    out=tmp_path/'feedback';c=cfg(rounds=25,point_budget=200)
    s=run(ROOT,c,out)
    assert s['rounds_completed']==25
    contexts=[json.loads(p.read_text()) for p in sorted((out/'contexts').glob('*.json'))]
    assert any(x['parameter_memory'] and x['relationship_memory'] for x in contexts[1:])
    parents=[]
    for p in (out/'work/provider').glob('*.json'):
        reply=json.loads(p.read_text())['value'];parents.append(reply.get('mock_parent_point'))
    assert any(parents)
    rows=[json.loads(p.read_text()) for p in sorted((out/'rounds').glob('*.json'))]
    points=read_points(rows,out)
    assert len(points)==200
    assert len({p['id'] for p in points})==200
    selected=retrieve(points,rows[-1]['policy']['suggested_support'],12)
    assert min(p['q'] for p in selected)<max(p['q'] for p in selected)


def evidence(label,q,status='scored',value=1.):
    return dict(id=label,label=label,origin='agent',status=status,q=q,reward=q,
        structure_id='same',branch='elastic',delta_keV=0.,
        parameters=dict(mass_GeV=1000.,splitting_coordinate=0.,selected=[dict(tensor_id='SS',degree=0,proton0=value)]))


@pytest.mark.parametrize('q,status,expected',[(2.,'scored','supported_ordering'),(-2.,'scored','contradicted_ordering'),
    (1e-7,'scored','inconclusive'),(None,'unsupported_physics','inconclusive'),(None,'numerical_unresolved','inconclusive')])
def test_relationships_require_real_scored_evidence(q,status,expected):
    claim=Relationship(hypothesis='Local sign check',left='batch:a',right='history:b',expected='greater')
    a=evidence('a',q,status,value=-1.);b=evidence('b',0.,value=1.)
    result=compare_relationships([claim],[a],[b])[0]
    assert result['status']==expected
    assert result['evidence']==['a','b'] and result['controlled_single_coordinate']


def test_unknown_reference_and_same_point_do_not_validate_a_relationship():
    claim=Relationship(hypothesis='Unverifiable',left='batch:a',right='history:absent',expected='greater')
    assert compare_relationships([claim],[evidence('a',2.)],[])[0]['reason']=='unknown_evidence_reference'
    same=claim.model_copy(update={'right':'batch:a'})
    assert compare_relationships([same],[evidence('a',2.)],[])[0]['reason']=='no_parameter_or_structure_change'


class FailingEvaluator(MockEvaluator):
    def evaluate(self,item,card):
        return self.ledger.perform('physics',dict(card=card.identity),lambda:dict(
            status='unsupported_physics',q=None,reward=None,failure_class='missing_nuclear_response',
            failure=dict(category='capability_gap',code='missing_nuclear_response'),card=card.model_dump(mode='json')))['value']


def test_missing_response_does_not_stop_C_or_become_negative_reward(tmp_path):
    out=tmp_path/'missing';s=run(ROOT,cfg(),out,evaluator_factory=FailingEvaluator)
    assert s['rounds_completed']==4 and s['best_q'] is None
    assert s['outcome_counts']=={'unsupported_physics':32}
    assert s['relationship_counts']=={'inconclusive':4}
    assert json.loads((out/'contexts/0002.json').read_text())['capability_gaps']


def test_resume_changed_contract_refused_and_memory_isolated(tmp_path):
    out=tmp_path/'c';run(ROOT,cfg(rounds=1),out)
    with pytest.raises((ValueError,RuntimeError)):
        run(ROOT,cfg(rounds=2),out,resume=True)
    run(ROOT,cfg('B',rounds=1),tmp_path/'b')
    assert json.loads((tmp_path/'b/contexts/0001.json').read_text())['parameter_memory']==[]


def test_corrupted_point_memory_is_not_loaded(tmp_path):
    out=tmp_path/'c';run(ROOT,cfg(rounds=1),out)
    row=json.loads((out/'rounds/0001.json').read_text())
    (out/'points/0001.json').write_text('[]')
    with pytest.raises(RuntimeError,match='Changed point'):
        read_points([row],out)


def test_invalid_proposal_continues_and_provider_failure_stops_without_reissue(tmp_path):
    class Invalid(MockProvider):
        def propose(self,context,schema):
            if context['round']==1:return dict(text='{}')
            return super().propose(context,schema)
    s=run(ROOT,cfg(),tmp_path/'invalid',provider=Invalid())
    assert s['rounds_completed']==4 and s['point_evaluations']==24
    class Broken(MockProvider):
        def propose(self,context,schema):return dict(provider_failure=dict(code='unknown_transport_outcome',outcome_unknown=True))
    out=tmp_path/'broken';s=run(ROOT,cfg(),out,provider=Broken())
    again=run(ROOT,cfg(),out,provider=Broken(),resume=True)
    assert s['status']=='blocked' and s['mock_calls']==again['mock_calls']==1


def test_live_calls_require_explicit_opt_in(tmp_path):
    class Live(MockProvider):offline=False
    with pytest.raises(ValueError,match='opt-in'):
        run(ROOT,cfg(),tmp_path/'live',provider=Live())


def test_optional_population_does_not_change_legacy_DE(tmp_path):
    import importlib.util
    path=ROOT/'benchmarks/joint_search_20261024/baseline/src/dm_discovery/unified_agent.py'
    spec=importlib.util.spec_from_file_location('dm_discovery._baseline_joint_optimize',path)
    legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
    c,ctx,raw,(_,items,_)=parsed(tmp_path,cfg('B',rounds=1,search_metric='reward'))
    runtime=runtime_config(c);item=items[0]
    outputs=[]
    for name in ('old','explicit_default','saved_baseline'):
        out=tmp_path/name;out.mkdir();ledger=JointLedger(out,runtime);ev=MockEvaluator(ROOT,runtime,ledger)
        kwargs={'initial_population':None} if name=='explicit_default' else {}
        implementation=legacy.optimize if name=='saved_baseline' else optimize
        outputs.append(implementation(item,runtime,ledger,ev,1,**kwargs))
    assert outputs[0]==outputs[1]
    # New diagnostics are additive. This scored fixture must retain the exact
    # legacy trajectory and every pre-existing field, including solver output.
    added={'best_q','best_reward','search_objective','DE_solver_success','optimizer_status'}
    assert set(outputs[0])-set(outputs[2])==added
    assert outputs[0]['DE_solver_success']==outputs[2]['DE_converged']
    assert outputs[0]['optimizer_status']==outputs[0]['optimization_feedback']['optimizer_status']
    legacy_view=json.loads(json.dumps({k:v for k,v in outputs[0].items() if k not in added}))
    assert legacy_view['optimization_feedback']['solver'].pop('convergence_requires_scored_point') is True
    assert legacy_view==outputs[2]
    out=tmp_path/'bad';out.mkdir();ledger=JointLedger(out,runtime)
    with pytest.raises(ValueError,match='population'):
        optimize(item,runtime,ledger,MockEvaluator(ROOT,runtime,ledger),1,initial_population=[[100.]])


@pytest.mark.parametrize('arm',['B','C'])
def test_actual_parallel_workers_match_serial(tmp_path,arm):
    c=cfg(arm,rounds=2)
    a=run(ROOT,c,tmp_path/'serial')
    b=run(ROOT,c.model_copy(update={'workers':2}),tmp_path/'parallel')
    assert a['best_q']==b['best_q'] and a['point_evaluations']==b['point_evaluations']
    for i in (1,2):
        assert (tmp_path/f'serial/points/{i:04d}.json').read_bytes()==(tmp_path/f'parallel/points/{i:04d}.json').read_bytes()


def test_unknown_point_reservation_is_not_replayed(tmp_path):
    c=cfg();rt=runtime_config(c);ledger=JointLedger(tmp_path,rt)
    identity={'point':1};ledger.reserve('point',identity)
    with pytest.raises(IncompleteWork):ledger.perform('point',identity,lambda:pytest.fail('replayed'))

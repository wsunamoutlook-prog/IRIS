"""Offline control-plane tests, explicitly not experimental/LLM validation."""
import json
from pathlib import Path
import pytest
from dm_discovery.schemas import digest
from dm_discovery.agent_providers import (AgentCard, Proposal, ProviderConfig, MockProvider,
    OpenAIResponsesProvider, parse_proposal, strict_json, _schema)
from dm_discovery.amplitude_agent import (AgentConfig, Ledger, BudgetExceeded, IncompleteWork,
    run_agent, context_for, initial_memory)


def card(**updates):
    d=dict(form='polynomial',mass_GeV=1000.,delta_keV=350.,neutron_ratio=1.,a0=1.,a1=0.,
           mediator_GeV=None,intermediate_GeV=None,kappa_GeV=None)
    return AgentCard.model_validate(d|updates)


class ToyEvaluator:
    contract=dict(dataset_hash='test-fixture',inference_tier='synthetic_test',version='toy-controller-test')
    def __init__(self):self.calls=0
    def evaluate(self,c,directory,ledger):
        self.calls+=1
        stress=0. if c.delta_keV else .25
        result=ledger.perform('physics',{'card':c.identity},lambda:dict(
            status='conditional_completed',feedback=dict(baseline_q0=6.,stress_min_q0=stress),
            inference_tier='synthetic_test',global_pvalue=None))
        return result['value']


@pytest.fixture
def root(tmp_path):
    p=tmp_path/'repo';p.mkdir();(p/'src').mkdir();(p/'tests').mkdir()
    return p


def proposal(context,c=None):
    return dict(round=context['round'],memory_hash=context['memory_hash'],strategy='Feedback test',
        candidates=[dict(id='test_card',rationale='Offline validation',card=(c or card()).model_dump(mode='json'))])


def test_automatic_feedback_loop_and_no_work_on_resume(root,tmp_path):
    cfg=AgentConfig(analysis_id='test',candidates_per_round=1)
    e=ToyEvaluator();out=tmp_path/'run'
    s=run_agent(root,cfg,out,evaluator=e)
    assert s['status']=='completed' and e.calls==3
    assert s['counters']['mock_calls']==3 and s['counters']['external_api_calls']==0
    memory=json.loads((out/'memory.json').read_text())['memory']
    cards=[r['card'] for r in memory['candidates']]
    assert cards[0]['delta_keV']==350 and cards[1]['delta_keV']==0 and cards[1]['a1']==1
    assert cards[2]['mass_GeV']==1250
    before=(out/'journal.jsonl').read_bytes();e2=ToyEvaluator()
    s2=run_agent(root,cfg,out,resume=True,evaluator=e2)
    assert e2.calls==0 and s2==s and (out/'journal.jsonl').read_bytes()==before


def test_mock_changes_when_feedback_changes():
    cfg=AgentConfig(analysis_id='test');m=initial_memory();c=card()
    m['candidates']=[dict(round=1,id='one',card=c.model_dump(mode='json'),shape_hash=c.shape_identity,
        rationale='fixture',result=dict(status='conditional_completed',feedback=dict(stress_min_q0=0.)))]
    low=MockProvider().propose(context_for(cfg,m,2))
    m['candidates'][0]['result']['feedback']['stress_min_q0']=2.
    high=MockProvider().propose(context_for(cfg,m,2))
    assert strict_json(low['text'])['candidates'][0]['card']['delta_keV']==0
    assert strict_json(high['text'])['candidates'][0]['card']['delta_keV']==350


def test_assistant_pause_submit_feedback_resume(root,tmp_path):
    cfg=AgentConfig(analysis_id='assistant_test',provider=ProviderConfig(kind='assistant_file'),max_rounds=2)
    e=ToyEvaluator();out=tmp_path/'assistant'
    assert run_agent(root,cfg,out,evaluator=e)['status']=='awaiting_assistant_proposal'
    assert e.calls==0
    context=json.loads((out/'round_01/context.json').read_text());p=tmp_path/'proposal.json'
    p.write_text(json.dumps(proposal(context)))
    s=run_agent(root,cfg,out,resume=True,proposal_path=p,evaluator=e)
    assert s['status']=='awaiting_assistant_proposal' and e.calls==1
    context=json.loads((out/'round_02/context.json').read_text())
    assert context['memory']['candidates'][0]['result']['feedback']['stress_min_q0']==0
    p.write_text(json.dumps(proposal(context,card(delta_keV=0,a0=0,a1=1))))
    s=run_agent(root,cfg,out,resume=True,proposal_path=p,evaluator=e)
    assert s['status']=='completed' and e.calls==2 and s['counters']['assistant_proposals']==2


@pytest.mark.parametrize('change',[
    {'a0':0,'a1':0},{'mass_GeV':float('nan')},{'delta_keV':-10},{'a1':17},
    {'form':'AA'},{'F':'__import__("os").system("anything")'},
    {'form':'scalar_pole','mediator_GeV':1.,'a1':1.},
    {'form':'scalar_loop','mediator_GeV':1.}, {'halo':{}}, {'spin':1.}
])
def test_strict_amplitude_rejections(change):
    with pytest.raises(ValueError):card(**change)


def test_poles_loops_and_normalization_dedup():
    assert card().shape_identity==card(a0=-2).shape_identity
    assert card(a0=1,a1=2).shape_identity==card(a0=2,a1=4).shape_identity
    assert card(a0=1,a1=2).shape_identity!=card(a0=1,a1=-2).shape_identity
    assert card(neutron_ratio=1).shape_identity!=card(neutron_ratio=-1).shape_identity
    p=card(form='scalar_pole',mediator_GeV=1.)
    l=card(form='scalar_loop',mediator_GeV=1.,intermediate_GeV=.3,kappa_GeV=0.)
    assert p.shape_identity==l.shape_identity


@pytest.mark.parametrize('text',['{"a":1,"a":2}','{"a":NaN}','not JSON','[Infinity]'])
def test_non_json_rejected(text):
    with pytest.raises(ValueError):strict_json(text)


def test_memory_reference_and_candidate_budget():
    ctx=context_for(AgentConfig(analysis_id='test',candidates_per_round=1),initial_memory(),1)
    p=proposal(ctx);p['memory_hash']='0'*64
    with pytest.raises(ValueError):parse_proposal(json.dumps(p),ctx)
    p=proposal(ctx);p['candidates']*=2;p['candidates'][1]=dict(p['candidates'][1],id='other')
    with pytest.raises(ValueError):parse_proposal(json.dumps(p),ctx)


def test_bad_proposal_is_feedback_not_physical_exclusion(root,tmp_path):
    class Bad:
        kind='mock'
        def propose(self,_):return dict(text='{"F":"evil code"}',source='bad_offline_fixture')
    e=ToyEvaluator();out=tmp_path/'bad'
    s=run_agent(root,AgentConfig(analysis_id='bad',max_rounds=1),out,evaluator=e,provider=Bad())
    assert s['status']=='completed_with_failures' and e.calls==0
    m=json.loads((out/'memory.json').read_text())['memory']
    assert m['failures'][0]['reason']=='strict_schema_or_memory_rejection'


def test_changed_source_config_data_and_artifacts_reject(root,tmp_path):
    cfg=AgentConfig(analysis_id='test',max_rounds=1);e=ToyEvaluator();out=tmp_path/'r'
    run_agent(root,cfg,out,evaluator=e)
    with pytest.raises(ValueError):run_agent(root,AgentConfig(analysis_id='other',max_rounds=1),out,resume=True,evaluator=e)
    e.contract=dict(e.contract,dataset_hash='changed')
    with pytest.raises(ValueError):run_agent(root,cfg,out,resume=True,evaluator=e)
    e.contract=ToyEvaluator.contract
    p=out/'round_01/candidate_01/result.json';p.write_text('{}')
    with pytest.raises(RuntimeError,match='evidence changed'):run_agent(root,cfg,out,resume=True,evaluator=e)


def test_reservations_budget_unknown_outcome_and_torn_journal(tmp_path):
    cfg=AgentConfig(analysis_id='test',max_rounds=1,max_profile_calls=1,max_total_reserved_evaluations=5)
    l=Ledger(tmp_path,cfg)
    assert l.perform('profile',{'job':1},lambda:dict(optimizer_evaluations=3,converged=True),units=5)['status']=='returned'
    with pytest.raises(BudgetExceeded):l.perform('profile',{'job':2},lambda:{},units=5)
    identity={'job':'unknown'};key=digest(identity)
    l.append(event='reserved',kind='provider',key=key,units=1800,identity=identity)
    l2=Ledger(tmp_path,cfg);calls=[]
    with pytest.raises(IncompleteWork):l2.perform('provider',identity,lambda:calls.append(1))
    assert calls==[] and l2.counters()['unresolved_work']==1
    with (tmp_path/'journal.jsonl').open('a') as f:f.write('{')
    with pytest.raises(RuntimeError,match='integrity'):Ledger(tmp_path,cfg)


def test_saved_result_before_completion_event_recovers_without_replay(tmp_path):
    from dm_discovery.storage import write_json
    cfg=AgentConfig(analysis_id='test');l=Ledger(tmp_path,cfg);identity={'job':1};key=digest(identity)
    l.append(event='reserved',kind='provider',key=key,units=1800,identity=identity)
    write_json(l.result_path('provider',key),dict(status='returned',value={'text':'saved'},duration_seconds=1.))
    l2=Ledger(tmp_path,cfg);calls=[]
    r=l2.perform('provider',identity,lambda:calls.append(1))
    assert r['value']['text']=='saved' and calls==[] and l2.counters()['unresolved_work']==0


def test_offline_api_request_parser_and_credential_not_logged(monkeypatch):
    monkeypatch.setenv('OFFLINE_TEST_KEY','private-test-token')
    cfg=ProviderConfig(kind='openai_responses',model='declared-test-model',key_env='OFFLINE_TEST_KEY',max_api_calls=1)
    ctx=context_for(AgentConfig(analysis_id='api_fixture'),initial_memory(),1);seen=[]
    def transport(payload,key,timeout):
        seen.append(payload);assert key=='private-test-token' and timeout<=60
        assert payload['store'] is False and 'tools' not in payload and 'previous_response_id' not in payload
        assert payload['text']['format']['type']=='json_schema'
        return dict(status='completed',id='offline-test',output=[dict(type='message',content=[
            dict(type='output_text',text=json.dumps(proposal(ctx)))])],usage=dict(input_tokens=100,output_tokens=200,total_tokens=300))
    reply=OpenAIResponsesProvider(cfg,transport=transport).propose(ctx)
    assert parse_proposal(reply['text'],ctx).round==1
    assert 'private-test-token' not in json.dumps(reply) and 'private-test-token' not in json.dumps(seen)
    with pytest.raises(ValueError,match='disabled'):OpenAIResponsesProvider(cfg)


@pytest.mark.parametrize('response',[
    {'status':'incomplete'}, {'status':'completed','output':[]},
    {'status':'completed','output':[{'type':'message','content':[{'type':'refusal'}]}]},
    {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{}'}]}]},
])
def test_api_bad_responses_no_implicit_retry(monkeypatch,response):
    monkeypatch.setenv('OFFLINE_TEST_KEY','secret')
    cfg=ProviderConfig(kind='openai_responses',model='test',key_env='OFFLINE_TEST_KEY',max_api_calls=1)
    calls=[]
    def t(*_):calls.append(1);return response
    p=OpenAIResponsesProvider(cfg,transport=t)
    with pytest.raises((RuntimeError,ValueError)):p.propose(context_for(AgentConfig(analysis_id='test'),initial_memory(),1))
    assert len(calls)==1


def test_api_transport_exception_sanitized(monkeypatch):
    monkeypatch.setenv('OFFLINE_TEST_KEY','secret')
    cfg=ProviderConfig(kind='openai_responses',model='test',key_env='OFFLINE_TEST_KEY',max_api_calls=1)
    def bad(*_):raise RuntimeError('Authorization Bearer secret')
    with pytest.raises(RuntimeError) as e:
        OpenAIResponsesProvider(cfg,transport=bad).propose(context_for(AgentConfig(analysis_id='test'),initial_memory(),1))
    assert 'secret' not in str(e.value) and e.value.__suppress_context__


def test_external_failure_stops_and_consumes_call(root,tmp_path):
    class FailedAPI:
        kind='openai_responses'
        def __init__(self):self.calls=0
        def propose(self,_):self.calls+=1;raise RuntimeError('Unknown charged outcome')
    cfg=AgentConfig(analysis_id='test',provider=ProviderConfig(kind='openai_responses',model='test',max_api_calls=1))
    p=FailedAPI();out=tmp_path/'api';s=run_agent(root,cfg,out,evaluator=ToyEvaluator(),provider=p)
    assert s['status']=='provider_failed_no_automatic_retry' and p.calls==1
    assert s['counters']['external_api_calls'] is None and s['counters']['reserved_api_calls']==1
    s2=run_agent(root,cfg,out,resume=True,evaluator=ToyEvaluator(),provider=p)
    assert s2['status']=='provider_failed_no_automatic_retry'
    assert p.calls==1


def test_schema_all_object_fields_required_and_no_tuple_prefix_items():
    schema=_schema()
    def visit(x):
        if isinstance(x,dict):
            assert 'prefixItems' not in x and 'default' not in x
            if x.get('type')=='object':
                assert set(x['required'])==set(x['properties']) and x['additionalProperties'] is False
            for v in x.values():visit(v)
        elif isinstance(x,list):
            for v in x:visit(v)
    visit(schema)


def test_copied_physics_helpers_remain_exactly_preserved():
    import ast
    root=Path(__file__).resolve().parents[1]
    def bodies(path):
        tree=ast.parse(path.read_text())
        return {n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,ast.FunctionDef)}
    old=bodies(root/'benchmarks/amplitude_lz_campaign.py');new=bodies(root/'src/dm_discovery/amplitude_lz_evaluator.py')
    for name in ('amplitude_audit','signal_template','interpolate_kernel','load_prepared'):
        assert old[name]==new[name]


def test_cached_input_corruption_detected():
    from dm_discovery.amplitude_lz_evaluator import verified_inputs
    root=Path(__file__).resolve().parents[1]
    contract=verified_inputs(root)
    assert contract['dataset_hash']=='c1191aea9ee7935ca1e7a13368227dea8710f5b3bb0433007f88f886073bc91c'
    assert contract['inference_tier']=='approximate_recast' and not contract['official_reproduction']


def test_normalization_duplicate_does_not_repeat_physics(root,tmp_path):
    class Duplicates:
        kind='mock'
        def propose(self,context):
            p=proposal(context);p['candidates'].append(dict(id='duplicate',rationale='Opposite normalization',
                card=card(a0=-2).model_dump(mode='json')))
            return dict(text=json.dumps(p),source='offline_duplicate_test')
    e=ToyEvaluator();out=tmp_path/'duplicates'
    s=run_agent(root,AgentConfig(analysis_id='test',max_rounds=1),out,evaluator=e,provider=Duplicates())
    assert e.calls==1 and s['submitted_cards']==2 and s['unique_spectral_cards']==1
    memory=json.loads((out/'memory.json').read_text())['memory']
    assert memory['candidates'][1]['result']['status']=='duplicate_spectral_shape'


def test_numerical_failure_has_no_rank_or_exclusion(root,tmp_path):
    class FailedFit(ToyEvaluator):
        def evaluate(self,*_):return dict(status='conditional_incomplete',ranking_eligible=False,global_pvalue=None)
    out=tmp_path/'failure'
    s=run_agent(root,AgentConfig(analysis_id='test',max_rounds=1),out,evaluator=FailedFit())
    assert s['status']=='completed_with_failures'
    r=json.loads((out/'memory.json').read_text())['memory']['candidates'][0]['result']
    assert 'feedback' not in r and 'excluded' not in r and not r['ranking_eligible']


def test_changed_source_blocks_resume(root,tmp_path):
    cfg=AgentConfig(analysis_id='test',max_rounds=1);out=tmp_path/'source'
    run_agent(root,cfg,out,evaluator=ToyEvaluator())
    (root/'src/new.py').write_text('# different source\n')
    with pytest.raises(ValueError,match='Cannot resume'):run_agent(root,cfg,out,resume=True,evaluator=ToyEvaluator())


def test_physics_failure_retains_diagnostic_but_provider_failure_does_not(tmp_path):
    l=Ledger(tmp_path,AgentConfig(analysis_id='test'))
    def bad_physics():raise ArithmeticError('Declared signal quadrature failed')
    r=l.perform('physics',{'job':1},bad_physics)
    assert r['reason']=='Declared signal quadrature failed'
    def bad_provider():raise RuntimeError('secret credential from remote error')
    r=l.perform('provider',{'job':2},bad_provider)
    assert 'reason' not in r and 'secret' not in json.dumps(r)


def test_reserved_api_budget_is_not_confirmed_api_calls(tmp_path):
    cfg=AgentConfig(analysis_id='test',provider=ProviderConfig(kind='openai_responses',model='test',max_api_calls=1))
    l=Ledger(tmp_path,cfg);identity={'unknown_call':1}
    l.append(event='reserved',kind='provider',key=digest(identity),units=1800,identity=identity)
    l=Ledger(tmp_path,cfg)
    assert l.counters()['reserved_api_calls']==1 and l.counters()['external_api_calls'] is None
    assert l.counters()['successful_api_responses']==0


def test_amplitude_guard_checks_both_nucleon_couplings(monkeypatch):
    import dm_discovery.amplitude_lz_evaluator as e
    c=card(neutron_ratio=4).amplitude()
    audit=e.checked_amplitude_audit(c)
    for point in audit['tree_check']['points']:
        assert point['max_proton_neutron_norm_upper_bound']==4*point['partial_wave_norm_upper_bound']
    monkeypatch.setattr(e,'amplitude_audit',lambda _:dict(tree_check=dict(points=[
        dict(sqrt_s_GeV=1001.,partial_wave_norm_upper_bound=.2)])))
    with pytest.raises(ValueError,match='p/n coupling'):e.checked_amplitude_audit(c)


def test_loop_ratio_guard_covers_declared_backscatter_endpoints():
    from dm_discovery.amplitude_lz_evaluator import checked_amplitude_audit
    good=card(form='scalar_loop',a0=1,a1=0,mediator_GeV=.2,intermediate_GeV=.1,kappa_GeV=.2).amplitude()
    assert len(checked_amplitude_audit(good)['loop_cuts'])==3
    bad=card(form='scalar_loop',a0=1,a1=0,mediator_GeV=.2,intermediate_GeV=.1,kappa_GeV=100).amplitude()
    with pytest.raises(ValueError,match='perturbative domain'):checked_amplitude_audit(bad)

"""Offline provider faults and bounded-context stress, not live API validation."""
import io
import json
from pathlib import Path
from urllib.error import HTTPError
import pytest
from dm_discovery.agent_providers import ProviderConfig,strict_json,http_transport
from dm_discovery.unified_provider import UnifiedResponsesProvider,UnifiedMockProvider,grammar
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unified_agent import run
from dm_discovery.unified_context import bounded_context,encode_context
from dm_discovery.schemas import digest
from test_unified_agent import FixtureEvaluator,root,context,proposal


def provider_config(**kwargs):
    return ProviderConfig(kind='openai_responses',model='offline-test-model',max_api_calls=3,
        key_env='DM_TEST_READINESS_KEY',max_context_bytes=100000,**kwargs)


def reply(text=None,**kwargs):
    d=dict(status='completed',id='resp_offline',output=[dict(type='message',content=[dict(type='output_text',text=text or json.dumps(proposal()))])],
        usage=dict(input_tokens=30,output_tokens=40,total_tokens=70))
    d.update(kwargs);return d


@pytest.mark.parametrize('failure,code',[
    ('timeout','transport_outcome_unknown'),('401','authentication'),('429','rate_limit'),
    ('500','server_error'),('incomplete','incomplete_response'),('refusal','refusal'),('malformed','malformed_response')])
def test_provider_fault_stops_and_resume_does_not_call_again(root,tmp_path,monkeypatch,failure,code):
    monkeypatch.setenv('DM_TEST_READINESS_KEY','offline-placeholder')
    calls=[]
    def transport(*args):
        calls.append(1)
        if failure=='timeout':raise TimeoutError('secret-looking-exception-text-must-not-be-saved')
        if failure.isdecimal():raise HTTPError('https://api.openai.com/v1/responses',int(failure),'private-error-body',{},None)
        if failure=='incomplete':return reply(status='incomplete',incomplete_details={'reason':'max_output_tokens'})
        if failure=='refusal':return reply(output=[dict(type='message',content=[dict(type='refusal',refusal='not logged')])])
        return reply(output=None)
    pc=provider_config();cfg=UnifiedConfig(analysis_id='fault',max_rounds=3,provider=pc)
    provider=UnifiedResponsesProvider(pc,transport=transport);out=tmp_path/'run'
    a=run(root,cfg,out,provider=provider,evaluator_factory=FixtureEvaluator)
    assert a['status']=='blocked' and a['error']['code']==code
    assert len(calls)==1 and a['counters']['reserved']['provider']==1
    assert a['counters']['reserved']['physics']==0 and a['counters']['real_api_calls']==0
    assert a['memory'][0]['provider_failure']['code']==code
    if failure in ('incomplete','refusal'):
        assert a['counters']['reported_tokens']['total_tokens']==70
        assert a['counters']['successful_api_responses']==0
    b=run(root,cfg,out,provider=provider,evaluator_factory=FixtureEvaluator,resume=True)
    assert a['counters']==b['counters'] and b['status']=='blocked' and len(calls)==1
    saved=''.join(p.read_text() for p in out.rglob('*.json'))
    assert 'offline-placeholder' not in saved and 'private-error-body' not in saved
    assert 'secret-looking-exception-text' not in saved


def test_missing_credential_fails_before_output_or_reservation(root,tmp_path,monkeypatch):
    monkeypatch.delenv('DM_TEST_READINESS_KEY',raising=False)
    pc=provider_config();cfg=UnifiedConfig(analysis_id='nokey',provider=pc)
    provider=UnifiedResponsesProvider(pc,transport=lambda *a:pytest.fail('network'))
    with pytest.raises(ValueError,match='credential'):
        run(root,cfg,tmp_path/'unused',provider=provider,evaluator_factory=FixtureEvaluator)
    assert not (tmp_path/'unused').exists()


@pytest.mark.parametrize('bad_input',['native_card','coordinate_index'])
def test_invalid_native_card_is_feedback_not_transport_failure(root,tmp_path,monkeypatch,bad_input):
    monkeypatch.setenv('DM_TEST_READINESS_KEY','offline-placeholder');seen=[]
    def transport(payload,*args):
        ctx=json.loads(payload['input']);seen.append(ctx)
        text=UnifiedMockProvider().propose(ctx)['text']
        if ctx['round']==1:
            p=json.loads(text)
            if bad_input=='native_card':p['candidates'][0]['amplitude_json']='{"invented":1}'
            else:p['candidates'][0]['coordinates']=[dict(path='terms.999.proton.value',lower=-1,upper=1,scale='linear')]
            text=json.dumps(p)
        else:assert ctx['memory'][0]['validation_error']
        return reply(text)
    pc=provider_config();cfg=UnifiedConfig(analysis_id='repair',max_rounds=2,de_generations=0,provider=pc)
    result=run(root,cfg,tmp_path/'repair',provider=UnifiedResponsesProvider(pc,transport=transport),evaluator_factory=FixtureEvaluator)
    assert result['status']=='completed' and len(seen)==2
    assert result['memory'][1]['best'] and result['counters']['reserved']['de']==5
    assert result['proposal_validation_failures']==1 and result['has_scored_result']


def test_mock_handles_explicitly_omitted_cards():
    ctx=context(memory=[dict(best=dict(reward=9.,card_omitted=True,card_hash='0'*64))])
    assert json.loads(UnifiedMockProvider().propose(ctx)['text'])['candidates']


def test_context_keeps_full_hash_and_physical_witness_under_budget():
    memory=[]
    for i in range(80):
        memory.append(dict(round=i//4+1,candidate_id=f'candidate_{i}',family=('scalar','fermion','vector')[i%3],
            best=dict(status='scored',reward=float(80-i),q=float(80-i),card={'large_F':list(range(2000))}),
            failures=[dict(status='physical_rejection',card={'large_F':list(range(2000))},
                failure=dict(code='partial_wave_bound',measured_norm=.8,limit=.5,witness={'kinetic_GeV':.5,'nucleon':'neutron'}))],
            outcome_counts={'scored':1,'physical_rejection':1}))
    full=dict(round=20,memory=memory,memory_hash=digest(memory),grammar=grammar())
    out=bounded_context(full,50000)
    assert len(encode_context(out).encode())<=50000 and out['memory_selection']['compacted']
    assert out['memory_hash']==digest(memory) and len(full['memory'])==80
    assert len(out['history_summary']['best_by_family'])==3
    assert out['history_summary']['failure_witnesses'][0]['failure']['witness']['kinetic_GeV']==.5
    assert any(r['candidate_id']=='candidate_0' for r in out['memory'])
    assert out==bounded_context(full,50000)


def test_twenty_round_four_candidate_graph_and_resume_with_bounded_context(root,tmp_path):
    class Provider(UnifiedMockProvider):
        def propose(self,ctx):
            assert len(encode_context(ctx).encode())<=60000
            p=json.loads(super().propose(ctx)['text'])
            p['candidates']=[dict(p['candidates'][0],id=f'c{ctx["round"]}_{i}',coordinates=[],rationale='bounded stress') for i in range(4)]
            return dict(text=json.dumps(p),usage=None,source='deterministic_feedback_mock')
    cfg=UnifiedConfig(analysis_id='long',max_rounds=20,candidates_per_round=4,
        # The explicit physics contract adds ~10 KiB to the former schemas.
        provider=ProviderConfig(max_context_bytes=60000),max_de_calls=80,max_physics_calls=100)
    a=run(root,cfg,tmp_path/'long',provider=Provider(),evaluator_factory=FixtureEvaluator)
    assert a['status']=='completed' and a['rounds_completed']==20 and len(a['memory'])==80
    ctx=json.loads((tmp_path/'long/contexts/round_20.json').read_text())
    assert ctx['memory_selection']['compacted'] and ctx['memory_hash']==digest(a['memory'][:-4])
    b=run(root,cfg,tmp_path/'long',provider=Provider(),evaluator_factory=FixtureEvaluator,resume=True)
    assert a['counters']==b['counters']


def test_http_response_and_proposal_have_distinct_size_limits(monkeypatch):
    raw=json.dumps({'padding':'x'*70000}).encode()
    class Response(io.BytesIO):pass
    class Opener:
        def open(self,*args,**kwargs):return Response(raw)
    monkeypatch.setattr('dm_discovery.agent_providers.build_opener',lambda *a:Opener())
    assert len(http_transport({},'offline-placeholder',1)['padding'])==70000
    with pytest.raises(ValueError,match='bounded'):strict_json(raw.decode())


def test_preflight_collects_missing_inputs_without_transport(tmp_path,monkeypatch):
    from dm_discovery.unified_preflight import preflight
    monkeypatch.delenv('DM_TEST_READINESS_KEY',raising=False)
    monkeypatch.setattr('dm_discovery.unified_provider.http_transport',lambda *a:pytest.fail('network'))
    r=preflight(tmp_path,UnifiedConfig(analysis_id='preflight',provider=provider_config()))
    assert r['status']=='blocked' and r['real_api_calls']==0
    failed={x['name'] for x in r['checks'] if x['status']=='blocked'}
    assert {'current_source_validation','frozen_inputs_and_forward_assets','credential_presence'}<=failed


def test_placeholder_model_never_reaches_transport(monkeypatch):
    monkeypatch.setenv('DM_TEST_READINESS_KEY','offline-placeholder')
    pc=provider_config().model_copy(update={'model':'REPLACE_WITH_EXACT_MODEL_ID'})
    with pytest.raises(ValueError,match='exact API model'):
        UnifiedResponsesProvider(pc,transport=lambda *a:pytest.fail('network')).propose(context())

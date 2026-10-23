"""Offline long-run orchestration tests; no live account/model claims."""
import json
from pathlib import Path
import pytest

from dm_discovery.agent_providers import ProviderConfig
from dm_discovery.unified_schema import UnifiedConfig, UnifiedProposal
from dm_discovery.unified_provider import UnifiedMockProvider, UnifiedResponsesProvider
from dm_discovery.unified_agent import run
from dm_discovery.unified_campaign import drive, validation_streak
from test_unified_agent import FixtureEvaluator, root


class OnePointProvider(UnifiedMockProvider):
    def propose(self, context):
        r = super().propose(context)
        p = json.loads(r['text'])
        p['candidates'][0]['coordinates'] = []
        r['text'] = json.dumps(p)
        return r


def test_500_slots_schema_and_uninterrupted_graph(root, tmp_path):
    cfg = UnifiedConfig(analysis_id='offline500', max_rounds=500,
        max_de_calls=500, max_physics_calls=500)
    out = tmp_path/'campaign'
    kwargs = dict(provider=OnePointProvider(), evaluator_factory=FixtureEvaluator)
    result = run(root, cfg, out, **kwargs)
    assert result['status'] == 'completed' and result['rounds_completed'] == 500
    assert result['counters']['mock_calls'] == 500
    assert result['counters']['real_api_calls'] == 0
    assert result['counters']['reserved']['de'] == 500
    assert {x['family'] for x in result['memory']} == {'scalar','fermion_local','vector','fermion'}
    resumed = run(root, cfg, out, resume=True, **kwargs)
    assert resumed['counters'] == result['counters']
    assert resumed['memory'] == result['memory']
    for n in (21, 100, 500):
        ctx = json.loads((out/'contexts'/f'round_{n}.json').read_text())
        assert ctx['round'] == n
        assert len((out/'contexts'/f'round_{n}.json').read_bytes()) > 0
    with pytest.raises(ValueError):
        UnifiedConfig(analysis_id='over',max_rounds=501)


def test_500_live_contract_and_payload_are_bounded(monkeypatch):
    project = Path(__file__).resolve().parents[1]
    cfg = UnifiedConfig.model_validate_json((project/'configs/unified_live500_sol61_20261018.json').read_text())
    assert cfg.max_rounds == cfg.provider.max_api_calls == 500
    assert cfg.candidates_per_round == 1
    assert cfg.max_de_calls == 500 * 8 * 5 == cfg.max_physics_calls
    assert cfg.max_total_reserved_evaluations == cfg.max_profile_calls * cfg.max_profile_evaluations
    monkeypatch.setenv('OPENAI_API_KEY','offline-test-only')
    seen = []
    def transport(payload, key, timeout):
        seen.append(payload)
        return dict(status='incomplete', incomplete_details={'reason':'max_output_tokens'}, output=[])
    provider = UnifiedResponsesProvider(cfg.provider,transport=transport)
    result = provider.propose(dict(round=500,memory=[],memory_hash='0'*64))
    assert result['provider_failure']['code'] == 'incomplete_response'
    assert seen[0]['model'] == 'gpt-6.1-sol'
    assert seen[0]['reasoning'] == {'effort':'medium'}
    assert seen[0]['service_tier'] == 'default'
    assert 'tools' not in seen[0] and seen[0]['store'] is False
    assert UnifiedProposal.model_json_schema()['properties']['round']['maximum'] == 500
    with pytest.raises(ValueError):
        ProviderConfig(kind='openai_responses',model='gpt-6.1-sol',max_api_calls=501)


def test_chunked_driver_resumes_same_budget(root, tmp_path):
    cfg = UnifiedConfig(analysis_id='chunks',max_rounds=7)
    def runner(*args, **kwargs):
        return run(*args,provider=OnePointProvider(),evaluator_factory=FixtureEvaluator,**kwargs)
    out = tmp_path/'chunks'
    a = drive(root,cfg,out,rounds_this_job=3,runner=runner)
    assert a['exit_code'] == 75 and a['rounds_completed'] == 3
    b = drive(root,cfg,out,rounds_this_job=3,runner=runner)
    assert b['exit_code'] == 75 and b['rounds_completed'] == 6
    c = drive(root,cfg,out,rounds_this_job=3,runner=runner)
    assert c['exit_code'] == 0 and c['rounds_completed'] == 7
    final = json.loads((out/'summary.json').read_text())
    assert final['counters']['mock_calls'] == final['counters']['reserved']['de'] == 7
    d = drive(root,cfg,out,rounds_this_job=3,runner=runner)
    assert d['exit_code'] == 0
    assert json.loads((out/'summary.json').read_text())['counters'] == final['counters']


def test_driver_stops_bad_proposals_and_operator_stop(root,tmp_path):
    cfg = UnifiedConfig(analysis_id='invalid',max_rounds=500)
    class Bad:
        kind = 'mock'
        def propose(self, context):
            return dict(text='{}', source='mock', usage=None)
    def runner(*args,**kwargs):
        return run(*args,provider=Bad(),evaluator_factory=FixtureEvaluator,**kwargs)
    out=tmp_path/'invalid'
    result=drive(root,cfg,out,runner=runner)
    assert result['reason'] == 'three_consecutive_invalid_proposals'
    assert result['rounds_completed'] == 3
    again=drive(root,cfg,out,runner=runner)
    assert again['rounds_completed'] == 3
    assert json.loads((out/'summary.json').read_text())['counters']['mock_calls'] == 3
    result=drive(root,cfg,tmp_path/'stop',runner=runner,stop_requested=lambda:True)
    assert result['exit_code'] == 76 and not (tmp_path/'stop').exists()
    assert validation_streak([{'validation_error':'x'}, {'best':{} }]) == 0


def test_driver_time_limit_never_starts_extra_round(root,tmp_path):
    cfg=UnifiedConfig(analysis_id='time')
    times=iter([0.,2.,2.])
    result=drive(root,cfg,tmp_path/'time',max_seconds=1,
        clock=lambda:next(times),runner=lambda *a,**k:pytest.fail('budget exceeded'))
    assert result['exit_code']==75 and not (tmp_path/'time').exists()

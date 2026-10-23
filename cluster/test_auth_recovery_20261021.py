"""Offline recovery integration: no credentials, real API, or detector calculation."""
import json
from pathlib import Path
import sys
from urllib.error import HTTPError

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tests'))
from test_unified_agent import FixtureEvaluator, root
from dm_discovery.agent_providers import ProviderConfig
from dm_discovery.unified_agent import run
from dm_discovery.unified_provider import UnifiedMockProvider, UnifiedResponsesProvider
from dm_discovery.unified_schema import UnifiedConfig
from auth_recovery_20261021 import recover, file_hash
from dm_discovery.schemas import digest


def setup_run(root, tmp_path, monkeypatch, http_status=401, max_rounds=3, max_api_calls=3):
    monkeypatch.setenv('DM_OFFLINE_RECOVERY_KEY', 'offline-placeholder')
    pc = ProviderConfig(kind='openai_responses', model='offline-test-model',
        key_env='DM_OFFLINE_RECOVERY_KEY', max_api_calls=max_api_calls)
    cfg = UnifiedConfig(analysis_id='auth-recovery-fixture', max_rounds=max_rounds,
                        provider=pc, de_generations=0)
    seen = []
    def transport(payload, *_):
        context = json.loads(payload['input']); seen.append(context['round'])
        if context['round'] == 2:
            raise HTTPError('https://api.openai.com/v1/responses', http_status, 'not logged', {}, None)
        p = json.loads(UnifiedMockProvider().propose(context)['text'])
        p['candidates'][0]['coordinates'] = []
        return dict(status='completed', id='resp_offline',
            output=[dict(type='message', content=[dict(type='output_text', text=json.dumps(p))])],
            usage=dict(input_tokens=1, output_tokens=1, total_tokens=2))
    provider = UnifiedResponsesProvider(pc, transport=transport)
    out = tmp_path / 'run'
    kwargs = dict(provider=provider, evaluator_factory=FixtureEvaluator)
    initial = run(root, cfg, out, **kwargs)
    return cfg, out, kwargs, seen, initial


@pytest.mark.parametrize('http_status', [401, 403])
def test_explicit_resume_preserves_failure_and_cumulative_budget(root, tmp_path, monkeypatch, http_status):
    cfg, out, kwargs, seen, initial = setup_run(root, tmp_path, monkeypatch, http_status)
    assert seen == [1, 2] and initial['status'] == 'blocked'
    # Ordinary resume must still refuse to repeat a paid request.
    run(root, cfg, out, resume=True, **kwargs)
    assert seen == [1, 2]
    before = {str(p.relative_to(out)): file_hash(p) for p in out.rglob('*.json')}
    record = tmp_path / 'recovery'
    result = recover(root, out, cfg, record, expected_round=2,
                     credential_source='offline-only', authorization='explicit test authorization')
    assert result['next_round'] == 3 and result['paid_requests_sent'] == 0
    assert before == {str(p.relative_to(out)): file_hash(p) for p in out.rglob('*.json')}
    assert file_hash(record / 'checkpoints.before.sqlite') == result['checkpoint_backup_sha256']
    final = run(root, cfg, out, resume=True, **kwargs)
    assert seen == [1, 2, 3]
    assert final['status'] == 'completed' and final['rounds_completed'] == 3
    assert final['memory'][:2] == initial['memory']
    assert final['counters']['reserved']['provider'] == 3
    assert final['counters']['provider_failures'] == 1
    assert final['counters']['successful_api_responses'] == 2
    run(root, cfg, out, resume=True, **kwargs)
    assert seen == [1, 2, 3]
    with pytest.raises(ValueError, match='already exists'):
        recover(root, out, cfg, record, expected_round=2,
                credential_source='offline-only', authorization='explicit test authorization')


@pytest.mark.parametrize('http_status', [429, 500])
def test_non_authentication_failures_are_not_recovered(root, tmp_path, monkeypatch, http_status):
    cfg, out, _, _, _ = setup_run(root, tmp_path, monkeypatch, http_status)
    before = file_hash(out / 'checkpoints.sqlite')
    with pytest.raises(ValueError, match='known authentication'):
        recover(root, out, cfg, tmp_path / 'recovery', expected_round=2,
                credential_source='offline-only', authorization='explicit test authorization')
    assert file_hash(out / 'checkpoints.sqlite') == before


def test_exhausted_budget_and_missing_authorization_are_refused(root, tmp_path, monkeypatch):
    cfg, out, _, _, _ = setup_run(root, tmp_path, monkeypatch, max_api_calls=2)
    with pytest.raises(ValueError, match='authorization'):
        recover(root, out, cfg, tmp_path / 'none', expected_round=2,
                credential_source='offline-only', authorization='')
    with pytest.raises(ValueError, match='budget exhausted'):
        recover(root, out, cfg, tmp_path / 'recovery', expected_round=2,
                credential_source='offline-only', authorization='explicit test authorization')


@pytest.mark.parametrize('damage', ['chain', 'unresolved', 'provider_result'])
def test_damaged_or_incomplete_history_is_refused(root, tmp_path, monkeypatch, damage):
    cfg, out, _, _, _ = setup_run(root, tmp_path, monkeypatch)
    path = out / 'work.jsonl'
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if damage == 'chain':
        rows[-1]['previous'] = 'f' * 64
        path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    elif damage == 'unresolved':
        body = dict(previous=rows[-1]['hash'], event='reserved', kind='physics',
                    key='f' * 64, identity={'offline': 'unfinished'}, units=0)
        with path.open('a') as f:
            f.write(json.dumps(dict(body, hash=digest(body))) + '\n')
    else:
        row = next(r for r in rows if r['kind'] == 'provider' and r['event'] == 'reserved')
        (out / 'work/provider' / (row['key'] + '.json')).write_text('{}')
    before = file_hash(out / 'checkpoints.sqlite')
    with pytest.raises(ValueError):
        recover(root, out, cfg, tmp_path / 'recovery', expected_round=2,
                credential_source='offline-only', authorization='explicit test authorization')
    assert file_hash(out / 'checkpoints.sqlite') == before

import json
import os
import pytest
from dm_discovery.contact_claude import ClaudeContactProvider,ProposalJournal,load_private_key,MODEL
from dm_discovery.amplitude_agent import IncompleteWork,BudgetExceeded
from dm_discovery.schemas import digest
from dm_discovery.parallel_de import worker_environment


def test_secret_file_parser_never_executes_and_permissions(tmp_path):
    p=tmp_path/'private';p.write_text("export ANTHROPIC_API_KEY='$(touch injected)'\n");p.chmod(0o600)
    with pytest.raises(ValueError):load_private_key(p)
    assert not (tmp_path/'injected').exists()
    p.write_text("export ANTHROPIC_API_KEY='dummy-test-credential'\n")
    assert load_private_key(p)=='dummy-test-credential'
    p.chmod(0o644)
    with pytest.raises(ValueError):load_private_key(p)


def test_exact_model_payload_and_no_hidden_thinking():
    calls=[]
    def transport(path,key,payload=None):
        calls.append((path,payload))
        if payload is None:return {'id':MODEL}
        assert payload['output_config']['format']['type']=='json_schema'
        assert payload['model']==MODEL and 'tools' not in payload
        return dict(id='msg_test',model=MODEL,stop_reason='end_turn',usage=dict(input_tokens=11,output_tokens=22),
            content=[dict(type='thinking',thinking='hidden'),dict(type='text',text='{"ok":true}')])
    provider=ClaudeContactProvider(key='test-key',transport=transport)
    assert provider.preflight()['generation_requests']==0
    result=provider.propose({'round':1},{'type':'object','properties':{},'additionalProperties':False})
    assert result['text']=='{"ok":true}' and 'hidden' not in json.dumps(result)
    assert len(calls)==2 and calls[0][0]=='models/'+MODEL
    with pytest.raises(ValueError,match='Credential'):provider.propose({'x':'test-key'},{})
    assert len(calls)==2


def test_transport_exception_is_redacted_and_not_retried():
    calls=[]
    def bad(*args):calls.append(1);raise RuntimeError('SECRET_MUST_NOT_APPEAR')
    result=ClaudeContactProvider(key='secret',transport=bad).propose({}, {})
    assert len(calls)==1 and result['provider_failure']['outcome_unknown']
    assert 'SECRET_MUST_NOT_APPEAR' not in json.dumps(result)


def test_journal_resume_tamper_unknown_and_budget(tmp_path):
    journal=ProposalJournal(tmp_path,limit=2);calls=[]
    def reply():calls.append(1);return dict(text='{}',response_received=True,usage=dict(input_tokens=1))
    a=journal.request({'i':1},reply)
    assert ProposalJournal(tmp_path,2).request({'i':1},reply)==a and len(calls)==1
    journal.request({'i':2},reply)
    with pytest.raises(BudgetExceeded):journal.request({'i':3},reply)
    assert len(calls)==2 and journal.counters()['reserved_api_calls']==2
    path=tmp_path/(digest({'i':1})+'.result.json');r=json.loads(path.read_text());r['reply']['text']='changed';path.write_text(json.dumps(r))
    with pytest.raises(RuntimeError,match='Changed'):journal.request({'i':1},reply)
    other=tmp_path/'unknown';other.mkdir();ident={'unknown':1}
    (other/(digest(ident)+'.reserved.json')).write_text(json.dumps(ident))
    with pytest.raises(IncompleteWork):ProposalJournal(other).request(ident,reply)
    assert len(calls)==2


def test_anthropic_secret_not_in_workers(monkeypatch):
    monkeypatch.setenv('ANTHROPIC_API_KEY','test');monkeypatch.setenv('DM_ANTHROPIC_ENV_FILE','private')
    with worker_environment('OTHER_KEY'):
        assert 'ANTHROPIC_API_KEY' not in os.environ and 'DM_ANTHROPIC_ENV_FILE' not in os.environ
    assert os.environ['ANTHROPIC_API_KEY']=='test'

"""Small synthetic tests for the scheduler gate; no live-provider claims."""
from copy import deepcopy
from check_live_smoke import assess
from dm_discovery.schemas import digest


def fixture():
    cfg=dict(max_rounds=500, provider=dict(max_api_calls=500, model='gpt-6.1-sol'))
    summary=dict(status='paused',rounds_completed=3,error=None,proposal_validation_failures=0,
        scored_candidates=3,contract=dict(provider_evidence='openai_responses',config=cfg,source_hash='source'),
        counters=dict(real_api_calls=3,reserved_api_calls=3,successful_api_responses=3,
            received_api_responses=3,unresolved=0,provider_failures=0,usage_incomplete=False))
    memories={n:dict(memory=[dict(round=r,best=dict(q=0.)) for r in range(1,n+1)]) for n in (1,2)}
    contexts={n:dict(round=n,memory_hash=digest(memories[n-1]['memory']),fit_diagnostics=dict(grid='fixture')) for n in (2,3)}
    return summary,contexts,memories,cfg,'source'


def test_valid_synthetic_contract():
    assert assess(*fixture())['status']=='passed'


def test_missing_feedback_and_unknown_work_block():
    s,c,m,cfg,src=fixture()
    for ctx in c.values():ctx.pop('fit_diagnostics')
    s['counters']['unresolved']=1
    assert assess(s,c,m,cfg,src)['status']=='blocked'


def test_invalid_or_mock_or_changed_contract_block():
    for field,value in [('proposal_validation_failures',1),('scored_candidates',0),('rounds_completed',2)]:
        args=fixture();args[0][field]=value
        assert assess(*args)['status']=='blocked'
    args=fixture();args[0]['contract']['provider_evidence']='mock'
    assert assess(*args)['status']=='blocked'
    args=fixture();args[0]['contract']['config']=deepcopy(args[3]);args[0]['contract']['config']['max_rounds']=501
    assert assess(*args)['status']=='blocked'

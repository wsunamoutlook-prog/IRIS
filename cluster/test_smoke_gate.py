"""Synthetic gate checks: candidate failures are distinct from run errors."""
from copy import deepcopy
from check_live_smoke import assess
from dm_discovery.schemas import digest


def fixture(rounds=3, rejected=None, numerical=None):
    cfg=dict(max_rounds=500, provider=dict(max_api_calls=500, model='gpt-6.1-sol'))
    rows=[dict(round=r,best=dict(q=0.)) for r in range(1,rounds+1)]
    if rejected:
        rows[rejected-1]=dict(round=rejected,best=None,validation_error='invalid native card')
    if numerical:
        rows[numerical-1]=dict(round=numerical,best=None,failures=[dict(
            status='numerical_unresolved',failure=dict(code='partial_wave_not_converged'))])
    summary=dict(status='paused',rounds_completed=rounds,error=None,
        proposal_validation_failures=int(bool(rejected)),memory=deepcopy(rows),
        scored_candidates=sum(bool(r.get('best')) for r in rows),
        contract=dict(provider_evidence='openai_responses',config=cfg,source_hash='source'),
        counters=dict(real_api_calls=rounds,reserved_api_calls=rounds,successful_api_responses=rounds,
            received_api_responses=rounds,unresolved=0,provider_failures=0,usage_incomplete=False))
    memories={n:dict(memory=deepcopy(rows[:n])) for n in range(1,rounds)}
    contexts={n:dict(round=n,memory=deepcopy(memories[n-1]['memory']),
        memory_hash=digest(memories[n-1]['memory']),fit_diagnostics=dict(grid='fixture'))
        for n in range(2,rounds+1)}
    return summary,contexts,memories,cfg,'source'


def test_valid_synthetic_contract():
    assert assess(*fixture())['status']=='passed'


def test_known_candidate_failures_continue_with_feedback():
    result=assess(*fixture(6,rejected=2,numerical=3),expected_rounds=6)
    assert result['status']=='passed' and result['proposal_validation_failures']==1


def test_latest_candidate_rejection_does_not_block_next_proposal():
    assert assess(*fixture(rejected=3))['status']=='passed'


def test_all_numerical_candidates_can_continue_with_verified_failure_feedback():
    args=fixture()
    summary,contexts,memories,_,_=args
    failure=dict(status='numerical_unresolved',failure=dict(code='profile_kkt_not_converged'),
                 q=None,reward=None)
    for row in summary['memory']:
        row.update(best=None,failures=[deepcopy(failure)])
    summary['scored_candidates']=0
    for n in memories:
        memories[n]['memory']=deepcopy(summary['memory'][:n])
    for n in contexts:
        contexts[n].update(memory=deepcopy(memories[n-1]['memory']),
                           memory_hash=digest(memories[n-1]['memory']))
        contexts[n].pop('fit_diagnostics',None)
    result=assess(*args)
    assert result['status']=='passed'
    assert result['failure_feedback_verified'] and not result['scored_feedback_verified']
    contexts[3]['memory']=[]
    assert assess(*args)['status']=='blocked'


def test_missing_rejection_feedback_blocks_even_with_correct_memory_hash():
    args=fixture(rejected=2)
    args[1][3]['memory']=[args[1][3]['memory'][0]]
    assert assess(*args)['status']=='blocked'


def test_compacted_rejection_and_numerical_feedback():
    args=fixture(6,rejected=2,numerical=3)
    args[1][3]['memory']=[]
    args[1][3]['history_summary']=dict(recent_validation_errors=[
        dict(round=2,validation_error='invalid native card')])
    failure=args[1][4]['memory'][2]['failures'][0]
    args[1][4]['memory']=[]
    args[1][4]['history_summary']=dict(failure_witnesses=[dict(round=3,**failure)])
    assert assess(*args,expected_rounds=6)['status']=='passed'
    args[1][4]['history_summary']['failure_witnesses']=[]
    assert assess(*args,expected_rounds=6)['status']=='blocked'


def test_missing_feedback_and_unknown_work_block():
    for mutate in ('diagnostics','hash','unknown','provider','usage'):
        args=fixture();s,c,m,cfg,src=args
        if mutate=='diagnostics':
            for ctx in c.values():ctx.pop('fit_diagnostics')
        if mutate=='hash':c[3]['memory_hash']='wrong'
        if mutate=='unknown':s['counters']['unresolved']=1
        if mutate=='provider':s['counters']['provider_failures']=1
        if mutate=='usage':s['counters']['usage_incomplete']=True
        assert assess(*args)['status']=='blocked'


def test_accounting_mock_and_changed_contract_block():
    for field,value in [('proposal_validation_failures',1),('scored_candidates',0),('rounds_completed',2)]:
        args=fixture();args[0][field]=value
        assert assess(*args)['status']=='blocked'
    args=fixture();args[0]['contract']['provider_evidence']='mock'
    assert assess(*args)['status']=='blocked'
    args=fixture();args[0]['contract']['config']=deepcopy(args[3]);args[0]['contract']['config']['max_rounds']=501
    assert assess(*args)['status']=='blocked'
    args=fixture();args[0]['counters']['real_api_calls']=4
    assert assess(*args)['status']=='blocked'

"""Exact known-return migration cannot refund, replay or mask another fault."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from dm_discovery.schemas import digest
from cluster import ac_sm200_fence_repair as repair


def fixture(tmp_path,monkeypatch):
    rows=[dict(round=i) for i in range(1,8)]
    rows[-1].update(validation_error='fenced reply',points_ref=None)
    (tmp_path/'rounds').mkdir()
    for r in rows:(tmp_path/'rounds'/f'{r["round"]:04d}.json').write_text(json.dumps(r))
    wrapped=dict(status='returned',value=dict(transport_attempted=True,response_received=True,format_error='fence'))
    p=tmp_path/'work/provider';p.mkdir(parents=True)
    (p/'7.json').write_text(json.dumps(wrapped))
    contract={'test':'unchanged'};(tmp_path/'contract.json').write_text(json.dumps(contract))
    boundary=dict(round=7,history_hash=digest(rows),last_round_hash=digest(rows[-1]),
        contract_hash=digest(contract),journal_hash='journal',provider_key='7',provider_hash=digest(wrapped))
    monkeypatch.setitem(repair.BOUNDARIES,'A',boundary)
    reserved={('provider',str(i)):dict(kind='provider',key=str(i),identity={'round':i}) for i in range(1,8)}
    ledger=SimpleNamespace(reserved=reserved,completed=copy.deepcopy(reserved),
        _counts=copy.deepcopy(repair.COUNTS['A']),rows=[dict(hash='journal')],
        result_path=lambda *a:p/'7.json')
    state=SimpleNamespace(next=('context',),values=dict(round=8,memory=rows,provider_failure={}))
    return state,ledger,boundary,contract


def test_closed_boundary_keeps_charged_a7_and_advances_to_a8(tmp_path,monkeypatch):
    state,ledger,boundary,_=fixture(tmp_path,monkeypatch)
    got=repair.check_boundary('A',state,ledger,tmp_path)
    assert got==dict(boundary,counts=repair.COUNTS['A'],next_round=8)
    assert state.values['memory'][-1]['validation_error']=='fenced reply'
    assert ledger._counts['provider']==7 and ledger._counts['de']==1600


@pytest.mark.parametrize('change',['pending_node','round','memory','refund','unclosed','journal',
    'duplicate_call','provider_pending','provider_changed','a7_scored'])
def test_changed_or_unknown_boundary_rejected(tmp_path,monkeypatch,change):
    state,ledger,_,_=fixture(tmp_path,monkeypatch)
    if change=='pending_node':state.next=('propose',)
    elif change=='round':state.values['round']=7
    elif change=='memory':state.values['memory'][0]['changed']=True
    elif change=='refund':ledger._counts['provider']=6
    elif change=='unclosed':ledger.completed.pop(('provider','7'))
    elif change=='journal':ledger.rows[-1]['hash']='another'
    elif change=='duplicate_call':ledger.reserved[('provider','7')]['identity']['round']=6
    elif change=='provider_pending':state.values['provider_failure']={'unknown':True}
    elif change=='provider_changed':(tmp_path/'work/provider/7.json').write_text('{}')
    elif change=='a7_scored':state.values['memory'][-1]['points_ref']={'path':'fabricated'}
    with pytest.raises(ValueError):repair.check_boundary('A',state,ledger,tmp_path)


def test_acknowledges_only_exact_paid_a7_with_matching_contract_and_provider(tmp_path,monkeypatch):
    state,ledger,boundary,contract=fixture(tmp_path,monkeypatch);row=state.values['memory'][-1]
    assert not repair.acknowledged_fault(tmp_path,row)
    receipt=dict(version=repair.VERSION,arm='A',new_contract_hash=digest(contract),
        closed_boundary=dict(boundary,counts=repair.COUNTS['A'],next_round=8))
    (tmp_path/repair.RECEIPT).write_text(json.dumps(receipt))
    assert repair.acknowledged_fault(tmp_path,row)
    assert not repair.acknowledged_fault(tmp_path,dict(row,round=8))
    assert not repair.acknowledged_fault(tmp_path,dict(row,validation_error='different fault'))
    (tmp_path/'contract.json').write_text('{}')
    with pytest.raises(ValueError):repair.acknowledged_fault(tmp_path,row)


def test_guard_continues_only_verified_boundary_and_still_stops_new_fault(tmp_path,monkeypatch):
    from cluster import ac_sm200_20261103 as driver
    state,ledger,boundary,contract=fixture(tmp_path,monkeypatch)
    receipt=dict(version=repair.VERSION,arm='A',new_contract_hash=digest(contract),
        closed_boundary=dict(boundary,counts=repair.COUNTS['A'],next_round=8))
    (tmp_path/repair.RECEIPT).write_text(json.dumps(receipt))
    monkeypatch.setattr(driver.A,'context_factory',lambda *a,**kw:lambda *a:'context-reached')
    base=tmp_path/'campaign';base.mkdir()
    ctx=driver.guarded_context(tmp_path,base,'A')
    assert ctx(None,8,[],state.values['memory'],tmp_path,{})=='context-reached'
    rows=copy.deepcopy(state.values['memory']);rows.append(dict(round=8,validation_error='new fault'))
    with pytest.raises(driver.GuardPause):ctx(None,9,[],rows,tmp_path,{})
    assert json.loads((base/driver.STOP).read_text())['round']==8


def test_submit_exact_new_continuation_once_after_fresh_checks(tmp_path):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    calls=[]
    def fake(args,**kw):calls.append(args);return SimpleNamespace(stdout=str(700+len(calls)))
    receipt=submit_jobs(Path('/isolated'),tmp_path,{},fake,continuation_parent='/validation_campaign1',
        continuation_project='/project_prompt1',continuation_kind='json_fence_20261105')
    assert calls[0][-3:]==['/validation_campaign1','/project_prompt1','json_fence_20261105']
    assert receipt['complete'] and all('--dependency=afterok:701' in c and c[-1]=='--resume' for c in calls[1:])
    with pytest.raises(FileExistsError):submit_jobs(Path('/isolated'),tmp_path,{},fake)
    assert len(calls)==3


@pytest.mark.parametrize('kind,prior',[('unknown','/reference'),('json_fence_20261105',None)])
def test_bad_continuation_mode_never_submitted(tmp_path,kind,prior):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    def forbidden(*a,**kw):raise AssertionError('No submission allowed')
    with pytest.raises(ValueError):submit_jobs(Path('/isolated'),tmp_path,{},forbidden,
        continuation_parent='/closed',continuation_project=prior,continuation_kind=kind)
    assert not (tmp_path/'submission.json').exists()

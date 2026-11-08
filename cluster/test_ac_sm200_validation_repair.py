"""No replay/refund or input relaxation at this exact operational boundary."""
import copy
import json
from types import SimpleNamespace
from pathlib import Path
import pytest
from dm_discovery.schemas import digest
from cluster import ac_sm200_validation_repair as repair
from cluster.ac_sm200_fixed_repair_check import compare


def boundary(tmp_path,monkeypatch):
    history=[dict(round=1,provider_failure={'historical':'retained'}),
             dict(round=2,validation_error='empty companion',points_ref=None)]
    monkeypatch.setitem(repair.ROUND_HASH,'C',digest(history[-1]))
    (tmp_path/'rounds').mkdir()
    for r in history:(tmp_path/'rounds'/f'{r["round"]:04d}.json').write_text(json.dumps(r))
    returned=dict(status='returned',value=dict(transport_attempted=True,response_received=True))
    file=tmp_path/'provider.json';file.write_text(json.dumps(returned))
    reserved={('provider',str(i)):dict(kind='provider',key=str(i),identity={'round':i}) for i in (1,2)}
    ledger=SimpleNamespace(reserved=reserved,completed=copy.deepcopy(reserved),
        _counts=dict(provider=2,de=0,point=0,physics=0,profile=0),
        result_path=lambda *a:file,rows=[dict(hash='test-journal')])
    state=SimpleNamespace(next=('context',),values=dict(round=3,memory=history,provider_failure={}))
    return state,ledger


def test_closed_budgeted_boundary_has_no_replay(tmp_path,monkeypatch):
    state,ledger=boundary(tmp_path,monkeypatch)
    result=repair.check_boundary('C',state,ledger,tmp_path)
    assert result['round']==2 and result['next_round']==3 and result['counts']['provider']==2
    assert state.values['memory'][1]['validation_error']=='empty companion'


@pytest.mark.parametrize('change',['checkpoint','next_round','history','point_spend','provider_refund','unknown_work','duplicate_call','provider_failure','unreceived'])
def test_unverified_boundaries_fail_closed(tmp_path,monkeypatch,change):
    state,ledger=boundary(tmp_path,monkeypatch)
    if change=='checkpoint':state.next=('propose',)
    elif change=='next_round':state.values['round']=2
    elif change=='history':state.values['memory'][1]['validation_error']='another failure'
    elif change=='point_spend':ledger._counts['point']=1
    elif change=='provider_refund':ledger._counts['provider']=1
    elif change=='unknown_work':ledger.completed.pop(('provider','2'))
    elif change=='duplicate_call':ledger.reserved[('provider','2')]['identity']['round']=1
    elif change=='provider_failure':state.values['provider_failure']={'unknown':True}
    elif change=='unreceived':(tmp_path/'provider.json').write_text(json.dumps(dict(status='returned',value={})))
    with pytest.raises(ValueError):repair.check_boundary('C',state,ledger,tmp_path)


@pytest.mark.parametrize('change',['data','background','response','unitarity','profile_policy','new_field'])
def test_scientific_contract_changes_rejected(change):
    before=dict(profile_policy=repair.OLD_POLICY,data='d',background='b',response='r',unitarity=.5)
    after=dict(before,profile_policy=repair.NEW_POLICY)
    repair.check_experiment(before,after)
    after[change]='changed'
    with pytest.raises(ValueError):repair.check_experiment(before,after)


def test_reference_values_and_tolerance_preserved():
    old_exp=dict(profile_policy=repair.OLD_POLICY,data='frozen');new_exp=dict(old_exp,profile_policy=repair.NEW_POLICY)
    rows=[dict(family=f,**{k:1. for k in ('q','q_bins','q_aux','count','reference_count','partial_wave')}) for f in ('scalar','fermion','vector')]
    old=dict(status='passed',experiment_hash=digest(old_exp),rows=rows)
    new=dict(old,source_hash=repair.NEW_SOURCE,experiment_hash=digest(new_exp))
    assert compare(old,new,old_exp,new_exp)['comparison_tolerance']==1e-5
    bad=copy.deepcopy(new);bad['rows'][2]['q']+=1e-3
    with pytest.raises(ValueError,match='control changed'):compare(old,bad,old_exp,new_exp)
    bad['rows'][2]['q']=float('nan')
    with pytest.raises(ValueError):compare(old,bad,old_exp,new_exp)


def test_new_parent_project_is_bound_to_one_afterok_submission(tmp_path):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    calls=[]
    def fake(args,**kw):calls.append(args);return SimpleNamespace(stdout=str(900+len(calls)))
    result=submit_jobs(Path('/isolated'),tmp_path,{},fake,continuation_parent='/closed',continuation_project='/oldsource')
    assert calls[0][-2:]==['/closed','/oldsource'] and result['complete']
    assert all('--dependency=afterok:901' in cmd and cmd[-1]=='--resume' for cmd in calls[1:])
    with pytest.raises(FileExistsError):submit_jobs(Path('/isolated'),tmp_path,{},fake)
    assert len(calls)==3


def test_unknown_fault_never_acknowledged(tmp_path):
    row=dict(round=2,validation_error='new error')
    assert not repair.acknowledged_fault(tmp_path,row)
    (tmp_path/repair.RECEIPT).write_text(json.dumps(dict(version=repair.VERSION,arm='C')))
    assert not repair.acknowledged_fault(tmp_path,row)


def test_c_inner_boundary_guard_requires_exact_verified_receipt(tmp_path,monkeypatch):
    from cluster.c_agent_structure import context_factory,BoundaryPause,config
    from cluster import c_agent_structure
    state,ledger=boundary(tmp_path,monkeypatch);row=state.values['memory'][-1]
    (tmp_path/'contexts').mkdir()
    (tmp_path/'contexts/0002.json').write_text(json.dumps(dict(explicit_agent_point_requirement=750)))
    with pytest.raises(BoundaryPause):context_factory()(config(200),3,[],state.values['memory'],tmp_path,{})
    contract=dict(test='contract');(tmp_path/'contract.json').write_text(json.dumps(contract))
    provider=tmp_path/'work/provider';provider.mkdir(parents=True)
    wrapped=json.loads((tmp_path/'provider.json').read_text());(provider/'2.json').write_text(json.dumps(wrapped))
    receipt=dict(version=repair.VERSION,arm='C',new_contract_hash=digest(contract),
        closed_boundary=dict(provider_key='2',provider_result_hash=digest(wrapped)))
    (tmp_path/repair.RECEIPT).write_text(json.dumps(receipt))
    assert repair.acknowledged_fault(tmp_path,row)
    class ContextReached(Exception):pass
    def reached(*a,**kw):raise ContextReached()
    monkeypatch.setattr(c_agent_structure,'build_context',reached)
    with pytest.raises(ContextReached):context_factory()(config(200),3,[],state.values['memory'],tmp_path,{})
    changed=copy.deepcopy(state.values['memory']);changed[-1]['validation_error']='new unreviewed fault'
    with pytest.raises(BoundaryPause):context_factory()(config(200),3,[],changed,tmp_path,{})

"""Real SQLite, mocked proposals/physics: never invoke paid or experimental work."""
import gc
from contextlib import closing
import sqlite3
from pathlib import Path
import pytest

from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import write_json,run_lock
from cluster import ac_sm200_c250 as c
from cluster import ac_sm200_memory_migration as m

ROOT=Path(__file__).resolve().parents[1]


class Provider(js.MockProvider):
    def __init__(self,failures=(2,),first_failure=None):
        self.calls=[];self.failures=failures;self.first_failure=first_failure
    def propose(self,context,schema):
        self.calls.append((context['round'],context['memory_hash']))
        if context['round']==1 and self.first_failure is not None:
            return dict(provider_failure=self.first_failure,transport_attempted=True,response_received=True)
        if context['round'] in self.failures:
            return dict(provider_failure=dict(code='http_error',http_status=503,outcome_unknown=True),
                        transport_attempted=True,response_received=True)
        return super().propose(context,schema)


def failed_parent(tmp_path,*,point_budget=80,arm='C',failed_round=2,first_failure=None):
    p=tmp_path/'original/run_C';cfg=JointConfig(arm=arm,rounds=failed_round+1,api_budget=failed_round+1,
        population=5,generations=0,point_budget=point_budget)
    provider=Provider((failed_round,),first_failure)
    result=js.run(ROOT,cfg,p,provider=provider)
    if first_failure is not None:
        # Synthetic fixture reproduces an already repaired, charged old failure.
        assert result['status']=='blocked' and result['rounds_completed']==1
        with closing(sqlite3.connect(p/'checkpoints.sqlite',check_same_thread=False)) as conn:
            ledger=js.JointLedger(p,js.runtime_config(cfg,False))
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(ROOT,cfg,p,[],ledger,None,None).compile(checkpointer=saver)
            app.update_state(dict(configurable={'thread_id':'joint_'+arm}),
                dict(round=2,provider_failure={},error=''),as_node='advance')
        result=js.run(ROOT,cfg,p,provider=provider,resume=True)
    gc.collect()
    assert result['status']=='blocked' and result['rounds_completed']==failed_round
    ledger=js.JointLedger(p,js.runtime_config(cfg,False))
    key=next(k for (kind,k),v in ledger.reserved.items() if kind=='provider' and v['identity']['round']==failed_round)
    failure=m.rows_in(p)[-1]['provider_failure']
    write_json(p.parent/'STOP_AC.json',dict(arm='C',round=failed_round,reason=dict(kind='provider_failure',detail=failure)))
    auth=dict(version=c.VERSION,arm='C',decision='abandon_unknown_keep_charge_no_retry',
        parent_contract_sha256=m.sha(p/'contract.json'),parent_history_hash=digest(m.rows_in(p)),
        old_proposal_cap=cfg.api_budget,old_round_cap=cfg.rounds,new_proposal_cap=cfg.rounds+2,point_cap=point_budget,
        abandoned_round=failed_round,failed_round_sha256=m.sha(p/'rounds'/f'{failed_round:04d}.json'),provider_key=key,
        provider_result_sha256=m.sha(p/'work/provider'/f'{key}.json'),stop_sha256=m.sha(p.parent/'STOP_AC.json'))
    return p,auth,cfg


def frozen(parent):
    return {str(p.relative_to(parent)):m.sha(p) for p in parent.rglob('*') if p.is_file()
        and p.name not in ('.lock',c.CLAIM) and 'startup_integrity' not in p.parts}


def test_extension_preserves_unknown_memory_charges_cache_and_parent(tmp_path):
    parent,auth,cfg=failed_parent(tmp_path);before=frozen(parent)
    target=tmp_path/'new_campaign/run_C'
    r=c.prepare(ROOT,parent,target,auth=auth)
    assert r['actual_context']['next_round']==3 and r['failed_calls_refunded'] is False
    assert frozen(parent)==before
    assert m.rows_in(target)==m.rows_in(parent)
    assert m.rows_in(target)[1]['provider_failure']['outcome_unknown'] is True
    assert m.load(target/'parent_STOP_AC.json')==m.load(parent.parent/'STOP_AC.json')
    assert m.load(target/'contract.json')['config']['point_budget']==cfg.point_budget
    provider=Provider()
    result=c.resume(ROOT,target,provider=provider,pause_after_round=True)
    assert provider.calls==[(3,auth['parent_history_hash'])]
    assert result['point_evaluations']==2*cfg.points_per_round
    assert js.JointLedger(target,js.runtime_config(cfg,False))._counts['provider']==3
    assert frozen(parent)==before
    again=Provider();final=c.resume(ROOT,target,provider=again)
    assert [r for r,_ in again.calls]==[4,5] and final['rounds_completed']==5
    assert js.JointLedger(target,js.runtime_config(cfg,False))._counts['provider']==5
    with pytest.raises(ValueError,match='cap exhausted'):c.resume(ROOT,target,provider=Provider())
    with pytest.raises(ValueError,match='continuation claim'):c.prepare(ROOT,parent,tmp_path/'duplicate',auth=auth)


def test_point_limit_still_stops_before_raised_proposal_limit(tmp_path):
    parent,auth,_=failed_parent(tmp_path,point_budget=24);target=tmp_path/'new/run_C'
    c.prepare(ROOT,parent,target,auth=auth)
    provider=Provider();r=c.resume(ROOT,target,provider=provider)
    assert [n for n,_ in provider.calls]==[3,4]
    assert r['rounds_completed']==4 and r['stop_reason']=='point_budget' and r['point_evaluations']==24


def test_another_unknown_failure_is_not_implicitly_acknowledged(tmp_path):
    parent,auth,_=failed_parent(tmp_path);target=tmp_path/'new/run_C'
    c.prepare(ROOT,parent,target,auth=auth)
    p=Provider((3,));r=c.resume(ROOT,target,provider=p)
    assert r['status']=='blocked' and [n for n,_ in p.calls]==[3]
    with pytest.raises(ValueError,match='unacknowledged'):c.resume(ROOT,target,provider=Provider())


def test_historical_known_rejection_is_preserved_and_not_replayed(tmp_path):
    failure=dict(code='http_error',http_status=400,outcome_unknown=False)
    parent,auth,cfg=failed_parent(tmp_path,failed_round=3,first_failure=failure)
    before=frozen(parent);target=tmp_path/'child/run_C'
    c.prepare(ROOT,parent,target,auth=auth)
    provider=Provider(())
    result=c.resume(ROOT,target,provider=provider,pause_after_round=True)
    assert [n for n,_ in provider.calls]==[4]
    assert m.rows_in(target)[0]['provider_failure']==failure
    assert result['point_evaluations']==2*cfg.points_per_round
    assert js.JointLedger(target,js.runtime_config(cfg,False))._counts['provider']==4
    assert frozen(parent)==before


@pytest.mark.parametrize('unknown',[True,None,0])
def test_other_historical_unknown_or_ambiguous_outcome_still_blocks(tmp_path,unknown):
    failure=dict(code='http_error',http_status=400)
    if unknown is not None:failure['outcome_unknown']=unknown
    parent,auth,_=failed_parent(tmp_path,failed_round=3,first_failure=failure)
    target=tmp_path/'child'
    with pytest.raises(ValueError,match='Additional provider failures'):
        c.prepare(ROOT,parent,target,auth=auth)
    assert not target.exists()


def test_new_known_rejection_is_not_treated_as_inherited_repair():
    auth=dict(abandoned_round=197)
    failure=dict(code='http_error',http_status=400,outcome_unknown=False)
    assert c.inherited_known_failure(dict(round=1,provider_failure=failure),auth)
    for n in (197,198,250):
        assert not c.inherited_known_failure(dict(round=n,provider_failure=failure),auth)


@pytest.mark.parametrize('field,value',[
    ('point_cap',31),('old_proposal_cap',4),('new_proposal_cap',3),('abandoned_round',1),
    ('arm','A'),('failed_round_sha256','bad'),('provider_result_sha256','bad'),
    ('parent_history_hash','bad'),('stop_sha256','bad'),('decision','refund_and_retry')])
def test_bad_or_overbroad_authorization_is_rejected_before_copy(tmp_path,field,value):
    parent,auth,_=failed_parent(tmp_path);auth[field]=value;target=tmp_path/'new/run_C'
    with pytest.raises((ValueError,KeyError)):c.prepare(ROOT,parent,target,auth=auth)
    assert not target.exists()


def test_a_cannot_use_c_extension(tmp_path):
    parent,auth,_=failed_parent(tmp_path,arm='A')
    with pytest.raises(ValueError,match='Authorization'):c.prepare(ROOT,parent,tmp_path/'new',auth=auth)


@pytest.mark.parametrize('change',['work','checkpoint','additional_stop','future_context','lock'])
def test_integrity_and_other_stops_remain_enforced(tmp_path,change):
    parent,auth,_=failed_parent(tmp_path);target=tmp_path/'new'
    if change=='lock':
        with run_lock(parent),pytest.raises(RuntimeError):c.prepare(ROOT,parent,target,auth=auth)
        return
    if change=='work':
        p=next((parent/'work/physics').glob('*.json'));v=m.load(p);v['corrupt']=True;write_json(p,v)
    elif change=='checkpoint':
        (parent/'checkpoints.sqlite').write_bytes(b'not sqlite')
    elif change=='additional_stop':write_json(parent.parent/'STOP_CONTEXT_C.json',dict(unknown=True))
    else:write_json(parent/'contexts/0003.json',dict(unknown=True))
    with pytest.raises(Exception):c.prepare(ROOT,parent,target,auth=auth)
    assert not target.exists()


def test_scope_restores_legacy_unknown_failure_behavior(tmp_path):
    parent,auth,_=failed_parent(tmp_path);row=m.rows_in(parent)[-1]
    old_ledger,old_fault=js.JointLedger,c.original.fault
    with c.policy_scope(auth,parent):
        assert c.original.fault(row,parent) is None
        assert c.original.fault(row,tmp_path/'different')['kind']=='provider_failure'
    assert js.JointLedger is old_ledger and c.original.fault is old_fault
    assert c.original.fault(row,parent)['kind']=='provider_failure'


def test_verified_clone_reuses_older_results_but_detects_changed_payload(tmp_path):
    parent,auth,_=failed_parent(tmp_path,failed_round=5);target=tmp_path/'new/run_C'
    c.prepare(ROOT,parent,target,auth=auth)
    pointer=m.load(target/'startup_integrity/latest.json')
    report=m.load(target/'startup_integrity'/pointer['file'])['startup_report']
    assert report['reused_older_payloads']['physics']>0 and report['all_provider_responses_checked']
    work=next((target/'work/physics').glob('*.json'));value=m.load(work);value['corruption']=True;write_json(work,value)
    with pytest.raises(RuntimeError,match='Changed immutable'):c.resume(ROOT,target,provider=Provider(()))


@pytest.mark.parametrize('artifact',['contract','authorization','claim'])
def test_prepared_target_identity_cannot_be_relaxed(tmp_path,artifact):
    parent,auth,_=failed_parent(tmp_path);target=tmp_path/'new/run_C'
    c.prepare(ROOT,parent,target,auth=auth)
    path={'contract':target/'contract.json','authorization':target/'continuation_authorization.json','claim':parent/c.CLAIM}[artifact]
    value=m.load(path);value['tampered']=True;write_json(path,value)
    with pytest.raises(ValueError):c.checked_target(ROOT,target)


@pytest.mark.parametrize('change',['request','wire','receipt'])
def test_late_response_or_changed_request_cannot_be_silently_abandoned(tmp_path,change):
    parent,auth,_=failed_parent(tmp_path)
    d=parent/'provider_transport';d.mkdir(exist_ok=True)
    request=d/'0002.request.json';write_json(request,dict(offline_fixture=True))
    auth['provider_request_sha256']=m.sha(request)
    if change=='request':write_json(request,dict(changed=True))
    else:write_json(d/f'0002.{change}.json',dict(new_evidence=True))
    with pytest.raises(ValueError):c.prepare(ROOT,parent,tmp_path/'child',auth=auth)

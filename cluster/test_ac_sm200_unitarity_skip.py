"""Known point outcomes continue, without score fabrication or budget refunds."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from dm_discovery.schemas import digest
from cluster import ac_sm200_20261103 as driver
from cluster import ac_sm200_unitarity_skip as migration

ROOT=Path(__file__).resolve().parents[1]


def result(code='amplitude_numerics'):
    return dict(status='numerical_unresolved',failure_class='numerical_unresolved',q=None,reward=None,
        optimizer_action='reject_parameter_point',failure=dict(stage='unitarity',code=code,
        failure_class='numerical_unresolved',reason='Numerical precision unresolved'))


def artifact(tmp_path,results):
    from collections import Counter
    points=[dict(result=p) for p in results]
    path=tmp_path/'points.json';path.write_text(json.dumps(points))
    return dict(round=10,points_ref=dict(path='points.json',hash=digest(points)),
        outcome_counts=dict(Counter(p['status'] for p in results)))


@pytest.mark.parametrize('code',sorted(driver.UNITARITY_SKIP_CODES))
@pytest.mark.parametrize('arm',['A','C'])
def test_classified_unitarity_points_reach_next_context_unchanged(tmp_path,monkeypatch,code,arm):
    row=artifact(tmp_path,[result(code),dict(status='scored',q=3.,reward=2.7),dict(status='physical_rejection')])
    before=(tmp_path/'points.json').read_bytes()
    monkeypatch.setattr(getattr(driver,arm),'context_factory',lambda *a,**kw:lambda *a:'next-context')
    base=tmp_path/'campaign';base.mkdir()
    assert driver.fault(row,tmp_path) is None
    assert driver.guarded_context(ROOT,base,arm)(None,11,[],[row],tmp_path,{})=='next-context'
    assert not (base/driver.STOP).exists() and (tmp_path/'points.json').read_bytes()==before
    assert row['outcome_counts']['numerical_unresolved']==1


@pytest.mark.parametrize('change',['missing_score','non_null_q','non_null_reward','missing_reason','wrong_action'])
def test_other_numerics_and_untrusted_results_still_stop(tmp_path,change):
    p=result()
    if change=='unknown_code':p['failure']['code']='unknown'
    elif change=='profile_stage':p['failure']['stage']='profile'
    elif change=='fit_feedback':p['failure']['stage']='fit_feedback'
    elif change=='missing_class':p['failure'].pop('failure_class')
    elif change=='missing_score':p.pop('q')
    elif change=='non_null_q':p['q']=1.
    elif change=='non_null_reward':p['reward']=1.
    elif change=='missing_reason':p['failure'].pop('reason')
    elif change=='wrong_action':p['optimizer_action']='accept'
    row=artifact(tmp_path,[p]);assert driver.fault(row,tmp_path)


def test_skip_requires_full_hash_verified_artifact(tmp_path):
    row=artifact(tmp_path,[result()]);assert driver.fault(row)
    row['points_ref']['hash']='changed'
    with pytest.raises(ValueError,match='hash mismatch'):driver.fault(row,tmp_path)


@pytest.mark.parametrize('n',[0,2])
def test_numerical_counts_cannot_be_hidden_or_refunded(tmp_path,n):
    row=artifact(tmp_path,[result()]);row['outcome_counts']['numerical_unresolved']=n
    with pytest.raises(ValueError,match='count differs'):driver.fault(row,tmp_path)


def test_one_known_point_does_not_mask_other_fault(tmp_path):
    p=result();p['status']='unresolved'
    row=artifact(tmp_path,[result(),p]);assert driver.fault(row,tmp_path)
    row=artifact(tmp_path,[result()]);row['provider_failure']={'code':'http_error'}
    assert driver.fault(row,tmp_path)['kind']=='provider_failure'
    row.pop('provider_failure');row['validation_error']='bad proposal'
    assert driver.fault(row,tmp_path)['kind']=='invalid_proposal'


def protocol_pair():
    # Preserve the historical v1 -> v2 migration test after the active driver
    # moves to a broader policy. This is a protocol fixture, never run evidence.
    new=driver.protocol(ROOT,'A')
    new['deployment_protocol']='AC-SM200-point-unitarity-skip-2'
    new['fault_policy']='skip classified unscored unitarity points; stop both arms for other diagnosed faults; retain all work and budget'
    new.pop('invalid_proposal_policy')
    new['driver_hashes'].pop('ac_sm200_proposal_skip.py')
    new.pop('numerical_point_policy')
    new['driver_hashes'].pop('ac_sm200_numerical_skip.py')
    new['unitarity_numerical_policy']=dict(version=1,codes=sorted(driver.UNITARITY_SKIP_CODES),
        stage='unitarity',status='numerical_unresolved',q=None,reward=None,
        physical_exclusion=False,retry=False,budget_refund=False)
    old=copy.deepcopy(new)
    old['deployment_protocol']='AC-SM200-fail-stop-1';old['fault_policy']=migration.OLD_POLICY
    old.pop('unitarity_numerical_policy');old['driver_hashes'].pop('ac_sm200_unitarity_skip.py')
    old['driver_hashes']['ac_sm200_20261103.py']='old-driver'
    return old,new


def test_only_operational_policy_migrates():
    old,new=protocol_pair();migration.check_protocol(old,new)


@pytest.mark.parametrize('change',['budget','points','exploration','sampling','model','physics_driver','scores','retry'])
def test_migration_rejects_unrelated_changes(change):
    old,new=protocol_pair()
    if change=='budget':new['proposals_per_arm']=201
    elif change=='points':new['parameter_points_per_DM_structure']=401
    elif change=='exploration':new['minimum_structural_exploration_fraction']=.1
    elif change=='sampling':new['parameter_policy']='random'
    elif change=='model':new['model']='different'
    elif change=='physics_driver':new['driver_hashes']['a_de400_20261030.py']='changed'
    elif change=='scores':new['unitarity_numerical_policy']['q']=0.
    elif change=='retry':new['unitarity_numerical_policy']['retry']=True
    with pytest.raises(ValueError):migration.check_protocol(old,new)


def boundary_fixture(tmp_path):
    row=artifact(tmp_path,[result()]);history=[dict(round=i) for i in range(1,10)]+[row]
    rd=tmp_path/'rounds';rd.mkdir()
    for r in history:(rd/f'{r["round"]:04d}.json').write_text(json.dumps(r))
    wrapped=dict(status='returned',value=dict(transport_attempted=True,response_received=True))
    p=tmp_path/'provider.json';p.write_text(json.dumps(wrapped))
    reserved={('provider',str(i)):dict(kind='provider',key=str(i),identity={'round':i}) for i in range(1,11)}
    counts=dict(provider=10,de=2800,point=0,physics=2799,profile=2774)
    expected=dict(history_hash=digest(history),last_round_hash=digest(row),journal_hash='journal',
        counts=copy.deepcopy(counts),provider_key='10',provider_hash=digest(wrapped))
    ledger=SimpleNamespace(reserved=reserved,completed=copy.deepcopy(reserved),_counts=counts,
        rows=[dict(hash='journal')],result_path=lambda *a:p)
    state=SimpleNamespace(next=('context',),values=dict(round=11,memory=history,provider_failure={}))
    return state,ledger,expected


def test_closed_a10_keeps_numerical_point_and_all_charges(tmp_path):
    state,ledger,expected=boundary_fixture(tmp_path)
    got=migration.check_boundary('A',state,ledger,tmp_path,expected)
    assert got['next_round']==11 and got['counts']['de']==2800 and got['counts']['provider']==10
    assert state.values['memory'][-1]['outcome_counts']['numerical_unresolved']==1


@pytest.mark.parametrize('change',['pending','refund','history','round','provider','journal','duplicate'])
def test_unclosed_or_changed_boundary_cannot_resume(tmp_path,change):
    state,ledger,expected=boundary_fixture(tmp_path)
    if change=='pending':ledger.completed.pop(('provider','10'))
    elif change=='refund':ledger._counts['de']-=1
    elif change=='history':state.values['memory'][0]['changed']=True
    elif change=='round':state.values['round']=10
    elif change=='provider':(tmp_path/'provider.json').write_text('{}')
    elif change=='journal':ledger.rows[-1]['hash']='changed'
    elif change=='duplicate':ledger.reserved[('provider','10')]['identity']['round']=9
    with pytest.raises(ValueError):migration.check_boundary('A',state,ledger,tmp_path,expected)


def test_submission_is_unique_and_waits_for_preparation(tmp_path):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    calls=[]
    def fake(args,**kw):calls.append(args);return SimpleNamespace(stdout=str(100+len(calls)))
    receipt=submit_jobs(ROOT,tmp_path,{},fake,continuation_parent='/parent',continuation_project='/reference',
        continuation_kind='unitarity_skip_20261105')
    assert calls[0][-1]=='unitarity_skip_20261105'
    assert all('--dependency=afterok:101' in a and a[-1]=='--resume' for a in calls[1:])
    with pytest.raises(FileExistsError):submit_jobs(ROOT,tmp_path,{},fake)
    assert receipt['complete'] and len(calls)==3

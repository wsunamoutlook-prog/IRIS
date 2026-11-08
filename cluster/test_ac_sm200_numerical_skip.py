"""Numerical outcomes across all routes continue; immutable budgets survive resume."""
import copy
import json
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

import pytest
from dm_discovery.schemas import digest
from dm_discovery.sm_mock import SMMockEvaluator
from dm_discovery.agent_structure import mock_proposal
from dm_discovery.sm_competition import wrap
from cluster import ac_sm200_20261103 as driver
from cluster import ac_sm200_numerical_skip as migration
from cluster.test_ac_sm200_unitarity_skip import artifact,protocol_pair as old_protocol_pair

ROOT=Path(__file__).resolve().parents[1]


def numerical(stage=None,code=None):
    value=dict(status='numerical_unresolved',q=None,reward=None,reason='Synthetic numerical diagnostic')
    if stage is not None:value.update(failure_class='numerical_unresolved',
        failure=dict(stage=stage,code=code,reason=value['reason']))
    return value


@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('stage,code',[(None,None),('physics_or_profile','numerical_unresolved'),
    ('profile','profile_kkt_not_converged'),('fit_feedback','likelihood_reconstruction_failed'),
    ('unitarity','partial_wave_not_converged'),('future_numerical_stage','new_numerical_diagnostic')])
def test_every_diagnosed_numerical_stage_reaches_next_round(tmp_path,monkeypatch,arm,stage,code):
    row=artifact(tmp_path,[numerical(stage,code),dict(status='scored',q=3.,reward=2.7)])
    before=(tmp_path/'points.json').read_bytes()
    monkeypatch.setattr(getattr(driver,arm),'context_factory',lambda *a,**kw:lambda *a:'next')
    assert driver.guarded_context(ROOT,tmp_path,arm)(None,11,[],[row],tmp_path,{})=='next'
    assert not (tmp_path/driver.STOP).exists()
    assert (tmp_path/'points.json').read_bytes()==before


@pytest.mark.parametrize('change',['failed_worker_fallback','missing_q','score','reward','class',
    'exclusion','unknown_status','unclassified','blank_reason','accept'])
def test_unknown_or_scored_results_cannot_be_silently_skipped(tmp_path,change):
    p=numerical()
    if change=='failed_worker_fallback':p.pop('reason')
    elif change=='missing_q':p.pop('q')
    elif change=='score':p['q']=0.
    elif change=='reward':p['reward']=0.
    elif change=='class':p['failure_class']='infrastructure_failure'
    elif change=='exclusion':p['physical_exclusion']=True
    elif change=='unknown_status':p['status']='unresolved'
    elif change=='unclassified':p['failure']={'code':'unclassified_domain_error'}
    elif change=='blank_reason':p['reason']='   '
    elif change=='accept':p['optimizer_action']='accept'
    assert driver.fault(artifact(tmp_path,[p]),tmp_path)


@pytest.mark.parametrize('kind',['sm_process','background_only'])
def test_sm_result_requires_exact_saved_round_and_accounting(tmp_path,kind):
    n=int(kind=='sm_process')
    row=dict(round=1,sm_result=numerical(),sm_choice={'kind':kind},evaluations=n,
        outcome_counts={'numerical_unresolved':1} if n else {},best=None,best_q=None,best_reward=None)
    assert driver.fault(row)
    (tmp_path/'rounds').mkdir();path=tmp_path/'rounds/0001.json'
    path.write_text(json.dumps(row));before=path.read_bytes()
    assert driver.fault(row,tmp_path) is None and path.read_bytes()==before
    row['evaluations']=2
    with pytest.raises(ValueError,match='artifact differs'):driver.fault(row,tmp_path)
    path.write_text(json.dumps(row))
    with pytest.raises(ValueError,match='accounting differs'):driver.fault(row,tmp_path)


class NumericEvaluator(SMMockEvaluator):
    """Synthetic returned results; no physics thresholds or scores changed."""
    def background(self,choice):return numerical()
    def process(self,choice):
        return self.ledger.perform('physics',dict(process=choice.process.model_dump(mode='json')),
            lambda:numerical())['value']
    def evaluate(self,item,card):
        return self.ledger.perform('physics',dict(card=card.identity),
            lambda:numerical('physics_or_profile','numerical_unresolved'))['value']


class NumericRoutesProvider:
    offline=True
    def __init__(self):self.calls=[]
    def propose(self,ctx,schema):
        self.calls.append(ctx['round'])
        kind={1:'background_only',2:'sm_process'}.get(ctx['round'],'dm_plus_background')
        raw=wrap(ctx,mock_proposal(ctx) if kind=='dm_plus_background' else None,kind=kind,focus='neutron')
        if kind=='sm_process':
            raw['explanation']['process']=dict(channel='neutron_xe_elastic',energies_MeV=[8.,14.],weights=[.3,.7])
        return dict(text=json.dumps(raw))


@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('workers',[1,2])
def test_entire_numerical_batches_sm_background_parallel_and_resume(tmp_path,arm,workers):
    p=NumericRoutesProvider();kw=dict(provider=p,workers=workers,rounds=4,evaluator_factory=NumericEvaluator)
    first=driver.run(ROOT,tmp_path,arm,pause_after_round=True,**kw)
    assert first['rounds_completed']==1 and first['point_evaluations']==0
    done=driver.run(ROOT,tmp_path,arm,resume=True,**kw)
    n=400 if arm=='A' else 1000
    assert done['status']=='completed' and done['point_evaluations']==2*n+1
    assert done['best_q'] is None and done['best_reward'] is None and p.calls==[1,2,3,4]
    assert done['outcome_counts']=={'numerical_unresolved':2*n+1}
    out=tmp_path/f'run_{arm}';before=(out/'work.jsonl').read_bytes()
    rows=[json.loads(p.read_text()) for p in sorted((out/'rounds').glob('*.json'))]
    assert [r['evaluations'] for r in rows]==[0,1,n,n]
    assert not (tmp_path/driver.STOP).exists()
    for r in rows[2:]:
        assert r['failures'] and r['best_q'] is None
        assert driver.fault(r,out) is None
    driver.run(ROOT,tmp_path,arm,resume=True,**kw)
    assert before==(out/'work.jsonl').read_bytes() and p.calls==[1,2,3,4]


def evidence(name):
    p=ROOT/'deployment_local_evidence'/name
    if not p.exists():p=ROOT/'benchmarks/AC_SM200_20261103'/name
    return json.loads(p.read_text())


def protocol_pair():
    # Historical v2 -> v3 migration, independent of the active v4 driver.
    return (evidence('numerical_skip_parent_boundary_20261105.json')['arms']['A']['protocol'],
            evidence('proposal_skip_parent_boundary_20261106.json')['arms']['A']['protocol'])


def check_historical_protocol(old,new):
    from cluster.ac_sm200_proposal_skip import OLD_POLICY
    with patch.multiple(driver,VERSION='AC-SM200-point-numerical-skip-3',FAULT_POLICY=OLD_POLICY):
        migration.check_protocol(old,new)


def test_only_operational_policy_can_change():
    old,new=protocol_pair();check_historical_protocol(old,new)


@pytest.mark.parametrize('change',['budget','model','driver','score','retry','refund','stages'])
def test_migration_rejects_unrelated_changes(change):
    old,new=protocol_pair();new=copy.deepcopy(new)
    if change=='budget':new['proposals_per_arm']+=1
    elif change=='model':new['model']='different'
    elif change=='driver':new['driver_hashes']['a_agent_structure.py']='changed'
    else:new['numerical_point_policy'][{'score':'q','refund':'budget_refund'}.get(change,change)]=True
    with pytest.raises(ValueError):check_historical_protocol(old,new)


def test_actual_a11_failures_are_covered_without_mutation():
    path=ROOT/migration.EVIDENCE
    if not path.exists():path=ROOT/'benchmarks/AC_SM200_20261103'/Path(migration.EVIDENCE).name
    before=path.read_bytes();e=json.loads(before)
    points=e['arms']['A']['numerical_results']
    assert len(points)==2 and {p['result']['failure']['stage'] for p in points}=={'unitarity','physics_or_profile'}
    assert all(driver.skippable_numerical_result(p['result']) for p in points)
    for arm in ('A','C'):
        check_historical_protocol(e['arms'][arm]['protocol'],evidence('proposal_skip_parent_boundary_20261106.json')['arms'][arm]['protocol'])
    assert path.read_bytes()==before


def test_numerical_continuation_submission_is_unique_and_gated(tmp_path):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    calls=[]
    def fake(args,**kw):calls.append(args);return SimpleNamespace(stdout=str(100+len(calls)))
    receipt=submit_jobs(ROOT,tmp_path,{},fake,continuation_parent='/parent',continuation_project='/reference',
        continuation_kind='numerical_skip_20261105')
    assert calls[0][-1]=='numerical_skip_20261105' and receipt['complete']
    assert all('--dependency=afterok:101' in a and a[-1]=='--resume' for a in calls[1:])
    with pytest.raises(FileExistsError):submit_jobs(ROOT,tmp_path,{},fake)

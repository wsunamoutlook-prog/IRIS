"""Operational controls only: no live provider, cluster submission or new fit."""
import json
from pathlib import Path
import pytest
from cluster.ac_sm200_20261103 import config,protocol,run,fault,mark_fault,guarded_context,GuardPause,STOP
from dm_discovery.sm_competition import wrap
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]

class Provider:
    offline=True
    def __init__(self,bad=False):self.calls=[];self.bad=bad
    def propose(self,ctx,schema):
        self.calls.append(ctx['round'])
        if self.bad:return dict(text='invalid JSON')
        raw=wrap(ctx,None,kind='sm_process',focus='neutron')
        raw['explanation']['process']=dict(channel='neutron_xe_elastic',energies_MeV=[8.,14.],weights=[.3,.7])
        return dict(text=json.dumps(raw))

@pytest.mark.parametrize('arm,points,agent',[('A',80000,1),('C',200000,750)])
def test_limits_and_structure_choice(arm,points,agent):
    cfg=config(arm)
    assert cfg.rounds==cfg.api_budget==200 and cfg.point_budget==points and cfg.workers==8
    assert cfg.agent_points==agent and cfg.sm_competition
    assert cfg.structure_policy==('agent_structure_v1' if arm=='A' else 'agent_structure_c_v1')
    p=protocol(ROOT,arm);assert p['coverage_detail']=='54' and p['minimum_structural_exploration_fraction']==.25
    assert not p['automatic_retry'] and not p['automatic_monitoring'] and p['SM_DM_quota'] is None

@pytest.mark.parametrize('arm',['A','C'])
def test_graph_charged_process_resume_without_repeat(tmp_path,arm):
    p=Provider()
    first=run(ROOT,tmp_path,arm,provider=p,workers=1,rounds=3,pause_after_round=True)
    assert first['rounds_completed']==1 and first['point_evaluations']==1
    done=run(ROOT,tmp_path,arm,provider=p,workers=1,rounds=3,resume=True)
    assert done['status']=='completed' and done['point_evaluations']==3 and p.calls==[1,2,3]
    assert done['mock_calls']==3 and done['api_calls_reserved']==0
    work=tmp_path/f'run_{arm}/work.jsonl';before=work.read_bytes()
    run(ROOT,tmp_path,arm,provider=p,workers=1,rounds=3,resume=True)
    assert work.read_bytes()==before and p.calls==[1,2,3]

@pytest.mark.parametrize('arm',['A','C'])
def test_invalid_proposals_charged_and_do_not_stop_either_arm(tmp_path,arm):
    p=Provider(bad=True)
    done=run(ROOT,tmp_path,arm,provider=p,workers=1,rounds=3)
    assert done['status']=='completed' and done['point_evaluations']==0
    assert p.calls==[1,2,3] and not (tmp_path/STOP).exists()
    row=json.loads((tmp_path/f'run_{arm}/rounds/0001.json').read_text())
    assert row['validation_error'] and not row['points_ref']
    ledger=[json.loads(x) for x in (tmp_path/f'run_{arm}/work.jsonl').read_text().splitlines()]
    assert sum(r['event']=='reserved' and r['kind']=='provider' for r in ledger)==3
    peer='C' if arm=='A' else 'A';other=Provider()
    assert run(ROOT,tmp_path,peer,provider=other,workers=1,rounds=3)['status']=='completed'
    assert other.calls==[1,2,3]

@pytest.mark.parametrize('status',['numerical_unresolved','unresolved','invalid_parameter_point','unexpected_status'])
def test_numerical_and_unknown_outcomes_stop(status):
    assert fault(dict(outcome_counts={status:1,'scored':999}))

@pytest.mark.parametrize('status',['unsupported_physics','physical_rejection','population_unavailable','not_evaluable'])
def test_known_nonfaults_remain_unscored(status):
    assert fault(dict(outcome_counts={status:1000})) is None

def test_missing_ER_is_not_fault_and_unclassified_domain_is(tmp_path):
    assert fault(dict(sm_result=dict(status='not_evaluable',capability_gap='ER response'))) is None
    assert fault(dict(sm_result=dict(status='numerical_unresolved',reason='solver')))
    points=[dict(result=dict(status='unsupported_physics',failure=dict(code='unclassified_domain_error')))]
    (tmp_path/'points.json').write_text(json.dumps(points))
    row=dict(points_ref=dict(path='points.json',hash=digest(points)))
    assert fault(row,tmp_path)['kind']=='unclassified_domain_error'
    row['points_ref']['hash']='wrong'
    with pytest.raises(ValueError,match='hash mismatch'):fault(row,tmp_path)

def test_first_fault_preserved_and_no_next_provider(tmp_path):
    first=mark_fault(tmp_path,'A',dict(kind='test'),1)
    mark_fault(tmp_path,'C',dict(kind='later'),2)
    assert json.loads((tmp_path/STOP).read_text())==first
    with pytest.raises(GuardPause):guarded_context(ROOT,tmp_path,'C')(config('C'),1,[],[],tmp_path,{})

def test_submission_receipt_and_dependencies_no_retry(tmp_path):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    from types import SimpleNamespace
    calls=[]
    def fake(args,**kw):
        calls.append(args);return SimpleNamespace(stdout=str(900+len(calls))+';cluster\n')
    r=submit_jobs(ROOT,tmp_path,dict(source_hash='fixture'),fake)
    assert r['complete'] and len(calls)==3
    for args in calls[1:]:assert '--dependency=afterok:901' in args and '--kill-on-invalid-dep=yes' in args
    with pytest.raises(FileExistsError):submit_jobs(ROOT,tmp_path,{},fake)
    assert len(calls)==3

def test_unknown_submission_retained_without_next_job(tmp_path):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    from types import SimpleNamespace
    calls=[]
    def fake(args,**kw):calls.append(args);return SimpleNamespace(stdout='unknown')
    with pytest.raises(RuntimeError,match='Unknown submission'):submit_jobs(ROOT,tmp_path,{},fake)
    r=json.loads((tmp_path/'submission.json').read_text())
    assert len(calls)==1 and r['jobs']['preparation']['status']=='submission_pending_or_unknown'
    with pytest.raises(FileExistsError):submit_jobs(ROOT,tmp_path,{},fake)
    assert len(calls)==1

"""Rejected proposals advance; science gates and charged history remain intact."""
import copy
import json
from pathlib import Path

import pytest
from cluster import ac_sm200_20261103 as driver
from cluster import ac_sm200_proposal_skip as migration
from dm_discovery.agent_structure import mock_proposal
from dm_discovery.sm_competition import wrap

ROOT=Path(__file__).resolve().parents[1]


class ReturnedProvider:
    offline=True
    def __init__(self):self.calls=[];self.contexts=[]
    def propose(self,ctx,schema):
        self.calls.append(ctx['round']);self.contexts.append(ctx)
        r=ctx['round'];meta=dict(transport_attempted=True,response_received=True)
        if r==1:return dict(meta,text='bad JSON',format_error='Expecting JSON')
        if r==2:return dict(meta,text='"Truncated output"',known_output_failure='max_tokens')
        if r==3:return dict(meta,text='{}')
        if r==4:
            amp=mock_proposal(ctx);amp['points'][0]['mass_GeV']=1e99
            return dict(meta,text=json.dumps(wrap(ctx,amp)))
        raw=wrap(ctx,None,kind='sm_process',focus='neutron')
        raw['explanation']['process']=dict(channel='neutron_xe_elastic',energies_MeV=[8.],weights=[1.])
        return dict(meta,text=json.dumps(raw))


@pytest.mark.parametrize('arm',['A','C'])
def test_repeated_format_and_native_bounds_failures_then_valid_work_resume(tmp_path,arm):
    p=ReturnedProvider();kw=dict(provider=p,workers=1,rounds=5)
    first=driver.run(ROOT,tmp_path,arm,pause_after_round=True,**kw)
    assert first['rounds_completed']==1 and first['point_evaluations']==0
    out=tmp_path/f'run_{arm}'
    first_row=(out/'rounds/0001.json').read_bytes()
    done=driver.run(ROOT,tmp_path,arm,resume=True,**kw)
    assert done['status']=='completed' and done['point_evaluations']==1
    assert p.calls==[1,2,3,4,5] and not (tmp_path/driver.STOP).exists()
    rows=[json.loads(f.read_text()) for f in sorted((out/'rounds').glob('*.json'))]
    assert all(r['validation_error'] and not r['points_ref'] for r in rows[:4])
    assert 'mass_GeV' in rows[3]['validation_error']
    assert not rows[-1]['validation_error'] and rows[-1]['evaluations']==1
    assert all(driver.verified_rejected_proposal(row,out) for row in rows[:4])
    assert p.contexts[-1]['mandatory_proposal_repair_feedback']['total_failed_proposals']==4
    assert all(not e['physical_exclusion'] for e in p.contexts[-1]['mandatory_proposal_repair_feedback']['examples'])
    assert (out/'rounds/0001.json').read_bytes()==first_row
    before=(out/'work.jsonl').read_bytes()
    driver.run(ROOT,tmp_path,arm,resume=True,**kw)
    assert (out/'work.jsonl').read_bytes()==before and p.calls==[1,2,3,4,5]


def test_rejected_result_hash_must_still_match(tmp_path):
    driver.run(ROOT,tmp_path,'A',provider=ReturnedProvider(),workers=1,rounds=2,pause_after_round=True)
    out=tmp_path/'run_A';row=json.loads((out/'rounds/0001.json').read_text())
    assert driver.verified_rejected_proposal(row,out)
    path=next((out/'work/provider').glob('*.json'));wrapped=json.loads(path.read_text())
    wrapped['value']['text']='tampered'
    path.write_text(json.dumps(wrapped))
    with pytest.raises(ValueError,match='result changed'):driver.verified_rejected_proposal(row,out)


@pytest.mark.parametrize('failure',[
    {'code':'transport_outcome_unknown','outcome_unknown':True},
    {'code':'http_error','http_status':401},
])
def test_provider_or_infrastructure_failure_is_not_a_rejected_proposal(tmp_path,failure):
    class BadProvider:
        offline=True
        def propose(self,*a):return dict(provider_failure=failure,transport_attempted=True,response_received=False)
    s=driver.run(ROOT,tmp_path,'A',provider=BadProvider(),workers=1,rounds=3)
    row=json.loads((tmp_path/'run_A/rounds/0001.json').read_text())
    assert s['status']=='blocked' and s['point_evaluations']==0
    assert driver.fault(row,tmp_path/'run_A')['kind']=='provider_failure'


def parent_protocol(arm='A'):
    path=ROOT/migration.EVIDENCE
    if not path.exists():path=ROOT/'benchmarks/AC_SM200_20261103'/Path(migration.EVIDENCE).name
    return json.loads(path.read_text())['arms'][arm]['protocol']


@pytest.mark.parametrize('arm',['A','C'])
def test_actual_parent_protocol_only_changes_authorized_operation(arm,monkeypatch):
    # Verify the historical v3 -> v4 transition against its frozen successor.
    # The current context v5 transition has a separate, stricter migrator.
    monkeypatch.setattr(driver,'VERSION','AC-SM200-proposal-skip-4')
    migration.check_protocol(parent_protocol(arm),proposal_successor(arm))


def proposal_successor(arm='A'):
    return json.loads((ROOT/'cluster/fixtures/context_budget_parent_protocols.json').read_text())['arms'][arm]


@pytest.mark.parametrize('change',['budget','physics','refill','numeric_policy','scoring'])
def test_proposal_continuation_cannot_change_science_or_budget(change,monkeypatch):
    monkeypatch.setattr(driver,'VERSION','AC-SM200-proposal-skip-4')
    old=parent_protocol();new=proposal_successor()
    if change=='budget':new['proposals_per_arm']+=1
    elif change=='physics':new['driver_hashes']['a_de400_20261030.py']='changed'
    elif change=='refill':new['invalid_proposal_policy']['refill']=True
    elif change=='numeric_policy':new['numerical_point_policy']['q']=0.
    else:new['parameter_policy']='different'
    with pytest.raises(ValueError):migration.check_protocol(old,new)


@pytest.mark.parametrize('change',[None,'source','input','environment','evidence'])
def test_physics_control_reuse_requires_exact_prior_evidence(tmp_path,monkeypatch,change):
    from cluster import ac_sm200_reuse_physics as reuse
    from dm_discovery import EVALUATOR_VERSION
    prior=tmp_path/'prior';root=tmp_path/'new'
    for p in (prior,root):(p/'logs').mkdir(parents=True)
    for name in ('expected_experiment.json','expected_SM_experiment.json'):
        for p in (prior,root):(p/name).write_text('{}')
    for name in ('.venv-cluster','.venv-wimpydd','.validation-packages'):
        (prior/name).mkdir();(root/name).symlink_to(prior/name,target_is_directory=True)
    checks='benchmarks/AC_SM200_checks/old';evidence={}
    for name in ('matching','poles','fixed_forward','sm_profiles'):
        p=prior/checks/name/'summary.json';p.parent.mkdir(parents=True)
        p.write_text(json.dumps(dict(status='passed',source_hash='same')))
        evidence[p.relative_to(prior).as_posix()]=reuse.sha(p)
    v=prior/'logs/validation_summary.json'
    v.write_text(json.dumps(dict(status='passed',source_hash='same',source_unchanged=True,
        coverage_complete=True,failed=0,skipped=0,passed=1976,tests=1976,run_directory='original-run')))
    evidence['logs/validation_summary.json']=reuse.sha(v)
    (prior/'logs/pytest.xml').write_text('<testsuites/>')
    (prior/'deployment_manifest.json').write_text('{}')
    (prior/'logs/ac_sm200_preparation.json').write_text(json.dumps(dict(status='passed',
        source_hash='same',evaluator_version=EVALUATOR_VERSION,checks=checks,evidence_sha256=evidence,
        deployment_manifest_sha256=reuse.sha(prior/'deployment_manifest.json'))))
    monkeypatch.setattr(reuse,'source_fingerprint',lambda p:'different' if change=='source' and p==root else 'same')
    if change=='input':(root/'expected_SM_experiment.json').write_text('{"changed":true}')
    if change=='environment':
        (root/'.venv-cluster').unlink();(root/'.venv-cluster').mkdir()
    if change=='evidence':v.write_text(v.read_text()+'\n')
    target=root/'benchmarks/AC_SM200_checks/new'
    if change:
        with pytest.raises(ValueError):reuse.reuse(root,prior,target)
        assert not target.exists()
    else:
        record=reuse.reuse(root,prior,target)
        assert record['mode']=='reused_verified_unchanged_physics' and not record['fresh_physics_tests']
        assert (root/'logs/validation_summary.json').read_bytes()==v.read_bytes()
        assert json.loads((root/'logs/physics_validation_origin.json').read_text())==record

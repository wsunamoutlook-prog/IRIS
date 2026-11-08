"""Regression for error-feedback starvation; no real API or physical scoring."""
import copy
import json
import pytest

from cluster import joint_sonnet as tr
from cluster.c_novelty_20261029 import proposal_repair_feedback
from cluster.test_c_named_coordinates import fixture
from dm_discovery.joint_context import bounded_context, encoded, TRANSPORT_RESERVE, RECEIPT_RESERVE
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest


def history():
    return [dict(round=i,validation_error=reason,proposal_diagnostic=dict(stage='transport'),
        family='fermion',branch='exo',selected=[],outcome_counts={},
        policy=dict(policy_version='novel-theory-first-1')) for i,reason in enumerate([
            'first error','missing base field','invalid override index',
            'missing base field','coefficient outside bounds'],1)]


def test_empty_and_physical_failures_are_not_fabricated_errors():
    rows=[dict(round=1,outcome_counts={'numerical_unresolved':1000}),
          dict(round=2,outcome_counts={'physical_rejection':1000})]
    got=proposal_repair_feedback(rows)
    assert got['examples']==[] and got['total_failed_proposals']==0


def test_latest_distinct_errors_have_exact_provenance_without_history_mutation():
    rows=history();before=copy.deepcopy(rows);got=proposal_repair_feedback(rows)
    assert [r['source_round'] for r in got['examples']]==[5,4,3]
    assert got['total_failed_proposals']==5 and got['omitted_failure_records']==2
    for example in got['examples']:
        original=rows[example['source_round']-1]
        assert example['reason']==original['validation_error']
        assert example['source_record_hash']==digest(original)
        assert example['reason_hash']==digest(original['validation_error'])
        assert example['physical_exclusion'] is False
    assert rows==before


def test_long_reason_is_bounded_and_truncation_is_explicit():
    rows=[dict(round=i,validation_error=str(i)+'x'*20000) for i in range(1,10)]
    got=proposal_repair_feedback(rows)
    assert len(got['examples'])==3 and len(encoded(got))<5000
    assert all(len(r['reason'])==800 and r['reason_truncated'] for r in got['examples'])
    assert got['examples'][0]['reason_hash']==digest(rows[-1]['validation_error'])


def test_errors_survive_when_optional_structure_memory_cannot_fit(tmp_path):
    ctx,_=fixture(tmp_path);rows=history()
    for row in rows:row['validation_error']+='x'*12000
    required=proposal_repair_feedback(rows)
    ctx['mandatory_proposal_repair_feedback']=required
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        structure_policy='novelty_first_v1',batch_size=1000)
    diagnostics={'science':{'marker':'complete science map'},'control':{'marker':'complete control map'},'padding':''}
    initial=bounded_context(ctx,rows,[],diagnostics,cfg)
    room=cfg.context_bytes-TRANSPORT_RESERVE-RECEIPT_RESERVE-initial['memory_selection']['mandatory_bytes']-2000
    assert room>0
    diagnostics['padding']='x'*room
    packed=bounded_context(ctx,rows,[],diagnostics,cfg)
    assert packed['structure_memory']==[]  # the historical failure mode
    assert packed['mandatory_proposal_repair_feedback']==required
    assert packed['fit_diagnostics']==diagnostics
    assert packed['memory_selection']['diagnostic_complete'] is True
    assert len(encoded(packed))<cfg.context_bytes


def test_actual_outbound_payload_keeps_mandatory_errors(tmp_path):
    ctx,wire=fixture(tmp_path);required=proposal_repair_feedback(history())
    ctx['mandatory_proposal_repair_feedback']=required
    ctx['proposal_coordinate_contract']=tr.novelty_coordinate_guides(ctx)
    named=tr.named_base_from_vector(wire);calls=[]
    def respond(path,key,payload=None):
        assert payload is not None
        calls.append(path)
        sent=json.loads(payload['messages'][0]['content'])
        assert sent['mandatory_proposal_repair_feedback']==required
        assert 'mandatory_proposal_repair_feedback' in payload['system']
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},
            content=[dict(type='text',text=json.dumps(named))])
    result=tr.SonnetProvider('offline-fixture-key',arm='C',transport=respond).propose(ctx,{})
    assert not result.get('format_error') and not result.get('provider_failure')
    assert calls==['messages']
    expected,_=tr.normalize_C_wire(wire,ctx)
    assert json.loads(result['text'])==expected  # no numerical change


def test_production_factory_adds_errors_before_memory_admission(tmp_path):
    from cluster.c_novelty_20261029 import config,context_factory
    from dm_discovery.three_spin_policy import catalog
    rows=history();cfg=config(rounds=10)
    ctx=context_factory()(cfg,6,catalog(),rows,tmp_path,{})
    assert ctx['mandatory_proposal_repair_feedback']==proposal_repair_feedback(rows)


@pytest.mark.parametrize('bad',[None,'old_output','old_paths','outside','missing','mixed_jobs'])
def test_prepared_paths_require_current_checkpoint_and_one_fresh_check(tmp_path,bad):
    from cluster.c_preparation_paths import prepared_paths
    out=tmp_path/'run';root=tmp_path/'project';base=root/'benchmarks/continuation_checks/123'
    for name in ('inventory','poles','fixed'):(base/name).mkdir(parents=True)
    record=dict(prepared_output=str(out.resolve()),
        artifact_paths={name:f'benchmarks/continuation_checks/123/{name}' for name in ('inventory','poles','fixed')})
    if bad=='old_output':record['prepared_output']=str(tmp_path/'oldrun')
    if bad=='old_paths':record.pop('artifact_paths')
    if bad=='outside':record['artifact_paths']['inventory']='../../other/inventory'
    if bad=='missing':(base/'poles').rmdir()
    if bad=='mixed_jobs':
        (base.parent/'124/poles').mkdir(parents=True)
        record['artifact_paths']['poles']='benchmarks/continuation_checks/124/poles'
    if bad:
        with pytest.raises(ValueError):prepared_paths(root,out,record)
    else:
        paths=prepared_paths(root,out,record)
        assert paths=={name:base/name for name in ('inventory','poles','fixed')}


@pytest.mark.parametrize('bad',[None,'tampered','unfinished','duplicate'])
def test_offline_journal_snapshot_is_closed_and_does_not_claim_result_verification(tmp_path,bad):
    from cluster.check_c_feedback_context_20261029 import journal_snapshot
    rows=[];previous='0'*64
    for event in ('reserved','completed'):
        body=dict(previous=previous,event=event,kind='provider',key='a'*64)
        row=dict(body,hash=digest(body));rows.append(row);previous=row['hash']
    if bad=='tampered':rows[0]['kind']='point'
    if bad=='unfinished':rows.pop()
    if bad=='duplicate':
        body=dict(previous=previous,event='completed',kind='provider',key='a'*64)
        rows.append(dict(body,hash=digest(body)))
    p=tmp_path/'work.jsonl';raw=''.join(json.dumps(r)+'\n' for r in rows).encode();p.write_bytes(raw)
    if bad:
        with pytest.raises(ValueError):journal_snapshot(p)
    else:
        kept,counts=journal_snapshot(p)
        assert kept==raw and counts['provider']==1 and counts['point']==0


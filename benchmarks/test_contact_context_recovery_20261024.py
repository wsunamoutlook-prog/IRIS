"""Actual context regression plus synthetic end-to-end checkpoint recovery."""
import copy
import json
from pathlib import Path
import pytest
from benchmarks import contact_two_stage_recovery_20261024 as fixed
from benchmarks import contact_two_stage_20261023 as old
from benchmarks import test_contact_two_stage_20261023 as fixtures
from dm_discovery.contact_claude import ClaudeContactProvider, MODEL
from dm_discovery.contact_search import mock_response, save
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]
ACTUAL=ROOT/'benchmarks/contact_deployment_20261023/expanded07_oversized_context.json'


def test_exact_failed_context_no_transport_and_all_bins_preserved():
    c=json.loads(ACTUAL.read_text())
    assert fixed.encoded_bytes(c)==300161
    calls=[]
    def transport(*args):
        calls.append(1)
        return dict(id='msg_fixture',model=MODEL,stop_reason='end_turn',content=[dict(type='text',text='{}')])
    provider=ClaudeContactProvider(key='dummy-for-fixture-only',transport=transport)
    with pytest.raises(ValueError,match='Context budget exceeded'):
        provider.propose(c,fixed.response_schema())
    assert not calls
    repaired=fixed.compact_context(c,fixtures.inventory())
    assert repaired['fit_diagnostics']==c['fit_diagnostics']
    assert repaired['memory_hash']==c['memory_hash']
    assert len(repaired['memory'])==len(c['memory'])
    assert repaired['policy']==c['policy']
    for before, after in zip(c['memory'], repaired['memory']):
        assert after.get('outcome_counts')==before.get('outcome_counts')
        if before.get('best'):
            assert after['best']['q']==before['best']['q']
            assert after['best']['reward']==before['best']['reward']
            ref=after['best']['complexity_shared_ref']
            assert repaired['memory_shared'][ref]==before['best']['complexity']
        for a,b in zip(before.get('failures',[]),after.get('failures',[])):
            assert a['status']==b['status'] and a.get('reason')==b.get('reason')
    assert fixed.encoded_bytes(repaired)<295000
    assert provider.propose(repaired,fixed.response_schema())['text']=='{}'
    assert len(calls)==1
    long=copy.deepcopy(c)
    long['memory']=[dict(copy.deepcopy(c['memory'][i%len(c['memory'])]),round=i+1) for i in range(20)]
    large=fixed.compact_context(long,fixtures.inventory())
    assert len(large['memory'])==20 and large['fit_diagnostics']==c['fit_diagnostics']
    assert fixed.encoded_bytes(large)<295000
    # Make sure the final guard rejects an essential oversized payload before
    # any provider reservation; never silently truncate detector bin arrays.
    impossible=copy.deepcopy(c)
    impossible['fit_diagnostics']['extra_required_fixture']='z'*300000
    with pytest.raises(ValueError,match='before provider reservation'):
        fixed.compact_context(impossible,fixtures.inventory())


def test_repaired_coordinator_full_mock_resume(tmp_path,monkeypatch):
    monkeypatch.setattr(fixtures,'driver',fixed)
    fixtures.test_complete_mock_refinement_and_resume_without_new_work(tmp_path,monkeypatch)


def test_recovery_preserves_calls_and_skips_only_proved_local_failure(tmp_path,monkeypatch):
    root=tmp_path/'root';(root/'logs').mkdir(parents=True)
    save(root/'logs/validation_summary.json',dict(status='passed',source_hash='fixture'))
    calls=[]
    class LocalProvider(ClaudeContactProvider):
        def __init__(self,**kwargs):
            def transport(path,key,payload=None):
                if payload is None:return dict(id=MODEL)
                calls.append(1)
                c=json.loads(payload['messages'][0]['content'])
                return dict(id='msg_fixture',model=MODEL,stop_reason='end_turn',content=[dict(type='text',text=mock_response(c)['text'])])
            super().__init__(key='fixture-no-secret',transport=transport)
    for module in (old,fixed):
        monkeypatch.setattr(module,'ROOT',root)
        monkeypatch.setattr(module,'source_fingerprint',lambda _: 'fixture')
        monkeypatch.setattr(module,'load_inventory',lambda *args:fixtures.inventory())
        monkeypatch.setattr(module,'PairedContactEvaluator',fixtures.Fixture)
        monkeypatch.setattr(module,'ParallelDEPool',fixtures.NoPool)
        monkeypatch.setattr(module,'ClaudeContactProvider',LocalProvider)
        monkeypatch.setattr(module,'load_private_key',lambda _: 'fixture-no-secret')
        monkeypatch.setattr(module,'STOP',False)
        original_config=module.config
        monkeypatch.setattr(module,'config',lambda original=original_config,**kw:original(**kw).model_copy(update=dict(de_workers=1,de_population=5,de_generations=1)))
    original_context=old.context_for_screen
    def oversized(*args,**kwargs):
        c=original_context(*args,**kwargs)
        if c['policy']['arm']=='expanded':c['oversized_fixture']='x'*300001
        return c
    monkeypatch.setattr(old,'context_for_screen',oversized)
    before=tmp_path/'before';after=tmp_path/'after'
    a=old.run(before,root,live=True,credential='fixture',through_round=1)
    assert a['status']=='paused_at_boundary' and len(calls)==1
    assert a['proposal_counters']['reserved_api_calls']==2
    # Use the real, injected-transport provider specifically for the proof,
    # so a regression cannot disguise an accidental network call.
    monkeypatch.setattr(fixed,'ClaudeContactProvider',ClaudeContactProvider)
    after.mkdir()
    recovery=fixed.recover_checkpoint(before,after,'fixture')
    failure=json.loads((before/'rounds/expanded_01.json').read_text())
    assert fixed.acknowledged_failure(recovery,'expanded_01',failure)
    assert not fixed.acknowledged_failure(recovery,'expanded_02',failure)
    assert recovery['proofs'][0]['transport_calls']==0
    # Remove the copied directory only inside this temporary test workspace;
    # now exercise the entire public recovery path itself.
    import shutil
    shutil.rmtree(after)
    monkeypatch.setattr(fixed,'ClaudeContactProvider',LocalProvider)
    # LocalProvider delegates the oversize check to the same implementation.
    # Its fake-transport constructor must honor the proof's injected transport.
    class RecoveryProvider(LocalProvider):
        def __init__(self,**kwargs):
            if 'transport' in kwargs:ClaudeContactProvider.__init__(self,**kwargs)
            else:super().__init__(**kwargs)
    monkeypatch.setattr(fixed,'ClaudeContactProvider',RecoveryProvider)
    b=fixed.run(after,root,live=True,credential='fixture',recover_from=before,through_round=2)
    assert b['completed_by_arm']==dict(old9=2,expanded=2)
    assert b['computed_by_arm']==dict(old9=2,expanded=1)
    assert len(calls)==3 and b['proposal_counters']['reserved_api_calls']==4
    prior_calls=len(calls)
    c=fixed.run(after,root,live=True,credential='fixture',recover_from=before,through_round=2,resume=True)
    assert len(calls)==prior_calls and c['physics_counters']==b['physics_counters']


def test_refuse_unknown_transport_failure(tmp_path):
    row=dict(provider_failure=dict(code='transport_outcome_unknown',outcome_unknown=True))
    recovery=dict(acknowledged_failures={'old9_01':'different-hash'})
    assert not fixed.acknowledged_failure(recovery,'old9_01',row)

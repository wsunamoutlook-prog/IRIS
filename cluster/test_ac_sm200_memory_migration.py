"""Real graph/SQLite migration with synthetic evaluator; no cluster/API calls."""
import json
from pathlib import Path

import pytest

from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json
from cluster import ac_sm200_memory_migration as m
from cluster.ac_sm200_feedback_v2_runner import resume, checked_target

ROOT=Path(__file__).resolve().parents[1]


class SpyProvider(js.MockProvider):
    def __init__(self):self.calls=[]
    def propose(self,context,schema):
        self.calls.append((context['round'],context['memory_hash']))
        return super().propose(context,schema)


def parent_run(tmp_path,rounds=3,arm='C'):
    cfg=JointConfig(arm=arm,rounds=rounds,population=5,generations=0,point_budget=100,api_budget=rounds)
    parent=tmp_path/'parent';provider=SpyProvider()
    result=js.run(ROOT,cfg,parent,provider=provider,pause_after_round=True)
    # The synthetic driver shares this process; retire its SQLite connection
    # before treating it like a terminal Slurm process with stable disk files.
    import gc
    gc.collect()
    assert result['rounds_completed']==1
    return parent,cfg,provider


def hashes(parent):
    return {str(p.relative_to(parent)):m.sha(p) for p in parent.rglob('*') if p.is_file() and p.name not in ('.lock',m.CLAIM)}


@pytest.mark.parametrize('arm',['A','C'])
def test_warm_continuation_keeps_memory_budget_and_never_replays_parent(tmp_path,arm):
    parent,cfg,provider=parent_run(tmp_path,arm=arm)
    before=hashes(parent);target=tmp_path/'child'
    receipt=m.prepare(ROOT,parent,target)
    assert receipt['actual_context']['next_round']==2 and not receipt['job_submitted']
    assert before==hashes(parent)
    assert m.rows_in(target)==m.rows_in(parent)
    old_ledger=js.JointLedger(parent,js.runtime_config(cfg,False))
    new_ledger=js.JointLedger(target,js.runtime_config(cfg,False))
    assert new_ledger.rows==old_ledger.rows and new_ledger._counts==old_ledger._counts
    # Cached immutable physical work is reused without calling an evaluator.
    reserved=next(r for r in new_ledger.reserved.values() if r['kind']=='physics')
    cached=new_ledger.reserve('physics',reserved['identity'])
    assert cached is not None and new_ledger._counts==old_ledger._counts
    continued=SpyProvider()
    result=resume(ROOT,target,provider=continued,pause_after_round=True)
    assert [r for r,_ in continued.calls]==[2]
    assert continued.calls[0][1]==digest(m.rows_in(parent))
    assert result['api_calls_reserved']==0  # offline provider, no actual paid calls
    assert js.JointLedger(target,js.runtime_config(cfg,False))._counts['provider']==2
    assert m.rows_in(target)[:1]==m.rows_in(parent)
    assert before==hashes(parent)
    again=SpyProvider();final=resume(ROOT,target,provider=again)
    assert [r for r,_ in again.calls]==[3] and final['rounds_completed']==3
    assert final['api_calls_reserved']==0
    assert js.JointLedger(target,js.runtime_config(cfg,False))._counts['provider']==3
    with pytest.raises(ValueError,match='exhausted budget'):
        resume(ROOT,target,provider=SpyProvider())
    with pytest.raises(ValueError,match='already assigned'):
        m.prepare(ROOT,parent,tmp_path/'duplicate')


def test_unknown_provider_and_exhausted_cap_are_fail_closed(tmp_path):
    parent,cfg,_=parent_run(tmp_path)
    row=m.load(parent/'rounds/0001.json');row['provider_failure']={'outcome_unknown':True,'http_status':503}
    write_json(parent/'rounds/0001.json',row)
    report=m.inspect(parent)
    assert 'unknown_provider_outcome:1' in report['blockers']
    with pytest.raises(ValueError,match='unknown_provider'):
        m.prepare(ROOT,parent,tmp_path/'blocked')
    assert not (tmp_path/'blocked').exists()
    other,_,_=parent_run(tmp_path/'cap',rounds=1)
    with pytest.raises(ValueError,match='proposal_budget_exhausted'):
        m.prepare(ROOT,other,tmp_path/'capchild')


def test_running_parent_lock_and_partial_export_rejected(tmp_path):
    parent,cfg,_=parent_run(tmp_path)
    with run_lock(parent):
        with pytest.raises(RuntimeError,match='Another process'):
            m.prepare(ROOT,parent,tmp_path/'child')
    (parent/'checkpoints.sqlite').rename(parent/'saved.sqlite')
    assert any('partial_export_missing' in b for b in m.inspect(parent)['blockers'])
    with pytest.raises(ValueError,match='partial_export_missing'):
        m.prepare(ROOT,parent,tmp_path/'child')


@pytest.mark.parametrize('change',['source','dataset','checkpoint','work','stop','pending'])
def test_corruption_and_unsafe_boundaries_are_not_skipped(tmp_path,change):
    parent,cfg,_=parent_run(tmp_path)
    if change in ('source','dataset'):
        c=m.load(parent/'contract.json')
        if change=='source':c['source_hash']='bad'
        else:c['experiment']['dataset_hash']='bad'
        write_json(parent/'contract.json',c)
    elif change=='checkpoint':
        row=m.load(parent/'rounds/0001.json');row['fixture_tamper']=True;write_json(parent/'rounds/0001.json',row)
    elif change=='work':
        p=next((parent/'work/physics').glob('*.json'));d=m.load(p);d['tampered']=True;write_json(p,d)
    elif change=='stop':
        write_json(parent.parent/'STOP_AC.json',{'unresolved':True})
    else:
        ledger=js.JointLedger(parent,js.runtime_config(cfg,False));ledger.reserve('provider',dict(round=2,unknown='fixture'))
    with pytest.raises((ValueError,RuntimeError)):
        m.prepare(ROOT,parent,tmp_path/'child')
    assert not (tmp_path/'child').exists()


def test_child_cannot_resume_with_changed_code_manifest_or_contract(tmp_path):
    parent,_,_=parent_run(tmp_path);child=tmp_path/'child';m.prepare(ROOT,parent,child)
    c=m.load(child/'contract.json');c['config']['point_budget']+=1;write_json(child/'contract.json',c)
    with pytest.raises(ValueError,match='Prepared contract changed'):
        checked_target(ROOT,child)


def test_existing_target_not_overwritten(tmp_path):
    parent,_,_=parent_run(tmp_path);child=tmp_path/'child';child.mkdir()
    with pytest.raises(ValueError,match='new, separate'):
        m.prepare(ROOT,parent,child)


@pytest.mark.parametrize('arm',['A','C'])
def test_production_context_wire_native_coordinates_and_complete_bins_offline(tmp_path,monkeypatch,arm):
    from cluster.ac_sm200_20261103 import config
    from dm_discovery.three_spin_policy import catalog
    fixture=json.loads((ROOT/'cluster/fixtures/context_budget_C47.json').read_text())
    diagnostics=fixture['diagnostics']
    monkeypatch.setattr(js,'latest_feedback',lambda *args:diagnostics)
    class NoWork:
        _counts={'provider':0,'de':0,'point':0}
    old=dict(physical=True,experiment=fixture['base']['contract'])
    result=m.offline_context(ROOT,tmp_path/'run',old,config(arm,1),catalog(),[],NoWork())
    assert result['diagnostic_hash']==digest(diagnostics)
    assert result['wire_bytes']<=300000
    assert result['real_api_calls']==result['physical_scores']==0


def test_future_context_is_not_overwritten_by_new_feedback(tmp_path):
    parent,_,_=parent_run(tmp_path)
    write_json(parent/'contexts/0002.json',{'reserved_old_context':True})
    with pytest.raises(ValueError,match='unclosed future context'):
        m.prepare(ROOT,parent,tmp_path/'child')

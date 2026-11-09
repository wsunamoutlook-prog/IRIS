"""Continuation invariants, actual memory preflight and zero duplicate calls."""
import copy
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from cluster import ac_sm200_20261103 as driver
from cluster import ac_sm200_context_repair as fix
from cluster.test_ac_sm200_proposal_skip import ReturnedProvider
from dm_discovery import joint_search as js, three_spin_policy, three_spin_poles, sm_competition_evaluator
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]


def test_cluster_validation_invokes_existing_required_regressions():
    import shlex
    script=(ROOT/'cluster/ac_sm200_context_prepare.sbatch').read_text()
    line=next(line for line in script.splitlines() if ' -m pytest ' in line)
    files=[token for token in shlex.split(line) if token.startswith('cluster/test_')]
    assert len(files)==15 and all((ROOT/name).is_file() for name in files)
    assert {'cluster/test_context_presentation.py','cluster/test_ac_sm200_context_repair.py',
            'cluster/test_ac_sm200_wrapper_continue.py'}.issubset(files)


@pytest.mark.parametrize('arm',['A','C'])
def test_real_frozen_parent_protocol_allows_only_current_context_repair(arm):
    old=json.loads((ROOT/'cluster/fixtures/context_budget_parent_protocols.json').read_text())['arms'][arm]
    fix.check_protocol(old,driver.protocol(ROOT,arm))


def previous_protocol(current):
    old=copy.deepcopy(current);old['deployment_protocol']='AC-SM200-proposal-skip-4'
    old.pop('context_policy')
    for n in ('context_presentation.py','ac_sm200_context_repair.py'):old['driver_hashes'].pop(n)
    for n in ('ac_sm200_20261103.py','a_agent_structure.py','c_agent_structure.py'):old['driver_hashes'][n]='old-context-driver'
    return old


@pytest.mark.parametrize('change',[None,'budget','physics','numerical_policy','model','presentation','extra_driver'])
def test_only_declared_operational_change_is_permitted(change):
    new=driver.protocol(ROOT,'C');old=previous_protocol(new)
    if change=='budget':new['proposals_per_arm']+=1
    elif change=='physics':new['driver_hashes']['a_de400_20261030.py']='changed'
    elif change=='numerical_policy':new['numerical_point_policy']['retry']=True
    elif change=='model':new['model']='different'
    elif change=='presentation':new['context_policy']['complete_diagnostics']=False
    elif change=='extra_driver':new['driver_hashes']['unrelated.py']='new'
    if change is None:fix.check_protocol(old,new)
    else:
        with pytest.raises(ValueError):fix.check_protocol(old,new)


def prepare_fixture(tmp_path,monkeypatch,arm):
    parent=tmp_path/'parent';base=tmp_path/'new';base.mkdir()
    cfg=driver.config(arm,workers=1,rounds=2);stop=[False]
    class SignalProvider(js.MockProvider):
        def propose(self,*args):
            result=super().propose(*args);stop[0]=True
            result.update(transport_attempted=True,response_received=True)
            return result
    with pytest.raises((driver.APause,driver.CPause)):
        driver.run(ROOT,parent,arm,provider=SignalProvider(),workers=1,rounds=2,stop=stop)
    source=parent/f'run_{arm}';old=json.loads((source/'contract.json').read_text())
    old['physical']=True;new_protocol=copy.deepcopy(old['protocol'])
    old['protocol']=previous_protocol(new_protocol);js.write_json(source/'contract.json',old)
    monkeypatch.setattr(driver,'config',lambda *a:cfg)
    monkeypatch.setattr(driver,'protocol',lambda *a:new_protocol)
    monkeypatch.setattr(sm_competition_evaluator,'SMCompetitionEvaluator',lambda *a:SimpleNamespace(contract=old['experiment']))
    monkeypatch.setattr(three_spin_policy,'inventory',lambda *a:three_spin_policy.catalog())
    monkeypatch.setattr(three_spin_poles,'load_certificate',lambda *a:{})
    monkeypatch.setattr(fix,'CALLS',{'A':1,'C':1})
    ledger=js.JointLedger(source,js.runtime_config(cfg,True))
    before,history=fix.boundary(ROOT,source,arm,cfg,ledger)
    expected=dict(contract_hash=digest(old),history_hash=digest(history),
                  journal_hash=before['journal_hash'],counts=before['counts'],
                  actual_point_records=1000 if arm=='C' else 0,
                  complete_diagnostic_hash=digest(None),diagnostic_bins=0)
    return parent,base,cfg,expected,ledger,history


@pytest.mark.parametrize('arm',['A','C'])
def test_clone_keeps_history_budget_and_reads_all_actual_points(tmp_path,monkeypatch,arm):
    parent,base,cfg,expected,ledger,history=prepare_fixture(tmp_path,monkeypatch,arm)
    source=parent/f'run_{arm}';before=(source/'work.jsonl').read_bytes()
    old_contract=(source/'contract.json').read_bytes()
    record=fix.clone_arm(ROOT,base,parent,arm,dict(checks='synthetic-controls'),expected)
    target=base/f'run_{arm}';probe=record['actual_history_preflight']
    assert record['boundary']['next_round']==2 and record['real_api_calls']==record['physical_scores']==0
    assert probe['actual_point_records']==(1000 if arm=='C' else 0)
    assert probe['full_actual_history'] and probe['wire_bytes']<=300000
    assert (target/'work.jsonl').read_bytes()==before==(source/'work.jsonl').read_bytes()
    assert (source/'contract.json').read_bytes()==old_contract
    assert (target/'rounds/0001.json').read_bytes()==(source/'rounds/0001.json').read_bytes()
    assert (target/'checkpoints.sqlite').stat().st_ino!=(source/'checkpoints.sqlite').stat().st_ino
    assert not (target/'boundary_pause.json').exists()
    result=next((source/'work/provider').glob('*.json'))
    assert result.stat().st_ino==(target/result.relative_to(source)).stat().st_ino
    # Resume through the actual graph. The original round is never replayed.
    from dm_discovery.sm_mock import SMMockEvaluator
    provider=ReturnedProvider();runtime=js.runtime_config(cfg)
    copied=js.JointLedger(target,runtime)
    graph=js.build_graph(ROOT,cfg,target,three_spin_policy.catalog(),copied,
        SMMockEvaluator(ROOT,runtime,copied),provider,context_factory=driver.guarded_context(ROOT,base,arm))
    with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as conn:
        saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
        app=graph.compile(checkpointer=saver);options=dict(configurable={'thread_id':'joint_'+arm})
        app.invoke(None,options,durability='sync')
        state=app.get_state(options)
        assert not state.next and len(state.values['memory'])==2
    assert provider.calls==[2] and copied._counts['provider']==2
    assert (target/'work.jsonl').read_bytes().startswith(before)
    assert (target/'rounds/0001.json').read_bytes()==(source/'rounds/0001.json').read_bytes()
    with pytest.raises(ValueError,match='Target exists'):
        fix.clone_arm(ROOT,base,parent,arm,dict(checks='synthetic-controls'),expected)


@pytest.mark.parametrize('bad',['history','budget','pending','changed_result'])
def test_unknown_or_changed_boundary_cannot_be_migrated(tmp_path,monkeypatch,bad):
    parent,base,cfg,expected,ledger,history=prepare_fixture(tmp_path,monkeypatch,'A')
    source=parent/'run_A'
    if bad=='history':expected['history_hash']='changed'
    elif bad=='budget':expected['counts']['de']+=1
    elif bad=='pending':ledger.reserve('de',dict(round=1,index=0),units=0)
    else:
        p=next((source/'work/provider').glob('*.json'));v=json.loads(p.read_text())
        v['value']['text']='changed';p.write_text(json.dumps(v))
    with pytest.raises((ValueError,RuntimeError)):
        fix.clone_arm(ROOT,base,parent,'A',dict(checks='synthetic-controls'),expected)
    assert not (base/'run_A').exists()

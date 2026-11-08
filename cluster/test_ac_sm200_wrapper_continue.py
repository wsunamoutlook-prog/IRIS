"""Framing-only continuation preserves closed work and mutable-file isolation."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from cluster import ac_sm200_20261103 as driver
from cluster import ac_sm200_wrapper_continue as fix
from cluster.test_ac_sm200_proposal_skip import ReturnedProvider
from dm_discovery import joint_search as js
from dm_discovery import three_spin_policy, three_spin_poles, sm_competition_evaluator

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('change',['budget','physics_driver','skip_policy','inventory'])
def test_only_framing_driver_can_change(change):
    old=driver.protocol(ROOT,'A');new=copy.deepcopy(old)
    new['driver_hashes']['sm_prompt_json.py']='new'
    fix.check_protocol(old,new)
    if change=='budget':new['proposals_per_arm']+=1
    elif change=='physics_driver':new['driver_hashes']['a_de400_20261030.py']='bad'
    elif change=='skip_policy':new['invalid_proposal_policy']['retry']=True
    else:new['driver_hashes']['extra.py']='bad'
    with pytest.raises(ValueError):fix.check_protocol(old,new)


def fixture(tmp_path,monkeypatch,arm):
    parent=tmp_path/'parent';base=tmp_path/'new';base.mkdir()
    cfg=driver.config(arm,workers=1,rounds=2)
    stop=[False]
    class SignalProvider(ReturnedProvider):
        def propose(self,*args):
            reply=super().propose(*args);stop[0]=True;return reply
    with pytest.raises((driver.APause,driver.CPause)):
        driver.run(ROOT,parent,arm,provider=SignalProvider(),workers=1,rounds=2,stop=stop)
    out=parent/f'run_{arm}';old=json.loads((out/'contract.json').read_text())
    # Synthetic fixture only; no physical evaluator or real provider is called.
    old['physical']=True;new_protocol=copy.deepcopy(old['protocol'])
    old['protocol']['driver_hashes']['sm_prompt_json.py']='previous-framing-driver'
    js.write_json(out/'contract.json',old)
    js.write_json(out/'boundary_pause.json',dict(status='paused_at_round_boundary'))
    monkeypatch.setattr(driver,'config',lambda a:cfg)
    monkeypatch.setattr(driver,'protocol',lambda *a:new_protocol)
    monkeypatch.setattr(sm_competition_evaluator,'SMCompetitionEvaluator',lambda *a:SimpleNamespace(contract=old['experiment']))
    monkeypatch.setattr(three_spin_policy,'inventory',lambda *a:three_spin_policy.catalog())
    monkeypatch.setattr(three_spin_poles,'load_certificate',lambda *a:{})
    monkeypatch.setattr(fix,'offline_context',lambda *a:dict(status='passed',real_api_calls=0,physical_scores=0))
    return parent,base,cfg


@pytest.mark.parametrize('arm',['A','C'])
def test_closed_checkpoint_and_budget_preserved_without_replaying(tmp_path,monkeypatch,arm):
    parent,base,cfg=fixture(tmp_path,monkeypatch,arm)
    source=parent/f'run_{arm}';before=(source/'work.jsonl').read_bytes()
    old_contract=(source/'contract.json').read_bytes()
    record=fix.clone_arm(ROOT,base,parent,arm,dict(checks='unused-fixture'))
    target=base/f'run_{arm}'
    assert record['boundary']['next_round']==2 and record['boundary']['counts']['provider']==1
    assert record['real_api_calls']==record['physical_scores']==0
    assert (target/'work.jsonl').read_bytes()==before==(source/'work.jsonl').read_bytes()
    assert (source/'contract.json').read_bytes()==old_contract
    assert (target/'rounds/0001.json').read_bytes()==(source/'rounds/0001.json').read_bytes()
    assert not (target/'boundary_pause.json').exists() and (source/'boundary_pause.json').exists()
    result=next((source/'work/provider').glob('*.json'));linked=target/result.relative_to(source)
    assert result.stat().st_ino==linked.stat().st_ino
    assert (source/'work.jsonl').stat().st_ino!=(target/'work.jsonl').stat().st_ino
    assert (source/'contract.json').stat().st_ino!=(target/'contract.json').stat().st_ino
    with pytest.raises(ValueError,match='Target exists'):
        fix.clone_arm(ROOT,base,parent,arm,dict(checks='unused-fixture'))


@pytest.mark.parametrize('change',['pending_work','changed_result'])
def test_unknown_or_corrupt_work_stops_before_copy(tmp_path,monkeypatch,change):
    parent,base,cfg=fixture(tmp_path,monkeypatch,'A');source=parent/'run_A'
    if change=='pending_work':
        ledger=js.JointLedger(source,js.runtime_config(cfg,True))
        ledger.reserve('de',dict(round=1,index=0),units=0)
    else:
        p=next((source/'work/provider').glob('*.json'));v=json.loads(p.read_text())
        v['value']['text']='changed';p.write_text(json.dumps(v))
    with pytest.raises((ValueError,RuntimeError)):
        fix.clone_arm(ROOT,base,parent,'A',dict(checks='unused-fixture'))
    assert not (base/'run_A').exists()

"""Campaign envelopes and fixed point accounting; no paid transport."""
import json
from pathlib import Path
import numpy as np
import pytest

from dm_discovery.contact_search import make_context, mock_response
from dm_discovery.joint_policy import (JointConfig, legacy_context, legacy_materialize,
                                     joint_base_context, validate_proposal)
from dm_discovery.joint_search import run, mock_inventory, MockProvider, MockEvaluator
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]


def test_a_continuation_does_not_reset_branch_or_rng(tmp_path):
    inv=mock_inventory()
    for r in range(1,21):
        assert legacy_context(r,inv,[],tmp_path,{})==make_context('expanded',r,inv,[],tmp_path,{})
    policies=[]
    for r in range(21,101):
        ctx=legacy_context(r,inv,[],tmp_path,{})
        raw=json.loads(mock_response(ctx)['text'])
        item,p=legacy_materialize(raw,ctx)
        assert p.round==ctx['round']==ctx['policy']['round']==r
        assert ctx['policy']['branch']==('elastic','endo','exo')[(r-1)%3]
        assert ctx['policy']['uniform']==((r-1)%4==0)
        if item is not None:
            assert item.id==f'expanded_{r:02d}'
            assert json.loads(item.amplitude_json)['name']==item.id
        policies.append(ctx['policy'])
    assert len({tuple(p['forced_support']) for p in policies if p['uniform']})>1
    raw['round']=99
    with pytest.raises(ValueError,match='Stale'):legacy_materialize(raw,ctx)


def test_c_single_call_75_points_and_25_broad(tmp_path):
    cfg=JointConfig(arm='C',rounds=1,batch_size=100,point_budget=100,api_budget=1,complete_allocation=True)
    ctx=joint_base_context(cfg,1,mock_inventory(),[],tmp_path,{})
    raw=MockProvider().propose(ctx,{})['text']
    assert len(raw.encode())<65536
    p,items,_=validate_proposal(json.loads(raw),ctx,cfg,set())
    assert len(p.points)==len(items)==75
    summary=run(ROOT,cfg,tmp_path/'run')
    assert summary['point_evaluations']==summary['direct_point_evaluations']==100
    assert summary['de_point_evaluations']==0 and summary['mock_calls']==1
    points=json.loads((tmp_path/'run/points/0001.json').read_text())
    assert sum(p['origin']=='agent' for p in points)==75
    assert sum(p['origin']=='broad' for p in points)==25
    journal=(tmp_path/'run/work.jsonl').read_bytes()
    run(ROOT,cfg,tmp_path/'run',resume=True)
    assert journal==(tmp_path/'run/work.jsonl').read_bytes()


class FlatEvaluator(MockEvaluator):
    def evaluate(self,item,card):
        return self.ledger.perform('physics',dict(card=card.identity),lambda:dict(
            status='unsupported_physics',q=None,reward=None,failure_class='missing_nuclear_response'))['value']


@pytest.mark.parametrize('arm',['A','B'])
def test_all_unscorable_de_uses_budget_without_false_convergence(tmp_path,arm):
    cfg=JointConfig(arm=arm,rounds=1,point_budget=100,api_budget=1,complete_allocation=True)
    # Fix a nonempty support, not a winner, including the legacy first forced draw.
    summary=run(ROOT,cfg,tmp_path/arm,evaluator_factory=FlatEvaluator)
    assert summary['point_evaluations']==100 and summary['best_q'] is None
    row=json.loads((tmp_path/arm/'rounds/0001.json').read_text())
    assert row['optimizer_point_attempts']==100
    assert row['budget_fill_point_attempts']==0
    assert row['DE_converged'] is False and row['DE_solver_success'] is False
    assert row['optimizer_status']=='no_scored_point'
    points=json.loads((tmp_path/arm/'points/0001.json').read_text())
    assert not any(p['origin']=='budget_fill' for p in points)
    assert all(p['q'] is None and p['reward'] is None for p in points)


def test_point_budget_and_proposal_limits_before_launch():
    for arm in 'ABC':
        cfg=JointConfig(arm=arm,rounds=100,api_budget=100,point_budget=10000,
                        batch_size=100 if arm=='C' else 8,workers=8,complete_allocation=True)
        assert cfg.points_per_round==100
    with pytest.raises(ValueError):JointConfig(arm='C',batch_size=101)


def test_long_legacy_memory_preserves_bins_and_provenance(tmp_path,monkeypatch):
    import copy
    import dm_discovery.contact_search as legacy
    bins=dict(all_bins=[i/17 for i in range(11000)])
    monkeypatch.setattr(legacy,'latest_feedback',lambda *args:bins)
    card=dict(mass_GeV=1000.,delta_keV=350.,blocks=[dict(tensor='x'*120,coefficients=[1.,2.,3.,4.]) for _ in range(48)])
    history=[dict(round=r,candidate_id=f'prior_{r}',family='fermion',branch='endo',
        selected=[dict(tensor_id=str(i),degree=0,proton0=1.,neutron0=2.) for i in range(40)],
        best=dict(status='scored',q=101-r,reward=100-r,card=copy.deepcopy(card)),
        failures=[dict(status='unsupported_physics',failure_class='missing_nuclear_response',card=copy.deepcopy(card))])
        for r in range(1,100)]
    original=copy.deepcopy(history)
    c=legacy_context(100,mock_inventory(),history,tmp_path,{})
    assert len(json.dumps(c).encode())<300000
    assert c['fit_diagnostics']==bins and c['memory_hash']==digest(original)
    assert history==original
    assert c['memory_encoding']['total_rounds']==99
    kept={r['round']:r for r in c['memory']}
    assert {1,99}<=kept.keys()
    assert kept[1]['best']['card']==kept[99]['best']['card']==card
    for r,row in kept.items():
        assert row['history_artifact']['hash']==digest(original[r-1])

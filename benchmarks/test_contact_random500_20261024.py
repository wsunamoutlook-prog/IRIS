"""Synthetic coordinator tests, not independent validation of physics."""
import json
from pathlib import Path
import numpy as np
import pytest
from benchmarks import contact_random500_20261024 as driver
from dm_discovery.contact_search import load_inventory, save
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig


@pytest.fixture(scope='module')
def inventory():
    root=Path(__file__).resolve().parents[1]
    return load_inventory(root/'benchmarks/contact_onshell_matching_20261023_v2',source_fingerprint(root))


def test_budget_and_frozen_gates():
    from dm_discovery.contact_search import config as current
    a=driver.config();b=driver.config(refinement=True)
    assert a.de_population*(a.de_generations+1)==100
    assert b.de_population*(b.de_generations+1)==500
    assert a.max_de_calls==52500 and a.de_workers==8
    assert a.unitarity==b.unitarity==current('expanded').unitarity
    assert a.complexity_weight==current('expanded').complexity_weight
    assert a.search_policy==a.family_reflection=='off'
    UnifiedConfig.model_validate(a.model_dump())
    with pytest.raises(ValueError):driver.draw(501,[])


def test_precommitted_determinism_unique_ids_and_bounds(inventory):
    indices=(1,2,3,20,21,100,499,500)
    ids=[]
    for i in indices:
        a=driver.draw(i,inventory);b=driver.draw(i,inventory)
        assert a==b and a!=driver.draw(i,inventory,driver.SEED+1)
        assert a['branch']==driver.BRANCHES[(i-1)%3]
        assert a['allowed_count']==(45 if a['branch']=='elastic' else 39)
        assert a['construction_status']=='constructed'
        item=UnifiedCandidate.model_validate(a['item']);ids.append(item.identity)
        x,bounds=item.optimizer_coordinates()
        assert all(lo<=value<=hi for value,(lo,hi) in zip(x,bounds))
        card=item.card()
        assert card.name==a['candidate_id'] and not card.exchanges
        assert all(len(b.contact.momenta)+2*max(b.proton.degree,b.neutron.degree)<=2 for b in card.blocks)
        assert 1<=card.mass_GeV<=1e5
    assert len(set(ids))==len(indices)


def test_null_draw_not_replaced():
    row=driver.draw(1,[])
    assert row['construction_status']=='null_draw' and row['item'] is None
    assert row['selected']==[]


def test_invalid_draw_retained(inventory,monkeypatch):
    def fail(*_):raise ArithmeticError('unresolved test point')
    monkeypatch.setattr(driver,'materialize',fail)
    row=driver.draw(1,inventory)
    assert row['construction_status']=='construction_unresolved'
    assert row['construction_error']['type']=='ArithmeticError'
    assert row['item'] is None and len(row['selected'])>0


class FixtureEvaluator:
    def __init__(self,root,cfg,ledger):
        self.ledger=ledger
        self.contract=dict(dataset_hash=driver.DATA,background_hash=driver.BG)
    def evaluate(self,item,card):
        def calculate():
            if item.id.endswith('_001'):
                return dict(status='unsupported_physics',q=None,reward=None,reason='fixture_missing_response')
            if item.id.endswith('_003'):
                return dict(status='numerical_unresolved',q=None,reward=None,reason='fixture_unresolved')
            q=5-(np.log10(card.mass_GeV)-2.7)**2
            return dict(status='scored',q=q,reward=q-.1,card=card.model_dump(mode='json'),
                inference_tier='synthetic_test',global_pvalue=None)
        return self.ledger.perform('physics',dict(card=card.identity),calculate)['value']


class NoPool:
    def __init__(self,*_):pass
    def __enter__(self):return None
    def __exit__(self,*_):pass


def test_failure_continuation_resume_and_no_llm(tmp_path,monkeypatch,inventory):
    root=tmp_path/'root';(root/'logs').mkdir(parents=True)
    save(root/'logs/validation_summary.json',dict(status='passed',source_hash='fixture'))
    monkeypatch.setattr(driver,'ROOT',root)
    monkeypatch.setattr(driver,'source_fingerprint',lambda _: 'fixture')
    monkeypatch.setattr(driver,'load_inventory',lambda *_:inventory)
    monkeypatch.setattr(driver,'PairedContactEvaluator',FixtureEvaluator)
    monkeypatch.setattr(driver,'ParallelDEPool',NoPool)
    monkeypatch.setattr(driver,'verify_winner',lambda *_:dict(status='fixture_only'))
    original=driver.config
    monkeypatch.setattr(driver,'config',lambda count=500,refinement=False:
        original(count,refinement).model_copy(update=dict(de_workers=1,de_population=5,de_generations=2 if refinement else 1)))
    monkeypatch.setattr(driver,'STOP',False)
    out=tmp_path/'run'
    first=driver.run(out,root,count=4,through=1)
    assert first['status']=='paused_at_boundary' and first['completed_screens']==1
    plan=(out/'cold_manifest.json').read_bytes()
    result=driver.run(out,root,count=4,resume=True)
    assert result['status']=='completed' and result['completed_screens']==4
    assert result['scored_screen_candidates']==2 and result['completed_refinements']==2
    assert result['point_outcomes']['unsupported_physics']>0
    assert result['point_outcomes']['numerical_unresolved']>0
    assert result['counters']['real_api_calls']==result['counters']['mock_calls']==0
    failed=json.loads((out/'rounds/expanded_random_001.json').read_text())
    assert failed['best_q'] is None
    assert failed['optimizer_interpretation']=='no_scorable_points_sentinel_not_physical_convergence'
    journal=(out/'work.jsonl').read_bytes()
    repeat=driver.run(out,root,count=4,resume=True)
    assert repeat==result and (out/'work.jsonl').read_bytes()==journal
    assert (out/'cold_manifest.json').read_bytes()==plan
    selection=json.loads((out/'refinement_selection.json').read_text())
    assert all(r['candidate_id'].endswith(('_002','_004')) for r in selection)
    row=json.loads((out/'rounds/expanded_random_002.json').read_text())
    refined=driver.refinement_item(row,1)
    assert refined.coordinates==UnifiedCandidate.model_validate(row['proposal']).coordinates


def test_ranking_keeps_raw_q_separate_from_reward():
    rows=[dict(candidate_id=str(i),best_q=dict(q=i),best_reward=dict(reward=-i)) for i in range(8)]
    rows.append(dict(candidate_id='unscored',best_q=None))
    assert [r['candidate_id'] for r in driver.rank(rows)]==['7','6','5','4','3']

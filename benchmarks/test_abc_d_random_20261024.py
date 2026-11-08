"""D coordination checks. Synthetic objectives do not validate new physics."""
import json
from pathlib import Path
import numpy as np
import pytest
from benchmarks import abc_d_random_20261024 as d
from dm_discovery.contact_search import load_inventory, save
from dm_discovery.joint_search import runtime_config, mock_inventory
from dm_discovery.joint_policy import JointConfig
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedCandidate

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture(scope='module')
def inventory():
    candidates=[ROOT/'benchmarks/abc100_deployment_20261024/matching_final',
                ROOT/'benchmarks/abc100_cluster_matching']
    path=next(p for p in candidates if p.exists())
    return load_inventory(path,source_fingerprint(ROOT))


def test_frozen_physics_budget_no_provider(tmp_path):
    cfg=d.config(); a=runtime_config(JointConfig(arm='A',rounds=100,point_budget=10000,api_budget=100,workers=8))
    ignore={'analysis_id','seed','provider'}
    assert cfg.model_dump(exclude=ignore)==a.model_dump(exclude=ignore)
    assert cfg.max_de_calls==cfg.max_physics_calls==10000
    assert cfg.de_population*(cfg.de_generations+1)==100 and cfg.de_workers==8
    assert cfg.search_policy==cfg.family_reflection=='off'
    ledger=d.NoProviderLedger(tmp_path,cfg)
    with pytest.raises(RuntimeError,match='forbids provider'):ledger.reserve('provider',{})
    assert ledger.counters()['reserved']['provider']==0
    for count in (0,101):
        with pytest.raises(ValueError):d.config(count)


def test_plan_is_original_random_prefix_with_no_history(inventory):
    plan=d.manifest(inventory)
    assert plan==d.prior.manifest(inventory,100)
    assert plan==d.manifest(inventory)  # no feedback argument or state
    coverage=d.prior.coverage(plan)
    assert coverage['branches']=={'elastic':34,'endo':33,'exo':33}
    assert coverage['slots']==coverage['construction_outcomes']['constructed']==100
    assert coverage['historical_seeds']==coverage['real_api_calls']==coverage['mock_calls']==0
    assert len({r['candidate_id'] for r in plan})==100
    for row in plan:
        item=UnifiedCandidate.model_validate(row['item']);x,bounds=item.optimizer_coordinates()
        assert all(lo<=v<=hi for v,(lo,hi) in zip(x,bounds))
        assert row['allowed_count']==(45 if row['branch']=='elastic' else 39)
        assert all(s['degree']==0 or s['tensor_id'] in {r['id'] for r in inventory if r['max_degree']==1} for s in row['selected'])


class Fixture:
    def __init__(self,root,cfg,ledger):
        self.ledger=ledger;self.contract=dict(dataset_hash=d.DATA,background_hash=d.BG)
    def evaluate(self,item,card):
        def calculate():
            n=int(item.id.rsplit('_',1)[-1])
            if n%3==1:return dict(status='unsupported_physics',q=None,reward=None,reason='fixture_missing_response')
            if n%3==0:return dict(status='numerical_unresolved',q=None,reward=None,reason='fixture_unresolved')
            return dict(status='scored',q=2.,reward=1.,card=card.model_dump(mode='json'),inference_tier='synthetic_test')
        # The synthetic outcome depends on the fixture label, unlike physics.
        return self.ledger.perform('physics',dict(card=card.identity,fixture=item.id),calculate)['value']


class NoPool:
    def __init__(self,*_):pass
    def __enter__(self):return None
    def __exit__(self,*_):pass


def fixture_run(tmp_path,monkeypatch,count):
    root=tmp_path/'root';(root/'logs').mkdir(parents=True)
    save(root/'logs/validation_summary.json',dict(status='passed',source_hash='fixture'))
    monkeypatch.setattr(d,'ROOT',root)
    monkeypatch.setattr(d,'source_fingerprint',lambda _: 'fixture')
    monkeypatch.setattr(d,'load_inventory',lambda *_: mock_inventory())
    # A small constructed amplitude in every synthetic budget-test slot. The
    # actual 100 random candidates are separately verified above, unchanged.
    template=d.prior.draw(2,mock_inventory())
    assert template['item'] is not None
    def plan(_inventory,n):
        rows=[]
        for i in range(1,n+1):
            row=json.loads(json.dumps(template));row['index']=i;row['candidate_id']=f'fixture_{i:03d}'
            item=UnifiedCandidate.model_validate(row['item'])
            row['item']=item.model_copy(update={'id':row['candidate_id']}).model_dump(mode='json')
            rows.append(row)
        return rows
    monkeypatch.setattr(d,'manifest',plan)
    monkeypatch.setattr(d,'ContactNuclearEvaluator',Fixture)
    monkeypatch.setattr(d,'ParallelDEPool',NoPool)
    original=d.config
    monkeypatch.setattr(d,'config',lambda count=100:original(count).model_copy(update={'de_workers':1}))
    monkeypatch.setattr(d,'STOP',False)
    return root,tmp_path/'run'


def test_failure_fill_resume_budget_and_immutable_history(tmp_path,monkeypatch):
    root,out=fixture_run(tmp_path,monkeypatch,4)
    first=d.run(out,root,count=4,through=1)
    assert first['completed_screens']==1 and first['counters']['reserved']['de']==100
    first_row=(out/'rounds/fixture_001.json').read_bytes()
    row=json.loads(first_row)
    assert row['optimizer_point_attempts']==50 and row['budget_fill_point_attempts']==50
    assert row['best_q'] is None and row['outcome_counts']=={'unsupported_physics':100}
    finished=d.run(out,root,count=4,resume=True)
    assert finished['status']=='completed' and finished['counters']['reserved']['de']==400
    assert finished['point_outcomes']=={'unsupported_physics':200,'scored':100,'numerical_unresolved':100}
    assert finished['counters']['real_api_calls']==finished['counters']['mock_calls']==0
    assert (out/'rounds/fixture_001.json').read_bytes()==first_row
    journal=(out/'work.jsonl').read_bytes()
    assert d.run(out,root,count=4,resume=True)==finished
    assert (out/'work.jsonl').read_bytes()==journal
    assert not (out/'memory').exists() and not (out/'refinements').exists()
    plan=json.loads((out/'cold_manifest.json').read_text());plan[0]['branch']='tampered'
    (out/'cold_manifest.json').write_text(json.dumps(plan))
    with pytest.raises((ValueError,RuntimeError)):d.run(out,root,count=4,resume=True)


def test_100_round_exact_budget_with_no_api(tmp_path,monkeypatch):
    root,out=fixture_run(tmp_path,monkeypatch,100)
    report=d.run(out,root,count=100)
    assert report['status']=='completed' and report['completed_screens']==100
    assert report['counters']['reserved']['de']==10000
    assert report['counters']['reserved']['physics']<=10000
    assert report['counters']['reserved']['provider']==0
    assert report['completed_refinements']==0
    assert sum(report['point_outcomes'].values())==10000
    assert not (out/'memory').exists()


def test_null_draw_retained_without_points(tmp_path):
    cfg=d.config(1);ledger=d.NoProviderLedger(tmp_path,cfg)
    row=d.execute(d.prior.draw(1,[]),cfg,ledger,None,None)
    assert row['status']=='null_draw' and row['evaluations']==0 and row['best_q'] is None
    assert ledger.counters()['reserved']['de']==0

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path

import pytest
from pydantic import ValidationError

import phase_budget as b
import phase_history
import continue_astra as go
from dm_discovery import joint_search as js, parallel_de
from dm_discovery.amplitude_agent import BudgetExceeded, IncompleteWork
from dm_discovery.schemas import digest


def parent_config():
    return b.JointConfig(arm='C', theory_scope='three_spin_contact', pole_search=True, sm_competition=True,
        detector_response='eft2024_moments', structure_policy='agent_structure_c_v1', seed=2026102802,
        rounds=261, api_budget=261, point_budget=230000, batch_size=1000, workers=8).model_dump(mode='json')


def test_scope_preserves_every_other_config_and_physics_limit():
    old = parent_config()
    cfg = b.from_parent(old)
    assert cfg.model_dump(mode='json') == dict(old, rounds=311, api_budget=311, point_budget=271003)
    assert cfg.point_budget-221003==50000 and cfg.point_budget-200000<=100000
    with b.budget_scope():
        r = js.runtime_config(cfg, True)
        prior = js.runtime_config(b.JointConfig.model_validate(old), True)
        assert r.model_dump(mode='json') == dict(prior.model_dump(mode='json'), max_physics_calls=271003,
                                                   max_de_calls=271003, max_rounds=311)
        assert type(prior) is b.UnifiedConfig
        assert parallel_de.worker_init is b.phase_worker_init
    assert js.runtime_config is b._original_runtime and parallel_de.worker_init is b._original_worker_init
    with pytest.raises(ValidationError):
        b.UnifiedConfig.model_validate_json(r.model_dump_json())
    with pytest.raises(ValidationError):
        b.JointConfig.model_validate(cfg.model_dump())


@pytest.mark.parametrize('key,value', [('rounds',260),('api_budget',262),('point_budget',229999),('workers',4)])
def test_reject_changed_parent_boundary(key,value):
    with pytest.raises(ValueError):
        b.from_parent(dict(parent_config(), **{key:value}))


@pytest.mark.parametrize('key,value', [('arm','A'),('rounds',312),('api_budget',312),('point_budget',271004)])
def test_do_not_extend_other_arms_or_other_budgets(key,value):
    with pytest.raises(ValueError):
        b.PhaseConfig.model_validate(dict(b.from_parent(parent_config()).model_dump(), **{key:value}))


class TestWorkerEvaluator:
    __test__ = False
    def __init__(self, _root, cfg, _ledger):
        self.contract = {'detector':cfg.detector_response, 'seed':cfg.seed}
        self.config = cfg


def spawned_limits():
    cfg = parallel_de._worker_evaluator.config
    return cfg.max_de_calls, cfg.max_physics_calls, cfg.de_workers, cfg.max_rounds


def test_spawned_worker_revalidates_exact_json(tmp_path):
    cfg = b.runtime_config(b.from_parent(parent_config()), True)
    frozen = digest(TestWorkerEvaluator(tmp_path,cfg,None).contract)
    with b.budget_scope(), ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context('spawn'),
            initializer=parallel_de.worker_init,
            initargs=(str(tmp_path),cfg.model_dump_json(),TestWorkerEvaluator,frozen,None,None)) as pool:
        assert pool.submit(spawned_limits).result(timeout=90) == (271003,271003,8,311)


@pytest.mark.parametrize('kind,maximum', [('point',271003),('physics',271003),('de',271003),('provider',311)])
def test_ledger_enforces_last_unit_and_preserves_unknown(tmp_path,kind,maximum):
    cfg = b.runtime_config(b.from_parent(parent_config()), True)
    ledger = js.JointLedger(tmp_path,cfg)
    ledger._counts[kind] = maximum-1
    assert ledger.reserve(kind,{'test':'last'}) is None
    with pytest.raises(IncompleteWork):
        ledger.reserve(kind,{'test':'last'})
    with pytest.raises(BudgetExceeded):
        ledger.reserve(kind,{'test':'outside'})
    assert ledger._counts[kind] == maximum


def test_independent_history_including_nested_lineage(tmp_path):
    parent, child = tmp_path/'source', tmp_path/'child'
    child.mkdir()
    names = ('summary.json','contract.json','work/point/a.json','rounds/0261.json',
             'checkpoints.sqlite','lineage/checkpoints.sqlite','lineage/copied_sha256.jsonl',
             'astra_preparation.json','lineage/contract.json','graph_trace.jsonl','work.jsonl')
    for name in names:
        p=parent/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(name.encode())
    (parent/'.lock').touch()
    (parent/'checkpoints.sqlite-shm').touch()
    stamps,count=phase_history.copy_history(parent,child,lambda *a,**kw:None)
    assert count==len(names) and set(stamps)=={'work/point/a.json'}
    for rel, destination, expected in map(json.loads,(child/'lineage/copied_sha256.jsonl').read_text().splitlines()):
        assert sha256((child/destination).read_bytes()).hexdigest()==expected
        assert (parent/rel).read_bytes()==(child/destination).read_bytes()
        assert not (parent/rel).samefile(child/destination)
    assert (child/'lineage/previous/contract.json').read_bytes()==b'lineage/contract.json'
    assert (child/'lineage/contract.json').read_bytes()==b'contract.json'
    assert not (child/'summary.json').exists() and not (child/'checkpoints.sqlite').exists()
    with pytest.raises(FileExistsError):
        phase_history.copy_history(parent,child,lambda *a:None)


def test_authorization_document_binds_exact_terminal_and_phase():
    path=Path(__file__).with_name('authorization.json')
    a=json.loads(path.read_bytes())
    assert go.m.sha(path)==go.AUTH_SHA and a['model']==go.warm.MODEL
    assert (a['parent_rounds'],a['first_round'],a['last_round'])==(261,b.START,b.END)
    assert a['additional_proposals']==b.END-b.START+1
    assert a['terminal_counts']['point']==a['parent_points']==b.PARENT_POINTS
    assert a['cumulative_point_cap']==b.LIMIT and a['additional_point_cap']==b.NEW_POINTS
    assert (a['explicit_points'],a['exploration_points'])==(750,250) and a['inherit_memory'] is True

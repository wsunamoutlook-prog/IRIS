import json
from pathlib import Path
import numpy as np
import pytest
from pydantic import ValidationError
from dm_discovery.schemas import ModelSpec,Term,ScanConfig
from dm_discovery.grammar import proposals
from dm_discovery.storage import Store,write_json,cache_key,run_lock
from dm_discovery.detector import synthetic_dataset
from dm_discovery.search import build_graph


def test_strict_schema_majorana_and_unknown():
    with pytest.raises(ValidationError):ModelSpec(terms=[dict(operator="O1",proton=1,neutron=1)],surprise=True)
    with pytest.raises(ValidationError):ModelSpec(model_level="relativistic_EFT",dm_nature="Majorana",terms=[dict(operator="VV",proton=1,neutron=1)])
    with pytest.raises(ValidationError):ModelSpec(terms=[dict(operator="O1",proton=float('nan'),neutron=1)])


def test_canonical_term_order_and_parameter_not_structure():
    a=Term(operator="O1",proton=1e-9,neutron=1e-9);b=Term(operator="O11",proton=1e-9,neutron=1e-9)
    m=ModelSpec(terms=(a,b));n=ModelSpec(terms=(b,a))
    assert m.model_hash==n.model_hash
    other=ModelSpec(terms=(Term(operator="O1",proton=2e-9,neutron=1e-9),b),mass_GeV=100)
    assert m.structure_hash==other.structure_hash
    assert m.model_hash!=other.model_hash


def test_grammar_counts_no_fake_theories():
    p=proposals(1)
    assert len(p)==9
    assert len({m.model_hash for m in p})==9
    assert len({m.structure_hash for m in p})==7 # 3 supported NR, 3 unsupported NR, 1 SS; channels collapse


def test_cache_invalidation():
    args=['model',[1,2],'backend','data','response','config','source']
    base=cache_key(*args)
    for i in range(len(args)):
        changed=args.copy();changed[i]='new'
        assert cache_key(*changed)!=base


def test_immutable_recovery_and_lock(tmp_path):
    store=Store(tmp_path)
    a={"attempt_id":1,"status":"completed"}
    write_json(tmp_path/'attempts'/'0001.json',a,True)
    store.recover();store.recover()
    assert store.records()==[a]
    with pytest.raises(FileExistsError):write_json(tmp_path/'attempts'/'0001.json',{},True)
    with run_lock(tmp_path):
        with pytest.raises(RuntimeError):
            with run_lock(tmp_path):pass
    store.close()


def test_graph_records_completed_unsupported_and_duplicate(tmp_path):
    cfg=ScanConfig(max_proposals=3,evaluations_per_model=12,max_physics_calls=30,toys=0)
    data=synthetic_dataset(cfg.seed,cfg.exposure_kg_day)
    store=Store(tmp_path)
    g=build_graph(store,cfg,data,tmp_path,'test-source')
    m=ModelSpec(terms=(Term(operator="O1",proton=1e-9,neutron=1e-9),))
    bad=ModelSpec(terms=(Term(operator="O4",proton=1e-9,neutron=1e-9),))
    for i,mod in enumerate([m,bad,m],1):
        g.invoke(dict(model=mod.model_dump(mode="json"),attempt=dict(attempt_id=i,status="pending",stages=[])))
    r=store.records()
    assert [a['status'] for a in r]==['completed','unsupported_matching','duplicate']
    assert r[0]['physics_calls']<=12
    assert r[0]['parameter_samples'][-1]['final_recheck']
    assert r[0]['nll_best']<=r[0]['nll_background']+1e-8
    assert json.loads((tmp_path/'checkpoint.json').read_text())['next_attempt']==4
    assert len((tmp_path/'physics_calls.jsonl').read_text().splitlines())==r[0]['physics_calls']
    store.close()

import json
from pathlib import Path
import pytest
from dm_discovery.schemas import ScanConfig
from dm_discovery.storage import write_json
from dm_discovery import search


def test_interrupt_resume_no_overwrite_or_duplicate_calls(tmp_path,monkeypatch):
    (tmp_path/'logs').mkdir()
    write_json(tmp_path/'logs'/'validation_summary.json',{'status':'passed','source_hash':search.source_fingerprint(tmp_path)})
    (tmp_path/'logs'/'validation_report.md').write_text('Temporary test fixture validation')
    cfg=ScanConfig(seed=10,max_proposals=3,evaluations_per_model=12,max_physics_calls=36,toys=2)
    real=search.build_graph
    class InterruptedGraph:
        def __init__(self,graph):self.graph=graph;self.n=0
        def invoke(self,*args,**kwargs):
            self.n+=1
            if self.n==2:raise KeyboardInterrupt()
            return self.graph.invoke(*args,**kwargs)
    monkeypatch.setattr(search,'build_graph',lambda *a,**kw:InterruptedGraph(real(*a,**kw)))
    with pytest.raises(KeyboardInterrupt):search.run(tmp_path,cfg)
    run_dir=next((tmp_path/'runs'/'synthetic_test').iterdir())
    before=(run_dir/'attempts'/'0001.json').read_bytes()
    manifest=json.loads((run_dir/'run_manifest.json').read_text())
    assert manifest['status']=='interrupted'
    monkeypatch.setattr(search,'build_graph',real)
    out=search.run(tmp_path,cfg,run_dir.name)
    assert out['attempts']==3
    assert (run_dir/'attempts'/'0001.json').read_bytes()==before
    calls=(run_dir/'physics_calls.jsonl').read_bytes() if (run_dir/'physics_calls.jsonl').exists() else b''
    search.run(tmp_path,cfg,run_dir.name)
    assert ((run_dir/'physics_calls.jsonl').read_bytes() if calls else b'')==calls
    with pytest.raises(ValueError,match='changed code/config'):
        search.run(tmp_path,ScanConfig(seed=10,max_proposals=4),run_dir.name)

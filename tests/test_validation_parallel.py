import json
from pathlib import Path
import pytest
from dm_discovery.validation_runner import plan,run_validation


def fixture(root):
    (root/'tests').mkdir(parents=True);(root/'src').mkdir()
    (root/'pytest.ini').write_text('[pytest]\n')
    cfg=root/'validation.yaml';cfg.write_text('suite: all\nofficial_reproduction: blocked_until_payload_validated\n')
    return cfg


def test_partition_and_allocation_limit(tmp_path,monkeypatch):
    fixture(tmp_path)
    (tmp_path/'tests/test_a.py').write_text('def test_a(): pass\n')
    (tmp_path/'tests/test_b.py').write_text('def test_b():\n    workers=8\n    assert workers==8\n')
    monkeypatch.setenv('SLURM_CPUS_PER_TASK','2')
    steps=plan(tmp_path,2)
    assert [(n,w,len(fs)) for n,w,fs in steps]==[('parallel',2,1),('internal_pools',1,1)]
    with pytest.raises(ValueError,match='allocated'):plan(tmp_path,3)


def test_serial_parallel_coverage_and_worker_evidence(tmp_path):
    cfg=fixture(tmp_path)
    (tmp_path/'tests/test_parallel_fixture.py').write_text('''import pytest,time
@pytest.mark.parametrize('x',range(32))
def test_value(x):
    time.sleep(.03)
    assert x*x>=0
''')
    (tmp_path/'tests/test_nested_fixture.py').write_text('''import pytest
def test_internal_pool_allocation():
    workers=8
    assert workers==8
@pytest.mark.skip(reason='explicit fixture skip')
def test_skip(): pass
''')
    assert run_validation(tmp_path,cfg,1)==0
    serial=json.loads((tmp_path/'logs/validation_summary.json').read_text())
    assert run_validation(tmp_path,cfg,8)==0
    parallel=json.loads((tmp_path/'logs/validation_summary.json').read_text())
    assert (serial['tests'],serial['passed'],serial['skipped'])==(34,33,1)
    assert (parallel['tests'],parallel['passed'],parallel['skipped'])==(34,33,1)
    assert serial['source_hash']==parallel['source_hash'] and parallel['coverage_complete']
    run=Path(parallel['run_directory'])
    progress=json.loads((run/'parallel/progress.json').read_text())
    assert len(progress['workers_seen'])==8 and progress['completed']==32
    assert (Path(serial['run_directory'])/'summary.json').exists()


def test_failure_does_not_publish_pass(tmp_path):
    cfg=fixture(tmp_path)
    (tmp_path/'tests/test_bad.py').write_text('def test_bad(): assert False\n')
    (tmp_path/'tests/test_later.py').write_text('def test_later():\n    workers=1\n    assert workers\n')
    assert run_validation(tmp_path,cfg,2)==1
    result=json.loads((tmp_path/'logs/validation_summary.json').read_text())
    assert result['status']=='failed' and result['failed']==1 and result['tests']==2
    assert result['coverage_complete'] and result['phases'][1]['finished']==1


def test_source_change_invalidates_otherwise_passing_run(tmp_path):
    cfg=fixture(tmp_path)
    (tmp_path/'tests/test_change.py').write_text("from pathlib import Path\ndef test_change():\n    Path('src/changed.py').write_text('x=1')\n")
    assert run_validation(tmp_path,cfg,1)==1
    result=json.loads((tmp_path/'logs/validation_summary.json').read_text())
    assert result['status']=='failed' and result['source_unchanged'] is False

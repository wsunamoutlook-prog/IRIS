"""Crash recovery/integrity regressions; all artifacts use isolated tmp directories."""
import json
from unittest.mock import patch
import pytest
from dm_discovery import search
from dm_discovery.storage import Store, write_json, read_jsonl
from dm_discovery.schemas import ModelSpec, Term, ScanConfig
from dm_discovery.detector import synthetic_dataset


@pytest.mark.parametrize('damage', ['changed_json', 'missing_json', 'filename_id', 'db_id'])
def test_recovery_rejects_divergence_before_importing_orphan(tmp_path, damage):
    store = Store(tmp_path)
    original = {'attempt_id': 1, 'status': 'completed', 'nll_best': 3.0}
    store.commit(original)
    artifact = tmp_path/'attempts/0001.json'
    if damage == 'changed_json':
        artifact.write_text(json.dumps({**original, 'nll_best': 123.0}))
    elif damage == 'missing_json':
        artifact.unlink()
    elif damage == 'filename_id':
        artifact.rename(tmp_path/'attempts/0007.json')
    else:
        with store.db:
            store.db.execute('UPDATE attempts SET payload=? WHERE id=1', (json.dumps({**original, 'attempt_id': 2}),))
    write_json(tmp_path/'attempts/0003.json', {'attempt_id': 3, 'status': 'completed'}, True)
    try:
        with pytest.raises(RuntimeError):
            store.recover()
        assert store.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0] == 1
    finally:
        store.close()


def test_recovery_imports_durable_json_after_interrupted_db_commit(tmp_path):
    artifact = {'attempt_id': 1, 'status': 'completed', 'nll_best': 3.0}
    write_json(tmp_path/'attempts/0001.json', artifact, True)
    original = (tmp_path/'attempts/0001.json').read_bytes()
    store = Store(tmp_path)
    try:
        store.recover()
        store.recover()
        assert store.records() == [artifact]
        assert (tmp_path/'attempts/0001.json').read_bytes() == original
    finally:
        store.close()


@pytest.mark.parametrize('contents', [
    '{"attempt_id": 1}',
    '{"attempt_id":',
    '{"attempt_id": 1}\n{"attempt_id":',
    '{"attempt_id": 1}\n\n',
    '[]\n',
    '{"nll": NaN}\n',
])
def test_torn_or_malformed_journal_fails_closed_without_modification(tmp_path, contents):
    path = tmp_path/'physics_calls.jsonl'
    path.write_text(contents)
    original = path.read_bytes()
    with pytest.raises(RuntimeError, match='Journal integrity failure'):
        read_jsonl(path)
    assert path.read_bytes() == original


@pytest.mark.parametrize('interruption_call', [10, 11])
def test_resume_retains_prior_best_and_charges_all_reserved_calls(tmp_path, interruption_call):
    dataset = synthetic_dataset(4, 10000, 10)
    model = ModelSpec(terms=(Term(operator='O1', proton=1e-9, neutron=1e-9),))
    config = ScanConfig(seed=5, evaluations_per_model=12, max_physics_calls=12, toys=0)
    actual = search.evaluate_fixed
    calls = 0
    def interrupt(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == interruption_call:
            raise KeyboardInterrupt('Reserved call interrupted before evaluation')
        return actual(*args, **kwargs)
    with patch.object(search, 'evaluate_fixed', interrupt):
        with pytest.raises(KeyboardInterrupt):
            search.optimize(model, dataset, config, tmp_path, 'fixture', 1)
    before = read_jsonl(tmp_path/'parameter_evaluations.jsonl')
    prior_best = min(row['nll'] for row in before)
    journal_prefix = (tmp_path/'physics_calls.jsonl').read_bytes()
    result = search.optimize(model, dataset, config, tmp_path, 'fixture', 1)
    assert prior_best < result['nll_background'] - 1
    assert result['nll_best'] <= prior_best + 1e-10
    assert result['physics_calls'] == 12
    assert result['physics_calls_this_invocation'] == 12-interruption_call
    assert result['resume_state']['restored_valid_points'] == interruption_call-1
    assert result['resume_state']['optimizer_state_restored'] is False
    assert len(result['parameter_samples']) == 11  # one charged call produced no sample
    assert result['parameter_samples'][-1]['final_recheck'] is True
    assert result['parameter_samples'][:len(before)] == before
    assert (tmp_path/'physics_calls.jsonl').read_bytes().startswith(journal_prefix)
    evaluated = json.loads((tmp_path/result['evaluator_artifact']['path']).read_text())
    assert evaluated['nll'] == result['nll_best']


def test_corrupt_journal_is_not_converted_into_model_rejection(tmp_path):
    dataset = synthetic_dataset(4, 10000)
    model = ModelSpec(terms=(Term(operator='O1', proton=1e-9, neutron=1e-9),))
    (tmp_path/'physics_calls.jsonl').write_text('{"attempt_id": 1, "call":')
    with pytest.raises(RuntimeError, match='Journal integrity failure'):
        search.optimize(model, dataset, ScanConfig(toys=0), tmp_path, 'fixture', 1)
    assert not (tmp_path/'parameter_evaluations.jsonl').exists()


@pytest.mark.parametrize('name', ['pyproject.toml', 'requirements.lock', 'requirements-wimpydd.lock'])
def test_dependency_declarations_invalidate_source_gate(tmp_path, name):
    before = search.source_fingerprint(tmp_path)
    path = tmp_path/name
    path.write_text('version-one\n')
    intermediate = search.source_fingerprint(tmp_path)
    path.write_text('version-two\n')
    after = search.source_fingerprint(tmp_path)
    assert len({before, intermediate, after}) == 3


@pytest.mark.parametrize('damage', ['truncated_zip', 'missing_manifest', 'wrong_member_hash', 'missing_zip'])
def test_existing_source_snapshot_must_be_verified(tmp_path, damage):
    source = tmp_path/'project'
    (source/'src').mkdir(parents=True)
    (source/'src/example.py').write_text('version = 1\n')
    output = tmp_path/'snapshot'
    output.mkdir()
    search.snapshot_sources(source, output)
    search.snapshot_sources(source, output)
    archive = output/'source_snapshot.zip'
    manifest = output/'source_snapshot_manifest.json'
    if damage == 'truncated_zip':
        archive.write_bytes(b'PK\x03\x04truncated')
    elif damage == 'missing_manifest':
        manifest.unlink()
    elif damage == 'missing_zip':
        archive.unlink()
    else:
        data = json.loads(manifest.read_text())
        data['files']['src/example.py'] = '0'*64
        manifest.write_text(json.dumps(data))
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    with pytest.raises(RuntimeError, match='Source snapshot integrity failure'):
        search.snapshot_sources(source, output)
    assert {p.name: p.read_bytes() for p in output.iterdir()} == before


@pytest.mark.parametrize('changed', ['source_hash', 'evaluator_version', 'likelihood_version'])
def test_cross_version_report_rejected_before_any_write(tmp_path, changed):
    run_dir = tmp_path/'runs/synthetic_test/historical-run'
    run_dir.mkdir(parents=True)
    manifest = dict(source_hash=search.source_fingerprint(tmp_path),
        evaluator_version=search.EVALUATOR_VERSION, likelihood_version=search.LIKELIHOOD_VERSION)
    manifest[changed] = 'different-historical-context'
    write_json(run_dir/'run_manifest.json', manifest, True)
    (run_dir/'model_ranking.csv').write_text('historical ranking must remain byte-for-byte\n')
    (run_dir/'run_report.md').write_text('Historical report\n')
    # No SQLite or dataset exists: the guard must run before opening/creating
    # any database and before attempting numerical postprocessing.
    before = {str(p.relative_to(run_dir)): p.read_bytes() for p in run_dir.rglob('*') if p.is_file()}
    with pytest.raises(ValueError, match='Cannot regenerate report with changed '+changed):
        search.report(run_dir)
    after = {str(p.relative_to(run_dir)): p.read_bytes() for p in run_dir.rglob('*') if p.is_file()}
    assert after == before
    assert not (run_dir/'attempts.sqlite').exists()

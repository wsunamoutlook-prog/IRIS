"""Startup cache behavior only: no fitting, API calls, or production-state writes."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

import startup_validation as gate


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.fixture
def case(tmp_path):
    root, output = tmp_path / "project", tmp_path / "runs/live500"
    root.mkdir()
    output.mkdir(parents=True)
    config = root / "config.json"
    identity = dict(
        version=gate.VERSION, source_hash="frozen-source", evaluator_version="frozen-version",
        config=dict(max_rounds=500, de_workers=8), config_hash="frozen-config",
        experiment=dict(dataset_hash="dataset", background_hash="background"),
        environment=dict(status="passed", errors=[], main_python=[3, 13, 5]),
        dependencies=dict(numpy="pinned"), main_packages=dict(numpy="pinned"),
        runtime=dict(machine="x86_64"), files={name: "hash-" + name for name in gate.CHECK_FILES},
    )
    put(config, identity["config"])
    put(output / "contract.json", {k: identity[k] for k in
        ("source_hash", "evaluator_version", "config", "experiment", "dependencies")})
    # Deliberately opaque: the startup gate must not open/repair/rewrite these.
    for name in ("checkpoints.sqlite", "work.jsonl", "summary.json",
                 "rounds/0001/result.json", "memory/0001.json"):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("keep existing bytes: " + name).encode())
    validation = dict(status="passed", source_hash=identity["source_hash"], failed=0, passed=1303)
    put(root / "logs/validation_summary.json", validation)
    full_calls = []

    def evidence(logdir, job):
        paths = gate.evidence_paths(logdir, job)
        put(paths["environment"], identity["environment"])
        put(paths["validation"], validation)
        put(paths["regression"], dict(status="passed", source_hash=identity["source_hash"],
            evaluator_version=identity["evaluator_version"], contract=identity["experiment"],
            input_hashes_unchanged=True))
        put(paths["benchmark"], dict(status="passed", source_hash=identity["source_hash"],
            evaluator_version=identity["evaluator_version"], config_hash=identity["config_hash"],
            frozen_contract_equal=True, exact_counter_equality=True,
            exact_scientific_equality={s: True for s in ("s0", "s05", "s05_warm", "s1")},
            execution_assessment=dict(status="passed"), worker_pids=list(range(8)),
            cold_eight_point_speedup=3.5, **identity["experiment"]))
        return paths

    def full(root, config, logdir, job):
        full_calls.append(job)
        return evidence(logdir, job)

    def ensure(job="101", **kwargs):
        return gate.ensure(root, output, config, job,
                           inspect=lambda *_: deepcopy(identity), full=full, **kwargs)

    return dict(root=root, output=output, config=config, identity=identity,
                ensure=ensure, evidence=evidence, full_calls=full_calls)


def snapshot(directory):
    return {str(p.relative_to(directory)): p.read_bytes()
            for p in directory.rglob("*") if p.is_file()}


def test_full_once_then_reuse_preserves_every_campaign_byte(case):
    before = snapshot(case["output"])
    first = case["ensure"]()
    second = case["ensure"]("102")
    assert first["mode"] == "full_validation"
    assert second["mode"] == "reused"
    assert second["certificate"] == first["certificate"]
    assert case["full_calls"] == ["101"]
    assert snapshot(case["output"]) == before


@pytest.mark.parametrize("field", ["source_hash", "evaluator_version", "config",
                                  "experiment", "dependencies"])
def test_contract_change_blocks_without_validation_or_state_reset(case, field):
    case["ensure"]()
    before = snapshot(case["output"])
    case["identity"][field] = {"changed": True} if isinstance(case["identity"][field], dict) else "changed"
    with pytest.raises(ValueError, match="contract differs"):
        case["ensure"]("102")
    assert case["full_calls"] == ["101"]
    assert snapshot(case["output"]) == before


@pytest.mark.parametrize("field", ["environment", "main_packages", "runtime", "files", "version"])
def test_noncontract_identity_change_requires_new_full_validation(case, field):
    old = case["ensure"]()
    if field == "version":
        case["identity"][field] = "new-policy"
    else:
        case["identity"][field]["new"] = "changed"
    with pytest.raises(ValueError, match="No valid matching"):
        case["ensure"]("102", reuse_only=True)
    new = case["ensure"]("102")
    assert new["mode"] == "full_validation"
    assert old["certificate"] != new["certificate"]
    assert Path(old["certificate"]).exists()
    assert case["full_calls"] == ["101", "102"]


@pytest.mark.parametrize("name", ["environment", "validation", "regression", "benchmark"])
@pytest.mark.parametrize("damage", ["missing", "changed"])
def test_missing_or_tampered_evidence_is_never_reused(case, name, damage):
    first = case["ensure"]()
    path = Path(first["evidence"][name]["path"])
    if damage == "missing":
        path.unlink()
    else:
        row = gate.read(path)
        row["status"] = "failed"
        put(path, row)
    with pytest.raises(ValueError, match="No valid matching"):
        case["ensure"]("102", reuse_only=True)
    assert case["full_calls"] == ["101"]
    assert case["ensure"]("102")["mode"] == "full_validation"
    assert list(Path(first["certificate"]).parent.glob("*.invalid.*.json"))


def test_corrupt_cache_preserved_and_revalidated(case):
    first = case["ensure"]()
    path = Path(first["certificate"])
    path.write_text("{broken")
    assert case["ensure"]("102")["mode"] == "full_validation"
    saved = list(path.parent.glob("*.invalid.*.json"))
    assert len(saved) == 1 and saved[0].read_text() == "{broken"


def test_failed_current_validation_does_not_get_hidden_by_cache(case):
    case["ensure"]()
    put(case["root"] / "logs/validation_summary.json", dict(status="failed", failed=1))
    with pytest.raises(ValueError, match="No valid matching"):
        case["ensure"]("102", reuse_only=True)


def test_failed_full_validation_publishes_no_certificate(case):
    def failing(*args):
        raise ValueError("full suite failed")
    before = snapshot(case["output"])
    with pytest.raises(ValueError, match="full suite failed"):
        gate.ensure(case["root"], case["output"], case["config"], "101",
                    inspect=lambda *_: case["identity"], full=failing)
    assert not list((case["output"].parent / "scheduler_logs/startup_validation_cache").glob("*.json"))
    assert snapshot(case["output"]) == before


def test_inputs_changing_during_full_validation_block_publication(case):
    calls = []
    def inspect(*args):
        row = deepcopy(case["identity"])
        if calls:
            row["files"]["data"] = "changed-during-tests"
        calls.append(1)
        return row
    with pytest.raises(ValueError, match="changed during validation"):
        gate.ensure(case["root"], case["output"], case["config"], "101", inspect=inspect,
                    full=lambda r, c, log, job: case["evidence"](log, job))
    assert not list((case["output"].parent / "scheduler_logs/startup_validation_cache").glob("*.json"))


@pytest.mark.parametrize("broken", ["failed", "wrong_source", "missing_spin", "failed_assessment",
                                   "wrong_workers", "unequal", "wrong_data"])
def test_bad_old_benchmark_is_rejected_even_before_caching(case, broken):
    paths = case["evidence"](case["output"].parent / "scheduler_logs", "99")
    row = gate.read(paths["benchmark"])
    if broken == "failed":
        row["status"] = "failed"
    elif broken == "wrong_source":
        row["source_hash"] = "old-source"
    elif broken == "missing_spin":
        row["exact_scientific_equality"].pop("s1")
    elif broken == "failed_assessment":
        row["execution_assessment"]["status"] = "failed"
    elif broken == "wrong_workers":
        row["worker_pids"] = [1, 1]
    elif broken == "unequal":
        row["exact_counter_equality"] = False
    else:
        row["dataset_hash"] = "changed"
    put(paths["benchmark"], row)
    with pytest.raises(ValueError):
        gate.check_evidence(paths, case["identity"])


def test_adopt_real_prior_evidence_then_reuse_without_replaying_tests(case):
    identity = case["identity"]
    manifest = case["root"] / "original_deployment.json"
    put(manifest, dict(source_hash=identity["source_hash"], files=identity["files"]))
    put(case["output"] / "source_snapshot_manifest.json",
        dict(source_hash=identity["source_hash"], files=identity["files"]))
    case["evidence"](case["output"].parent / "scheduler_logs", "99")
    before = snapshot(case["output"])
    result = case["ensure"](adopt_job="99", deployment_manifest=manifest)
    assert result["mode"] == "imported_existing_evidence"
    assert case["ensure"]("102", reuse_only=True)["mode"] == "reused"
    assert case["full_calls"] == []
    assert snapshot(case["output"]) == before


def test_adoption_refuses_changed_validation_helper(case):
    identity = case["identity"]
    manifest = case["root"] / "original_deployment.json"
    files = deepcopy(identity["files"])
    files["benchmarks/de_parallel8_20261019.py"] = "older"
    put(manifest, dict(source_hash=identity["source_hash"], files=files))
    with pytest.raises(ValueError, match="helper changed"):
        case["ensure"](adopt_job="99", deployment_manifest=manifest)
    assert case["full_calls"] == []


def test_nonempty_campaign_without_contract_blocks(case):
    (case["output"] / "contract.json").unlink()
    before = snapshot(case["output"])
    with pytest.raises(ValueError, match="no contract"):
        case["ensure"]()
    assert snapshot(case["output"]) == before
    assert case["full_calls"] == []


def test_requeue_refuses_overwriting_previous_job_evidence(case):
    logdir = case["output"].parent / "scheduler_logs"
    paths = case["evidence"](logdir, "101")
    before = {name: path.read_bytes() for name, path in paths.items()}
    with pytest.raises(ValueError, match="already has startup evidence"):
        gate.run_full(case["root"], case["config"], logdir, "101")
    assert {name: path.read_bytes() for name, path in paths.items()} == before


def test_evidence_publication_never_overwrites_existing_record(tmp_path):
    path = tmp_path / "evidence.json"
    gate.write_new(path, {"original": True})
    with pytest.raises(FileExistsError):
        gate.write_new(path, {"replacement": True})
    assert gate.read(path) == {"original": True}

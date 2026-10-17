"""Verify preserved round-4 artifacts; only write a new verification summary."""
from collections import Counter
import json
from pathlib import Path
import sqlite3

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.backend_audit import verify_vendor
from dm_discovery.data_contract import validate_synthetic_dataset
from dm_discovery.joint_likelihood import JointLikelihood, JointProfileResult
from dm_discovery.joint_runner import JointRunConfig
from dm_discovery.pipeline import evaluate_fixed, verify_evaluation
from dm_discovery.schemas import ModelSpec, digest
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.storage import read_jsonl

ROOT = Path(__file__).resolve().parents[1]
RUNS = ["20260913T221822Z-9ce49bb6", "20260913T221822Z-7c9a1193", "20260913T221822Z-b0f12862"]
CALIBRATION = "20260913T221822Z-db6b9666"
JOINT = "20260913T221822Z-09ff7499"


def read(path):
    return json.loads(path.read_text())


def verify_fit_directory(directory, source, expected_attempts, expected_calls=None):
    data = read(directory / "dataset.json")
    dataset = validate_synthetic_dataset(data)
    attempts = [read(p) for p in sorted((directory / "attempts").glob("*.json"))]
    calls = read_jsonl(directory / "physics_calls.jsonl")
    samples = read_jsonl(directory / "parameter_evaluations.jsonl")
    assert len(attempts) == expected_attempts
    assert len(calls) == len(samples)
    assert [row["call"] for row in calls] == list(range(1, len(calls) + 1))
    if expected_calls is not None:
        assert len(calls) == expected_calls
    by_call = {sample["physics_call"]: sample for sample in samples}
    assert len(by_call) == len(samples)
    for call in calls:
        assert call["attempt_id"] == by_call[call["call"]]["attempt_id"]
    statuses = Counter(row["status"] for row in attempts)
    complete = []
    for row in attempts:
        assert row["dataset_hash"] == dataset.dataset_hash
        assert row["analysis_id"] == dataset.analysis_id
        assert row["inference_tier"] == "synthetic_test"
        assert row["evaluator_version"] == EVALUATOR_VERSION
        if row["status"] != "completed":
            assert row["status"] == "unsupported_matching"
            assert row.get("nll_best") is None
            continue
        complete.append(row)
        artifact = read(directory / row["evaluator_artifact"]["path"])
        assert verify_evaluation(artifact, data) == row["evaluator_artifact"]["result_hash"]
        assert artifact["nll"] == row["nll_best"]
        assert row["nll_best"] <= row["nll_background"] + 1e-10
        assert row["global_pvalue"] is None
        assert row["parameter_samples"] == [s for s in samples if s["attempt_id"] == row["attempt_id"]]
        assert row["physics_calls"] == len(row["parameter_samples"])
        assert row["parameter_samples"][-1]["final_recheck"]
        assert row["parameter_samples"][-1]["status"] == "valid"
    db_path = directory / "attempts.sqlite"
    if db_path.exists():
        with sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True) as db:
            persisted = [json.loads(payload) for payload, in db.execute("SELECT payload FROM attempts ORDER BY id")]
        assert persisted == attempts
    invalid = [s for s in samples if s["status"] != "valid"]
    assert all(s["status"] == "unreliable_nuclear_response" and s["nll"] is None for s in invalid)
    assert len(invalid) == sum(r.get("invalid_parameter_points", 0) for r in attempts)
    return dict(directory=str(directory.relative_to(ROOT)), analysis_id=dataset.analysis_id,
                dataset_hash=dataset.dataset_hash, source_hash=source, attempts=len(attempts),
                statuses=dict(statuses), physics_calls=len(calls), invalid_parameter_points=len(invalid),
                best_delta_logL=max(r["delta_logL_vs_background"] for r in complete))


def main():
    source = source_fingerprint(ROOT)
    validation = read(ROOT / "logs/validation_summary.json")
    assert validation["status"] == "passed" and validation["source_hash"] == source
    assert validation["passed"] == validation["tests"] == 237 and validation["failed"] == 0
    results = []
    for name, count, calls in zip(RUNS, [9, 15, 15], [180, 441, 750]):
        directory = ROOT / "runs/synthetic_test" / name
        manifest = read(directory / "run_manifest.json")
        assert manifest["source_hash"] == source
        assert manifest["status"] == "completed_budgeted_run"
        assert manifest["committed"] == count
        assert manifest["physics_calls"] == calls <= manifest["config"]["max_physics_calls"]
        assert digest(manifest["config"]) == manifest["config_hash"]
        snapshot_sources(ROOT, directory)  # verifies existing ZIP without rewriting
        result = verify_fit_directory(directory, source, count, calls)
        assert manifest["dataset_hash"] == result["dataset_hash"]
        assert manifest["completed"] == result["statuses"]["completed"]
        results.append(result)

    directory = ROOT / "calibrations/synthetic_test" / CALIBRATION
    manifest = read(directory / "manifest.json")
    summary = read(directory / "summary.json")
    assert manifest["source_hash"] == source and manifest["status"] == "completed"
    snapshot_sources(ROOT, directory)
    calibration_fits = [verify_fit_directory(directory / "observed", source, 15, 180)]
    calibration_fits += [verify_fit_directory(directory / f"toy_{i:04d}", source, 15, 180) for i in range(6)]
    assert summary["background_toys"] == len(summary["toy_results"]) == 6
    assert summary["p_plus_one"] == (summary["exceedances"] + 1) / 7
    assert summary["exceedances"] == sum(r["test_statistic"] >= summary["observed"]["test_statistic"] for r in summary["toy_results"])
    assert summary["total_physics_calls"] == sum(r["physics_calls"] for r in calibration_fits) == 1260

    directory = ROOT / "joint_runs/synthetic_test" / JOINT
    joint_manifest = read(directory / "manifest.json")
    config = JointRunConfig.model_validate(read(directory / "config.json"))
    engine = JointLikelihood(config.spec)
    assert joint_manifest["source_hash"] == source and joint_manifest["status"] == "completed"
    assert joint_manifest["dataset_hash"] == config.spec.dataset_hash
    assert joint_manifest["config_hash"] == digest(config.model_dump(mode="json"))
    snapshot_sources(ROOT, directory)
    joint_profiles = [JointProfileResult.model_validate(read(p)) for p in sorted(directory.glob("profile_*.json"))]
    assert len(joint_profiles) == len(config.signal_strengths) == 5
    for strength, profile in zip(config.signal_strengths, joint_profiles):
        assert profile.converged and profile.status == "converged"
        assert profile.evaluation.signal_strength == strength
        assert profile.projected_gradient_inf_norm <= profile.gradient_tolerance
        assert profile.evaluations <= config.max_evaluations
        assert profile.evaluation == engine.evaluate(strength, profile.evaluation.nuisance_values)
    assert sum(p.evaluations for p in joint_profiles) == joint_manifest["optimizer_evaluations"] == 72
    assert sum(p.result_evaluations for p in joint_profiles) == joint_manifest["result_evaluations"] == 5

    directory = ROOT / "runs/synthetic_test" / RUNS[0]
    row = read(directory / "attempts/0001.json")
    data = read(directory / "dataset.json")
    model = ModelSpec.model_validate(row["best_model"])
    saved = read(directory / row["evaluator_artifact"]["path"])
    first = evaluate_fixed(model, data)
    second = evaluate_fixed(model, data)
    assert first == second == saved
    verify_vendor(ROOT)
    output = dict(status="passed", source_hash=source, evaluator_version=EVALUATOR_VERSION,
        inference_tier="synthetic_test", validation=validation, runs=results,
        calibration=dict(directory=f"calibrations/synthetic_test/{CALIBRATION}", summary=summary, fits=calibration_fits),
        joint=dict(directory=f"joint_runs/synthetic_test/{JOINT}", manifest=joint_manifest,
                   fixed_point_rechecks=5, max_projected_gradient=max(p.projected_gradient_inf_norm for p in joint_profiles)),
        scan_physics_calls=sum(r["physics_calls"] for r in results), calibration_physics_calls=1260,
        verification_physics_calls=2, complete_stage_records_verified=141,
        fixed_evaluation_repeatability="two recomputations equal preserved result exactly",
        source_snapshots_verified=5, vendor_integrity="passed",
        note="Counts exclude tests, earlier/intermediate runs, synthetic generation and template-toy calls. Joint checks evaluate count templates, not physics.")
    (ROOT / "logs/round4/verification.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({k: v for k, v in output.items() if k not in ("calibration", "joint")}, indent=2))


if __name__ == "__main__":
    main()

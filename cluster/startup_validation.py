"""Reuse verified startup evidence; never alter campaign state or evaluate a candidate.

This deployment helper is outside the scientific source fingerprint. Its own
hash is part of the startup identity; its tests live alongside it. All per-point
physics and the campaign's immutable resume-contract checks remain unchanged.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import uuid

from check_environment import check as check_environment, pins

VERSION = "verified-startup-reuse-1"
CHECK_FILES = (
    "configs/validation.yaml", "benchmarks/de_parallel8_20261019.py",
    "benchmarks/profile_recovery_20261020.py", "cluster/check_environment.py",
    "cluster/startup_validation.py",
    "benchmarks/mass_profile_20261018/delivery/summary.json",
    "benchmarks/amplitude_campaign_20261011/moment_baseline.json",
    "benchmarks/amplitude_campaign_20261011/moment_baseline.npz",
    "benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz",
    "benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json",
    "logs/profile_recovery_20261020/old_cluster/certificate.json",
    "logs/profile_recovery_20261020/old_cluster/serial/work/profile/"
    "0d9f3a8137ded0f669f338371044c5412eeb00c2f86aed79f70b8bfdc84146da.json",
)


def read(path):
    return json.loads(Path(path).read_text())


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def identity_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def write_new(path, value):
    """Publish atomically, without replacing an existing evidence record."""
    path = Path(path)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("x") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def inspect_identity(root, config_path):
    # No provider, ensure_null(), profile(), or evaluate() is called here.
    from dm_discovery import EVALUATOR_VERSION
    from dm_discovery.schemas import digest
    from dm_discovery.search import source_fingerprint
    from dm_discovery.unified_schema import UnifiedConfig
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    environment = check_environment(root)
    if environment["status"] != "passed":
        raise ValueError("Dependency environment check failed: " + json.dumps(environment["errors"]))
    config = UnifiedConfig.model_validate(read(config_path))
    evaluator = UnifiedEvaluator(root, config, None)
    evaluator.load_forward()  # Existing checks verify actual input/array hashes.
    return dict(
        version=VERSION, source_hash=source_fingerprint(root),
        evaluator_version=EVALUATOR_VERSION, config=config.model_dump(mode="json"),
        config_hash=digest(config.model_dump(mode="json")), experiment=evaluator.contract,
        environment=environment,
        main_packages={name: importlib.metadata.version(name)
                       for name in pins(root / "requirements.lock")},
        runtime=dict(python=platform.python_version(), system=platform.system(),
                     machine=platform.machine(), libc=list(platform.libc_ver())),
        dependencies={name: importlib.metadata.version(name) for name in
                      ("langgraph", "langgraph-checkpoint", "langgraph-checkpoint-sqlite",
                       "numpy", "scipy")},
        files={name: file_hash(root / name) for name in CHECK_FILES},
    )


def check_resume_contract(output, identity):
    path = output / "contract.json"
    if not path.exists():
        if output.exists() and any(output.iterdir()):
            raise ValueError("Existing nonempty campaign has no contract; preserve and inspect it")
        return
    contract = read(path)
    for name in ("source_hash", "evaluator_version", "config", "experiment", "dependencies"):
        if contract.get(name) != identity[name]:
            raise ValueError("Existing campaign contract differs in " + name + "; no reset or migration")


def evidence_paths(logdir, job):
    if not job.isdecimal():
        raise ValueError("Numeric original Slurm job ID required")
    return dict(
        environment=logdir / f"de8_environment_{job}.json",
        validation=logdir / f"de8_validation_{job}.json",
        regression=logdir / f"profile_recovery_{job}" / "diagnostics.json",
        benchmark=logdir / f"de8_benchmark_{job}" / "certificate.json",
    )


def check_evidence(paths, identity):
    rows = {name: read(path) for name, path in paths.items()}
    if rows["environment"] != identity["environment"]:
        raise ValueError("Validation environment differs from current environment")
    for name in ("validation", "regression", "benchmark"):
        row = rows[name]
        if row.get("status") != "passed" or row.get("source_hash") != identity["source_hash"]:
            raise ValueError("Missing, failed, or stale " + name)
    v, r, b = (rows[name] for name in ("validation", "regression", "benchmark"))
    if v.get("failed") != 0 or v.get("passed", 0) < 1:
        raise ValueError("Full validation did not pass")
    if (r.get("evaluator_version") != identity["evaluator_version"]
            or r.get("contract") != identity["experiment"]
            or r.get("input_hashes_unchanged") is not True):
        raise ValueError("Profile regression contract mismatch")
    if (b.get("evaluator_version") != identity["evaluator_version"]
            or b.get("config_hash") != identity["config_hash"]
            or b.get("frozen_contract_equal") is not True
            or b.get("exact_counter_equality") is not True
            or any(b.get("exact_scientific_equality", {}).get(group) is not True
                   for group in ("s05", "s05_warm", "s0", "s1"))
            or b.get("execution_assessment", {}).get("status") != "passed"
            or len(set(b.get("worker_pids", []))) != identity["config"]["de_workers"]
            or b.get("cold_eight_point_speedup", 0) <= 1):
        raise ValueError("Parallel execution certificate mismatch")
    for key in ("dataset_hash", "background_hash"):
        if b.get(key) != identity["experiment"][key]:
            raise ValueError("Parallel benchmark " + key + " changed")


def current_validation_ok(root, identity):
    try:
        row = read(root / "logs/validation_summary.json")
        return (row.get("status") == "passed" and row.get("failed") == 0
                and row.get("passed", 0) > 0
                and row.get("source_hash") == identity["source_hash"])
    except (OSError, ValueError):
        return False


def cache_matches(path, identity):
    try:
        row = read(path)
        if row.get("identity") != identity or row.get("status") != "passed":
            return False
        paths = {k: Path(v["path"]) for k, v in row["evidence"].items()}
        if set(paths) != {"environment", "validation", "regression", "benchmark"}:
            return False
        if any(file_hash(paths[k]) != row["evidence"][k]["sha256"] for k in paths):
            return False
        check_evidence(paths, identity)
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def register(cache, identity, paths, mode):
    check_evidence(paths, identity)
    record = dict(status="passed", version=VERSION, mode=mode, identity=identity,
                  created_at_utc=datetime.now(timezone.utc).isoformat(),
                  evidence={k: dict(path=str(p.resolve()), sha256=file_hash(p))
                            for k, p in paths.items()})
    write_new(cache, record)


def check_legacy_provenance(root, output, identity, deployment_manifest):
    """Import actual passed evidence, never manufacture a validation success."""
    manifest = read(deployment_manifest)
    if manifest["source_hash"] != identity["source_hash"]:
        raise ValueError("Original deployment source mismatch")
    for name in ("benchmarks/de_parallel8_20261019.py",
                 "benchmarks/profile_recovery_20261020.py", "cluster/check_environment.py"):
        if manifest["files"].get(name) != identity["files"][name]:
            raise ValueError("Original validation helper changed: " + name)
    for name, expected in identity["files"].items():
        if name in manifest["files"] and manifest["files"][name] != expected:
            raise ValueError("Original deployment validation input changed: " + name)
    snapshot = read(output / "source_snapshot_manifest.json")
    if (snapshot["source_hash"] != identity["source_hash"]
            or snapshot["files"].get("configs/validation.yaml")
            != identity["files"]["configs/validation.yaml"]):
        raise ValueError("Original validation configuration mismatch")
    if not current_validation_ok(root, identity):
        raise ValueError("Current full validation is absent, failed, or stale")


def run_full(root, config, logdir, job):
    paths = evidence_paths(logdir, job)
    # A requeue must not overwrite evidence from an earlier invocation.
    if any(paths[k].exists() for k in ("validation", "regression", "benchmark")):
        raise ValueError("Job already has startup evidence; preserve it and inspect the cache miss")
    commands = (
        ([sys.executable, "benchmarks/profile_recovery_20261020.py", "--root", str(root),
          "--output", str(paths["regression"].parent)], f"profile_recovery_{job}.log"),
        ([sys.executable, "-m", "dm_discovery", "validate", "--config", "configs/validation.yaml"],
         f"de8_validation_{job}.log"),
        ([sys.executable, "benchmarks/de_parallel8_20261019.py", "--root", str(root),
          "--config", str(config), "--output", str(paths["benchmark"].parent)],
         f"de8_benchmark_{job}.log"),
    )
    for command, logfile in commands:
        with (logdir / logfile).open("x") as stream:
            subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT, check=True)
        if "-m" in command:
            write_new(paths["validation"], read(root / "logs/validation_summary.json"))
    return paths


def ensure(root, output, config, job, *, reuse_only=False, adopt_job=None,
           deployment_manifest=None, inspect=inspect_identity, full=run_full):
    started = time.monotonic()
    logdir = output.parent / "scheduler_logs"
    logdir.mkdir(parents=True, exist_ok=True)
    directory = logdir / "startup_validation_cache"
    directory.mkdir(exist_ok=True)
    with (directory / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        identity = inspect(root, config)
        check_resume_contract(output, identity)
        key = identity_hash(identity)
        cache = directory / (key + ".json")
        reused = cache_matches(cache, identity) and current_validation_ok(root, identity)
        if reused:
            mode = "reused"
        elif adopt_job:
            if deployment_manifest is None:
                raise ValueError("Import requires the original deployment manifest")
            check_legacy_provenance(root, output, identity, deployment_manifest)
            paths = evidence_paths(logdir, adopt_job)
            register(cache, identity, paths, "imported_existing_evidence")
            mode = "imported_existing_evidence"
        elif reuse_only:
            raise ValueError("No valid matching startup certificate; no tests or physics were run")
        else:
            # Retain a damaged/stale cache record instead of overwriting it.
            if cache.exists():
                cache.rename(cache.with_name(cache.stem + ".invalid." + uuid.uuid4().hex + ".json"))
            env_path = evidence_paths(logdir, job)["environment"]
            write_new(env_path, identity["environment"])
            paths = full(root, config, logdir, job)
            if inspect(root, config) != identity:
                raise ValueError("Source, inputs, configuration, or environment changed during validation")
            if not current_validation_ok(root, identity):
                raise ValueError("Full validator did not produce a current passed record")
            register(cache, identity, paths, "full_validation")
            mode = "full_validation"
        report = dict(status="passed", mode=mode, identity_hash=key, certificate=str(cache),
                      evidence=read(cache)["evidence"], elapsed_seconds=time.monotonic()-started,
                      scientific_source_hash=identity["source_hash"],
                      per_candidate_physics="unchanged; existing evaluator hard gates remain active",
                      campaign_state="read only; contract/checkpoints/results/budgets not modified")
        write_new(logdir / f"startup_gate_{job}_{uuid.uuid4().hex}.json", report)
        return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--job-id", required=True)
    p.add_argument("--reuse-only", action="store_true")
    p.add_argument("--adopt-job")
    p.add_argument("--deployment-manifest", type=Path)
    args = p.parse_args()
    if not args.job_id.isdecimal():
        p.error("job-id must be numeric")
    try:
        result = ensure(args.root.resolve(), args.output.resolve(), args.config.resolve(),
                        args.job_id, reuse_only=args.reuse_only, adopt_job=args.adopt_job,
                        deployment_manifest=args.deployment_manifest)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        print(json.dumps(dict(status="blocked", reason=str(exc)), indent=2))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

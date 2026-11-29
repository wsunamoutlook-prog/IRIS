"""Check the materialized Astra setup against its archived deployment receipts."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
BASE = BENCH / "AC_SM200_context_budget_20261108"
C250 = BENCH / "AC_SM200_C250_20261117"
ASTRA = BENCH / "AC_SM200_Astra_20261123"
BASE_MANIFEST_SHA = "595c70796426759ef7a75970d748ec84ac542eb352fc1c9f78834b0f1b5f1294"


def read_json(path):
    return json.loads(path.read_bytes())


def check_file(path, expected):
    if not path.is_file():
        raise SystemExit(f"Missing file: {path.relative_to(ROOT)}")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != expected:
        raise SystemExit(f"SHA-256 mismatch: {path.relative_to(ROOT)}")


def check_files(directory, hashes, aliases=None):
    aliases = aliases or {}
    for name, expected in hashes.items():
        check_file(aliases.get(name, directory / name), expected)
    return len(hashes)


def check_continuation_stages():
    phase = BENCH / "AC_SM200_Astra_C311_20261126"
    extension = BENCH / "AC_SM200_Astra_C461_20261127/receipt_fix_v2"
    parent = read_json(phase / "submission.json")
    registration = read_json(extension / "registered.json")
    authorization = read_json(extension / "authorization.json")

    check_file(phase / "submission.json", authorization["parent_submission_sha256"])
    check_file(phase / "authorization.json", authorization["parent_authorization_sha256"])
    check_file(phase / "manifest.json", authorization["parent_release_sha256"])
    check_file(phase / "local_regressions_01.xml", parent["local_regressions"]["xml_sha256"])
    for stage, receipt in ((phase, parent), (extension, registration)):
        check_file(stage / "authorization.json", receipt["authorization_sha256"])
        check_file(stage / "manifest.json", receipt["manifest_sha256"])
        count = check_files(stage, read_json(stage / "manifest.json"))
        print(f"{stage.relative_to(BENCH)}: {count} deployed files.")

    for role, key in (("verify", "verification_job"), ("prepare", "preparation_job")):
        receipt = read_json(extension / f"{role}_submission.json")
        if (receipt["role"] != role or receipt["job_id"] != registration[key]
                or receipt["manifest_sha256"] != registration["manifest_sha256"]):
            raise SystemExit(f"Registration mismatch for the {role} job.")


def main():
    manifest = BASE / "deployment_manifest.context_budget2.json"
    check_file(manifest, BASE_MANIFEST_SHA)
    frozen_aliases = {
        "README.md": ROOT / "release/frozen_context_budget2/README.md",
        "docs/AC_SM200_VALIDATION_RECOVERY_REPORT_20261104.md": (
            BENCH / "AC_SM200_20261103/validation_repair_patch_files_20261104"
            / "docs/AC_SM200_VALIDATION_RECOVERY_REPORT_20261104.md"
        ),
        "deployment_local_evidence/context_budget_parent_boundary_20261108.json":
            BASE / "context_budget_parent_boundary_20261108.json",
        "deployment_local_evidence/context_related_v2.xml": BASE / "context_related_v2.xml",
    }
    frozen = check_files(ROOT, read_json(manifest)["files"], frozen_aliases)
    recent = read_json(BASE / "recent_startup_verified_20261112T215135Z/overlay_manifest.json")
    recent_script = "verify_recent_startup_20261112.sbatch"
    recent_count = check_files(ROOT, recent["files"], {recent_script: BASE / recent_script})
    c250 = read_json(
        C250 / "retrieved_proofs_20261117T205109Z/c250_known_history_20261117/stage_manifest.json"
    )
    c250_count = check_files(ROOT, c250["runtime_manifest"])
    check_files(ROOT, c250["new_files_sha256"])

    initial = read_json(ASTRA / "run_submission.json")["files_sha256"]
    if initial != read_json(ASTRA / "prepare_submission.json")["files_sha256"]:
        raise SystemExit("The preparation and run receipts disagree on the initial Astra files.")
    handoff = read_json(ASTRA / "handoff_submission.json")
    if handoff["run_files_sha256"] != initial:
        raise SystemExit("The handoff references a different Astra deployment.")
    check_file(ASTRA / "handoff.sbatch", handoff["files_sha256"]["handoff.sbatch"])
    astra_count = check_files(ASTRA, initial)
    for directory in (ASTRA / "recovery_c241", ASTRA / "recovery_c241_v2"):
        receipt = read_json(directory / "submission.json")
        astra_count += check_files(directory, receipt["files_sha256"])
        check_file(directory / "tests_local_01.xml", receipt["local_regressions"]["xml_sha256"])

    runtime = ASTRA / "runtime_c241_20261124"
    stage = read_json(runtime / "submission.json")
    proof = read_json(runtime / "verified.json")
    if proof["submission"] != stage or proof["remaining"]:
        raise SystemExit("The runtime restoration receipt is incomplete or belongs to a different stage.")
    check_files(runtime, stage["files"], {
        "requirements.lock": ROOT / "requirements.lock",
        "restore_deployment.py": ASTRA / "recovery_c241/restore_deployment.py",
    })
    restored = read_json(runtime / "missing.json")
    if sorted(restored) != sorted(proof["restored"]):
        raise SystemExit("The restored paths differ from the deployment inventory.")
    restored_count = check_files(ROOT, restored)
    print(f"Frozen deployment: {frozen} files. Recent startup: {recent_count} files.")
    print(f"C250 runtime: {c250_count} files. Astra deployment: {astra_count} files.")
    print(f"Runtime restoration: {restored_count} files and the pinned dependency lock.")
    check_continuation_stages()


if __name__ == "__main__":
    main()

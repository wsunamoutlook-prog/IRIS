"""Isolated, hash-checked audit of the publisher's archived backend.

This interface deliberately cannot promote an audited backend to the production
evaluator. Its numerical probes are distinct from an experimental reproduction.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from .storage import write_json


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_vendor(root):
    root=Path(root)
    m=json.loads((root/"vendor/wimpydd-1.6.2/manifest.json").read_text())
    archive=root/m["archive_path"]
    if sha256(archive)!=m["publisher_sha256"]:
        raise ValueError("Publisher archive hash mismatch")
    base=root/"vendor/wimpydd-1.6.2"
    for rel,expected in m["extracted_files"].items():
        p=(base/rel).resolve()
        if not p.is_relative_to(base.resolve()) or not p.is_file() or sha256(p)!=expected:
            raise ValueError("Vendor source integrity failed: "+rel)
    return m


def validate_probe_request(request):
    if set(request)!={"mode","energies_keV","timeout_seconds"}:
        raise ValueError("Unexpected backend audit fields")
    if request["mode"]!="archived_backend_audit_only":
        raise ValueError("This interface cannot run experimental inference")
    e=request["energies_keV"]
    if not isinstance(e,list) or not e or len(e)>32:
        raise ValueError("Require 1 to 32 recoil energies")
    if any(not isinstance(x,(int,float)) or not 0<x<=38 for x in e):
        raise ValueError("Only audited low-energy probe domain (0,38] keV")
    if not isinstance(request["timeout_seconds"],int) or not 1<=request["timeout_seconds"]<=120:
        raise ValueError("Timeout must be 1 to 120 seconds")


def run_backend_audit(root, request):
    validate_probe_request(request)
    root=Path(root).resolve()
    vendor=verify_vendor(root)
    rid=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    out=root/"benchmarks"/"backend_audits"/rid
    out.mkdir(parents=True)
    write_json(out/"request.json",request,True)
    runtime=out/"runtime"
    shutil.copytree(root/"vendor/wimpydd-1.6.2/WimPyDD",runtime/"WimPyDD")
    env=dict(os.environ,MPLBACKEND="Agg",MPLCONFIGDIR=str(runtime/"mplconfig"),PYTHONDONTWRITEBYTECODE="1")
    worker=Path(__file__).with_name("wimpydd_worker.py")
    output=out/"worker_results.json"
    command=[str(root/".venv-wimpydd/bin/python"),str(worker),str(out/"request.json"),str(output)]
    status={"audit_id":rid,"source":"publisher-archived WimPyDD 1.6.2, NOT LZ 2026 response",
            "inference_tier":"synthetic_test","analysis_id":"archived-backend-normalization-probe-v1",
            "dataset_hash":vendor["publisher_sha256"],"status":"running","production_backend_enabled":False}
    write_json(out/"manifest.json",status)
    try:
        p=subprocess.run(command,cwd=runtime,env=env,text=True,capture_output=True,timeout=request["timeout_seconds"])
        (out/"stdout.log").write_text(p.stdout);(out/"stderr.log").write_text(p.stderr)
        status["returncode"]=p.returncode
        status["status"]="completed" if p.returncode==0 and output.exists() else "failed"
        if status["status"]=="completed":
            results=json.loads(output.read_text())
            status["checks"]=results["checks"]
            status["status"]="completed" if all(c["passed"] for c in results["checks"]) else "benchmark_failed"
        verify_vendor(root)
        status["vendor_unchanged"]=True
    except subprocess.TimeoutExpired as exc:
        status.update(status="timeout",timeout_seconds=request["timeout_seconds"])
        for name,value in [("stdout.log",exc.stdout),("stderr.log",exc.stderr)]:
            if isinstance(value,bytes):value=value.decode(errors="replace")
            (out/name).write_text(value or "")
    except (OSError,ValueError) as exc:
        status.update(status="failed",error=str(exc))
    finally:
        status["finished_at"]=datetime.now(timezone.utc).isoformat()
        write_json(out/"manifest.json",status)
    # Runtime is retained to make import-generated changes auditable.
    return {"output_dir":str(out),**status}

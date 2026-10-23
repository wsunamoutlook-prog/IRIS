import argparse
import importlib.metadata
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
import yaml
from .schemas import ScanConfig
from .storage import write_json
from .physics import PhysicsError


def project_root():
    return Path(__file__).resolve().parents[2]


def load_config_file(path):
    path=Path(path)
    # YAML 1.1 reads JSON numbers such as 1e-10 as strings. Preserve JSON
    # numeric types, including hard-gate tolerances, for JSON configurations.
    return json.loads(path.read_text()) if path.suffix.lower()=='.json' else yaml.safe_load(path.read_text())


def validate(root, config_path):
    from .search import source_fingerprint
    cfg=yaml.safe_load(Path(config_path).read_text())
    if cfg != {"suite":"all","official_reproduction":"blocked_until_payload_validated"}:
        raise ValueError("Unknown validation configuration; tolerances are fixed in tests")
    logdir=root/"logs";logdir.mkdir(exist_ok=True)
    result=subprocess.run([sys.executable,"-m","pytest","-q","--junitxml",str(logdir/"pytest.xml")],cwd=root,text=True,capture_output=True)
    output=result.stdout+result.stderr
    (logdir/"pytest.log").write_text(output)
    print(output)
    tree=ET.parse(logdir/"pytest.xml")
    suites=list(tree.getroot())
    total=sum(int(s.get("tests",0)) for s in suites)
    fail=sum(int(s.get("failures",0))+int(s.get("errors",0)) for s in suites)
    skip=sum(int(s.get("skipped",0)) for s in suites)
    summary=dict(status="passed" if result.returncode==0 else "failed",tests=total,failed=fail,skipped=skip,
                 passed=total-fail-skip,source_hash=source_fingerprint(root),official_reproduction="blocked",
                 unsupported=["natural-Xe archive completion", "high-energy LZ reproduction","general UV grammar","live-provider search-quality validation"])
    write_json(logdir/"validation_summary.json",summary)
    (logdir/"validation_report.md").write_text(f"# Validation\n\nEngineering: {summary['status']}. {summary['passed']} passed, {fail} failed, {skip} skipped.\n\nOfficial numerical reproduction: **blocked**, not counted as a passing or skipped test.\n\nTest tolerances are declared in tests before execution. Exact spinor traces and independent velocity quadrature are tested. DirectDM is separately probed in benchmarks/directdm_probe.json; its ODE warning prevents accepting it as a general validated backend.\n\nUnsupported: "+", ".join(summary["unsupported"])+".\n")
    return result.returncode


def main(argv=None):
    p=argparse.ArgumentParser(description="Auditable DM search research prototype")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("doctor");sub.add_parser("audit-data")
    for name in ("validate","reproduce","scan","agent","backend-audit","evaluate","calibrate-search","joint-profile","portal-evaluate","joint-physical-fit"):
        q=sub.add_parser(name);q.add_argument("--config",required=True)
        if name in ("evaluate","portal-evaluate"):q.add_argument("--model",required=True)
        if name in ("scan","agent","joint-physical-fit"):
            q.add_argument("--resume",default=None)
    q=sub.add_parser("inspect-release");q.add_argument("--archive",required=True)
    q=sub.add_parser("lz-event-recast");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q=sub.add_parser("lz-event-de");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q=sub.add_parser("lz-joint-fit");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q=sub.add_parser("lz-likelihood");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q=sub.add_parser("amplitude-smoke-search");q.add_argument("--output",required=True)
    q.add_argument("--seed",type=int,default=413);q.add_argument("--proposals",type=int,default=6)
    q.add_argument("--iterations",type=int,default=20)
    q=sub.add_parser("amplitude-agent");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q.add_argument("--resume",action='store_true');q.add_argument("--proposal",default=None)
    q.add_argument("--allow-live-api",action='store_true')
    q=sub.add_parser("unified-agent");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q.add_argument("--resume",action="store_true");q.add_argument("--proposal",default=None)
    q.add_argument("--allow-live-api",action="store_true");q.add_argument("--pause-after-round",action="store_true")
    q=sub.add_parser("unified-preflight");q.add_argument("--config",required=True)
    q=sub.add_parser("amplitude-f-agent");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q.add_argument("--resume",action="store_true");q.add_argument("--proposal",default=None)
    q=sub.add_parser("lz-fermi-joint");q.add_argument("--config",required=True);q.add_argument("--output",required=True)
    q.add_argument("--resume",action='store_true')
    q=sub.add_parser("report");q.add_argument("--run-id",required=True)
    args=p.parse_args(argv);root=project_root()
    try:
        if args.command=="doctor":
            versions={}
            for name in ("numpy","scipy","pydantic","langgraph","directdm","pytest"):
                try: versions[name]=importlib.metadata.version(name)
                except importlib.metadata.PackageNotFoundError: versions[name]="not_installed"
            print(json.dumps(dict(project=str(root),python=sys.version,dependencies=versions,
                wimpydd="isolated Python 3.10 archive; integrated pure Xe129/Xe131 synthetic evaluator" if (root/'vendor/wimpydd-1.6.2/manifest.json').exists() else "not_installed",
                experimental_inference="blocked",llm_calls=0),indent=2))
        elif args.command=="audit-data":
            from .audit import audit
            d=audit(root);print(json.dumps({"audit_hash":d["audit_hash"],"experimental_inference":d["experimental_inference"]}))
        elif args.command=="validate":
            return validate(root,args.config)
        elif args.command=="amplitude-smoke-search":
            from .amplitude_search import run_smoke
            print(json.dumps(run_smoke(root,Path(args.output).resolve(),seed=args.seed,
                                      proposals=args.proposals,iterations=args.iterations),indent=2))
        elif args.command=="amplitude-agent":
            from .amplitude_agent import AgentConfig,run_agent
            cfg=AgentConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_agent(root,cfg,Path(args.output).resolve(),resume=args.resume,
                proposal_path=args.proposal,allow_live=args.allow_live_api)
            print(json.dumps(result,indent=2,allow_nan=False))
            return 0 if result['status'] in ('completed','awaiting_assistant_proposal') else 2
        elif args.command=="unified-preflight":
            from .unified_schema import UnifiedConfig
            from .unified_preflight import preflight
            result=preflight(root,UnifiedConfig.model_validate(load_config_file(args.config)))
            print(json.dumps(result,indent=2,allow_nan=False))
            return 0 if result['status']=='ready_for_declared_offline_checks' else 2
        elif args.command=="unified-agent":
            from .unified_schema import UnifiedConfig
            from .unified_agent import run
            cfg=UnifiedConfig.model_validate(load_config_file(args.config))
            result=run(root,cfg,Path(args.output).resolve(),resume=args.resume,proposal_path=args.proposal,
                allow_live=args.allow_live_api,pause_after_round=args.pause_after_round)
            print(json.dumps({k:v for k,v in result.items() if k not in ('memory','contract')},indent=2,allow_nan=False))
            return 0 if result['status'] in ('completed','paused','awaiting_assistant_proposal') else 2
        elif args.command=="amplitude-f-agent":
            from .f_agent import FSearchConfig,run
            cfg=FSearchConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run(root,cfg,Path(args.output).resolve(),resume=args.resume,proposal_path=args.proposal)
            print(json.dumps({k:v for k,v in result.items() if k!="best"},indent=2,allow_nan=False))
            return 0 if result["status"] in ("completed","awaiting_assistant_proposal") else 2
        elif args.command=="lz-fermi-joint":
            from .lz_fermi_runner import FermiComparisonConfig, run_comparison
            cfg=FermiComparisonConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_comparison(root,cfg,Path(args.output).resolve(),resume=args.resume)
            print(json.dumps({k:v for k,v in result.items() if k not in ('comparisons','config','files')},indent=2,allow_nan=False))
            return 0 if result['status']=='completed' else 2
        elif args.command=="lz-event-recast":
            from .lz_recast import RecastConfig,run_recast
            cfg=RecastConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_recast(root,cfg,Path(args.output).resolve())
            print(json.dumps(result,indent=2))
            return 0 if result['status']=='completed' else 2
        elif args.command=="lz-joint-fit":
            from .lz_joint import JointConfig,run_joint_candidate
            cfg=JointConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_joint_candidate(root,cfg,Path(args.output).resolve())
            print(json.dumps(result,indent=2))
            return 0 if result['status']=='completed' else 2
        elif args.command=="lz-likelihood":
            from .lz_experiment import LZLikelihoodConfig,run_lz_likelihood
            cfg=LZLikelihoodConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_lz_likelihood(root,cfg,Path(args.output).resolve())
            print(json.dumps(result,indent=2,allow_nan=False))
            return 0 if result['status']=='completed' else 2
        elif args.command=="lz-event-de":
            from .lz_de import DEConfig,run_de
            cfg=DEConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_de(root,cfg,Path(args.output).resolve())
            print(json.dumps(result,indent=2))
            return 0 if result['status']=='completed' else 2
        elif args.command=="portal-evaluate":
            from .sm_portal import HiggsPortalSpec,run_portal
            model=HiggsPortalSpec.model_validate_json(Path(args.model).read_text())
            config=ScanConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            print(json.dumps(run_portal(root,model,config),indent=2))
        elif args.command=="joint-physical-fit":
            from .joint_physics import JointPhysicalConfig,run_joint_physics
            config=JointPhysicalConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_joint_physics(root,config,args.resume)
            print(json.dumps(result,indent=2))
            return 0 if result['status']=='completed' else 2
        elif args.command=="joint-profile":
            from .joint_runner import JointRunConfig,run_joint
            config=JointRunConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            result=run_joint(root,config)
            print(json.dumps(result,indent=2))
            return 0 if result['status']=='completed' else 2
        elif args.command=="calibrate-search":
            from .calibration import run_calibration
            print(json.dumps(run_calibration(root,yaml.safe_load(Path(args.config).read_text())),indent=2))
        elif args.command=="inspect-release":
            from .release_inspection import inspect_release
            result=inspect_release(args.archive)
            out=root/'data'/'release_inspections'/(result['archive_sha256']+'.json')
            if not out.exists():write_json(out,result,True)
            print(json.dumps({'report':str(out),**result},indent=2))
        elif args.command=="evaluate":
            from .schemas import ModelSpec
            from .search import source_fingerprint,utc,snapshot_sources
            from .detector import synthetic_dataset
            from .pipeline import evaluate_fixed
            import numpy as np
            import uuid
            from datetime import datetime,timezone
            validation=json.loads((root/'logs/validation_summary.json').read_text())
            if validation.get('status')!='passed' or validation.get('source_hash')!=source_fingerprint(root):
                raise ValueError('Run validate first; source validation gate stale or failed')
            config=ScanConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            if config.inference_tier!='synthetic_test':raise PhysicsError('missing_data','Experimental inputs not validated')
            model=ModelSpec.model_validate_json(Path(args.model).read_text())
            backend=None
            if config.nuclear_backend=='wimpydd_archive':
                from .nuclear_backend import prepare_archive
                backend=prepare_archive(root,np.linspace(.05,38,512),config.target)
            dataset=synthetic_dataset(config.seed,config.exposure_kg_day,config.injection_scale,backend,config.analysis_id)
            result=evaluate_fixed(model,dataset,backend)
            out=root/'evaluations'/'synthetic_test'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8])
            write_json(out/'result.json',result,True)
            write_json(out/'dataset.json',dataset,True)
            write_json(out/'model.json',model.model_dump(mode='json'),True)
            write_json(out/'manifest.json',dict(status='completed',source_hash=source_fingerprint(root),created_at=utc(),
                analysis_id=config.analysis_id,inference_tier='synthetic_test',dataset_hash=dataset['dataset_hash'],
                evaluator_version=result['evaluator_version'],result_hash=result['result_hash'],config=config.model_dump()),True)
            snapshot_sources(root,out)
            print(json.dumps(dict(output_dir=str(out),nll=result['nll'],signal_total=result['signal_total'],
                result_hash=result['result_hash'],inference_tier='synthetic_test'),indent=2))
        elif args.command=="backend-audit":
            from .backend_audit import run_backend_audit
            result=run_backend_audit(root,yaml.safe_load(Path(args.config).read_text()))
            print(json.dumps(result,indent=2))
            return 0 if result['status']=='completed' else 2
        elif args.command=="reproduce":
            cfg=yaml.safe_load(Path(args.config).read_text())
            result=dict(status="blocked",analysis_id=cfg.get("analysis_id"),inference_tier="official_reproduction",
                dataset_hash=None,reason="HEPData payload, response, background/sample likelihood not validated; see DATA_AUDIT.md")
            write_json(root/"logs"/"reproduction_status.json",result)
            print(json.dumps(result,indent=2));return 2
        elif args.command in ("scan","agent"):
            from .search import run
            config=ScanConfig.model_validate(yaml.safe_load(Path(args.config).read_text()))
            print(json.dumps(run(root,config,args.resume),indent=2))
        elif args.command=="report":
            from .search import report
            if Path(args.run_id).name!=args.run_id or args.run_id in (".",".."):
                raise ValueError("Invalid run-id")
            print(json.dumps(report(root/"runs"/"synthetic_test"/args.run_id),indent=2))
        return 0
    except (ValueError,RuntimeError,PhysicsError) as e:
        print(json.dumps({"status":getattr(e,"status","error"),"message":str(e)}),file=sys.stderr)
        return 2

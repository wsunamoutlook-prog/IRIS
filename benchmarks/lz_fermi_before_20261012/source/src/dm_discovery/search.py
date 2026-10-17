import csv
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import time
from datetime import datetime, timezone
from typing import TypedDict
import uuid
import numpy as np
from scipy.optimize import differential_evolution, minimize
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from . import EVALUATOR_VERSION
from .schemas import ModelSpec, ScanConfig, digest
from .physics import PhysicsError, recoil_rate, validate_physics
from .pipeline import evaluate_fixed,validate_dataset
from .matching import compile_model
from .detector import synthetic_dataset, convolve, response_matrix, RESPONSE_VERSION
from .likelihoods import profiled_nll, smoke_toys, LIKELIHOOD_VERSION
from .grammar import proposals
from .constraints import evaluate
from .storage import Store, write_json, run_lock, cache_key, read_jsonl


def utc():
    return datetime.now(timezone.utc).isoformat()


def source_fingerprint(root):
    files = list((root/"src").rglob("*.py"))+list((root/"tests").rglob("*.py"))
    files += [root/name for name in ('pyproject.toml','requirements.lock','requirements-wimpydd.lock') if (root/name).exists()]
    return digest({str(p.relative_to(root)):p.read_text() for p in sorted(files)})


class BudgetReached(Exception):
    pass


class State(TypedDict, total=False):
    model: dict
    attempt: dict
    memory: dict


def scaled_model(model, mass, strength):
    d = model.model_dump(mode="json")
    d["mass_GeV"] = float(mass)
    for term in d["terms"]:
        term["proton"] *= float(np.sqrt(strength))
        term["neutron"] *= float(np.sqrt(strength))
    return ModelSpec.model_validate(d)



def fit_coordinates(model, parameterization):
    if parameterization=='fixed_ratios':
        return ['mass_GeV','strength'],[(10.,300.),(0.,100.)],[50.,0.]
    names=['mass_GeV']
    for t in model.terms:
        if t.proton==0 or t.neutron==0:
            raise ValueError('Independent-pn fit requires nonzero declared coefficient scales')
        names.extend([t.operator+'_proton_multiplier',t.operator+'_neutron_multiplier'])
    return names,[(10.,300.)]+[(-10.,10.)]*(2*len(model.terms)),[50.]+[0.]*(2*len(model.terms))


def parameter_model(model, x, parameterization):
    if parameterization=='fixed_ratios':return scaled_model(model,x[0],x[1])
    d=model.model_dump(mode='json');d['mass_GeV']=float(x[0])
    for i,t in enumerate(d['terms']):
        t['proton']*=float(x[1+2*i]);t['neutron']*=float(x[2+2*i])
    return ModelSpec.model_validate(d)


def optimize(model, dataset, config, run_dir, source_hash, attempt_id, backend=None):
    e,edges = np.array(dataset["true_grid_keV"]),np.array(dataset["edges_keV"])
    n,b = np.array(dataset["counts"]),np.array(dataset["background"])
    null,beta0 = profiled_nll(n,np.zeros_like(b),b,dataset["background_aux_observation"],dataset["background_aux_sigma"])
    samples = []
    names,bounds,initial=fit_coordinates(model,config.fit_parameterization)
    best = dict(nll=null,mass=50.,strength=0. if config.fit_parameterization=='fixed_ratios' else None,
                coordinates=initial,background_scale=beta0,signal=np.zeros_like(b).tolist())
    start = time.monotonic()
    journal = run_dir/"physics_calls.jsonl"
    prior_calls = read_jsonl(journal)
    for call_number, row in enumerate(prior_calls, 1):
        if type(row.get('call')) is not int or row['call'] != call_number or type(row.get('attempt_id')) is not int or row['attempt_id'] < 1:
            raise RuntimeError('Physics reservation journal has invalid call or attempt identity')
    total_calls = len(prior_calls)
    prior_model_calls = sum(c["attempt_id"]==attempt_id for c in prior_calls)
    available = min(config.evaluations_per_model-prior_model_calls,config.max_physics_calls-total_calls)
    prior_samples = [row for row in read_jsonl(run_dir/'parameter_evaluations.jsonl') if row.get('attempt_id') == attempt_id]
    restored_valid = 0
    seen_calls = set()
    for row in prior_samples:
        call_number = row.get('physics_call')
        if type(call_number) is not int or not 1 <= call_number <= total_calls or call_number in seen_calls:
            raise RuntimeError('Persisted parameter point has an invalid or duplicated reservation')
        reservation = prior_calls[call_number-1]
        if reservation['attempt_id'] != attempt_id or reservation.get('key') != row.get('cache_key'):
            raise RuntimeError('Persisted parameter point does not match its physics reservation')
        seen_calls.add(call_number)
        if row.get('status') != 'valid':
            if row.get('status') not in ('outside_validity', 'unreliable_nuclear_response') or row.get('nll') is not None:
                raise RuntimeError('Persisted rejected parameter point has an invalid status or likelihood')
            continue
        coordinates = row.get('coordinates')
        if not isinstance(coordinates, dict) or set(coordinates) != set(names):
            raise RuntimeError('Persisted parameter coordinates do not match the fit parameterization')
        x = [coordinates[name] for name in names]
        if any(type(value) not in (int, float) or not np.isfinite(value) or not lo <= value <= hi for value, (lo, hi) in zip(x, bounds)):
            raise RuntimeError('Persisted parameter coordinates are nonfinite or outside fit bounds')
        nll = row.get('nll')
        if type(nll) not in (int, float) or not np.isfinite(nll):
            raise RuntimeError('Persisted parameter point has a nonfinite likelihood')
        candidate = parameter_model(model, x, config.fit_parameterization)
        nr, _ = compile_model(candidate)
        expected_key = cache_key(nr.model_hash, list(map(float,x)), EVALUATOR_VERSION, dataset['dataset_hash'],
            RESPONSE_VERSION, digest(config.model_dump()), source_hash)
        if expected_key != row['cache_key']:
            raise RuntimeError('Persisted parameter point belongs to different model/data/config/source')
        restored_valid += 1
        if nll <= best['nll']:
            best.update(nll=nll, mass=float(x[0]), coordinates=list(map(float,x)),
                strength=float(x[1]) if config.fit_parameterization=='fixed_ratios' else None)
    kernel=response_matrix(e,edges,dataset["sigma_keV"])
    response_path=run_dir/"cache"/(digest(kernel.tolist())+".json")
    if response_path.exists():
        saved=json.loads(response_path.read_text())
        if saved["matrix_hash"]!=digest(saved["matrix"]) or saved["matrix_hash"]!=digest(kernel.tolist()):
            raise PhysicsError("numerical_failure","Response cache integrity failed")
        kernel=np.array(saved["matrix"])
    evaluations = 0
    final_artifact={}
    final_reliability={}
    cache = {}
    stop_reason = "optimizer_converged"

    def compute(x, final=False):
        nonlocal evaluations,best
        # Reserve one call for a fresh best-point evaluation.
        limit = available if final else max(0,available-1)
        if evaluations >= limit or time.monotonic()-start > config.model_timeout_seconds:
            raise BudgetReached()
        candidate = parameter_model(model,x,config.fit_parameterization)
        nr,matching = compile_model(candidate)
        key = cache_key(nr.model_hash, list(map(float,x)),EVALUATOR_VERSION,dataset["dataset_hash"],
                        RESPONSE_VERSION,digest(config.model_dump()),source_hash)
        if key in cache and not final:
            return cache[key]
        with journal.open("a") as f:
            f.write(json.dumps(dict(attempt_id=attempt_id,call=total_calls+evaluations+1,key=key,time=utc()))+"\n")
            f.flush()
            os.fsync(f.fileno())
        evaluations += 1
        try:
            evaluated=evaluate_fixed(candidate,dataset,backend,record_stages=final)
        except PhysicsError as exc:
            if final or exc.status not in ('outside_validity','unreliable_nuclear_response'):
                raise
            # Reject only this parameter point. Never turn an invalid nuclear
            # response into a physical zero rate or a fitted NLL.
            row=dict(attempt_id=attempt_id,mass_GeV=float(x[0]),strength=None,nll=None,
                coordinates=dict(zip(names,map(float,x))),model_hash=candidate.model_hash,
                status=exc.status,reason=str(exc),physics_call=total_calls+evaluations,
                cache_key=key,final_recheck=False)
            samples.append(row)
            with (run_dir/'parameter_evaluations.jsonl').open('a') as handle:
                handle.write(json.dumps(row)+'\n');handle.flush();os.fsync(handle.fileno())
            return 1e100  # optimizer-only sentinel, never saved as a likelihood

        s=np.asarray(evaluated['signal_by_bin'])
        nll,bscale=evaluated['nll'],evaluated['background_scale']
        if final:
            final_reliability.update(evaluated.get('nuclear_reliability',{}))
            path=run_dir/'evaluations'/f'{attempt_id:04d}-{evaluated["result_hash"]}.json'
            if path.exists():
                if json.loads(path.read_text())!=evaluated:raise ValueError('Immutable evaluation mismatch')
            else:write_json(path,evaluated,True)
            final_artifact.update(path=str(path.relative_to(run_dir)),result_hash=evaluated['result_hash'])
        row = dict(attempt_id=attempt_id,mass_GeV=float(x[0]),strength=float(x[1]) if config.fit_parameterization=="fixed_ratios" else None,
                   coordinates=dict(zip(names,map(float,x))),nll=nll,
                   background_scale=bscale,status="valid",physics_call=total_calls+evaluations,cache_key=key,final_recheck=final)
        samples.append(row)
        with (run_dir/"parameter_evaluations.jsonl").open("a") as f:
            f.write(json.dumps(row)+"\n")
            f.flush()
            os.fsync(f.fileno())
        if nll <= best["nll"] or final:
            best = dict(nll=nll,mass=float(x[0]),strength=float(x[1]) if config.fit_parameterization=="fixed_ratios" else None,
                        coordinates=list(map(float,x)),background_scale=bscale,signal=s.tolist())
        cache[key] = nll
        return nll

    if available < 1 or (available < 2 and not restored_valid):
        raise PhysicsError("budget_exhausted","Insufficient global physics calls for fit + recheck")
    converged = False
    try:
        compute(initial)
        opt = differential_evolution(compute,bounds,seed=config.seed+attempt_id,popsize=5,
            maxiter=max(1,(available-20)//(5*len(bounds))),polish=False,workers=1,tol=1e-4,atol=1e-6)
        local = minimize(compute,opt.x,method="L-BFGS-B",bounds=bounds,options={"maxiter":12,"maxfun":20})
        converged = bool(local.success and np.isfinite(local.fun) and abs(float(local.fun)-best["nll"])<1e-6)
        if not converged:stop_reason = "optimizer_finished_without_convergence"
    except BudgetReached:
        stop_reason = "budget_or_timeout"
    # Hard budget remains in force; completed requires independent reevaluation.
    try:
        compute(best["coordinates"],final=True)
    except BudgetReached:
        raise PhysicsError("budget_exhausted","Timeout or budget prevented final evaluator recheck")
    best_model = parameter_model(model,best["coordinates"],config.fit_parameterization)
    nr,matching = compile_model(best_model)
    all_samples = prior_samples + samples
    return dict(evaluator_artifact=final_artifact,nuclear_reliability=final_reliability,nll_best=best["nll"],nll_background=null,delta_logL_vs_background=null-best["nll"],
        best_parameters={**dict(zip(names,best["coordinates"])),"background_scale":best["background_scale"]},
        fit_parameterization=config.fit_parameterization,parameter_bounds=dict(zip(names,bounds)),
        best_model=best_model.model_dump(mode="json"),nr_hash=nr.model_hash,matching_best=matching,
        signal_by_bin=best["signal"],background_by_bin=(b*best["background_scale"]).tolist(),
        signal_total=float(sum(best["signal"])),parameter_samples=all_samples,physics_calls=prior_model_calls+evaluations,
        physics_calls_this_invocation=evaluations,
        resume_state=dict(prior_reserved_calls=prior_model_calls, restored_valid_points=restored_valid,
            optimizer_state_restored=False, policy='restart optimizer; preserve prior best and all charged calls'),
        invalid_parameter_points=sum(row.get('status') not in (None,'valid') for row in all_samples),
        parameter_domain_coverage='restricted_by_invalid_points' if any(row.get('status') not in (None,'valid') for row in all_samples) else 'no_invalid_points_encountered_not_exhaustive',
        parameter_count=len(names)+1,complexity=len(model.terms),converged=converged,stop_reason=stop_reason,
        boundary_diagnostics={"mass_near_boundary":min(abs(best["mass"]-10),abs(best["mass"]-300))<.1,
            "signal_at_zero":sum(best["signal"])<1e-10,
            "signal_at_upper_bound":best["strength"]>99.99 if best["strength"] is not None else None,
            "coordinates_near_boundary":[name for name,value,(lo,hi) in zip(names,best["coordinates"],bounds) if min(abs(value-lo),abs(value-hi))<1e-4*(hi-lo)],
            "mass_identifiable":None,"note":"Mass unidentifiable at zero signal; no Hessian/coverage claim"},
        global_pvalue=None,uv_hash=None,elapsed_seconds=time.monotonic()-start)


def build_graph(store, config, dataset, run_dir, source_hash, backend=None):
    def node(name, fn):
        def wrapped(state):
            a = dict(state["attempt"])
            a["stages"] = [*a.get("stages",[]),name]
            state = {**state,"attempt":a}
            if a.get("status") in ("pending","completed") or name in ("score_and_record","reflect","update_memory","checkpoint"):
                try:
                    state = fn(state)
                except PhysicsError as exc:
                    state["attempt"].update(status=exc.status,reason=str(exc))
                except (ValueError,ArithmeticError) as exc:
                    state["attempt"].update(status="invalid_schema" if name=="validate_schema_and_grammar" else "numerical_failure",reason=str(exc))
            return state
        return wrapped

    def memory(s):
        s["memory"]={"completed":[r["model_hash"] for r in store.records() if r["status"]=="completed"],
                     "attempts":len(store.records()),"mode":"cold_start","source":"current run SQLite only"}
        return s
    def schema(s):
        m=ModelSpec.model_validate(s["model"])
        s["model"]=m.model_dump(mode="json")
        return s
    def canonical(s):
        m=ModelSpec.model_validate(s["model"])
        s["attempt"].update(model_hash=m.model_hash,structure_hash=m.structure_hash,model=m.model_dump(mode="json"))
        if any(r.get("model_hash")==m.model_hash for r in store.records()):
            raise PhysicsError("duplicate","Duplicate exact proposal; never counted as new theory")
        return s
    def physics(s):
        validate_physics(ModelSpec.model_validate(s["model"]))
        return s
    def matching(s):
        nr,a=compile_model(ModelSpec.model_validate(s["model"]))
        s["attempt"].update(matching=a,nr_hash=nr.model_hash)
        return s
    def response(s):
        k=response_matrix(dataset["true_grid_keV"],dataset["edges_keV"],dataset["sigma_keV"])
        khash=digest(k.tolist())
        path=run_dir/"cache"/(khash+".json")
        if not path.exists():
            write_json(path,{"matrix":k.tolist(),"matrix_hash":khash,"response_version":RESPONSE_VERSION,
                "dataset_hash":dataset["dataset_hash"],"source_hash":source_hash},True)
        s["attempt"].update(response_hash=khash,response_version=RESPONSE_VERSION)
        return s
    def fit(s):
        result=optimize(ModelSpec.model_validate(s["model"]),dataset,config,run_dir,source_hash,s["attempt"]["attempt_id"],backend)
        s["attempt"].update(result,status="completed")
        return s
    def constraints(s):
        s["attempt"]["constraints"]=evaluate(ModelSpec.model_validate(s["attempt"]["best_model"]))
        s["attempt"]["constraint_status"]="incomplete_coverage"
        return s
    def record(s):
        s["attempt"]["finished_at"]=utc()
        # Score only comparable same-run likelihoods; search score is not significance.
        s["attempt"]["agent_reward"]=s["attempt"].get("delta_logL_vs_background")
        return s
    def reflect(s):
        s["attempt"]["reflection"]={"method":"deterministic facts; no LLM call",
            "fact":s["attempt"]["status"],"proposal_strategy":"finite grammar without replacement; no learned guidance"}
        return s
    def update(s):
        s["memory"]["last_status"]=s["attempt"]["status"]
        s["attempt"]["memory_after"]=s["memory"]
        return s
    def checkpoint(s):
        store.commit(s["attempt"])
        write_json(run_dir/"checkpoint.json",{"next_attempt":s["attempt"]["attempt_id"]+1,"config_hash":digest(config.model_dump()),"time":utc()})
        return s
    graph=StateGraph(State)
    actions=[("load_current_run_memory",memory),("validate_schema_and_grammar",schema),
             ("canonicalize_and_deduplicate",canonical),("validate_physics",physics),
             ("compile_amplitude_and_matching",matching),("build_response_cache",response),
             ("optimize_parameters",fit),("evaluate_applicable_constraints",constraints),
             ("score_and_record",record),("reflect",reflect),("update_memory",update),("checkpoint",checkpoint)]
    prev=START
    for name,fn in actions:
        graph.add_node(name,node(name,fn));graph.add_edge(prev,name);prev=name
    graph.add_edge(prev,END)
    return graph.compile()


def csv_file(path, rows, fields):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore")
        w.writeheader();w.writerows(rows)


def report(run_dir):
    run_dir=Path(run_dir).resolve()
    manifest=json.loads((run_dir/"run_manifest.json").read_text())
    # Reporting recomputes the background baseline. Validate its numerical
    # context before opening SQLite or replacing any historical report files.
    current_context = dict(source_hash=source_fingerprint(run_dir.parents[2]),
        evaluator_version=EVALUATOR_VERSION, likelihood_version=LIKELIHOOD_VERSION)
    changed = [name for name, value in current_context.items() if manifest.get(name) != value]
    if changed:
        raise ValueError('Cannot regenerate report with changed '+', '.join(changed)+
            '; existing artifacts are preserved. Read the saved reports or use the original snapshot environment.')
    dataset=json.loads((run_dir/"dataset.json").read_text())
    validate_dataset(dataset)
    if dataset['dataset_hash']!=manifest['dataset_hash']:
        raise ValueError('Report dataset differs from run manifest')
    samples=read_jsonl(run_dir/'parameter_evaluations.jsonl')
    store=Store(run_dir)
    try:
        store.recover();records=store.records()
    finally:store.close()
    done=sorted([r for r in records if r["status"]=="completed"],key=lambda r:r["nll_best"])
    # Explicit background baseline in every ranking. Matched equivalents retained with hashes.
    n,b=np.array(dataset["counts"]),np.array(dataset["background"])
    bnull,_=profiled_nll(n,np.zeros_like(b),b,dataset["background_aux_observation"],dataset["background_aux_sigma"])
    baseline=dict(attempt_id="background",model_hash="background_only",structure_hash="background_only",nr_hash="background_only",
                  nll_best=bnull,delta_logL_vs_background=0.,complexity=0,parameter_count=1,constraint_status="background_baseline",
                  inference_tier="synthetic_test",dataset_hash=dataset["dataset_hash"])
    csv_file(run_dir/"model_ranking.csv",sorted([baseline]+done,key=lambda r:r["nll_best"]),
             ["attempt_id","model_hash","structure_hash","nr_hash","nll_best","delta_logL_vs_background","parameter_count","complexity","constraint_status","inference_tier","dataset_hash","invalid_parameter_points","parameter_domain_coverage"])
    journal=run_dir/"parameter_evaluations.jsonl"
    samples=read_jsonl(journal)
    csv_file(run_dir/"parameter_samples.csv",samples,["attempt_id","physics_call","mass_GeV","strength","background_scale","coordinates","nll","status","reason","final_recheck","cache_key"])
    csv_file(run_dir/"rejection_summary.csv",[r for r in records if r["status"]!="completed"],["attempt_id","status","reason","model_hash"])
    csv_file(run_dir/"constraint_coverage.csv",[dict(attempt_id=r["attempt_id"],**c) for r in done for c in r["constraints"]],["attempt_id","name","status","scope","source","assumptions"])
    os.environ.setdefault("MPLCONFIGDIR",str(run_dir/".mplconfig"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    centers=(np.array(dataset["edges_keV"])[1:]+np.array(dataset["edges_keV"])[:-1])/2
    fig,ax=plt.subplots(figsize=(8,4.8))
    ax.errorbar(centers,n,yerr=np.sqrt(n),fmt="o",label="Synthetic observations")
    ax.step(centers,b,where="mid",label="Generating background")
    if done:
        best=done[0]
        ax.step(centers,np.array(best["signal_by_bin"])+best["background_by_bin"],where="mid",label="Best finite-budget fit")
    ax.set(xlabel="Synthetic observed energy [keV]",ylabel="Counts / 2 keV bin",
           title="SYNTHETIC TEST — not LZ data\n"+dataset["dataset_hash"][:12])
    ax.legend();fig.tight_layout();fig.savefig(run_dir/"diagnostic.png",dpi=150);plt.close(fig)
    text=(f"# Run {run_dir.name}\n\nTier: **synthetic_test**. Source: project-generated data, not LZ.\n\n"
          f"Requested {manifest['requested']}; available grammar {manifest['available_proposals']}; committed {len(records)}; completed {len(done)}; other {len(records)-len(done)}.\n\n"
          f"Physical calls (including reserved/crashed calls): {manifest.get('physics_calls',0)}. Evaluated parameter samples: {len(samples)}.\n\n"
          "Ranking includes background-only. Coupling values and transition branches are not new operator structures. See each attempt for fixed-ratio or independent-pn parameterization and bounds. SS and O1 have equivalent leading-NR predictions.\n\n"
          "Optimization is finite-budget; convergence is recorded per attempt and no global optimum is certified. Invalid nuclear-response/validity points are explicitly recorded with null NLL and excluded; inspect parameter_domain_coverage before interpretation. Missing external constraints are not pass.\n\n"
          "No LZ fit, exclusion, discovery significance, unique UV identification, relic prediction, or calibrated coverage is supported. Global p-value is null.\n\n"
          "See toys.json for fixed-template background and injection smoke experiments; these do not calibrate the complete search.\n")
    (run_dir/"run_report.md").write_text(text)
    return {"run_dir":str(run_dir),"attempts":len(records),"completed":len(done),"parameter_evaluations":len(samples)}


def run(root, config, resume=None):
    root=Path(root).resolve()
    if config.inference_tier!="synthetic_test":
        raise PhysicsError("missing_data","LZ HEPData payload, background PDFs, response and sample linkage not validated")
    source_hash=source_fingerprint(root)
    gate=root/"logs"/"validation_summary.json"
    if not gate.exists():
        raise ValueError("Run validate first; validation gate is missing")
    validation=json.loads(gate.read_text())
    if validation.get("status")!="passed" or validation.get("source_hash")!=source_hash:
        raise ValueError("Validation gate stale or failed; rerun validate after source changes")
    run_id=resume or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    if Path(run_id).name!=run_id or run_id in (".",".."):
        raise ValueError("run-id must be a single directory name")
    run_dir=root/"runs"/"synthetic_test"/run_id
    if resume and not run_dir.exists():
        raise ValueError("Unknown run-id")
    run_dir.mkdir(parents=True,exist_ok=bool(resume))
    with run_lock(run_dir):
        backend=None
        if config.nuclear_backend=='wimpydd_archive':
            from .nuclear_backend import prepare_archive
            backend=prepare_archive(root,np.linspace(.05,38,512),config.target)
        if resume:
            manifest=json.loads((run_dir/"run_manifest.json").read_text())
            if manifest["config_hash"]!=digest(config.model_dump()) or manifest["source_hash"]!=source_hash:
                raise ValueError("Cannot resume with changed code/config; create a new run")
            dataset=json.loads((run_dir/"dataset.json").read_text())
            d=dict(dataset);h=d.pop("dataset_hash")
            if digest(d)!=h or manifest["dataset_hash"]!=h:
                raise ValueError("Dataset hash mismatch")
        else:
            dataset=synthetic_dataset(config.seed,config.exposure_kg_day,config.injection_scale,backend,config.analysis_id)
            write_json(run_dir/"dataset.json",dataset,True)
            dependencies={d.metadata['Name']:d.version for d in importlib.metadata.distributions()}
            manifest=dict(run_id=run_id,created_at=utc(),config=config.model_dump(),config_hash=digest(config.model_dump()),
                source_hash=source_hash,dataset_hash=dataset["dataset_hash"],analysis_id=config.analysis_id,
                inference_tier=config.inference_tier,evaluator_version=EVALUATOR_VERSION,likelihood_version=LIKELIHOOD_VERSION,
                dependencies=dependencies,python=platform.python_version(),git_commit=None,
                requested=config.max_proposals,available_proposals=len(proposals(config.seed,config.grammar)),status="running",
                llm_calls=0,api_cost_usd=0,proposal_provider=config.proposal_provider,global_pvalue=None,
                nuclear_backend=config.nuclear_backend,target=config.target,nuclear_response_hash=backend.response_hash if backend else None,
                synthetic_generation_rate_calls=1,toy_template_rate_calls=0)
            write_json(run_dir/"run_manifest.json",manifest)
            (run_dir/"validation_report.md").write_text((root/"logs"/"validation_report.md").read_text())
        snapshot_sources(root,run_dir)
        # Do not enter the graph with a torn journal: its reserved-call cost is
        # ambiguous, and treating the parse failure as a model rejection hides it.
        for name in ('physics_calls.jsonl','parameter_evaluations.jsonl','started_attempts.jsonl'):
            read_jsonl(run_dir/name)
        store=Store(run_dir)
        try:
            store.recover()
        except BaseException:
            store.close()
            raise
        graph=build_graph(store,config,dataset,run_dir,source_hash,backend)
        done_ids={r["attempt_id"] for r in store.records()}
        try:
            for i,m in enumerate(proposals(config.seed,config.grammar)[:config.max_proposals],1):
                if i in done_ids:
                    continue
                a=dict(attempt_id=i,status="pending",started_at=utc(),stages=["load_run_state","propose_model"],
                       inference_tier=config.inference_tier,analysis_id=config.analysis_id,dataset_hash=dataset["dataset_hash"],
                       evaluator_version=EVALUATOR_VERSION,seed=config.seed+i)
                with (run_dir/"started_attempts.jsonl").open("a") as f:
                    f.write(json.dumps({"attempt_id":i,"started_at":a["started_at"],"model_hash":m.model_hash})+"\n")
                    f.flush();os.fsync(f.fileno())
                with tracing_context(enabled=False):
                    graph.invoke(dict(model=m.model_dump(mode="json"),attempt=a),config={"recursion_limit":30})
                print(json.dumps({"attempt":i,"status":store.records()[-1]["status"]}),flush=True)
            manifest["status"]="search_completed_postprocessing_pending"
        except BaseException:
            manifest["status"]="interrupted"
            raise
        finally:
            records=store.records();store.close()
            journal=run_dir/"physics_calls.jsonl"
            manifest.update(updated_at=utc(),committed=len(records),completed=sum(r["status"]=="completed" for r in records),
                physics_calls=len(read_jsonl(journal)))
            starts=run_dir/"started_attempts.jsonl"
            manifest["started"]=len({s["attempt_id"] for s in read_jsonl(starts)})
            manifest["unsupported"]=sum(r["status"]=="unsupported_matching" for r in records)
            manifest["rejected"]=sum(r["status"] not in ("completed","unsupported_matching") for r in records)
            write_json(run_dir/"run_manifest.json",manifest)
        try:
            toyfile=run_dir/"toys.json"
            if not toyfile.exists():
                from .schemas import Term
                nr=ModelSpec(terms=(Term(operator="O1",proton=1e-9,neutron=1e-9),))
                e=np.array(dataset["true_grid_keV"])
                if backend:
                    nr=ModelSpec.model_validate({**nr.model_dump(),"applicability":"archived_one_body_elastic_low_energy"})
                rate=backend.rate(e,nr) if backend else recoil_rate(e,nr)
                s=convolve(e,rate,dataset["edges_keV"],config.exposure_kg_day)
                manifest["toy_template_rate_calls"]=1
                write_json(run_dir/"run_manifest.json",manifest)
                write_json(toyfile,smoke_toys(np.array(dataset["background"]),s,np.array(dataset["counts"]),config.seed+1000,config.toys),True)
            outcome=report(run_dir)
            manifest["status"]="completed_budgeted_run" if config.max_proposals<=len(proposals(config.seed,config.grammar)) else "grammar_exhausted"
            write_json(run_dir/"run_manifest.json",manifest)
            return outcome
        except BaseException:
            manifest["status"]="postprocessing_failed"
            write_json(run_dir/"run_manifest.json",manifest)
            raise


def snapshot_sources(root,run_dir):
    """Immutable source/config/validation snapshot, vendor archive referenced by hash."""
    import zipfile
    import hashlib
    path=run_dir/'source_snapshot.zip'
    manifest_path=run_dir/'source_snapshot_manifest.json'
    if path.exists():
        try:
            manifest=json.loads(manifest_path.read_text())
            if manifest['source_hash'] != source_fingerprint(root) or manifest['zip_sha256'] != hashlib.sha256(path.read_bytes()).hexdigest():
                raise ValueError('Snapshot source or ZIP hash mismatch')
            with zipfile.ZipFile(path) as archive:
                if archive.testzip() is not None or set(archive.namelist()) != set(manifest['files']) or len(archive.namelist()) != len(manifest['files']):
                    raise ValueError('Snapshot member list or CRC mismatch')
                for name, expected in manifest['files'].items():
                    if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                        raise ValueError('Snapshot member hash mismatch: '+name)
        except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:
            raise RuntimeError(f'Source snapshot integrity failure: {exc}; preserve existing artifacts') from exc
        return
    if manifest_path.exists():
        raise RuntimeError('Source snapshot integrity failure: manifest exists without ZIP')
    files=sorted(set(list((root/'src').rglob('*.py'))+list((root/'tests').rglob('*.py'))
        +list((root/'configs').rglob('*.yaml'))+list((root/'configs').rglob('*.json'))
        +[p for p in (root/'pyproject.toml',root/'requirements.lock',root/'requirements-wimpydd.lock',
                       root/'logs/validation_summary.json',root/'vendor/wimpydd-1.6.2/manifest.json') if p.exists()]))
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(p,str(p.relative_to(root)))
    write_json(manifest_path,dict(
        source_hash=source_fingerprint(root),zip_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}),True)

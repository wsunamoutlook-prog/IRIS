"""Budgeted differential evolution for the existing LZ surrogate likelihood.

Search policy changes; the round12 rate and likelihood do not. Discrete model
hypotheses and response/halo assumptions stay outside the continuous optimizer.
"""
from pathlib import Path
from typing import Literal
import csv
import hashlib
import json
import math
import os
import shutil

import numpy as np
import scipy
from pydantic import Field, model_validator
from scipy.optimize import differential_evolution

from .lz_recast import (RECAST_VERSION, EventAssumptions, GF_GEV_MINUS2,
    Z_RATIO, XenonPublishedCurve, maximum_splitting, gaussian_window_probability,
    TONNE_YEAR_KG_DAY, o1_research_rate, observation_backend, solar_higgsino_constraint)
from .physics import MN_GEV, GEV2_CM2, reduced_mass, recoil_endpoints, XE_NUCLEAR_GEV, C_KMS
from .schemas import Halo, Strict, digest
from .storage import write_json

SEARCH_VERSION = "lz-differential-evolution-1.1.0"
DE_EVALUATOR_VERSION = "lz-endpoint-gauss-recast-1.0.0"
ModelName = Literal["free_isoscalar", "free_Z_ratio", "free_pn_angle", "fixed_higgsino_1080"]


class DEConfig(Strict):
    analysis_id: str = "LZ-one-candidate-DE-round13"
    inference_tier: Literal["approximate_recast"] = "approximate_recast"
    models: tuple[ModelName, ...] = ("free_isoscalar", "free_Z_ratio", "fixed_higgsino_1080")
    mass_bounds_GeV: tuple[float, float] = (50., 10000.)
    splitting_bounds_keV: tuple[float, float] = (0., 600.)
    coupling_norm_bounds_GeV_minus2: tuple[float, float] = (1e-12, 1e-3)
    halo: Halo = Halo()
    observation: EventAssumptions = EventAssumptions(
        gaussian_sigma_keV=(32.526911934581186,), constant_acceptances=(.5,))
    seeds: tuple[int, ...] = (1701, 2903)
    maxiter: int = Field(default=45, ge=1, le=200)
    popsize: int = Field(default=6, ge=5, le=30)
    objective_population_atol: float = Field(default=1e-4, ge=1e-8, le=.01)
    max_forward_calls: int = Field(default=6000, ge=1, le=20000)
    integration_relative_tolerance: Literal[0.01] = .01
    integration_nll_tolerance: Literal[0.003] = .003
    restart_nll_tolerance: Literal[0.01] = .01
    baseline_dirs: tuple[str, ...] = (
        "benchmarks/lz_round12_event_recast_20260917",
        "benchmarks/lz_round12_thermal_refinement_20260917")
    polish: Literal[False] = False
    workers: Literal[1] = 1
    api_budget_usd: Literal[0] = 0
    toys: Literal[0] = 0

    @model_validator(mode="after")
    def scope(self):
        if not self.models or len(set(self.models)) != len(self.models):
            raise ValueError("Choose distinct model hypotheses")
        if not 1 <= len(self.seeds) <= 4 or len(set(self.seeds)) != len(self.seeds):
            raise ValueError("Choose one to four distinct restart seeds")
        if any(s < 0 or s > 2**32-1 for s in self.seeds):
            raise ValueError("Seed outside uint32 range")
        for bounds,lo,hi in [(self.mass_bounds_GeV,10,10000),(self.splitting_bounds_keV,0,600)]:
            if not all(math.isfinite(x) for x in bounds) or not lo <= bounds[0] < bounds[1] <= hi:
                raise ValueError("Bounds must be ordered and inside the existing research domain")
        lo,hi=self.coupling_norm_bounds_GeV_minus2
        if not (math.isfinite(lo) and math.isfinite(hi) and 0 < lo < hi <= 1):
            raise ValueError("Declare positive finite coupling-norm search bounds <=1 GeV^-2; these are not physical exclusions")
        if self.halo.vesc_kms + self.halo.vlab_kms > 850:
            raise ValueError("Research halo maximum speed is850km/s")
        if len(self.observation.gaussian_sigma_keV) != 1 or len(self.observation.constant_acceptances) != 1:
            raise ValueError("Use one response scenario per DE run; do not optimize assumed detector scenarios")
        if len(self.baseline_dirs) > 4 or len(set(self.baseline_dirs)) != len(self.baseline_dirs):
            raise ValueError("At most four distinct baseline directories")
        # Two grids per evaluation, one baseline point per model, and one final
        # independent finer-grid call per restart. Refinement retries share the cap.
        nominal = (2 * len(self.seeds) * sum((self.maxiter+1)*max(5,self.popsize*dimensions(m)) for m in self.models)
                   + 2*len(self.models) + len(self.models)*len(self.seeds))
        if nominal > self.max_forward_calls:
            raise ValueError(f"Nominal DE and validation budget {nominal} exceeds max_forward_calls")
        return self


def dimensions(model):
    return 1 if model == "fixed_higgsino_1080" else 3 if model == "free_pn_angle" else 2


def bounds_for(model, cfg):
    if model == "fixed_higgsino_1080":
        return [cfg.splitting_bounds_keV]
    bounds = [tuple(math.log10(x) for x in cfg.mass_bounds_GeV), cfg.splitting_bounds_keV]
    if model == "free_pn_angle":
        bounds.append((-math.pi/2, math.pi/2))
    return bounds


def decode(model, x):
    if len(x) != dimensions(model) or not np.isfinite(x).all():
        raise ValueError("Invalid DE coordinate vector")
    if model == "fixed_higgsino_1080":
        cn = GF_GEV_MINUS2/math.sqrt(2)
        return 1080., float(x[0]), Z_RATIO*cn, cn, False
    mass, delta = 10**float(x[0]), float(x[1])
    if model == "free_pn_angle":
        # Common sign is unobservable for a single real O1 amplitude.
        cp,cn = 1e-7*math.sin(float(x[2])), 1e-7*math.cos(float(x[2]))
    else:
        cn=1e-7; cp=cn*(1 if model == "free_isoscalar" else Z_RATIO)
    return mass, delta, cp, cn, True


def quadrature_grid(mass, delta, halo, order, extra_edges=()):
    """Positive Gauss weights with every isotope's halo kinematic breaks.

    Rates vanish outside the union of exact maximum-speed recoil intervals.
    The vesc-vlab eta branch change is included too. This resolves intervals
    narrower than any fixed energy grid without clipping the response.
    """
    outer=[recoil_endpoints(mass,ma,(halo.vesc_kms+halo.vlab_kms)/C_KMS,delta)
           for ma in XE_NUCLEAR_GEV]
    outer=[pair for pair in outer if pair is not None and pair[1]>pair[0]]
    if not outer:raise NumericalEvaluationFailure('No quadrature support')
    low=min(p[0] for p in outer);high=max(p[1] for p in outer)
    breaks=[low,high,*np.arange(low,high,5.)]
    # New experiment adapters can align the same validated quadrature with
    # response bins. The historical LZ-only call has no additional breaks.
    breaks.extend(float(v) for v in extra_edges if low < v < high)
    breaks.extend(v for pair in outer for v in pair)
    for ma in XE_NUCLEAR_GEV:
        pair=recoil_endpoints(mass,ma,(halo.vesc_kms-halo.vlab_kms)/C_KMS,delta)
        if pair is not None:breaks.extend(v for v in pair if low < v < high)
    breaks=np.unique(breaks)
    center=(breaks[1:]+breaks[:-1])/2;half=(breaks[1:]-breaks[:-1])/2
    nodes,weights=np.polynomial.legendre.leggauss(order)
    return (center[:,None]+half[:,None]*nodes).ravel(),(half[:,None]*weights).ravel()


class ForwardBudgetReached(RuntimeError):
    pass


class NumericalEvaluationFailure(RuntimeError):
    pass


class Journal:
    def __init__(self, path):
        self.path=Path(path)
        self.path.touch(exist_ok=False)

    def append(self, payload, durable=False):
        with self.path.open("a") as f:
            f.write(json.dumps(payload,allow_nan=False,sort_keys=True)+"\n")
            f.flush()
            if durable:os.fsync(f.fileno())


class ForwardBudget:
    def __init__(self, limit, journal):
        self.limit=limit; self.used=0; self.journal=journal

    def reserve(self, **metadata):
        if self.used >= self.limit:
            raise ForwardBudgetReached("Hard forward-call cap reached; no call was made")
        self.used+=1
        # Charge before invoking physics; interrupted reservations remain spent.
        self.journal.append(dict(call_id=self.used,status="reserved",**metadata),durable=True)
        return self.used


class DEObjective:
    def __init__(self, model, cfg, budget, journal, rate_function=o1_research_rate):
        self.model=model; self.cfg=cfg; self.budget=budget; self.journal=journal
        self.rate_function=rate_function; self.backend=observation_backend(cfg.observation)
        self.cache={}; self.evaluations=0; self.cache_hits=0; self.failures=0
        self.context="initial"; self.best=None

    def moments(self, x, order, purpose):
        mass,delta,cp,cn,_=decode(self.model,x)
        call_id=self.budget.reserve(model=self.model,context=self.context,x=[float(v) for v in x],
                                    quadrature_order=order,purpose=purpose)
        try:
            en,weights=quadrature_grid(mass,delta,self.cfg.halo,order)
            rate=self.rate_function(en,mass,delta,cp,cn,self.cfg.halo)
            if not np.isfinite(rate).all() or np.any(rate < 0):
                raise ArithmeticError('Invalid rate; do not clip or take absolute values')
            obs=self.cfg.observation;sigma=obs.gaussian_sigma_keV[0]
            factor=obs.exposure_tonne_year*TONNE_YEAR_KG_DAY*obs.constant_acceptances[0]
            n=factor*np.dot(weights*rate,gaussian_window_probability(en,obs.roi_low_keV,obs.roi_high_keV,sigma))
            intensity=factor*np.dot(weights*rate,np.exp(-.5*((obs.energy_keV-en)/sigma)**2)/(math.sqrt(2*math.pi)*sigma))
            if not np.isfinite([n,intensity]).all() or min(n,intensity)<0:
                raise ArithmeticError('Invalid weighted observation integral')
            values=float(n),float(intensity)
        except Exception as exc:
            self.budget.journal.append(dict(call_id=call_id,status="failed",error=type(exc).__name__,message=str(exc)))
            raise
        self.budget.journal.append(dict(call_id=call_id,status="completed",expected_reference=values[0],intensity_reference=values[1]))
        return values

    def pack(self, x, moments, order):
        mass,delta,cp,cn,free=decode(self.model,x)
        n,intensity=moments
        if n<=0 or intensity<=0:
            raise NumericalEvaluationFailure("Positive kinematic support but no finite resolved likelihood")
        if free:
            reference_norm=math.hypot(cp,cn)
            lower,upper=[2*math.log(g/reference_norm) for g in self.cfg.coupling_norm_bounds_GeV_minus2]
            log_strength=min(max(-math.log(n),lower),upper)
        else:log_strength=0.
        strength=math.exp(log_strength);scale=math.exp(log_strength/2)
        nll=strength*n-log_strength-math.log(intensity)
        if not np.isfinite([strength,nll]).all():raise NumericalEvaluationFailure('Nonfinite profiled likelihood')
        norm=math.hypot(cp,cn)*scale
        lower,upper=self.cfg.coupling_norm_bounds_GeV_minus2
        return dict(x=[float(v) for v in x],mass_GeV=mass,splitting_keV=delta,
                    cp_GeV_minus2=cp*scale,cn_GeV_minus2=cn*scale,
                    sigma_n_reference_cm2=float(reduced_mass(mass,MN_GEV)**2*(cn*scale)**2/np.pi*GEV2_CM2),
                    free_normalization=free,profiled_strength=strength,expected_events=strength*n,
                    coupling_norm_GeV_minus2=norm,
                    coupling_at_search_bound=bool(free and (norm<=lower*(1+1e-6) or norm>=upper*(1-1e-6))),
                    reference_expected_events=n,reference_intensity_per_keV=intensity,
                    nll=nll,shape_nll=math.log(n)-math.log(intensity),quadrature_order=order)

    def agree(self, first, second):
        # No absolute floor: a freely rescaled tiny spectrum can still matter.
        ns=[first['reference_expected_events'],first['reference_intensity_per_keV']]
        nf=[second['reference_expected_events'],second['reference_intensity_per_keV']]
        relative=[abs(a/b-1) for a,b in zip(ns,nf)]
        return (all(e <= self.cfg.integration_relative_tolerance for e in relative)
                and abs(first['nll']-second['nll']) <= self.cfg.integration_nll_tolerance),relative

    def __call__(self, x):
        x=np.asarray(x,dtype=float);self.evaluations+=1
        attempt=dict(evaluation=self.evaluations,model=self.model,context=self.context,x=x.tolist())
        self.journal.append(dict(attempt,status="started"),durable=True)
        key=tuple(v.hex() for v in x)
        if key in self.cache:
            self.cache_hits+=1;record=self.cache[key]
            self.journal.append(dict(attempt,status="cache_hit",cached_status=record['status'],nll=record.get('nll')))
            return record['nll'] if record.get('nll') is not None else math.inf
        mass,delta,*_=decode(self.model,x)
        if delta >= maximum_splitting(mass,self.cfg.halo):
            record=dict(status="kinematically_inaccessible",nll=None)
            self.cache[key]=record
            self.journal.append(dict(attempt,**record))
            return math.inf
        try:
            coarse=self.pack(x,self.moments(x,8,"optimization_order8"),8)
            fine=self.pack(x,self.moments(x,16,"optimization_order16"),16)
            agreed,errors=self.agree(coarse,fine)
            refinements=0
            if not agreed:
                smaller=self.pack(x,self.moments(x,32,"resolution_retry"),32)
                agreed,errors=self.agree(fine,smaller);fine=smaller;refinements=1
            if not agreed:
                raise NumericalEvaluationFailure("Coarse/fine likelihood disagreement after resolution retry")
            record=dict(status="evaluated",**fine,relative_integration_errors=errors,resolution_retries=refinements)
            self.cache[key]=record
            if self.best is None or record['nll']<self.best['nll']:
                self.best=record
            self.journal.append(dict(attempt,**record))
            return record['nll']
        except ForwardBudgetReached:
            self.journal.append(dict(attempt,status="budget_exhausted"));raise
        except (ArithmeticError,ValueError,NumericalEvaluationFailure) as exc:
            self.failures+=1
            self.journal.append(dict(attempt,status="numerical_failure",error=str(exc)))
            # A numerical failure aborts this fit; it is never converted into
            # a physical exclusion or quietly given an optimizer penalty.
            raise NumericalEvaluationFailure(str(exc)) from exc

    def verify_best(self, x):
        cached=self.cache[tuple(float(v).hex() for v in x)]
        if cached['status'] != 'evaluated':
            raise NumericalEvaluationFailure("Optimizer has no finite evaluated solution")
        order=cached['quadrature_order']*2
        finer=self.pack(x,self.moments(x,order,"final_higher_order_verification"),order)
        valid,errors=self.agree(cached,finer)
        return dict(status="passed" if valid else "failed",nll_difference=finer['nll']-cached['nll'],
                    relative_integration_errors=errors,verified_prediction=finer)


def select_baselines(root, cfg):
    choices={};sources=[]
    for name in cfg.baseline_dirs:
        directory=Path(root)/name
        summary=json.loads((directory/'summary.json').read_text())
        prior=json.loads((directory/'config.json').read_text())
        if summary['evaluator_version'] != RECAST_VERSION or summary['inference_tier'] != cfg.inference_tier:
            raise ValueError("Baseline evaluator/tier mismatch")
        obs=EventAssumptions.model_validate(prior['observation'])
        for key in ('backend','energy_keV','exposure_tonne_year','roi_low_keV','roi_high_keV'):
            if getattr(obs,key) != getattr(cfg.observation,key):
                raise ValueError("Baseline observation definition mismatch")
        sources.append(dict(directory=str(directory.resolve()),**{
            name+'_sha256':hashlib.sha256((directory/name).read_bytes()).hexdigest()
            for name in ('grid.csv','summary.json','config.json')}))
        for r in csv.DictReader((directory/'grid.csv').open()):
            if not r['conditional_nll'] or r['status'] != 'evaluated':continue
            if Halo.model_validate(prior['halos'][int(r['halo_index'])]) != cfg.halo:continue
            if (float(r['sigma_keV']) != cfg.observation.gaussian_sigma_keV[0]
                or float(r['assumed_acceptance']) != cfg.observation.constant_acceptances[0]):continue
            if r['family']=='fixed_thermal_higgsino':
                model='fixed_higgsino_1080';x=[float(r['splitting_keV'])]
            else:
                ratio=float(r['cp_over_cn'])
                model='free_isoscalar' if ratio==1. else 'free_Z_ratio' if ratio==Z_RATIO else None
                x=[math.log10(float(r['mass_GeV'])),float(r['splitting_keV'])]
                norm=abs(float(r['fitted_cn_GeV_minus2']))*math.hypot(1.,ratio)
                if not cfg.coupling_norm_bounds_GeV_minus2[0] <= norm <= cfg.coupling_norm_bounds_GeV_minus2[1]:continue
            if model not in cfg.models:continue
            if not all(lo <= v <= hi for v,(lo,hi) in zip(x,bounds_for(model,cfg))):continue
            item=dict(x=x,nll=float(r['conditional_nll']),point_id=r['point_id'],directory=str(directory.resolve()))
            if model not in choices or item['nll']<choices[model]['nll']:
                choices[model]=item
    return choices,sources


def constraint_records(model, prediction, cfg, xenon):
    cp,cn=prediction['cp_GeV_minus2'],prediction['cn_GeV_minus2']
    family='fixed_thermal_higgsino' if model=='fixed_higgsino_1080' else 'phenomenological_O1'
    # Only the exactly specified isoscalar branch receives that published curve.
    ratio=1. if model=='free_isoscalar' else (cp/cn if cn else None)
    rows=[solar_higgsino_constraint(family,prediction['mass_GeV'],prediction['splitting_keV'],cfg.halo),
          xenon.evaluate(prediction['mass_GeV'],prediction['splitting_keV'],ratio,cn,cfg.halo)]
    rows += [dict(name=name,status='unsupported',reason='No model-specific calculation in this recast')
             for name in ('RelicDensity_independent_calculation','Collider','IndirectDetection_other')]
    return rows


def run_de(root, cfg, output):
    from .search import source_fingerprint,snapshot_sources
    root,out=Path(root),Path(output)
    validation=json.loads((root/'logs/validation_summary.json').read_text())
    source_hash=source_fingerprint(root)
    if validation.get('status')!='passed' or validation.get('source_hash')!=source_hash:
        raise ValueError('Run validate first; source validation gate stale or failed')
    observation_backend(cfg.observation)
    baselines,baseline_sources=select_baselines(root,cfg)
    xenon=XenonPublishedCurve(root)
    anchor_path=root/'benchmarks/lz_round7_kinematics_20260914/event_anchor.json'
    anchor=json.loads(anchor_path.read_text())
    if anchor['nominal_recoil_keV']!=cfg.observation.energy_keV:
        raise ValueError('Published anchor mismatch')
    out.mkdir(parents=True,exist_ok=False)
    write_json(out/'config.json',cfg.model_dump(mode='json'),True)
    dataset=dict(event_anchor_sha256=hashlib.sha256(anchor_path.read_bytes()).hexdigest(),source_event=anchor,
                 xenon_curve_sha256=xenon.sha256,solar_source='https://arxiv.org/html/2609.02775v1',
                 solar_bound_keV=566.,assumptions=cfg.observation.model_dump(mode='json'))
    dataset_hash=digest(dataset)
    identity=dict(inference_tier=cfg.inference_tier,evaluator_version=DE_EVALUATOR_VERSION,
                  underlying_rate_likelihood_version=RECAST_VERSION,
                  search_version=SEARCH_VERSION,source_hash=source_hash,dataset_hash=dataset_hash,
                  config_hash=digest(cfg.model_dump(mode='json')),global_pvalue=None)
    write_json(out/'dataset_manifest.json',dict(dataset,dataset_hash=dataset_hash),True)
    write_json(out/'baseline_inputs.json',dict(selected=baselines,sources=baseline_sources),True)
    write_json(out/'protocol.json',dict(**identity,
        optimizer=dict(scipy_version=scipy.__version__,strategy='best1bin',init='latinhypercube',
                       mutation=[.5,1.],recombination=.7,updating='deferred',workers=1,polish=False,
                       maxiter=cfg.maxiter,popsize=cfg.popsize,tol=0,atol=cfg.objective_population_atol),
        parameterization='log10(mass), linear nonnegative splitting; optional signed pn angle. Fixed Higgsino mass1080 and couplings never float.',
        objective='Existing one-attributed-signal extended NLL. Overall strength analytically profiled within declared finite coupling-norm bounds; shape_nll also recorded.',
        initialization='Grid-informed x0 when a compatible historical point exists; independent RNG populations share this anchor',
        external_constraints='Annotations of applicable published limits, not added chi-square terms; no claim of a constrained optimum',
        numerical_policy='Split at all isotope kinematic and eta-branch endpoints; Gauss orders8/16, optional32retry. Numerical failures abort fit; physical no-support returns infinity.',
        final_verification='Double quadrature order for every restart winner',
        coupling_domain='sqrt(cp^2+cn^2) is bounded as a declared search choice, not an independently established physical exclusion or UV-validity guarantee',
        cache='Exact float keys, run-local only, shared within a fixed model/scenario; no historical cache',
        uncertainty='DE is an optimizer, not a posterior sampler; population spread is not parameter uncertainty',
        bounds={m:bounds_for(m,cfg) for m in cfg.models},seeds=list(cfg.seeds),
        max_forward_calls=cfg.max_forward_calls,toys=0,llm_calls=0),True)
    shutil.copy2(root/'logs/validation_summary.json',out/'validation_summary.json')
    shutil.copy2(anchor_path,out/'published_event_anchor_unchanged.json')
    shutil.copy2(xenon.path,out/'published_xenon1t_curve.csv')
    snapshot_sources(root,out)
    budget=ForwardBudget(cfg.max_forward_calls,Journal(out/'forward_calls.jsonl'))
    evaluations=Journal(out/'evaluations.jsonl');generations=Journal(out/'generations.jsonl')
    results=[];objectives=[];stop_all=False
    for model in cfg.models:
        objective=DEObjective(model,cfg,budget,evaluations);objectives.append(objective)
        baseline=baselines.get(model)
        if baseline:
            objective.context='baseline_recheck'
            nll=objective(baseline['x'])
            if abs(nll-baseline['nll'])>cfg.integration_nll_tolerance:
                raise ValueError('Historical baseline does not reproduce under current objective')
        for seed in cfg.seeds:
            objective.context=f'seed-{seed}'
            start_calls=budget.used; start_evals=objective.evaluations
            result=dict(model=model,seed=seed,**identity)
            def callback(intermediate_result):
                generations.append(dict(model=model,seed=seed,generation=int(intermediate_result.nit),
                    x=intermediate_result.x.tolist(),nll=float(intermediate_result.fun) if math.isfinite(intermediate_result.fun) else None,
                    forward_calls_total=budget.used))
            try:
                opt=differential_evolution(objective,bounds_for(model,cfg),rng=np.random.default_rng(seed),
                    strategy='best1bin',init='latinhypercube',mutation=(.5,1.),recombination=.7,
                    maxiter=cfg.maxiter,popsize=cfg.popsize,tol=0,atol=cfg.objective_population_atol,
                    updating='deferred',workers=1,polish=False,callback=callback,
                    x0=baseline['x'] if baseline else None)
                result.update(optimizer_success=bool(opt.success),optimizer_message=str(opt.message),
                              generations=int(opt.nit),objective_calls=int(opt.nfev),
                              optimizer_nll=float(opt.fun) if math.isfinite(opt.fun) else None)
                if math.isfinite(opt.fun):
                    check=objective.verify_best(opt.x)
                    result.update(status='evaluated' if check['status']=='passed' else 'numerical_verification_failed',
                                  final_verification=check,best=check['verified_prediction'])
                    result['constraints']=constraint_records(model,result['best'],cfg,xenon)
                    result['all_constraints_satisfied']=None
                    result['improvement_over_grid_nll']=baseline['nll']-result['best']['nll'] if baseline else None
                    result['boundary_flags']=[name for name,v,(lo,hi) in zip(
                        ['splitting_keV'] if dimensions(model)==1 else ['log10_mass','splitting_keV','pn_angle'],
                        opt.x,bounds_for(model,cfg)) if min(v-lo,hi-v)/(hi-lo)<.005]
                else:
                    result.update(status='no_finite_solution_found',best=None)
            except (ForwardBudgetReached,NumericalEvaluationFailure) as exc:
                result.update(status='budget_exhausted' if isinstance(exc,ForwardBudgetReached) else 'numerical_failure',
                              error=str(exc),best_so_far=objective.best)
                stop_all=isinstance(exc,ForwardBudgetReached)
            result.update(forward_calls=budget.used-start_calls,evaluations_including_cache=objective.evaluations-start_evals)
            results.append(result)
            write_json(out/f'{model}_seed{seed}.json',result,True)
            if stop_all:break
        if stop_all:break
    comparisons=[]
    for model in cfg.models:
        runs=[r for r in results if r['model']==model and r['status']=='evaluated']
        values=[r['best']['nll'] for r in runs]
        spread=max(values)-min(values) if values else None
        comparisons.append(dict(model=model,completed_restarts=len(runs),requested_restarts=len(cfg.seeds),
            nll_spread=spread,score_agreement=bool(len(runs)==len(cfg.seeds) and len(runs)>1 and spread<=cfg.restart_nll_tolerance),
            parameter_identifiability='not_established_by_restart_agreement',
            best=min(runs,key=lambda r:r['best']['nll']) if runs else None))
    write_json(out/'restart_comparison.json',comparisons,True)
    summary=dict(**identity,analysis_id=cfg.analysis_id,output_dir=str(out),
        status='completed' if len(results)==len(cfg.models)*len(cfg.seeds) and all(r['status']=='evaluated' for r in results) else 'incomplete',
        model_hypotheses=len(cfg.models),requested_optimizer_runs=len(cfg.models)*len(cfg.seeds),
        optimizer_runs=len(results),scipy_converged_runs=sum(r.get('optimizer_success',False) for r in results),
        forward_calls=budget.used,forward_call_cap=cfg.max_forward_calls,
        objective_evaluations_including_baselines=sum(o.evaluations for o in objectives),
        cache_hits=sum(o.cache_hits for o in objectives),numerical_failures=sum(o.failures for o in objectives),
        finer_grid_failures=sum(r['status']=='numerical_verification_failed' for r in results),
        all_restarts_score_agree=all(c['score_agreement'] for c in comparisons),
        global_optimum_certified=False,global_statistical_calibration=False,
        constraints_in_objective=False,all_constraints_satisfied=None,toys=0,llm_calls=0,
        rate_and_likelihood_formula_changed=False,integration_changed=True,coupling_search_domain_bounded=True)
    write_json(out/'summary.json',summary,True)
    return summary

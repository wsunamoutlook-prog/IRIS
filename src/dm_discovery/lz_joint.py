"""Bounded LZ candidate + real XENON1T approximate joint Likelihood.

Both LZ modes use an explicitly assumed Gaussian/constant-prefilter response
and an assumed scalar observation window, not the collaboration's S1/S2 ROI.
Table-support-only runs are conditional on ignoring *reported* unmodelled
XENON1T tails; their NLL is never exposed as a full-response joint NLL.
"""
from pathlib import Path
from typing import Literal
import hashlib
import json
import math
import shutil

import numpy as np
from pydantic import Field, model_validator
from scipy.optimize import differential_evolution

from .schemas import Strict, Halo, digest
from .storage import write_json
from .lz_de import (decode, quadrature_grid, Journal, ForwardBudget,
                    ForwardBudgetReached, NumericalEvaluationFailure)
from .lz_recast import (o1_research_rate, maximum_splitting,
                        gaussian_window_probability, TONNE_YEAR_KG_DAY)
from .xenon_likelihood import Xenon1TLikelihood, FILES, XENON_VERSION

JOINT_VERSION = 'lz-xenon-common-strength-1.0.0'
Mode = Literal['conditional_candidate', 'assumed_one_event_benchmark']


class CandidateProxy(Strict):
    backend: Literal['assumed_energy_proxy'] = 'assumed_energy_proxy'
    energy_keV: Literal[248.] = 248.
    exposure_tonne_year: Literal[2.84] = 2.84
    observed_window_keV: tuple[float, float] = (5.4, 269.9)
    gaussian_sigma_keV: float = Field(default=32.526911934581186, ge=1, le=60)
    prefilter_acceptance: float = Field(default=.5, gt=0, le=1)
    selection_status: Literal['assumed_not_official_roi'] = 'assumed_not_official_roi'
    count_information: Literal['assumed'] = 'assumed'
    response_status: Literal['global_gaussian_proxy_assumed'] = 'global_gaussian_proxy_assumed'

    @model_validator(mode='after')
    def window(self):
        low, high = self.observed_window_keV
        if not 0 <= low < self.energy_keV < high <= 2100:
            raise ValueError('Fixed assumed observed window must contain candidate')
        return self


class JointConfig(Strict):
    analysis_id: str = 'LZ-XENON1T-joint-round14'
    inference_tier: Literal['approximate_recast'] = 'approximate_recast'
    models: tuple[Literal['free_isoscalar', 'free_Z_ratio'], ...] = ('free_isoscalar',)
    modes: tuple[Mode, ...] = ('conditional_candidate', 'assumed_one_event_benchmark')
    response_policy: Literal['require_bounded_response', 'table_support_only_assumed'] = 'require_bounded_response'
    missing_response_nll_tolerance: Literal[0.01] = .01
    integration_nll_tolerance: Literal[0.003] = .003
    integration_relative_tolerance: Literal[0.001] = .001
    external_delta_nll_level: float = Field(default=1.35, gt=0, le=10)
    coupling_norm_upper_GeV_minus2: float = Field(default=1e-3, gt=1e-10, le=1)
    mass_bounds_GeV: tuple[float, float] = (50., 10000.)
    splitting_bounds_keV: tuple[float, float] = (0., 450.)
    halo: Halo = Halo()
    observation: CandidateProxy = CandidateProxy()
    seeds: tuple[int, ...] = (1701, 2903)
    maxiter: int = Field(default=35, ge=1, le=60)
    popsize: int = Field(default=6, ge=5, le=12)
    population_atol: float = Field(default=1e-4, ge=1e-8, le=.01)
    max_forward_calls: int = Field(default=6000, ge=1, le=10000)
    fixed_points: tuple[tuple[float, float], ...] = (
        (50., 0.), (1000., 0.), (1080., 250.), (1080., 350.), (550., 343.5), (50., 110.))
    run_de: bool = True
    toys: Literal[0] = 0
    api_budget_usd: Literal[0] = 0

    @model_validator(mode='after')
    def domain(self):
        for values in (self.models, self.modes, self.seeds):
            if not values or len(set(values)) != len(values):
                raise ValueError('Distinct nonempty models, modes and seeds required')
        if len(self.seeds) > 2 or any(not 0 <= s < 2**32 for s in self.seeds):
            raise ValueError('At most two uint32 restart seeds')
        for bounds, low, high in [(self.mass_bounds_GeV, 10, 10000),
                                  (self.splitting_bounds_keV, 0, 600)]:
            if not low <= bounds[0] < bounds[1] <= high:
                raise ValueError('Bounds outside current O1 research domain')
        if self.halo.vesc_kms + self.halo.vlab_kms > 850:
            raise ValueError('Research maximum halo speed is 850 km/s')
        if len(self.fixed_points) > 20 or any(not 10 <= m <= 10000 or not 0 <= d <= 600
                                             for m, d in self.fixed_points):
            raise ValueError('Invalid fixed-point audit')
        nominal = 2 * len(self.models) * len(self.fixed_points)
        if self.run_de:
            nominal += len(self.models)*len(self.modes)*len(self.seeds)*(4*self.popsize*(self.maxiter+1)+1)
        if nominal > self.max_forward_calls:
            raise ValueError(f'Nominal forward budget {nominal} exceeds hard cap')
        return self


def evaluate_profile(release, moments, cfg, mode, reference_norm):
    n, intensity = moments['lz_count'], moments['lz_intensity']
    signals = np.asarray(moments['xenon_bins'])
    result = release.profile(signals, n, intensity, mode,
                            (cfg.coupling_norm_upper_GeV_minus2/reference_norm)**2,
                            cfg.external_delta_nll_level)
    a = result['strength']
    outside = a*moments['outside_true_count']
    bound = release.missing_response_bound(a*signals, outside)
    covered = bound is not None and bound <= cfg.missing_response_nll_tolerance
    table_ok = not result['strength_at_table_bound']
    eligible = table_ok and (covered or cfg.response_policy == 'table_support_only_assumed')
    # A conditional shape at a=0 has a finite limiting density, but explains no
    # observed event. The independent rate-level diagnostic remains essential.
    external = result['external_level']
    level_a = external['strength']
    level_bound = release.missing_response_bound(level_a*signals,
                                                 level_a*moments['outside_true_count'])
    external['missing_response_nll_bound'] = level_bound
    external['full_response_mu_lz_at_level'] = (external['mu_lz'] if
        level_bound is not None and level_bound <= cfg.missing_response_nll_tolerance
        and external['status'] == 'bracketed' else None)
    one_a = 1/n
    one_signals = one_a*signals
    if np.any(one_signals > release.signals[-1]):
        one = dict(status='published_table_unsupported', xenon_nll=None)
    else:
        one_bound = release.missing_response_bound(one_signals, one_a*moments['outside_true_count'])
        one = dict(status='evaluated_table_component', xenon_nll=release.nll(one_signals),
                   missing_response_nll_bound=one_bound,
                   full_response_supported=one_bound is not None and one_bound <= cfg.missing_response_nll_tolerance)
    result.update(status=('evaluated' if eligible else 'response_unsupported'),
        mode=mode, score_kind=('conditional_table_support_joint_nll' if
            cfg.response_policy == 'table_support_only_assumed' else 'bounded_response_joint_nll'),
        nll=result['nll'] if eligible else None,
        full_response_joint_nll=result['nll'] if covered and table_ok else None,
        count_information='conditioned_away' if mode == 'conditional_candidate' else 'assumed',
        coupling_norm_GeV_minus2=reference_norm*math.sqrt(a),
        response_status='bounded_missing_response' if covered else 'unsupported_missing_response',
        outside_true_count=outside, missing_response_nll_bound=bound,
        one_expected_lz_reference=dict(mu_lz=1., strength=one_a,
            interpretation='diagnostic normalization, not measured signal count', **one),
        all_constraints_satisfied=None, global_pvalue=None)
    return result


class JointForward:
    def __init__(self, model, cfg, release, budget, journal, rate_function=o1_research_rate):
        self.model, self.cfg, self.release = model, cfg, release
        self.budget, self.journal, self.rate_function = budget, journal, rate_function
        self.cache, self.cache_hits = {}, 0

    def moments(self, x, order, purpose):
        m, d, cp, cn, _ = decode(self.model, x)
        call = self.budget.reserve(model=self.model, x=list(map(float, x)), order=order, purpose=purpose)
        try:
            e, w = quadrature_grid(m, d, self.cfg.halo, order, self.release.true_edges)
            rate = self.rate_function(e, m, d, cp, cn, self.cfg.halo)
            if not np.isfinite(rate).all() or np.any(rate < 0):
                raise ArithmeticError('Nonfinite or negative physical rate')
            true_weights = w*rate*TONNE_YEAR_KG_DAY
            bins = np.searchsorted(self.release.true_edges, e, side='right')-1
            inside = (bins >= 0) & (bins < 277)
            true_counts = np.bincount(bins[inside], weights=true_weights[inside], minlength=277)
            observed = self.release.fold(true_counts)
            obs = self.cfg.observation
            factor = obs.exposure_tonne_year*obs.prefilter_acceptance
            sigma = obs.gaussian_sigma_keV
            lz_count = factor*np.dot(true_weights, gaussian_window_probability(
                e, *obs.observed_window_keV, sigma))
            intensity = factor*np.dot(true_weights, np.exp(-.5*((obs.energy_keV-e)/sigma)**2)
                                      / (math.sqrt(2*math.pi)*sigma))
            values = dict(lz_count=float(lz_count), lz_intensity=float(intensity),
                xenon_bins=observed.tolist(), outside_true_count=float(true_weights[~inside].sum()),
                inside_true_count=float(true_counts.sum()), order=order)
            if not np.isfinite([lz_count, intensity, values['outside_true_count']]).all() or min(lz_count, intensity) <= 0:
                raise ArithmeticError('Unresolved positive-support LZ intensity')
        except Exception as exc:
            self.budget.journal.append(dict(call_id=call, status='failed', error=type(exc).__name__, message=str(exc)))
            raise NumericalEvaluationFailure(str(exc)) from exc
        self.budget.journal.append(dict(call_id=call, status='completed'))
        return values

    def agreement(self, first, second, norm):
        # L1 bound checks the entire response vector, not just its total.
        names = ('lz_count', 'lz_intensity', 'outside_true_count', 'inside_true_count')
        errors = [abs(first[k]-second[k])/max(abs(first[k]), abs(second[k]), 1e-300) for k in names]
        f, s = np.asarray(first['xenon_bins']), np.asarray(second['xenon_bins'])
        errors.append(float(np.abs(f-s).sum()/max(f.sum(), s.sum(), 1e-300)))
        difference = 0.
        for mode in self.cfg.modes:
            a = evaluate_profile(self.release, first, self.cfg, mode, norm)
            b = evaluate_profile(self.release, second, self.cfg, mode, norm)
            # Both may be scope-unsupported; still compare their defined table components.
            difference = max(difference, abs((a['lz_nll']+a['xenon_nll'])-(b['lz_nll']+b['xenon_nll'])))
            if a['status'] != b['status']:
                return False, dict(relative=max(errors), nll_difference=difference, scope_agreement=False)
        return (max(errors) <= self.cfg.integration_relative_tolerance and
                difference <= self.cfg.integration_nll_tolerance), dict(relative=max(errors), nll_difference=difference)

    def prediction(self, x, verify=False):
        key = tuple(map(float, x))
        m, d, cp, cn, _ = decode(self.model, key)
        norm = math.hypot(cp, cn)
        if d >= maximum_splitting(m, self.cfg.halo):
            return dict(status='kinematically_inaccessible', x=list(key), profiles={})
        if key in self.cache and not verify:
            self.cache_hits += 1
            return self.cache[key]
        if verify:
            old = self.cache[key]
            first = old['moments']
            second = self.moments(key, 2*first['order'], 'winner_verification')
            ok, check = self.agreement(first, second, norm)
        else:
            first = self.moments(key, 8, 'quadrature_coarse')
            second = self.moments(key, 16, 'quadrature_fine')
            ok, check = self.agreement(first, second, norm)
            if not ok:
                first, second = second, self.moments(key, 32, 'bounded_quadrature_retry')
                ok, check = self.agreement(first, second, norm)
        if not ok:
            raise NumericalEvaluationFailure('Joint quadrature mismatch: '+str(check))
        result = dict(status='evaluated', model=self.model, x=list(key), mass_GeV=m,
            splitting_keV=d, reference_cp=cp, reference_cn=cn, moments=second,
            quadrature_check=check, profiles={mode:evaluate_profile(self.release, second, self.cfg, mode, norm)
                                            for mode in self.cfg.modes})
        if not verify:
            self.cache[key] = result
        return result


def run_joint_candidate(root, cfg, output):
    from .search import source_fingerprint, snapshot_sources
    root, out = Path(root), Path(output)
    validation = json.loads((root/'logs/validation_summary.json').read_text())
    source = source_fingerprint(root)
    if validation.get('status') != 'passed' or validation.get('source_hash') != source:
        raise ValueError('Run validate first; source validation gate stale or failed')
    release = Xenon1TLikelihood(root)
    anchor_path = root/'benchmarks/lz_round7_kinematics_20260914/event_anchor.json'
    anchor = json.loads(anchor_path.read_text())
    if anchor['nominal_recoil_keV'] != cfg.observation.energy_keV:
        raise ValueError('Published candidate anchor mismatch')
    out.mkdir(parents=True, exist_ok=False)
    dataset = dict(event_anchor_sha256=hashlib.sha256(anchor_path.read_bytes()).hexdigest(),
        xenon_files=FILES, candidate_assumptions=cfg.observation.model_dump(mode='json'),
        response_policy=cfg.response_policy, missing_response_nll_tolerance=cfg.missing_response_nll_tolerance)
    identity = dict(analysis_id=cfg.analysis_id, source_hash=source, dataset_hash=digest(dataset),
        config_hash=digest(cfg.model_dump(mode='json')), evaluator_version=JOINT_VERSION,
        xenon_version=XENON_VERSION, inference_tier='approximate_recast', global_pvalue=None)
    write_json(out/'config.json', cfg.model_dump(mode='json'), True)
    write_json(out/'dataset_manifest.json', dict(**identity, inputs=dataset), True)
    registry = [dict(component='LZ_candidate', observation_id='LZ-2023-06-16T21:22:39Z',
        run_period='2023-03 to 2024-04', overlap_group='LZ-new-run', likelihood_kind=list(cfg.modes),
        count_information='assumed_or_conditioned_away', response='Gaussian/constant-prefilter assumed',
        embedded_auxiliary_ids=[], status='approximate_recast'),
        dict(component='XENON1T', observation_id='XENON1T-NR-1ty-SR0-SR1',
        run_period='2016-11 to 2018-02', overlap_group='XENON1T-NR-1ty',
        likelihood_kind='published_binwise_profile_fixed_reference',
        embedded_auxiliary_ids=['X1T-ER-calibration-profile'],
        nuisance_handling='ER mismodelling and normalization profiled per bin; others fixed upstream',
        true_energy_support_keV=release.true_edges[[0,-1]].tolist(), status='real_data_table_verified')]
    write_json(out/'component_registry.json', registry, True)
    write_json(out/'protocol.json', dict(**identity,
        notation='L_int: Lagrangian density; Lik: likelihood; NLL=-log(Lik)',
        comparison_group=digest(dict(inputs=dataset, halo=cfg.halo.model_dump(mode='json'))),
        LZ_modes='mutually exclusive alternative analyses, never multiplied',
        joint='same mass, splitting, pn ratio, halo and strength across experiments; no arbitrary weights',
        lz_response='K(y,pass|E)=constant_prefilter * Normal(y;E,sigma) * indicator_assumed_window(y); exact within proxy only',
        lz_window='5.4/269.9 are assumed observed edges here; published 50%-efficiency true-energy crossings do not establish this ROI',
        xenon_units='true counts for 1 tonne-year; migration matrix already includes selection',
        missing_response='Report all true recoils outside table; worst-case NLL bound uses P(pass)<=1 and table Lipschitz slope. Otherwise full joint NLL is null.',
        profile='enumerate all common-strength table knots and analytic stationary points; includes a=0 only in conditional mode',
        search='bounded DE, log10 mass and linear splitting, two distinct seeds, no polish, no historical cache',
        numerical_tolerances=dict(relative=cfg.integration_relative_tolerance, nll=cfg.integration_nll_tolerance),
        omitted_components={'LZ_old':'payload_unacquired_not_pass', 'PandaX':'signal_response_unvalidated_not_pass',
                            'IceCube_Fermi':'generic_O1_has_no_capture_or_annihilation_prediction'},
        confidence='External level is DeltaNLL, not calibrated CL; no discovery test or global p-value',
        max_forward_calls=cfg.max_forward_calls, toys=0, llm_calls=0), True)
    for name in FILES:
        shutil.copy2(release.directory/name, out/name)
    shutil.copy2(anchor_path, out/'published_event_anchor_unchanged.json')
    shutil.copy2(root/'logs/validation_summary.json', out/'validation_summary.json')
    snapshot_sources(root, out)
    budget = ForwardBudget(cfg.max_forward_calls, Journal(out/'forward_calls.jsonl'))
    journal, generations = Journal(out/'evaluations.jsonl'), Journal(out/'generations.jsonl')
    forwards = {m:JointForward(m,cfg,release,budget,journal) for m in cfg.models}
    fixed, runs, failures = [], [], []
    bounds = [(math.log10(cfg.mass_bounds_GeV[0]), math.log10(cfg.mass_bounds_GeV[1])), cfg.splitting_bounds_keV]
    try:
        for model, forward in forwards.items():
            for mass, delta in cfg.fixed_points:
                prediction = forward.prediction([math.log10(mass),delta])
                fixed.append(prediction)
                journal.append(dict(context='fixed_audit', model=model, prediction=prediction))
        if cfg.run_de:
            for model, forward in forwards.items():
                for mode in cfg.modes:
                    for seed in cfg.seeds:
                        start = budget.used
                        def objective(x):
                            try:
                                prediction = forward.prediction(x)
                                profile = prediction['profiles'].get(mode, {})
                                nll = profile.get('nll')
                                journal.append(dict(context='DE', model=model, mode=mode, seed=seed,
                                    x=list(map(float,x)), status=profile.get('status',prediction['status']),
                                    nll=nll, cache_hits=forward.cache_hits))
                                return math.inf if nll is None else nll
                            except NumericalEvaluationFailure as exc:
                                journal.append(dict(context='DE',model=model,mode=mode,seed=seed,
                                    x=list(map(float,x)), status='numerical_failure',message=str(exc)))
                                raise
                        def callback(intermediate_result):
                            generations.append(dict(model=model, mode=mode, seed=seed, generation=int(intermediate_result.nit),
                                nll=float(intermediate_result.fun) if math.isfinite(intermediate_result.fun) else None,
                                forward_calls=budget.used))
                        opt = differential_evolution(objective, bounds, rng=np.random.default_rng(seed),
                            popsize=cfg.popsize, maxiter=cfg.maxiter, tol=0, atol=cfg.population_atol,
                            polish=False, workers=1, updating='deferred', callback=callback)
                        best = forward.prediction(opt.x, verify=True) if math.isfinite(opt.fun) else None
                        row = dict(model=model, mode=mode, seed=seed, optimizer_success=bool(opt.success),
                            optimizer_message=str(opt.message), objective_calls=int(opt.nfev), generations=int(opt.nit),
                            forward_calls=budget.used-start, best=best,
                            status='evaluated' if best is not None else 'no_evaluable_point')
                        runs.append(row)
                        write_json(out/f'fit_{model}_{mode}_{seed}.json', dict(**identity, **row), True)
    except (NumericalEvaluationFailure, ForwardBudgetReached) as exc:
        failures.append(dict(type=type(exc).__name__, message=str(exc), forward_calls=budget.used))
    write_json(out/'fixed_points.json', fixed, True)
    # Preserve the physical predictions independently of proposals/cache hits.
    write_json(out/'physical_cache.json', [p for f in forwards.values() for p in f.cache.values()], True)
    summary = dict(**identity, status='completed' if not failures else 'stopped',
        fits=runs, failures=failures, completed_fits=len(runs), fixed_points=len(fixed),
        distinct_structures=1, coupling_hypotheses=len(cfg.models), forward_calls=budget.used,
        cache_hits=sum(f.cache_hits for f in forwards.values()),
        response_policy=cfg.response_policy, external_constraints_in_objective=['XENON1T'],
        all_constraints_satisfied=None, toys=0, llm_calls=0)
    write_json(out/'summary.json', summary, True)
    return dict(status=summary['status'], output_dir=str(out.resolve()), completed_fits=len(runs),
        forward_calls=budget.used, failures=failures, response_policy=cfg.response_policy, **identity)

"""Bounded, assumption-explicit reinterpretation of the published LZ candidate.

This research entry point has its own version and never relaxes ModelSpec's
low-energy guard. Its likelihood is a one-attributed-signal surrogate, not the
LZ event likelihood. A future official payload is a distinct, fail-closed backend.
"""
from itertools import product
from pathlib import Path
from typing import Literal
import csv
import hashlib
import json
import math
import shutil

import numpy as np
from pydantic import Field, model_validator
from scipy.special import ndtr

from .physics import (AMU_GEV, C_CMS, C_KMS, DAY_SECONDS, GEV2_CM2, GEV_KG,
    KEV_GEV, MN_GEV, XE_A, XE_ATOMIC_U, XE_MASS_FRACTIONS, XE_NUCLEAR_GEV,
    eta, helm_squared, reduced_mass, vmin)
from .schemas import Halo, Strict, digest
from .storage import write_json

RECAST_VERSION = "lz-one-candidate-helm-recast-1.0.0"
GF_GEV_MINUS2 = 1.1663787e-5
SIN2_THETA_W = .23122
Z_RATIO = -(1 - 4 * SIN2_THETA_W)
TONNE_YEAR_KG_DAY = 1000 * 365.25
SOLAR_SOURCE = "https://arxiv.org/html/2609.02775v1"
XENON_SOURCE = "https://arxiv.org/abs/1805.12562"
XENON_COMMIT = "e4632582c5e17187c29f04f8bede7ed09c10c79d"


class EventAssumptions(Strict):
    backend: Literal["one_attributed_signal", "official_bundle"] = "one_attributed_signal"
    official_bundle_path: str | None = None
    energy_keV: Literal[248.0] = 248.0
    exposure_tonne_year: Literal[2.84] = 2.84
    roi_low_keV: Literal[5.4] = 5.4
    roi_high_keV: Literal[269.9] = 269.9
    # These are deliberate scenarios, not collaboration-provided response data.
    gaussian_sigma_keV: tuple[float, ...] = (23.0, 32.526911934581186)
    constant_acceptances: tuple[float, ...] = (.5, 1.)

    @model_validator(mode="after")
    def domain(self):
        if not self.gaussian_sigma_keV or not self.constant_acceptances:
            raise ValueError("At least one response scenario is required")
        if len(self.gaussian_sigma_keV) > 4 or len(self.constant_acceptances) > 4:
            raise ValueError("At most four values per response axis")
        if any(not math.isfinite(s) or not 1 <= s <= 60 for s in self.gaussian_sigma_keV):
            raise ValueError("Declared Gaussian widths must be in [1,60] keV")
        if any(not math.isfinite(a) or not 0 < a <= 1 for a in self.constant_acceptances):
            raise ValueError("Acceptance must be in (0,1]")
        if self.backend == "one_attributed_signal" and self.official_bundle_path is not None:
            raise ValueError("Do not silently ignore an official payload")
        return self


class RecastConfig(Strict):
    analysis_id: str = "LZ-one-candidate-round12"
    inference_tier: Literal["approximate_recast"] = "approximate_recast"
    observation: EventAssumptions = EventAssumptions()
    masses_GeV: tuple[float, ...] = (50., 100., 500., 1080., 10000.)
    splittings_keV: tuple[float, ...] = (0., 100., 200., 250., 300., 325., 350., 375., 400., 450., 500., 566., 600.)
    halos: tuple[Halo, ...] = (Halo(), Halo(vlab_kms=276.))
    grid_step_keV: float = Field(default=.5, ge=.125, le=1)
    max_forward_calls: int = Field(default=650, ge=1, le=2000)
    reference_neutron_coupling_GeV_minus2: Literal[1e-7] = 1e-7
    api_budget_usd: Literal[0] = 0
    toys: Literal[0] = 0

    @model_validator(mode="after")
    def domain(self):
        if not self.masses_GeV or not self.splittings_keV or not self.halos:
            raise ValueError("Empty scan axes")
        if any(not math.isfinite(m) or not 10 <= m <= 10000 for m in self.masses_GeV):
            raise ValueError("Research mass range is [10,10000] GeV")
        if any(not math.isfinite(d) or not 0 <= d <= 600 for d in self.splittings_keV):
            raise ValueError("Research branch only supports elastic/endo delta in [0,600] keV")
        if len(self.halos) > 4 or any(h.vesc_kms + h.vlab_kms > 850 for h in self.halos):
            raise ValueError("At most four SHM scenarios, maximum speed <=850 km/s")
        if any(len(set(axis)) != len(axis) for axis in
               [self.masses_GeV, self.splittings_keV, self.observation.gaussian_sigma_keV,
                self.observation.constant_acceptances]):
            raise ValueError("Repeated grid values are not new evaluations")
        calls = 2 * len(self.halos) * len(self.splittings_keV) * (2 * len(self.masses_GeV) + 1)
        if calls > self.max_forward_calls:
            raise ValueError(f"Predeclared coarse+fine forward calls {calls} exceed budget")
        return self


def energy_grid(step):
    # The exact elastic endpoint of every permitted model is below 2100 keV.
    # Midpoints avoid evaluating vmin at E=0. Coarse/fine integrals are both saved.
    return np.arange(step / 2, 2100., step)


def maximum_splitting(mass, halo):
    return float(np.max(.5 * reduced_mass(mass, XE_NUCLEAR_GEV)
                        * ((halo.vesc_kms + halo.vlab_kms) / C_KMS)**2 / KEV_GEV))


def o1_research_rate(energy, mass, delta, cp, cn, halo):
    """LO constant O1 transition, all nine isotopes, events/(kg day keV).

    Complete isotope coverage uses phenomenological Helm at high q, not the
    validated low-energy archive or an independently validated nuclear model.
    """
    e = np.asarray(energy, dtype=float)
    if (e.ndim != 1 or not np.isfinite(e).all() or np.any(e <= 0) or np.any(e > 2100)
            or not all(math.isfinite(x) for x in (mass, delta, cp, cn))
            or not 10 <= mass <= 10000 or not 0 <= delta <= 600
            or halo.vesc_kms + halo.vlab_kms > 850):
        raise ValueError("Outside explicitly declared research kernel domain")
    total = np.zeros_like(e)
    for a, ma, atom, fraction in zip(XE_A, XE_NUCLEAR_GEV, XE_ATOMIC_U, XE_MASS_FRACTIONS):
        q = np.sqrt(2 * ma * e * KEV_GEV)
        coherent = (54 * cp + (a - 54) * cn)**2
        total += (fraction * halo.rho_GeV_cm3 / mass * C_CMS * DAY_SECONDS
                  * GEV2_CM2 * KEV_GEV / (atom * AMU_GEV * GEV_KG)
                  * ma / (2 * np.pi) * coherent * helm_squared(q, a)
                  * eta(vmin(e, mass, ma, delta), halo))
    if not np.isfinite(total).all() or np.any(total < 0):
        raise ArithmeticError("Invalid rate: never clip or take an absolute value")
    return total


def gaussian_window_probability(energy, low, high, sigma):
    """Stable Gaussian integral; not an official energy response."""
    lo, hi = (low - energy) / sigma, (high - energy) / sigma
    # Use the survival-function difference for two positive arguments.
    return np.where(lo > 0, ndtr(-lo) - ndtr(-hi), ndtr(hi) - ndtr(lo))


class OneAttributedSignal:
    """A fixed conditional data representation, replaceable at this boundary."""
    def __init__(self, assumptions):
        self.assumptions = assumptions

    def moments(self, energy, rate, sigma, acceptance):
        cfg = self.assumptions
        step = float(energy[1] - energy[0])
        factor = cfg.exposure_tonne_year * TONNE_YEAR_KG_DAY * acceptance
        n = factor * step * np.dot(rate, gaussian_window_probability(
            energy, cfg.roi_low_keV, cfg.roi_high_keV, sigma))
        intensity = factor * step * np.dot(rate, np.exp(-.5 * ((cfg.energy_keV - energy) / sigma)**2)
                                           / (math.sqrt(2 * math.pi) * sigma))
        if not np.isfinite([n, intensity]).all() or n < 0 or intensity < 0:
            raise ArithmeticError("Invalid observation integral")
        return float(n), float(intensity)

    @staticmethod
    def fit(n, intensity, free_normalization):
        if n <= 0 or intensity <= 0:
            return dict(status="zero_signal_likelihood", strength=None, nll=None, expected=None)
        strength = 1 / n if free_normalization else 1.
        # Separate logs retain valid finite scores for very small intensities.
        nll = strength * n - math.log(strength) - math.log(intensity)
        return dict(status="evaluated", strength=strength, nll=nll, expected=strength*n)


def observation_backend(assumptions):
    if assumptions.backend == "official_bundle":
        if not assumptions.official_bundle_path or not Path(assumptions.official_bundle_path).is_file():
            raise ValueError("missing_data: official LZ bundle path is not available")
        raise ValueError("unsupported: official LZ bundle needs a validated S1/S2, selection, background and nuisance adapter")
    return OneAttributedSignal(assumptions)


def solar_higgsino_constraint(family, mass, delta, halo):
    base = dict(name="SolarCapture_IceCube", source=SOLAR_SOURCE,
                method="published_bound_lookup_not_independent_capture_calculation",
                scope="Pure 1.08 TeV Higgsino, all DM, SHM rho=.3/v0=220/vesc=544; solar speed232; published solar composition, annihilation and loop thermalization")
    if family != "fixed_thermal_higgsino":
        return dict(base, status="not_applicable", reason="Generic O1 does not specify annihilation or solar thermalization")
    if (mass != 1080 or halo.rho_GeV_cm3 != .3 or halo.v0_kms != 220 or halo.vesc_kms != 544):
        return dict(base, status="unsupported", reason="Outside published benchmark assumptions; no mass/halo extrapolation")
    # Earth-frame vlab is not the solar velocity and does not alter this lookup.
    return dict(base, status="excluded_under_published_assumptions" if delta <= 566 else "not_excluded_by_this_bound",
                minimum_splitting_keV=566., tree_only_minimum_keV=506.)


class XenonPublishedCurve:
    """Published 90% SI limit, only its elastic isoscalar SHM interpretation."""
    def __init__(self, root):
        self.path = (Path(root) / "data/acquisition_round5_xenon/source" /
            ("xenon1t_approximate_nuclear_recoil_likelihood-" + XENON_COMMIT) /
            "xe_likelihood/data/ancillary_data/xenon1t_1ty.csv")
        self.table = np.loadtxt(self.path, delimiter=",", skiprows=1)
        if (self.table.shape != (16, 7) or not np.isfinite(self.table).all()
                or np.any(self.table[:, :2] <= 0) or np.any(np.diff(self.table[:, 0]) <= 0)):
            raise ValueError("Invalid published XENON1T limit curve")
        self.sha256 = hashlib.sha256(self.path.read_bytes()).hexdigest()

    def evaluate(self, mass, delta, ratio, cn, halo):
        base = dict(name="XENON1T_SI_90pct", source=XENON_SOURCE,
                    method="published_curve_log_log_interpolation_not_joint_likelihood",
                    source_sha256=self.sha256, scope="Elastic isoscalar SI; publication SHM benchmark")
        if delta != 0 or ratio != 1:
            return dict(base, status="not_applicable", reason="No elastic SI limit applied to inelastic or isospin-changing models")
        if halo != Halo() or not self.table[0, 0] <= mass <= self.table[-1, 0]:
            return dict(base, status="unsupported", reason="No halo rescaling or mass extrapolation")
        if cn is None:
            return dict(base, status="not_evaluated", reason="LZ fit produced no coupling")
        limit = float(np.exp(np.interp(np.log(mass), np.log(self.table[:, 0]), np.log(self.table[:, 1]))))
        sigma = float(reduced_mass(mass, MN_GEV)**2 * cn**2 / np.pi * GEV2_CM2)
        return dict(base, status="excluded_under_published_assumptions" if sigma > limit else "not_excluded_by_this_bound",
                    sigma_n_cm2=sigma, limit_cm2=limit, ratio_to_limit=sigma / limit)


def _csv(path, rows):
    with Path(path).open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def run_recast(root, config, output):
    from .search import source_fingerprint, snapshot_sources
    root, out = Path(root), Path(output)
    backend = observation_backend(config.observation)
    validation = json.loads((root / "logs/validation_summary.json").read_text())
    if validation.get("status") != "passed" or validation.get("source_hash") != source_fingerprint(root):
        raise ValueError("Run validate first; source validation gate is stale or failed")
    out.mkdir(parents=True, exist_ok=False)
    xenon = XenonPublishedCurve(root)
    anchor_path = root / "benchmarks/lz_round7_kinematics_20260914/event_anchor.json"
    anchor = json.loads(anchor_path.read_text())
    if anchor["nominal_recoil_keV"] != config.observation.energy_keV:
        raise ValueError("Published event anchor mismatch")
    write_json(out / "config.json", config.model_dump(mode="json"), True)
    protocol = dict(inference_tier="approximate_recast", evaluator_version=RECAST_VERSION,
        interpretation="Hypothesis: one candidate is assigned to DM; remaining data are not fitted. Conditional on that assignment.",
        likelihood="N_ROI - log(dN/dE_observed at 248 keV); free strength MLE=1/N_unit where applicable",
        response="Assumed constant acceptance and Gaussian energy smearing; NOT reconstructed official efficiency/PDF",
        systematic_treatment="23 keV and sqrt(23^2+23^2) keV are alternative surrogate widths; no official nuisance profiling",
        roi="5.4--269.9 keV surrogate reconstructed-NR-energy window",
        background="Not modelled; no signal-vs-background test and no discovery significance",
        high_energy_sideband="Not used: official S1/S2 window cannot be treated as an empty NR-energy bin",
        nuclear="Natural Xe all 9 isotopes, phenomenological high-q Helm, LO constant O1 transition; high-q nuclear accuracy unvalidated",
        solar="Published conditional 1.08 TeV Higgsino bound only; no new capture/annihilation solver",
        xenon="Published elastic isoscalar SI90 curve only; no inelastic extrapolation or likelihood combination",
        tolerances=dict(coarse_fine_relative=.01, coarse_fine_absolute=1e-25),
        cache="New research version; no historical cache is read or rewritten",
        formal_confidence_intervals=False, global_pvalue=None)
    write_json(out / "protocol.json", protocol, True)
    dataset = dict(event_anchor_sha256=hashlib.sha256(anchor_path.read_bytes()).hexdigest(),
                   source_event=anchor, xenon_curve_sha256=xenon.sha256,
                   solar_source=SOLAR_SOURCE, solar_bound_keV=566.,
                   assumptions=config.observation.model_dump(mode="json"))
    dataset_hash = digest(dataset)
    write_json(out / "dataset_manifest.json", dict(dataset, dataset_hash=dataset_hash), True)
    shutil.copy2(anchor_path, out / "published_event_anchor_unchanged.json")
    shutil.copy2(xenon.path, out / "published_xenon1t_curve.csv")
    shutil.copy2(root / "logs/validation_summary.json", out / "validation_summary.json")
    snapshot_sources(root, out)
    scenarios = list(product(config.observation.gaussian_sigma_keV, config.observation.constant_acceptances))
    energy = energy_grid(config.grid_step_keV)
    fine_energy = energy_grid(config.grid_step_keV / 2)
    rows, constraints, integrations, kin, ledger = [], [], [], [], []
    fitted_spectra = []
    points = [("phenomenological_O1", ratio, mass, delta)
              for ratio, mass, delta in product((1., Z_RATIO), config.masses_GeV, config.splittings_keV)]
    points += [("fixed_thermal_higgsino", Z_RATIO, 1080., delta) for delta in config.splittings_keV]
    calls = 0
    for hi, halo in enumerate(config.halos):
        kin.append(dict(halo_index=hi, mass_GeV=1080., maximum_splitting_any_Xe_keV=maximum_splitting(1080., halo),
                        published_solar_bound_keV=566., vlab_kms=halo.vlab_kms,
                        maximum_speed_kms=halo.vesc_kms + halo.vlab_kms))
        for pi, (family, ratio, mass, delta) in enumerate(points):
            cn = GF_GEV_MINUS2 / math.sqrt(2) if family == "fixed_thermal_higgsino" else config.reference_neutron_coupling_GeV_minus2
            cp = ratio * cn
            predictions = []
            for label, en in [("coarse", energy), ("fine", fine_energy)]:
                if calls >= config.max_forward_calls:
                    raise RuntimeError("Forward-call budget exhausted")
                calls += 1
                rate = o1_research_rate(en, mass, delta, cp, cn, halo)
                ledger.append(dict(call=calls, point_id=f"h{hi}-p{pi}", grid=label, energy_points=len(en)))
                predictions.append([backend.moments(en, rate, s, a) for s, a in scenarios])
            reachable = delta < maximum_splitting(mass, halo)
            for si, (sigma, acceptance) in enumerate(scenarios):
                point_id = f"h{hi}-p{pi}-s{si}"
                (nc, ic), (n, intensity) = predictions[0][si], predictions[1][si]
                errors = [abs(x-y)/max(abs(y), 1e-300) for x,y in [(nc,n),(ic,intensity)]]
                valid = all(abs(x-y) <= 1e-25 + .01*abs(y) for x,y in [(nc,n),(ic,intensity)])
                if reachable and (n <= 0 or intensity <= 0):
                    valid = False
                integrations.append(dict(point_id=point_id, count_relative_error=errors[0],
                    intensity_relative_error=errors[1], passed=valid, kinematically_accessible=reachable))
                fit = backend.fit(n, intensity, family == "phenomenological_O1") if valid else dict(
                    status="numerical_resolution_failure", strength=None, nll=None, expected=None)
                if valid and not reachable:
                    fit["status"] = "kinematically_inaccessible"
                fitted_cn = cn * math.sqrt(fit["strength"]) if fit["strength"] is not None else None
                external = [solar_higgsino_constraint(family, mass, delta, halo),
                            xenon.evaluate(mass, delta, ratio, fitted_cn, halo)]
                external += [dict(name=k, status="unsupported", source=None, reason="No model-specific calculation in this recast")
                             for k in ("RelicDensity_independent_calculation", "Collider", "IndirectDetection_other")]
                for item in external:
                    constraints.append(dict(point_id=point_id, **item))
                vetoes = [x["name"] for x in external if x["status"] == "excluded_under_published_assumptions"]
                row = dict(point_id=point_id, family=family, cp_over_cn=ratio, mass_GeV=mass, splitting_keV=delta,
                    halo_index=hi, vlab_kms=halo.vlab_kms, sigma_keV=sigma, assumed_acceptance=acceptance,
                    status=fit["status"], reference_expected_events=n, reference_event_intensity_per_keV=intensity,
                    fitted_strength=fit["strength"], fitted_cn_GeV_minus2=fitted_cn,
                    fitted_sigma_n_cm2=float(reduced_mass(mass,MN_GEV)**2*fitted_cn**2/np.pi*GEV2_CM2) if fitted_cn is not None else None,
                    expected_events=fit["expected"], conditional_nll=fit["nll"],
                    solar_status=external[0]["status"], xenon_status=external[1]["status"],
                    excluded_by_applicable_bound=";".join(vetoes), all_constraints_satisfied=None,
                    global_pvalue=None, inference_tier="approximate_recast")
                rows.append(row)
            # Save reference spectra only for later rendering of the finite grid's best points.
            fitted_spectra.append((f"h{hi}-p{pi}", rate))
    # Rank only within a common assumed response and halo; no Wilks conversion.
    best = []
    for hi, si in product(range(len(config.halos)), range(len(scenarios))):
        group = [r for r in rows if r["halo_index"] == hi and r["point_id"].endswith(f"-s{si}") and r["conditional_nll"] is not None]
        for family in ("phenomenological_O1", "fixed_thermal_higgsino"):
            eligible = [r for r in group if r["family"] == family]
            if eligible:
                b = min(eligible, key=lambda r:r["conditional_nll"])
                best.append(dict(b))
        if group:
            minimum = min(r["conditional_nll"] for r in group)
            for r in group:
                r["delta_twice_nll_within_scenario"] = 2 * (r["conditional_nll"] - minimum)
    for r in rows:
        r.setdefault("delta_twice_nll_within_scenario", None)
    _csv(out / "grid.csv", rows)
    _csv(out / "integration_checks.csv", integrations)
    _csv(out / "higgsino_kinematic_ceiling.csv", kin)
    write_json(out / "constraint_ledger.json", constraints, True)
    write_json(out / "forward_call_ledger.json", ledger, True)
    write_json(out / "best_points_per_scenario.json", best, True)
    selected = {b["point_id"].rsplit("-s",1)[0] for b in best}
    np.savez_compressed(out / "best_reference_spectra.npz", energy_keV=fine_energy,
                        **{key: rate for key,rate in fitted_spectra if key in selected})
    summary = dict(status="completed" if all(x["passed"] for x in integrations) else "completed_with_numerical_failures",
        analysis_id=config.analysis_id, inference_tier="approximate_recast", evaluator_version=RECAST_VERSION,
        source_hash=source_fingerprint(root), dataset_hash=dataset_hash, config_hash=digest(config.model_dump(mode="json")),
        output_dir=str(out), nr_operator_types=1, kinematic_structure_types=2,
        model_hypotheses=["free_isoscalar_O1", "free_Z_ratio_O1", "fixed_thermal_higgsino_1080"],
        coupling_patterns_are_not_new_operators=True, parameter_halo_points=len(points)*len(config.halos),
        response_scenarios_per_point=len(scenarios), likelihood_evaluations=sum(r["conditional_nll"] is not None for r in rows),
        analytic_normalization_fits=sum(r["conditional_nll"] is not None and r["family"] == "phenomenological_O1" for r in rows),
        forward_calls=calls, grid_rows=len(rows), numerical_failures=sum(not x["passed"] for x in integrations),
        toys=0, llm_calls=0, global_pvalue=None, full_LZ_likelihood=False,
        independent_high_q_nuclear_validation=False, independent_solar_calculation=False,
        all_constraints_satisfied=None, production_low_energy_guard_unchanged=True,
        caches="No historical cache reused; source hash and separate research evaluator invalidate cross-version reuse")
    write_json(out / "summary.json", summary, True)
    return summary

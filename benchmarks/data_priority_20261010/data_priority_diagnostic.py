"""Bounded O1 spectral-window diagnostics, not experimental likelihoods.

Read-only reuse of the existing Helm/SHM research branch.  No fit, event
selection, exclusion or significance is inferred from a true-energy window.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

import numpy as np

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.external_o1 import VERSION, nuclei, quadrature, rate_by_element, support
from dm_discovery.schemas import Halo, digest
from dm_discovery.search import snapshot_sources, source_fingerprint

ROOT = Path(__file__).resolve().parents[1]
POINTS = [(500, 0), (1000, 0), (3000, 0), (1000, 200), (1000, 250),
          (1000, 300), (1000, 350), (550, 343.5), (3000, 350)]
WINDOWS = {
    "Xe": {"x1t_true_grid": [.875, 70.125], "low": [14, 225],
           "reference": [225, 271], "high": [271, 800]},
    "CaWO4": {"released_low_window": [.307, 40], "middle": [40, 120],
              "high_diagnostic": [120, 300]},
    "CF3I": {"published_window_ceiling": [7, 100]},
    "C3F8": {"published_window_ceiling": [2.45, 100]},
}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def integrate(mass, delta, halo, order):
    values = {}
    for target, windows in WINDOWS.items():
        edges = sorted({x for bounds in windows.values() for x in bounds})
        e, w = quadrature(target, mass, delta, halo, order, extra=edges)
        rates = rate_by_element(e, target, mass, delta, 1e-8, halo)
        r = sum(rates.values())
        values[target + "/total"] = float(np.dot(w, r))
        for name, (lo, hi) in windows.items():
            mask = (e >= lo) & (e < hi)
            values[target + "/" + name] = float(np.dot(w[mask], r[mask]))
    return values


def ratio(a, b):
    return None if b == 0 else float(a / b)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = ROOT / args.output
    source_hash = source_fingerprint(ROOT)
    validation = json.loads((ROOT / "logs/validation_summary.json").read_text())
    if validation["source_hash"] != source_hash or validation["status"] != "passed":
        raise ValueError("Current source needs a passing validation before fixed-point evaluation")
    out.mkdir(parents=True, exist_ok=False)
    protocol = dict(
        model="one constant, real isoscalar O1 response; c_p=c_n=1e-8 GeV^-2",
        mass_delta_points=POINTS, vlab_kms=[232, 250, 276],
        halo=dict(rho_GeV_cm3=.3, v0_kms=220, vesc_kms=544),
        quadrature_orders=[32, 64], relative_tolerance=.003,
        absolute_tolerance_per_kg_day=1e-12, windows_keV=WINDOWS,
        inference_tier="approximate_recast",
        prediction_level="unselected theoretical true-recoil-energy rates only",
        window_reference="https://arxiv.org/abs/2609.26698 (diagnostic boundaries only)",
        caveats=[
            "No detector response or efficiency, exposures, fitted normalization or observed counts used.",
            "The 225--271 keV reference window is not the official LZ selection.",
            "No claim of zero observed events in any true-energy window.",
            "XENON1T fraction measures spectrum inside its published true-energy grid, not selected events.",
            "CaWO4 and PICO rates do not incorporate nuclear recoil acceptance.",
            "Helm/SHM and isoscalar O1 are conditional assumptions; not all spin-1/2 amplitudes.",
            "Quadrature agreement tests numerical integration, not nuclear or detector validation.",
            "No annual-modulation prediction: three fixed halo-speed scenarios, not time averaging.",
        ],
        source_hash=source_hash, evaluator_version=EVALUATOR_VERSION,
        research_response_version=VERSION, global_pvalue=None,
        official_reproduction=False, experimental_likelihood=None,
    )
    protocol["dataset_hash"] = digest({"synthetic_parameter_grid": POINTS, "windows": WINDOWS,
                                       "vlab": protocol["vlab_kms"], "halo": protocol["halo"]})
    write(out / "protocol.json", protocol)  # Declared before evaluating the grid.
    shutil.copy2(__file__, out / Path(__file__).name)
    shutil.copy2(ROOT / "logs/validation_summary.json", out / "validation_summary.json")
    snapshot_sources(ROOT, out)
    rows = []
    all_errors = []
    for mass, delta in POINTS:
        for speed in protocol["vlab_kms"]:
            halo = Halo(vlab_kms=speed)
            low_order = integrate(mass, delta, halo, 32)
            high_order = integrate(mass, delta, halo, 64)
            errors = {k: abs(low_order[k] - high_order[k]) for k in high_order}
            passed = all(errors[k] <= 1e-12 + .003 * abs(high_order[k]) for k in errors)
            relative = {k: ratio(errors[k], abs(high_order[k])) for k in errors}
            all_errors.extend(x for x in relative.values() if x is not None)
            reference = high_order["Xe/reference"]
            ratios = {key + "_to_Xe_reference": ratio(high_order[key], reference)
                      for key in ["Xe/low", "Xe/high", "CaWO4/high_diagnostic",
                                  "CaWO4/released_low_window", "CF3I/published_window_ceiling",
                                  "C3F8/published_window_ceiling"]}
            ratios["Xe_fraction_in_X1T_true_grid"] = ratio(high_order["Xe/x1t_true_grid"], high_order["Xe/total"])
            ranges = {}
            for target in WINDOWS:
                intervals = [x["energy_interval_keV"] for x in support(target, mass, delta, halo)
                             if x["energy_interval_keV"] is not None]
                ranges[target] = None if not intervals else [min(x[0] for x in intervals), max(x[1] for x in intervals)]
            rows.append(dict(mass_GeV=mass, delta_keV=delta, vlab_kms=speed,
                             rates_per_kg_day=high_order, ratios=ratios,
                             physical_energy_range_keV=ranges, quadrature_passed=passed,
                             quadrature_relative_error=relative, quadrature_absolute_error=errors))
    write(out / "results.json", rows)
    # Independent elementary kinematic threshold, not a new nuclear response.
    vmax = (544 + 232) / 299792.458
    threshold = []
    for target, element, a in [("Xe", "Xe", 131), ("CaWO4", "W", 184),
                               ("CF3I", "I", 127), ("C3F8", "F", 19)]:
        nucleus = next(x for x in nuclei(target) if x["element"] == element and x["A"] == a)
        ma = nucleus["nuclear_mass_GeV"]
        mu = 1000 * ma / (1000 + ma)
        threshold.append(dict(isotope=f"{element}-{a}", reduced_mass_GeV=mu,
                              maximum_delta_keV=.5 * mu * vmax**2 * 1e6))
    write(out / "kinematic_thresholds.json", threshold)
    summary = dict(status="passed" if all(x["quadrature_passed"] for x in rows) else "numerical_review_required",
                   source_hash=source_hash, evaluator_version=EVALUATOR_VERSION,
                   research_response_version=VERSION, dataset_hash=protocol["dataset_hash"],
                   inference_tier=protocol["inference_tier"], prediction_level=protocol["prediction_level"],
                   independent_structures=1, mass_splitting_points=len(POINTS), halo_scenarios=3,
                   evaluated_scenarios=len(rows), numerical_orders=2,
                   target_spectrum_evaluations=len(rows) * 2 * len(WINDOWS),
                   integration_comparisons=sum(len(x["quadrature_relative_error"]) for x in rows),
                   max_quadrature_relative_error=max(all_errors),
                   fits=0, toys=0, llm_calls=0, global_pvalue=None, official_reproduction=False,
                   script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    write(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())

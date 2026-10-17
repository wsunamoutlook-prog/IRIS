"""Conditional high-energy CRESST diagnostic; never an official constraint.

The four-event selection and high-energy response are not a released likelihood.
We ask what rate-weighted efficiency a literature-inspired selection would need,
using already fixed LZ-proxy-normalized models. No fitting or theory search.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil

import numpy as np
from scipy.optimize import brentq

from dm_discovery.external_o1 import VERSION, poisson_signal_upper, quadrature, rate_by_element
from dm_discovery.schemas import Halo, digest
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.storage import write_json

ROOT = Path(__file__).resolve().parents[1]
EXPOSURE = 52.2  # kg of full CaWO4 crystal times day; original paper's rounding
OBSERVED = 4    # literature figure-based scenario, NOT the official <=40 keV AR


def expected_raw(row, order):
    halo = Halo.model_validate(row['halo'])
    energy, weight = quadrature('CaWO4', row['mass_GeV'], row['delta_keV'], halo,
                                order, extra=[30., 120.])
    mask = (energy >= 30.) & (energy <= 120.)
    rates = rate_by_element(energy[mask], 'CaWO4', row['mass_GeV'], row['delta_keV'],
                            row['cp_GeV_minus2'], halo)
    # Stoichiometry already includes the tungsten mass fraction. Do not multiply
    # by 0.64 here: the separate 0.64 scenario below is an assumed efficiency.
    return {element: float(EXPOSURE * np.dot(weight[mask], rate))
            for element, rate in rates.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', default='benchmarks/lz_external_crosscheck_20260923')
    parser.add_argument('--audit', default='data/cresst_high_energy_audit_20260923')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    src, audit, out = (ROOT / args.input, ROOT / args.audit, ROOT / args.output)
    source_hash = source_fingerprint(ROOT)
    previous = json.loads((src / 'summary.json').read_text())
    validation = json.loads((ROOT / 'logs/validation_summary.json').read_text())
    if (previous['source_hash'] != source_hash or validation['source_hash'] != source_hash
            or validation['status'] != 'passed'):
        raise ValueError('Source must match validated fixed-model results')
    source_manifest = json.loads((audit / 'manifest.json').read_text())
    for entry in source_manifest['sources']:
        if entry.get('http_status') != 200 or hashlib.sha256(
                (audit / entry['file']).read_bytes()).hexdigest() != entry['sha256']:
            raise ValueError('Source download missing or changed')
    inputs = json.loads((src / 'fixed_models.json').read_text())
    if len(inputs) != 15 or any('cp_GeV_minus2' not in row for row in inputs):
        raise ValueError('Expected the existing 15 fixed scenarios, no silent skips')
    if any(row['cp_GeV_minus2'] != row['cn_GeV_minus2'] or row['lz_acceptance'] != .5
           for row in inputs):
        raise ValueError('This diagnostic requires isoscalar coupling and LZ proxy acceptance 0.5')

    out.mkdir(parents=True, exist_ok=False)
    snapshot_sources(ROOT, out)
    shutil.copy2(__file__, out / Path(__file__).name)
    shutil.copy2(src / 'fixed_models.json', out / 'input_fixed_models.json')
    shutil.copy2(audit / 'manifest.json', out / 'source_manifest.json')
    dataset = dict(
        sources=source_manifest, upstream_dataset_hash=previous['dataset_hash'],
        input_results_sha256=hashlib.sha256((src / 'fixed_models.json').read_bytes()).hexdigest(),
        observed_count=OBSERVED, exposure_kg_day=EXPOSURE, window_keV=[30., 120.],
        observation_kind='literature_figure_based_recast_scenario',
        complete_high_energy_event_catalog=False, selection_efficiency_released=False,
        calibrated_energy_migration=False, official_high_energy_likelihood=False,
        official_published_AR_upper_keV=40.,
        references={
            'experiment': 'https://arxiv.org/html/1509.01515v2#S6',
            'recast': 'https://arxiv.org/html/1608.02662v2#S4',
            'forecast': 'https://arxiv.org/html/2609.01475v1',
            'data_index': 'https://cresst-experiment.org/papers/data'},
        open_requirements=['complete event list and fixed selection definition',
                           'energy/NR selection efficiency for that selection',
                           'high-energy migration and scale uncertainties'],
    )
    dataset_hash = digest(dataset)
    write_json(out / 'dataset.json', dataset, True)
    # Write the protocol BEFORE computing any new rates or selecting outcomes.
    write_json(out / 'protocol.json', dict(
        inference_tier='approximate_recast', evaluator_version=VERSION,
        source_hash=source_hash, dataset_hash=dataset_hash,
        order_pair=[32, 64], relative_tolerance=.003, absolute_count_tolerance=1e-10,
        poisson_cdf_tolerance=1e-12, poisson_root_tolerance=1e-10,
        mass_points='unchanged five points and three halo scenarios from round 17',
        energy_response='ideal measured=true energy ONLY for this diagnostic',
        response='unknown spectrum-weighted efficiency; optional flat 0.64 scenario',
        statistics='one-sided P(N<=4 | s90)=0.1, no background subtraction',
        coverage='conditional on a complete, fixed four-event selection; not established for figure selection',
        efficiency_threshold='s90 / raw_counts; values above one are retained, not clipped',
        lz_acceptance_scenarios=[.25, .5, .75],
        no_joint_counting='Do not combine with overlapping official Lise AR or with duplicate LZ observations',
        parameter_fits=0, toys=0, llm_calls=0, global_pvalue=None,
        official_reproduction=False, full_constraint_decision=None,
    ), True)

    upper = poisson_signal_upper(OBSERVED)
    # Independent small-n CDF sum, without the production chi-square quantile.
    def poisson_cdf(mean):
        return math.exp(-mean) * sum(mean**k / math.factorial(k) for k in range(OBSERVED + 1))

    independent_upper = brentq(lambda mean: poisson_cdf(mean) - .1, 0., 100., xtol=1e-13)
    stats_ok = abs(poisson_cdf(upper) - .1) <= 1e-12 and abs(upper-independent_upper) <= 1e-10
    stats = dict(signal_upper_90=upper, independent_upper_90=independent_upper,
                 cdf_at_upper=poisson_cdf(upper), passed=stats_ok,
                 literature_quoted_upper=6.7, cdf_at_literature_upper=poisson_cdf(6.7),
                 note='The literature value is not adopted; it differs from our explicitly defined inversion.')
    write_json(out / 'poisson_verification.json', stats, True)
    rows = []
    for row in inputs:
        coarse, fine = expected_raw(row, 32), expected_raw(row, 64)
        errors = {k: abs(coarse[k] - fine[k]) for k in fine}
        passed = all(errors[k] <= 1e-10 + .003 * abs(fine[k]) for k in fine)
        raw = sum(fine.values())
        threshold = upper / raw if raw > 0 else None
        sensitivity = []
        for lz_acceptance in [.25, .5, .75]:
            scaled_raw = raw * .5 / lz_acceptance
            sensitivity.append(dict(lz_proxy_acceptance=lz_acceptance,
                raw_count=scaled_raw,
                critical_efficiency=upper/scaled_raw if scaled_raw > 0 else None,
                assumed_cresst_efficiency=.64, assumed_selected_count=.64 * scaled_raw,
                exceeds_conditional_count_bound=bool(.64 * scaled_raw > upper)))
        rows.append(dict(mass_GeV=row['mass_GeV'], delta_keV=row['delta_keV'],
            halo=row['halo'], cp_GeV_minus2=row['cp_GeV_minus2'],
            raw_counts_by_element=fine, raw_counts=raw, signal_upper_90=upper,
            critical_efficiency=threshold,
            bound_reachable_with_efficiency_at_most_one=bool(raw > upper),
            assumed_efficiency_064_count=.64 * raw,
            conditional_tension_at_assumed_064=bool(.64 * raw > upper),
            lz_acceptance_sensitivity=sensitivity,
            quadrature_absolute_errors=errors, numerical_checks_passed=passed,
            full_constraint_decision=None, global_pvalue=None))
    write_json(out / 'results.json', rows, True)
    passed = stats_ok and all(row['numerical_checks_passed'] for row in rows)
    summary = dict(status='passed' if passed else 'numerical_review_required',
        meaning='Numerical diagnostic passed, not experimental compatibility or exclusion',
        inference_tier='approximate_recast', source_hash=source_hash,
        dataset_hash=dataset_hash, evaluator_version=VERSION,
        independent_structures=1, fixed_mass_splitting_points=5, halo_scenarios=len(rows),
        vector_rate_calls=2 * len(rows), quadrature_comparisons=3 * len(rows),
        parameter_fits=0, toys=0, llm_calls=0,
        numerical_max_absolute_count_error=max(max(r['quadrature_absolute_errors'].values()) for r in rows),
        signal_upper_90=upper,
        conditional_tensions_at_assumed_064=sum(r['conditional_tension_at_assumed_064'] for r in rows),
        global_pvalue=None, official_reproduction=False, full_constraint_decision=None,
    )
    write_json(out / 'summary.json', summary, True)
    write_json(out / 'file_hashes.json', {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(out.iterdir()) if p.is_file()}, True)
    print(json.dumps(summary, indent=2))
    return 0 if passed else 2


if __name__ == '__main__':
    raise SystemExit(main())

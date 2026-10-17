"""Independent count-profile and synthetic response checks, not LZ shape validation.

Reference profiling uses Poisson-deviance residuals + Gaussian residuals with
least_squares and a softmax neutron partition. Production uses analytic-gradient
SLSQP and affine exclusive fractions. Only measured inputs are shared.
"""
from pathlib import Path
import argparse
import json
import math
import numpy as np
from scipy.optimize import least_squares
from scipy.special import softmax
from scipy.stats import poisson

from dm_discovery.experiment_likelihood import ExperimentLikelihood, ExperimentSpec
from dm_discovery.lz_experiment import load_observations, count_baseline, observed_bins, DEFAULT_ARCHIVE
from dm_discovery.signal_contract import RecoilPrediction, SelectedResponse, fold_prediction
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.storage import write_json

ROOT = Path(__file__).resolve().parents[1]


def reference_profile(bg, observed, signal):
    B = np.array([[c['prefit_selected_counts'][s] for c in bg['components']]
                  for s in ['science', 'prompt', 'delayed']])
    widths = np.array([c['science_sigma']/c['prefit_selected_counts']['science'] for c in bg['components']])
    nbg = len(widths); n = np.array(observed, float)
    p0, d0 = bg['neutron_prompt_probability'], bg['neutron_delayed_probability']
    tag_width = np.array([bg['neutron_prompt_sigma'], bg['neutron_delayed_sigma']])
    prompt, delayed = bg['unrelated_prompt_probability'], bg['unrelated_delayed_probability']
    S = np.array([1, prompt/(1-prompt-delayed), delayed/(1-prompt-delayed)])
    initial = np.r_[np.ones(nbg), 3., math.log(p0/(1-p0-d0)), math.log(d0/(1-p0-d0))]
    lower = np.r_[np.zeros(nbg+1), -20., -20.]
    upper = np.r_[np.full(nbg, 10), 1000., 20., 20.]
    if signal is None:
        initial = np.r_[initial, 5.]; lower = np.r_[lower, 0.]; upper = np.r_[upper, 2000.]
    def residual(x):
        partition = softmax([0, x[nbg+1], x[nbg+2]])
        s = x[-1] if signal is None else signal
        mu = B@x[:nbg]+x[nbg]*partition+s*S
        # Independent residual representation, continuous at the saturated mean.
        delta = (mu-n)/n
        half = n*(delta-np.log1p(delta))
        if np.any(half < 0): raise ArithmeticError('Negative deviance from reference arithmetic')
        deviance = np.sign(mu-n)*np.sqrt(2*half)
        return np.r_[deviance, (x[:nbg]-1)/widths, (partition[1:]-[p0, d0])/tag_width]
    fit = least_squares(residual, initial, bounds=(lower, upper), x_scale='jac',
                        ftol=1e-12, xtol=1e-12, gtol=1e-10, max_nfev=2500)
    constant = -poisson.logpmf(n, n).sum()+np.log(np.r_[widths, tag_width]*math.sqrt(2*math.pi)).sum()
    return dict(nll=float(fit.cost+constant), success=bool(fit.success), evaluations=int(fit.nfev),
                signal_strength=float(fit.x[-1]) if signal is None else float(signal))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--output', required=True); args = parser.parse_args()
    out = ROOT/args.output; out.mkdir(parents=True, exist_ok=False)
    sh = source_fingerprint(ROOT)
    validation = json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation.get('status') != 'passed' or validation.get('source_hash') != sh:
        raise ValueError('Validate current sources first')
    protocol = dict(profile_nll_absolute_tolerance=5e-6, response_count_absolute_tolerance=1e-12,
        note='Numerical statistical/response checks. No independent detector or background PDF validation.',
        profile_reference='Poisson deviance least_squares, softmax transfer, finite-difference derivatives',
        response_reference='independent scalar loops and exact integrals of a linear synthetic rate')
    write_json(out/'protocol.json', protocol, True); snapshot_sources(ROOT, out)
    data = load_observations(ROOT/DEFAULT_ARCHIVE)
    bg = json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    spec = count_baseline(data, bg); engine = ExperimentLikelihood(spec)
    comparisons = []
    for strength in [0., 100., None]:
        production = engine.profile({} if strength is None else {'signal_strength': strength}, max_evaluations=1600)
        reference = reference_profile(bg, [1710, 66, 55], strength)
        error = abs(production['evaluation']['nll']-reference['nll'])
        comparisons.append(dict(signal_strength=strength, production=production, reference=reference,
            absolute_nll_error=error, passed=bool(production['converged'] and reference['success'] and error <= protocol['profile_nll_absolute_tolerance'])))
    # Observe all actual points and all empty bins. This is an import audit, not a shape fit.
    bins = observed_bins(data, x_edges=[3, 20, 50, 100, 200, 400, 600], y_edges=[2.8, 3.2, 3.5, 3.8, 4, 4.2])
    write_json(out/'real_2d_observed_bins.json', [s.model_dump(mode='json') for s in bins], True)
    edges = np.array([0., 1., 3.]); mean_rate = 1+2*(edges[:-1]+edges[1:])/2
    p = RecoilPrediction(model_id='synthetic-linear-recoil-rate', target_id='synthetic-Xe', origin='synthetic', true_energy_edges_keV=edges.tolist(),
        differential_rate=mean_rate.tolist(), units='events_per_kg_day_keV', within_bin_convention='piecewise_constant_differential_rate',
        outside_rate_per_kg_day=0, outside_support_evidence='synthetic compact support [0,3]', physics_metadata={})
    matrices = dict(science=[[.2, .1], [.3, .2]], prompt=[[.05, .1]], delayed=[[.1, .05]])
    r = SelectedResponse(response_id='synthetic-numerical-example', target_id='synthetic-Xe', provenance='declared synthetic probabilities', quality='synthetic',
        true_energy_edges_keV=edges.tolist(), exposure_kg_day=7., probability_by_sample=matrices,
        selection_ids={k:'synthetic-'+k for k in matrices}, binning_ids={k:'synthetic-'+k for k in matrices},
        convention='probability_including_selection_excluding_exposure', energy_average='uniform_within_true_energy_bin',
        sample_independence='exclusive_categories_of_same_exposure')
    folded = fold_prediction(p, r)
    reference_counts = {k: [sum(7*prob*((hi+hi*hi)-(lo+lo*lo)) for prob,lo,hi in zip(row,edges[:-1],edges[1:]))
                             for row in rows] for k,rows in matrices.items()}
    count_error = max(abs(a-b) for k in matrices for a,b in zip(folded['expected_counts'][k], reference_counts[k]))
    write_json(out/'profile_comparisons.json', comparisons, True)
    write_json(out/'response_comparison.json', dict(production=folded, reference=reference_counts, max_absolute_error=count_error), True)
    summary = dict(status='passed' if all(c['passed'] for c in comparisons) and count_error <= protocol['response_count_absolute_tolerance'] else 'failed',
        source_hash=sh, dataset_hash=engine.dataset_hash, evaluator_version='experiment-poisson-shared-transfer-1.0.0',
        inference_tier='approximate_recast', purpose='numerical_validation_only', profile_comparisons=3,
        profile_observation_tier='approximate_recast', response_check_tier='synthetic_test',
        max_profile_nll_absolute_error=max(c['absolute_nll_error'] for c in comparisons),
        max_response_count_absolute_error=count_error, official_LZ_shape_validation=False, global_pvalue=None)
    write_json(out/'summary.json', summary, True); print(json.dumps(summary, indent=2))
    return 0 if summary['status']=='passed' else 2


if __name__ == '__main__': raise SystemExit(main())

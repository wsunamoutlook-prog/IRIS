"""Independent statistical references and real-release integrity checks."""
import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import minimize_scalar
from scipy.stats import poisson, multivariate_normal

from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood
from dm_discovery.lz_experiment import load_observations, observed_bins, count_baseline, DEFAULT_ARCHIVE
from dm_discovery.signal_contract import RecoilPrediction, SelectedResponse, fold_prediction, signal_component, histogram_observations

ROOT = Path(__file__).resolve().parents[1]


def spec_dict():
    return dict(analysis_id='test-statistical-fixture', inference_tier='synthetic_test', observations_kind='synthetic',
        representation='sample_totals', data_source_hash='synthetic-independent-reference',
        samples=[dict(name='science', event_sample_id='toy-science', counts=[5], selection_id='s', binning_id='one'),
                 dict(name='control', event_sample_id='toy-control', counts=[7], selection_id='c', binning_id='one')],
        parameters=[dict(name='signal_strength', lower=0, upper=30, initial=1, role='signal'),
                    dict(name='beta', lower=0, upper=5, initial=1, role='background')],
        components=[dict(name='signal', normalization='signal_strength', expected_counts=dict(science=[1], control=[0]), source='toy'),
                    dict(name='background', normalization='beta', expected_counts=dict(science=[2], control=[6]), source='toy')],
        auxiliary=dict(names=['beta'], observation=[1], covariance=[[.25]], independence='independent_of_event_samples'),
        sample_independence='conditionally_independent_disjoint_event_samples',
        count_convention='bin_integrated_counts_exposure_and_selection_applied_once', assumptions=[])


def test_shared_background_and_one_auxiliary_against_scipy_distribution():
    e = ExperimentLikelihood(ExperimentSpec.model_validate(spec_dict()))
    for signal, beta in [(0, .8), (2, 1), (8, 1.5)]:
        r = e.evaluate(dict(signal_strength=signal, beta=beta))
        ref = -poisson.logpmf(5, signal+2*beta)-poisson.logpmf(7, 6*beta)
        ref -= multivariate_normal.logpdf([beta], mean=[1], cov=[[.25]])
        assert r['nll'] == pytest.approx(ref, abs=1e-12)
        json.dumps(r, allow_nan=False)


def test_profile_against_independent_scalar_reference():
    e = ExperimentLikelihood(ExperimentSpec.model_validate(spec_dict()))
    for s in [0., 1., 8.]:
        fit = e.profile({'signal_strength': s})
        ref = minimize_scalar(lambda b: -poisson.logpmf(5, s+2*b)-poisson.logpmf(7, 6*b)
                              -multivariate_normal.logpdf([b], mean=[1], cov=[[.25]]), bounds=(.001, 5), method='bounded')
        assert fit['converged'], fit
        assert fit['evaluation']['nll'] == pytest.approx(ref.fun, abs=1e-8)
        assert fit['evaluation']['parameter_values']['beta'] == pytest.approx(ref.x, abs=1e-5)


def test_free_signal_mle_analytic_and_boundary():
    d = spec_dict(); d['samples'] = d['samples'][:1]; d['parameters'] = d['parameters'][:1]
    d['components'] = d['components'][:1]; del d['components'][0]['expected_counts']['control']; d['auxiliary'] = None
    for count in [0, 5]:
        d['samples'][0]['counts'] = [count]
        fit = ExperimentLikelihood(ExperimentSpec.model_validate(d)).profile()
        assert fit['converged']
        assert fit['evaluation']['parameter_values']['signal_strength'] == pytest.approx(count, abs=1e-5)
    d['samples'][0]['counts'] = [1]
    e = ExperimentLikelihood(ExperimentSpec.model_validate(d))
    r = e.evaluate({'signal_strength': 0})
    assert r['status'] == 'impossible' and r['nll'] is None
    json.dumps(r, allow_nan=False)


def test_empty_bin_poisson_penalty_is_retained():
    d = spec_dict(); d['samples'][0]['counts'] = [5, 0]
    d['components'][0]['expected_counts']['science'] = [1, 3]
    d['components'][1]['expected_counts']['science'] = [2, 0]
    r = ExperimentLikelihood(ExperimentSpec.model_validate(d)).evaluate({'signal_strength': 2, 'beta': 1})
    old = ExperimentLikelihood(ExperimentSpec.model_validate(spec_dict())).evaluate({'signal_strength': 2, 'beta': 1})
    assert r['nll']-old['nll'] == pytest.approx(6)


def transfer_dict():
    d = spec_dict(); d['parameters'].append(dict(name='tag', lower=0, upper=1, initial=.3, role='tagging'))
    d['components'][1]['expected_counts'] = dict(science=[10], control=[10])
    d['components'][1]['fractions'] = dict(science=dict(offset=1, coefficients={'tag': -1}),
                                         control=dict(offset=0, coefficients={'tag': 1}))
    d['auxiliary'] = dict(names=['beta', 'tag'], observation=[1, .3], covariance=[[.25, .01], [.01, .04]],
                          independence='independent_of_event_samples')
    return d


def test_transfer_conservation_correlated_aux_and_analytic_gradient():
    e = ExperimentLikelihood(ExperimentSpec.model_validate(transfer_dict()))
    point = dict(signal_strength=2, beta=1.3, tag=.4); x = e._vector(point)
    value, gradient, _, _ = e._compute(x)
    ref = -poisson.logpmf(5, 2+13*.6)-poisson.logpmf(7, 13*.4)
    ref -= multivariate_normal.logpdf([1.3, .4], mean=[1, .3], cov=[[.25, .01], [.01, .04]])
    assert value == pytest.approx(ref, abs=1e-12)
    r = e.evaluate(point)
    assert sum(s['expected'] for s in r['samples'].values()) == pytest.approx(15)
    for i in range(len(x)):
        h = np.eye(len(x))[i]*1e-5
        numerical = (e._compute(x+h)[0]-e._compute(x-h)[0])/2e-5
        assert gradient[i] == pytest.approx(numerical, abs=2e-8)
    assert e.profile({'signal_strength': 2})['converged']


@pytest.mark.parametrize('mutation', ['duplicate_sample', 'duplicate_id', 'negative_template', 'float_count',
                                    'nan_template', 'bad_fraction', 'wrong_tier', 'extra_sample'])
def test_reject_bad_statistical_contracts(mutation):
    d = transfer_dict()
    if mutation == 'duplicate_sample': d['samples'][1]['name'] = 'science'
    if mutation == 'duplicate_id': d['samples'][1]['event_sample_id'] = 'toy-science'
    if mutation == 'negative_template': d['components'][0]['expected_counts']['science'] = [-1]
    if mutation == 'float_count': d['samples'][0]['counts'] = [1.]
    if mutation == 'nan_template': d['components'][0]['expected_counts']['science'] = [float('nan')]
    if mutation == 'bad_fraction': d['components'][1]['fractions']['science']['offset'] = .9
    if mutation == 'wrong_tier': d['observations_kind'] = 'real'
    if mutation == 'extra_sample': d['components'][0]['expected_counts']['unobserved'] = [1]
    with pytest.raises(ValueError): ExperimentSpec.model_validate(d)


def test_profile_hard_budget_and_revalidation():
    s = ExperimentSpec.model_validate(transfer_dict()); e = ExperimentLikelihood(s)
    r = e.profile(max_evaluations=3)
    assert r['optimizer_evaluations'] <= 3 and not r['converged']
    assert r['status'] == 'budget_exhausted'
    # Pydantic model_copy must not bypass nested construction checks.
    with pytest.raises(ValueError): ExperimentLikelihood(s.model_copy(update={'observations_kind': 'real'}))


def test_real_release_import_counts_candidate_and_unmodified_hash(tmp_path):
    d = load_observations(ROOT/DEFAULT_ARCHIVE)
    assert [len(s['events']) for s in d['samples'].values()] == [1710, 66, 55]
    c = d['samples']['science']['events'][1076]
    assert c == pytest.approx([540.07916, 3.966964])
    bins = observed_bins(d, x_edges=[3, 50, 200, 600], y_edges=[2.8, 3.5, 4.2])
    assert [sum(s.counts) for s in bins] == [1710, 66, 55]
    with pytest.raises(ValueError): observed_bins(d, x_edges=[3, 500], y_edges=[2.8, 4.2])
    damaged = tmp_path/'release.tar.gz'; damaged.write_bytes((ROOT/DEFAULT_ARCHIVE).read_bytes()+b'changed')
    with pytest.raises(ValueError, match='hash'): load_observations(damaged)


def test_actual_count_baseline_matches_independent_distribution_at_fixed_point():
    data = load_observations(ROOT/DEFAULT_ARCHIVE)
    b = json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    e = ExperimentLikelihood(count_baseline(data, b))
    p = dict(zip(e.names, e.initial)); p['signal_strength'] = 10; p['neutron_total'] = 3
    r = e.evaluate(p)
    bmu = np.array([sum(row['prefit_selected_counts'][k] for row in b['components']) for k in ['science', 'prompt', 'delayed']])
    mu = bmu+10*np.array([1, .0001/.9713, .0286/.9713])+3*np.array([.08, .05, .87])
    a = e.spec.auxiliary
    ref = -poisson.logpmf([1710, 66, 55], mu).sum()
    ref -= multivariate_normal.logpdf([p[n] for n in a.names], mean=a.observation, cov=a.covariance)
    assert r['nll'] == pytest.approx(ref, abs=3e-11)
    assert 'neutron_total' not in a.names  # no invented neutron-rate prior
    assert r['inference_tier'] == 'approximate_recast' and not r['full_LZ_likelihood']


def response_inputs():
    p = dict(model_id='amplitude-test', target_id='synthetic-Xe', origin='amplitude', true_energy_edges_keV=[0, 1, 3],
             differential_rate=[2, 4], units='events_per_kg_day_keV',
             within_bin_convention='piecewise_constant_differential_rate', outside_rate_per_kg_day=0,
             outside_support_evidence='synthetic compact support', physics_metadata={'halo': 'toy'})
    r = dict(response_id='synthetic-probabilities', target_id='synthetic-Xe', provenance='analytic synthetic matrix', quality='synthetic',
             true_energy_edges_keV=[0, 1, 3], exposure_kg_day=10,
             probability_by_sample={'science': [[.2, .1], [.3, .2]], 'control': [[.1, .2]]},
             selection_ids={'science': 's', 'control': 'c'}, binning_ids={'science': 'two', 'control': 'one'},
             convention='probability_including_selection_excluding_exposure', energy_average='uniform_within_true_energy_bin',
             sample_independence='exclusive_categories_of_same_exposure')
    return p, r


def test_amplitude_origin_fold_units_efficiency_and_exposure_once():
    p, r = response_inputs(); f = fold_prediction(RecoilPrediction(**p), SelectedResponse(**r))
    assert f['expected_counts']['science'] == pytest.approx([12, 22])
    assert f['expected_counts']['control'] == pytest.approx([18])
    d = spec_dict(); d['samples'][0].update(counts=[1, 0], binning_id='two')
    from dm_discovery.experiment_likelihood import ObservedBins
    samples = [ObservedBins(**s) for s in d['samples']]
    component = signal_component(f, samples, observations_kind='synthetic')
    assert component.expected_counts['science'] == (12, 22)
    with pytest.raises(ValueError, match='Synthetic'): signal_component(f, samples, observations_kind='real')


@pytest.mark.parametrize('failure', ['negative', 'tail', 'mismatch', 'probability', 'wrong_target'])
def test_response_support_and_nonphysical_inputs_fail_closed(failure):
    p, r = response_inputs()
    if failure == 'negative':
        p['differential_rate'] = [-1, 4]
        with pytest.raises(ValueError): RecoilPrediction(**p)
    elif failure == 'tail':
        p['outside_rate_per_kg_day'] = .1
        f = fold_prediction(RecoilPrediction(**p), SelectedResponse(**r))
        assert f['status'] == 'response_unsupported' and f['expected_counts'] is None
        with pytest.raises(ValueError): signal_component(f, [], observations_kind='real')
    elif failure == 'mismatch':
        p['true_energy_edges_keV'] = [0, 1, 4]
        with pytest.raises(ValueError): fold_prediction(RecoilPrediction(**p), SelectedResponse(**r))
    elif failure == 'probability':
        r['probability_by_sample']['science'] = [[.9, .9], [.9, .9]]
        with pytest.raises(ValueError): SelectedResponse(**r)
    else:
        p['target_id'] = 'synthetic-Ar'
        with pytest.raises(ValueError, match='target'): fold_prediction(RecoilPrediction(**p), SelectedResponse(**r))


def test_2d_binning_keeps_zero_bins_and_last_edge_no_silent_cuts():
    h = histogram_observations([[0, 0], [1, 1], [2, 2]], [0, 1, 2], [0, 1, 2])
    assert h['counts'] == [1, 0, 0, 2]
    with pytest.raises(ValueError): histogram_observations([[3, 0]], [0, 1, 2], [0, 1, 2])

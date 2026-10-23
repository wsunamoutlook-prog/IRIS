"""Independent analytic and numerical checks of the synthetic joint likelihood."""
import json
import math

import numpy as np
import pytest
from scipy.optimize import minimize_scalar
from scipy.stats import multivariate_normal, poisson

from dm_discovery.joint_likelihood import (
    BackgroundComponent, GaussianAuxiliary, JointLikelihood,
    JointLikelihoodSpec, NuisanceNormalization, PoissonSample,
)

CONVENTION = "expected_counts_including_exposure_and_selection"
INDEPENDENCE = "conditionally_independent_disjoint_event_samples"


def sample(name="search", counts=(8,), signal=(2.,), backgrounds=None, exposure=100.):
    if backgrounds is None:
        backgrounds = [{"name": "background", "nuisance": "b", "expected_counts": (3.,)}]
    return PoissonSample(name=name, event_sample_id=f"events-{name}", counts=counts,
                         signal_expected_counts=signal, backgrounds=backgrounds,
                         exposure_kg_day=exposure, template_convention=CONVENTION,
                         bin_independence="disjoint_poisson_bins")


def make_spec(samples=None, nuisances=None, auxiliary=None):
    return JointLikelihoodSpec(analysis_id="synthetic-joint-unit-fixture",
                               samples=[sample()] if samples is None else samples,
                               nuisances=[{"name": "b", "upper": 5.}] if nuisances is None else nuisances,
                               auxiliary=auxiliary, sample_independence=INDEPENDENCE)


def auxiliary(names=("b",), observation=(1.,), covariance=((.25,),)):
    return GaussianAuxiliary(names=names, observation=observation, covariance=covariance,
                             independence="independent_of_event_samples")


def test_joint_fixed_nll_matches_independent_probability_densities():
    search = sample(counts=(6, 0), signal=(1., 2.), backgrounds=[
        {"name": "beta", "nuisance": "shared", "expected_counts": (3., 1.)},
        {"name": "gamma", "nuisance": "local", "expected_counts": (2., 0.)},
    ])
    control = sample("control", counts=(4,), signal=(0.,), backgrounds=[
        {"name": "calibration", "nuisance": "shared", "expected_counts": (5.,)},
    ])
    cov = np.array([[.25, .06], [.06, .09]])
    aux = auxiliary(("local", "shared"), (1.1, .9), cov)
    spec = make_spec([search, control], [{"name": "shared", "upper": 4.}, {"name": "local", "upper": 3.}], aux)
    result = JointLikelihood(spec).evaluate(2., {"shared": .8, "local": 1.2})
    expected = np.array([2. + .8 * 3 + 1.2 * 2, 4. + .8, .8 * 5])
    expected_nll = -poisson.logpmf([6, 0, 4], expected).sum() - multivariate_normal.logpdf([1.2, .8], mean=[1.1, .9], cov=cov)
    assert result.nll == pytest.approx(expected_nll, abs=1e-12)
    assert result.expected_counts["search"] == pytest.approx(expected[:2])
    assert result.auxiliary_nll == pytest.approx(-multivariate_normal.logpdf([1.2, .8], mean=[1.1, .9], cov=cov))
    assert result.inference_tier == "synthetic_test"
    assert result.analysis_id == spec.analysis_id
    assert len(result.dataset_hash) == 64
    assert json.loads(result.model_dump_json())["status"] == "finite"


def test_shared_auxiliary_is_counted_once_and_component_splitting_is_invariant():
    one = sample(counts=(10,), signal=(0.,), backgrounds=[
        {"name": "a", "nuisance": "b", "expected_counts": (6.,)}])
    split = sample(counts=(10,), signal=(0.,), backgrounds=[
        {"name": "a1", "nuisance": "b", "expected_counts": (2.,)},
        {"name": "a2", "nuisance": "b", "expected_counts": (4.,)}])
    control = sample("control", counts=(0,), signal=(0.,), backgrounds=[
        {"name": "control", "nuisance": "b", "expected_counts": (0.,)}])
    a = JointLikelihood(make_spec([one], auxiliary=auxiliary())).evaluate(0., {"b": 2.})
    b = JointLikelihood(make_spec([split, control], auxiliary=auxiliary())).evaluate(0., {"b": 2.})
    assert a.nll == b.nll
    assert a.auxiliary_nll == b.auxiliary_nll
    assert b.auxiliary_nll == pytest.approx(.5 * (math.log(2 * math.pi * .25) + 4))


def test_exposure_metadata_is_not_applied_again_and_is_hashed():
    a = JointLikelihood(make_spec([sample(exposure=10.)])).evaluate(1., {"b": 1.})
    b = JointLikelihood(make_spec([sample(exposure=1000.)])).evaluate(1., {"b": 1.})
    assert a.expected_counts == b.expected_counts == {"search": (5.,)}
    assert a.dataset_hash != b.dataset_hash


def test_single_bin_unconstrained_profile_matches_analytic_poisson_mle():
    engine = JointLikelihood(make_spec())
    result = engine.profile(1.)
    assert result.analysis_id == result.evaluation.analysis_id == engine.spec.analysis_id
    # mu = 2 + 3 b; Poisson optimum is mu = observed n = 8.
    assert result.converged
    assert result.status == "converged"
    assert result.evaluation.nuisance_values["b"] == pytest.approx(2., abs=1e-6)
    assert result.evaluation.nll == pytest.approx(8. - 8. * math.log(8.) + math.lgamma(9), abs=1e-12)
    assert not result.active_lower_bounds and not result.active_upper_bounds


def test_shared_poisson_profile_matches_sufficient_statistic_mle():
    search = sample(counts=(8,), signal=(0.,), backgrounds=[
        {"name": "search-bg", "nuisance": "b", "expected_counts": (2.,)}])
    control = sample("control", counts=(16,), signal=(0.,), backgrounds=[
        {"name": "control-bg", "nuisance": "b", "expected_counts": (6.,)}])
    result = JointLikelihood(make_spec([search, control])).profile(0.)
    assert result.converged
    assert result.evaluation.nuisance_values["b"] == pytest.approx((8 + 16) / (2 + 6), abs=1e-6)


def test_gaussian_poisson_profile_matches_positive_quadratic_root():
    # NLL = b B - n log(b B) + (b-a)^2/(2 variance) + constants.
    # dNLL/db=0 => b^2 + (B variance-a)b - n variance=0.
    n, B, a, variance = 11, 4., .8, .3**2
    search = sample(counts=(n,), signal=(0.,), backgrounds=[
        {"name": "bg", "nuisance": "b", "expected_counts": (B,)}])
    engine = JointLikelihood(make_spec([search], auxiliary=auxiliary(observation=(a,), covariance=((variance,),))))
    result = engine.profile(0.)
    exact = (-(B * variance - a) + math.sqrt((B * variance - a)**2 + 4 * n * variance)) / 2
    assert result.converged
    assert result.evaluation.nuisance_values["b"] == pytest.approx(exact, abs=1e-7)
    independent = minimize_scalar(lambda b: -poisson.logpmf(n, B * b) + .5 * ((b - a)**2 / variance + math.log(2 * math.pi * variance)), bounds=(1e-8, 5.), method="bounded", options={"xatol": 1e-13})
    assert result.evaluation.nll == pytest.approx(independent.fun, abs=1e-12)


def test_correlated_profile_has_known_exact_stationary_point():
    # Construct n = mu(beta*) and auxiliary mean = beta*. Both terms minimize at
    # beta* independently, including a non-diagonal covariance and reversed order.
    search = sample(counts=(8, 10), signal=(0., 0.), backgrounds=[
        {"name": "a", "nuisance": "a", "expected_counts": (4., 1.)},
        {"name": "b", "nuisance": "b", "expected_counts": (0., 8.)},
    ])
    spec = make_spec([search], [{"name": "a", "upper": 4.}, {"name": "b", "upper": 4.}],
                     auxiliary(("b", "a"), (1., 2.), ((.25, .08), (.08, .16))))
    result = JointLikelihood(spec).profile(0.)
    assert result.converged
    assert result.evaluation.nuisance_values == pytest.approx({"a": 2., "b": 1.}, abs=2e-7)
    assert result.projected_gradient_inf_norm <= result.gradient_tolerance


def test_correlations_change_penalty_with_correct_cross_term_sign():
    search = sample(counts=(0,), signal=(0.,), backgrounds=[
        {"name": "a", "nuisance": "a", "expected_counts": (0.,)},
        {"name": "b", "nuisance": "b", "expected_counts": (0.,)},
    ])
    spec = make_spec([search], [{"name": "a", "upper": 4.}, {"name": "b", "upper": 4.}],
                     auxiliary(("a", "b"), (1., 1.), ((1., .5), (.5, 1.))))
    engine = JointLikelihood(spec)
    same = engine.evaluate(0., {"a": 2., "b": 2.})
    opposite = engine.evaluate(0., {"a": 2., "b": 0.})
    assert opposite.nll - same.nll == pytest.approx(4 / 3)


def test_correlated_profile_matches_independent_nested_scalar_minimization():
    search = sample(counts=(11, 2), signal=(2., 0.), backgrounds=[
        {"name": "a", "nuisance": "a", "expected_counts": (4., 1.)},
        {"name": "b", "nuisance": "b", "expected_counts": (1., 3.)},
    ])
    covariance = np.array([[.25, .09], [.09, .16]])
    spec = make_spec([search], [{"name": "a", "upper": 4.}, {"name": "b", "upper": 4.}],
                     auxiliary(("a", "b"), (1., .8), covariance))
    result = JointLikelihood(spec).profile(1.)

    def reference(a, b):
        means = [2 + 4 * a + b, a + 3 * b]
        return -poisson.logpmf([11, 2], means).sum() - multivariate_normal.logpdf([a, b], mean=[1., .8], cov=covariance)

    def inner(a):
        fitted = minimize_scalar(lambda b: reference(a, b), method="bounded", bounds=(0, 4), options={"xatol": 1e-12})
        return min((reference(a, 0.), 0.), (reference(a, 4.), 4.), (fitted.fun, fitted.x))

    outer = minimize_scalar(lambda a: inner(a)[0], method="bounded", bounds=(0, 4), options={"xatol": 1e-12})
    expected_nll, expected_a = min((inner(0.)[0], 0.), (inner(4.)[0], 4.), (outer.fun, outer.x))
    expected_b = inner(expected_a)[1]
    assert result.converged
    assert result.evaluation.nll == pytest.approx(expected_nll, abs=1e-11)
    assert result.evaluation.nuisance_values == pytest.approx({"a": expected_a, "b": expected_b}, abs=2e-7)


@pytest.mark.parametrize("counts,signal,upper,wanted,bound", [
    ((0,), (2.,), 5., 0., "lower"),
    ((100,), (0.,), 2., 2., "upper"),
])
def test_explicit_boundary_profiles(counts, signal, upper, wanted, bound):
    result = JointLikelihood(make_spec([sample(counts=counts, signal=signal)], [{"name": "b", "upper": upper}])).profile(1.)
    assert result.converged
    assert result.evaluation.nuisance_values["b"] == wanted
    assert getattr(result, f"active_{bound}_bounds") == ("b",)
    assert result.projected_gradient_inf_norm == 0


def test_negative_auxiliary_measurement_is_valid_with_nonnegative_nuisance():
    search = sample(counts=(0,), signal=(0.,))
    result = JointLikelihood(make_spec([search], auxiliary=auxiliary(observation=(-1.,)))).profile(0.)
    assert result.converged
    assert result.evaluation.nuisance_values["b"] == 0
    assert result.active_lower_bounds == ("b",)


def test_zero_bin_and_globally_impossible_model_are_explicit_json_safe():
    engine = JointLikelihood(make_spec([sample(counts=(1,), signal=(0.,), backgrounds=[])], []))
    fixed = engine.evaluate(0., {})
    result = engine.profile(0.)
    assert fixed.status == "impossible" and fixed.nll is None
    assert result.status == "impossible" and not result.converged
    assert result.evaluations == 1
    assert "Infinity" not in result.model_dump_json()
    empty = JointLikelihood(make_spec([sample(counts=(0,), signal=(0.,), backgrounds=[])], []))
    assert empty.evaluate(0., {}).nll == 0
    assert empty.profile(0.).status == "no_nuisances"
    assert empty.profile(0.).converged


def test_zero_initial_expectation_recovers_to_feasible_interior():
    engine = JointLikelihood(make_spec([sample(counts=(8,), signal=(0.,))]))
    result = engine.profile(0., initial={"b": 0.})
    assert result.converged
    assert result.evaluation.nuisance_values["b"] == pytest.approx(8 / 3, abs=1e-6)


def test_budget_is_hard_and_returns_a_nonconverged_reviewable_result():
    engine = JointLikelihood(make_spec())
    result = engine.profile(1., max_evaluations=3)
    assert result.status == "budget_exhausted"
    assert not result.converged
    assert result.evaluations == 3
    assert result.evaluation.status == "finite"
    assert result.evaluation.nll is not None


def test_iteration_limit_does_not_claim_convergence_and_repeats_exactly():
    engine = JointLikelihood(make_spec(auxiliary=auxiliary()))
    first = engine.profile(1., max_iterations=1)
    second = engine.profile(1., max_iterations=1)
    assert first == second
    assert not first.converged
    assert first.status == "optimizer_not_converged"
    assert not first.optimizer_success
    normal = engine.profile(1.)
    assert normal == engine.profile(1.)
    assert normal.converged


@pytest.mark.parametrize("field,value", [
    ("counts", [1.]), ("counts", [True]), ("counts", [-1]),
    ("counts", [2**53]), ("counts", [float("nan")]), ("counts", [[1]]),
    ("signal_expected_counts", [-1.]), ("signal_expected_counts", [float("nan")]),
    ("signal_expected_counts", [float("inf")]), ("signal_expected_counts", ["1"]),
    ("signal_expected_counts", [True]), ("signal_expected_counts", [[1.]]),
    ("signal_expected_counts", [1., 2.]), ("counts", []),
    ("exposure_kg_day", 0.), ("exposure_kg_day", -1.), ("exposure_kg_day", "100"),
    ("exposure_kg_day", float("inf")), ("template_convention", "rate_per_kg_day_keV"),
])
def test_invalid_sample_input_rejected(field, value):
    payload = sample().model_dump()
    payload[field] = value
    with pytest.raises(ValueError):
        PoissonSample.model_validate(payload)


def test_missing_normalization_or_independence_declaration_is_rejected():
    payload = sample().model_dump()
    payload.pop("template_convention")
    with pytest.raises(ValueError):
        PoissonSample.model_validate(payload)
    payload = make_spec().model_dump()
    payload.pop("sample_independence")
    with pytest.raises(ValueError):
        JointLikelihoodSpec.model_validate(payload)
    with pytest.raises(ValueError):
        GaussianAuxiliary(names=("b",), observation=(1.,), covariance=((1.,),))


@pytest.mark.parametrize("covariance", [
    ((0.,),), ((-1.,),), ((float("nan"),),), ((float("inf"),),),
    ((1., 0.),), ((1.,), (0.,)), ((True,),),
])
def test_invalid_auxiliary_covariance_rejected(covariance):
    with pytest.raises(ValueError):
        auxiliary(covariance=covariance)


@pytest.mark.parametrize("covariance", [
    ((1., 1.), (1., 1.)),  # positive semidefinite, not positive definite
    ((1., 2.), (2., 1.)),  # negative eigenvalue
    ((1., .5), (.4, 1.)),  # asymmetric
    ((1., 0.), (0., 1e-14)),  # numerically ill-conditioned
])
def test_non_spd_and_ill_conditioned_multivariate_covariance_rejected(covariance):
    with pytest.raises(ValueError):
        auxiliary(("a", "b"), (1., 1.), covariance)


def test_nuisance_names_and_event_partition_contracts_rejected():
    original = make_spec().model_dump()
    mutations = [
        {"samples": [sample(), sample()]},
        {"samples": [sample(), sample("control").model_copy(update={"event_sample_id": "events-search"})]},
        {"nuisances": [{"name": "other", "upper": 5.}]},
        {"nuisances": [{"name": "b", "upper": 5.}, {"name": "b", "upper": 5.}]},
        {"nuisances": [{"name": "b", "upper": 5.}, {"name": "unused", "upper": 5.}]},
        {"auxiliary": auxiliary(("unknown",), (1.,), ((1.,),))},
        {"inference_tier": "official_reproduction"},
        {"sample_independence": "same_events_rebinned"},
    ]
    for mutation in mutations:
        with pytest.raises(ValueError):
            JointLikelihoodSpec.model_validate({**original, **mutation})
    with pytest.raises(ValueError):
        auxiliary(("b", "b"), (1., 1.), ((1., 0.), (0., 1.)))


def test_duplicate_backgrounds_dimensions_and_bounds_rejected():
    with pytest.raises(ValueError):
        sample(backgrounds=[{"name": "bad", "nuisance": "b", "expected_counts": (1., 2.)}])
    bg = BackgroundComponent(name="x", nuisance="b", expected_counts=(1.,))
    with pytest.raises(ValueError):
        sample(backgrounds=[bg, bg])
    for payload in ({"upper": 0.}, {"upper": float("inf")}, {"lower": -1., "upper": 5.},
                    {"lower": 5., "upper": 5.}, {"upper": True}):
        with pytest.raises(ValueError):
            NuisanceNormalization(name="b", **payload)


@pytest.mark.parametrize("signal,values", [
    (-1., {"b": 1.}), (float("inf"), {"b": 1.}), (True, {"b": 1.}),
    (1., {}), (1., {"b": 1., "extra": 0.}), (1., {"b": -1.}),
    (1., {"b": 6.}), (1., {"b": float("nan")}), (1., {"b": "1"}),
])
def test_fixed_parameter_validation(signal, values):
    with pytest.raises(ValueError):
        JointLikelihood(make_spec()).evaluate(signal, values)


@pytest.mark.parametrize("options", [
    {"max_evaluations": 2}, {"max_evaluations": 10001}, {"max_evaluations": True},
    {"max_iterations": 0}, {"max_iterations": 1.5}, {"gradient_tolerance": 0.},
    {"boundary_tolerance": float("nan")}, {"initial": {"b": 6.}},
])
def test_profile_option_validation(options):
    with pytest.raises(ValueError):
        JointLikelihood(make_spec()).profile(1., **options)


def test_huge_templates_do_not_silently_overflow():
    with pytest.raises(ValueError, match="overflow"):
        JointLikelihood(make_spec([sample(backgrounds=[{"name": "huge", "nuisance": "b", "expected_counts": (1e308,)}])]))
    engine = JointLikelihood(make_spec([sample(signal=(1e308,), backgrounds=[])], []))
    with pytest.raises(ValueError, match="overflow"):
        engine.evaluate(10., {})


def test_auxiliary_subset_is_supported_and_extra_fields_are_rejected():
    search = sample(counts=(7, 3), signal=(0., 0.), backgrounds=[
        {"name": "a", "nuisance": "a", "expected_counts": (4., 0.)},
        {"name": "b", "nuisance": "b", "expected_counts": (0., 3.)},
    ])
    spec = make_spec([search], [{"name": "a", "upper": 4.}, {"name": "b", "upper": 4.}],
                     auxiliary(("b",), (1.,), ((.25,),)))
    result = JointLikelihood(spec).profile(0.)
    assert result.converged
    assert result.evaluation.nuisance_values == pytest.approx({"a": 7 / 4, "b": 1.}, abs=1e-6)
    with pytest.raises(ValueError):
        JointLikelihoodSpec.model_validate({**spec.model_dump(), "load_lz": True})


def test_compiler_revalidates_unchecked_model_copy_and_narrow_bounds_are_explicit():
    unchecked = sample().model_copy(update={"signal_expected_counts": (-1.,)})
    invalid = make_spec().model_copy(update={"samples": (unchecked,)})
    with pytest.raises(ValueError):
        JointLikelihood(invalid)
    narrow = JointLikelihood(make_spec(nuisances=[{"name": "b", "upper": 1e-10}]))
    with pytest.raises(ValueError, match="resolve every nuisance interval"):
        narrow.profile(1.)

"""Auditable, synthetic-only joint binned Poisson likelihood.

Templates are expected *counts*, already integrated over bins and including the
sample exposure and selection. Shared background normalizations appear once in
one global nuisance vector; an optional multivariate Gaussian auxiliary density
is added once. This module neither imports experimental data nor changes the
production likelihood. See docs/JOINT_LIKELIHOOD.md for conventions and limits.
"""
from __future__ import annotations

from collections.abc import Mapping
from numbers import Integral, Real
from typing import Literal

import numpy as np
from pydantic import Field, field_validator, model_validator
from scipy.optimize import minimize

from .likelihoods import poisson_nll
from .schemas import Strict, digest

JOINT_LIKELIHOOD_VERSION = "synthetic-joint-poisson-gaussian-v1"
_MAX_EXACT_COUNT = 2**53 - 1


def _number(value, label: str) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise ValueError(f"{label} must be a real number, not a string or boolean")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{label} must be finite") from exc
    if not np.isfinite(result):
        raise ValueError(f"{label} must be finite")
    return result


def _vector(value, label: str) -> tuple[float, ...]:
    if not isinstance(value, (tuple, list, np.ndarray)) or np.ndim(value) != 1:
        raise ValueError(f"{label} must be a one-dimensional sequence")
    return tuple(_number(x, label) for x in value)


def _identifier(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("Identifiers must be nonempty strings without outer whitespace")
    return value


class BackgroundComponent(Strict):
    name: str
    nuisance: str
    expected_counts: tuple[float, ...] = Field(min_length=1, max_length=10000)

    _ids = field_validator("name", "nuisance", mode="before")(_identifier)

    @field_validator("expected_counts", mode="before")
    @classmethod
    def valid_template(cls, value):
        result = _vector(value, "Background expected counts")
        if any(x < 0 for x in result):
            raise ValueError("Background expected counts must be nonnegative")
        return result


class PoissonSample(Strict):
    name: str
    # A unique ID identifies the disjoint event subset, not merely a histogram.
    event_sample_id: str
    counts: tuple[int, ...] = Field(min_length=1, max_length=10000)
    signal_expected_counts: tuple[float, ...] = Field(min_length=1, max_length=10000)
    backgrounds: tuple[BackgroundComponent, ...] = Field(default=(), max_length=32)
    exposure_kg_day: float = Field(gt=0)
    template_convention: Literal["expected_counts_including_exposure_and_selection"]
    bin_independence: Literal["disjoint_poisson_bins"]

    _ids = field_validator("name", "event_sample_id", mode="before")(_identifier)

    @field_validator("exposure_kg_day", mode="before")
    @classmethod
    def valid_exposure(cls, value):
        return _number(value, "Exposure in kg day")

    @field_validator("counts", mode="before")
    @classmethod
    def valid_counts(cls, value):
        if not isinstance(value, (tuple, list, np.ndarray)) or np.ndim(value) != 1:
            raise ValueError("Counts must be a one-dimensional sequence")
        if any(isinstance(x, (bool, np.bool_)) or not isinstance(x, Integral)
               or x < 0 or x > _MAX_EXACT_COUNT for x in value):
            raise ValueError("Counts must be integers in [0, 2**53 - 1]; floats and booleans are invalid")
        return tuple(int(x) for x in value)

    @field_validator("signal_expected_counts", mode="before")
    @classmethod
    def valid_signal(cls, value):
        result = _vector(value, "Signal expected counts")
        if any(x < 0 for x in result):
            raise ValueError("Signal expected counts must be nonnegative")
        return result

    @model_validator(mode="after")
    def shapes(self):
        if len(self.signal_expected_counts) != len(self.counts):
            raise ValueError("Signal and counts must have the same bin dimension")
        if len({b.name for b in self.backgrounds}) != len(self.backgrounds):
            raise ValueError("Background component names must be unique within each sample")
        if any(len(b.expected_counts) != len(self.counts) for b in self.backgrounds):
            raise ValueError("Every background template must match its sample bin dimension")
        return self


class NuisanceNormalization(Strict):
    name: str
    lower: float = Field(default=0, ge=0)
    upper: float = Field(gt=0)

    _id = field_validator("name", mode="before")(_identifier)

    @field_validator("lower", "upper", mode="before")
    @classmethod
    def valid_number(cls, value):
        return _number(value, "Nuisance bound")

    @model_validator(mode="after")
    def ordered(self):
        if self.lower >= self.upper:
            raise ValueError("Nuisance bounds must satisfy 0 <= lower < upper")
        return self


class GaussianAuxiliary(Strict):
    """One joint auxiliary observation of the named normalization parameters."""

    names: tuple[str, ...] = Field(min_length=1, max_length=32)
    observation: tuple[float, ...]
    covariance: tuple[tuple[float, ...], ...]
    independence: Literal["independent_of_event_samples"]

    @field_validator("names", mode="before")
    @classmethod
    def valid_names(cls, value):
        if not isinstance(value, (tuple, list)):
            raise ValueError("Auxiliary names must be a sequence")
        result = tuple(_identifier(x) for x in value)
        if len(set(result)) != len(result):
            raise ValueError("Auxiliary names must be unique: constrain each nuisance once")
        return result

    @field_validator("observation", mode="before")
    @classmethod
    def valid_observation(cls, value):
        # A Gaussian *observation* may be negative; its nuisance remains bounded.
        return _vector(value, "Auxiliary observation")

    @field_validator("covariance", mode="before")
    @classmethod
    def valid_covariance(cls, value):
        if not isinstance(value, (tuple, list, np.ndarray)):
            raise ValueError("Covariance must be a square matrix")
        return tuple(_vector(row, "Covariance row") for row in value)

    @model_validator(mode="after")
    def positive_definite(self):
        n = len(self.names)
        if len(self.observation) != n or len(self.covariance) != n or any(len(row) != n for row in self.covariance):
            raise ValueError("Auxiliary names, observation and square covariance dimensions must agree")
        cov = np.asarray(self.covariance, float)
        scale = float(np.max(np.abs(cov)))
        if scale == 0 or np.max(np.abs(cov - cov.T)) > 1e-12 * scale:
            raise ValueError("Covariance must be symmetric to a relative tolerance of 1e-12")
        # Remove only roundoff-level asymmetry, never clip negative eigenvalues.
        cov = 0.5 * cov + 0.5 * cov.T
        try:
            chol = np.linalg.cholesky(cov)
            condition = np.linalg.cond(cov)
            with np.errstate(over="raise", invalid="raise"):
                inverse = np.linalg.solve(cov, np.eye(n))
        except (np.linalg.LinAlgError, FloatingPointError) as exc:
            raise ValueError("Covariance must be numerically positive definite") from exc
        if not np.isfinite(condition) or condition > 1e12 or not np.all(np.isfinite(inverse)) or not np.all(np.isfinite(chol)):
            raise ValueError("Covariance is numerically ill-conditioned (maximum condition number 1e12)")
        return self


class JointLikelihoodSpec(Strict):
    analysis_id: str
    inference_tier: Literal["synthetic_test"] = "synthetic_test"
    samples: tuple[PoissonSample, ...] = Field(min_length=1, max_length=32)
    nuisances: tuple[NuisanceNormalization, ...] = Field(default=(), max_length=32)
    auxiliary: GaussianAuxiliary | None = None
    sample_independence: Literal["conditionally_independent_disjoint_event_samples"]

    _id = field_validator("analysis_id", mode="before")(_identifier)

    @model_validator(mode="after")
    def shared_parameter_contract(self):
        if len({s.name for s in self.samples}) != len(self.samples):
            raise ValueError("Sample names must be unique")
        if len({s.event_sample_id for s in self.samples}) != len(self.samples):
            raise ValueError("Repeated event_sample_id would count an event sample twice")
        if sum(len(s.counts) for s in self.samples) > 100000:
            raise ValueError("At most 100000 total bins are supported")
        names = {n.name for n in self.nuisances}
        if len(names) != len(self.nuisances):
            raise ValueError("Global nuisance names must be unique")
        used = {b.nuisance for s in self.samples for b in s.backgrounds}
        if used != names:
            raise ValueError("Background nuisance references must match all declared nuisance names exactly")
        if self.auxiliary is not None and not set(self.auxiliary.names).issubset(names):
            raise ValueError("Auxiliary names must refer to declared background nuisances")
        return self

    @property
    def dataset_hash(self) -> str:
        """Hash the full immutable synthetic fixture, including conventions/bounds."""
        return digest(self.model_dump(mode="json"))


class JointEvaluation(Strict):
    analysis_id: str
    dataset_hash: str
    evaluator_version: str = JOINT_LIKELIHOOD_VERSION
    inference_tier: Literal["synthetic_test"] = "synthetic_test"
    status: Literal["finite", "impossible"]
    nll: float | None
    signal_strength: float
    nuisance_values: dict[str, float]
    expected_counts: dict[str, tuple[float, ...]]
    sample_poisson_nll: dict[str, float | None]
    auxiliary_nll: float


class JointProfileResult(Strict):
    analysis_id: str
    evaluation: JointEvaluation
    dataset_hash: str
    evaluator_version: str = JOINT_LIKELIHOOD_VERSION
    inference_tier: Literal["synthetic_test"] = "synthetic_test"
    converged: bool
    status: Literal["converged", "optimizer_not_converged", "budget_exhausted", "impossible", "no_nuisances"]
    optimizer_success: bool
    optimizer_method: Literal["SLSQP"] = "SLSQP"
    optimizer_status: int | None
    optimizer_message: str
    iterations: int
    evaluations: int
    result_evaluations: Literal[1] = 1
    max_evaluations: int
    active_lower_bounds: tuple[str, ...]
    active_upper_bounds: tuple[str, ...]
    projected_gradient_inf_norm: float | None
    gradient_tolerance: float
    boundary_tolerance: float


class _ProfileBudgetExceeded(RuntimeError):
    pass


class JointLikelihood:
    """Compile fixed expected-count templates; profile only their normalizations."""

    def __init__(self, spec: JointLikelihoodSpec):
        # Revalidate even model_construct/model_copy inputs and snapshot nested data.
        if not isinstance(spec, JointLikelihoodSpec):
            raise TypeError("spec must be a JointLikelihoodSpec")
        self.spec = JointLikelihoodSpec.model_validate(spec.model_dump(mode="python"))
        self.names = tuple(n.name for n in self.spec.nuisances)
        self._name_to_column = {name: i for i, name in enumerate(self.names)}
        self._lower = np.array([n.lower for n in self.spec.nuisances], float)
        self._upper = np.array([n.upper for n in self.spec.nuisances], float)
        self._counts = np.concatenate([np.asarray(s.counts, float) for s in self.spec.samples])
        self._signal = np.concatenate([np.asarray(s.signal_expected_counts) for s in self.spec.samples])
        self._background = np.zeros((len(self._counts), len(self.names)))
        self._slices = {}
        start = 0
        with np.errstate(over="raise", invalid="raise"):
            try:
                for sample in self.spec.samples:
                    stop = start + len(sample.counts)
                    self._slices[sample.name] = slice(start, stop)
                    for component in sample.backgrounds:
                        self._background[start:stop, self._name_to_column[component.nuisance]] += component.expected_counts
                    start = stop
                upper_counts = self._background @ self._upper
            except FloatingPointError as exc:
                raise ValueError("Background templates and upper bounds overflow expected counts") from exc
        if not np.all(np.isfinite(upper_counts)):
            raise ValueError("Background templates and upper bounds overflow expected counts")
        self._aux_indices = np.array([], dtype=int)
        self._aux_observation = np.array([], float)
        self._aux_precision = np.empty((0, 0))
        self._aux_constant = 0.0
        if self.spec.auxiliary is not None:
            auxiliary = self.spec.auxiliary
            self._aux_indices = np.array([self._name_to_column[name] for name in auxiliary.names])
            self._aux_observation = np.asarray(auxiliary.observation)
            cov = np.asarray(auxiliary.covariance)
            cov = 0.5 * cov + 0.5 * cov.T
            self._aux_precision = np.linalg.solve(cov, np.eye(len(cov)))
            chol = np.linalg.cholesky(cov)
            self._aux_constant = float(0.5 * len(cov) * np.log(2 * np.pi) + np.log(np.diag(chol)).sum())

    def _parameters(self, signal_strength, nuisance_values):
        signal_strength = _number(signal_strength, "Signal strength")
        if signal_strength < 0:
            raise ValueError("Signal strength must be nonnegative")
        if not isinstance(nuisance_values, Mapping) or set(nuisance_values) != set(self.names):
            raise ValueError("Nuisance values must provide each declared name exactly once")
        x = np.array([_number(nuisance_values[name], f"Nuisance {name}") for name in self.names])
        if np.any(x < self._lower) or np.any(x > self._upper):
            raise ValueError("Nuisance values lie outside declared finite bounds")
        return signal_strength, x

    def _expectation(self, signal_strength, x):
        with np.errstate(over="raise", invalid="raise"):
            try:
                mu = signal_strength * self._signal + self._background @ x
            except FloatingPointError as exc:
                raise ValueError("Expected count calculation overflowed") from exc
        if not np.all(np.isfinite(mu)):
            raise ValueError("Expected count calculation overflowed")
        return mu

    def _auxiliary(self, x):
        gradient = np.zeros(len(self.names))
        with np.errstate(over="raise", invalid="raise"):
            try:
                delta = x[self._aux_indices] - self._aux_observation
                precision_delta = self._aux_precision @ delta
                value = float(self._aux_constant + 0.5 * delta @ precision_delta)
                gradient[self._aux_indices] = precision_delta
            except FloatingPointError as exc:
                raise ValueError("Auxiliary likelihood calculation overflowed") from exc
        if not np.isfinite(value) or not np.all(np.isfinite(gradient)):
            raise ValueError("Auxiliary likelihood calculation overflowed")
        return value, gradient

    def _value_gradient(self, signal_strength, x):
        mu = self._expectation(signal_strength, x)
        auxiliary, gradient = self._auxiliary(x)
        if np.any((mu == 0) & (self._counts > 0)):
            return float("inf"), gradient
        value = poisson_nll(self._counts, mu) + auxiliary
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            try:
                ratio = np.divide(self._counts, mu, out=np.zeros_like(mu), where=mu > 0)
                gradient = gradient + self._background.T @ (1 - ratio)
            except FloatingPointError as exc:
                raise ValueError("Likelihood gradient is numerically nonfinite") from exc
        if not np.isfinite(value) or not np.all(np.isfinite(gradient)):
            raise ValueError("Likelihood or gradient is numerically nonfinite")
        return float(value), gradient

    def evaluate(self, signal_strength: float, nuisance_values: Mapping[str, float]) -> JointEvaluation:
        """Return the normalized joint NLL; impossible expectations use nll=None."""
        signal_strength, x = self._parameters(signal_strength, nuisance_values)
        mu = self._expectation(signal_strength, x)
        auxiliary, _ = self._auxiliary(x)
        per_sample, expected = {}, {}
        impossible = False
        for sample in self.spec.samples:
            sl = self._slices[sample.name]
            expected[sample.name] = tuple(float(v) for v in mu[sl])
            if np.any((mu[sl] == 0) & (self._counts[sl] > 0)):
                per_sample[sample.name] = None
                impossible = True
            else:
                value = poisson_nll(self._counts[sl], mu[sl])
                if not np.isfinite(value):
                    raise ValueError("Poisson likelihood is numerically nonfinite")
                per_sample[sample.name] = value
        total = None if impossible else float(sum(per_sample.values()) + auxiliary)
        if total is not None and not np.isfinite(total):
            raise ValueError("Joint likelihood is numerically nonfinite")
        return JointEvaluation(analysis_id=self.spec.analysis_id, dataset_hash=self.spec.dataset_hash,
                               status="impossible" if impossible else "finite", nll=total,
                               signal_strength=signal_strength,
                               nuisance_values=dict(zip(self.names, map(float, x))),
                               expected_counts=expected, sample_poisson_nll=per_sample,
                               auxiliary_nll=auxiliary)

    def profile(self, signal_strength: float, *, initial: Mapping[str, float] | None = None,
                max_evaluations: int = 500, max_iterations: int = 300,
                gradient_tolerance: float = 1e-6, boundary_tolerance: float = 1e-8) -> JointProfileResult:
        """Bounded deterministic nuisance profile at a fixed signal strength.

        The evaluation budget counts uncached joint value/gradient calculations;
        result formatting does one additional fixed-point evaluation, explicitly
        reported as result_evaluations=1. No signal
        strength fitting, toy calibration, wall-clock guarantee, or global
        significance claim is made here.
        """
        for value, label, low, high in ((max_evaluations, "max_evaluations", 3, 10000),
                                       (max_iterations, "max_iterations", 1, 5000)):
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral) or not low <= value <= high:
                raise ValueError(f"{label} must be an integer in [{low}, {high}]")
        gradient_tolerance = _number(gradient_tolerance, "Gradient tolerance")
        boundary_tolerance = _number(boundary_tolerance, "Boundary tolerance")
        if not 1e-12 <= gradient_tolerance <= 1e-2 or not 1e-12 <= boundary_tolerance <= 1e-3:
            raise ValueError("Gradient/boundary tolerances outside supported numerical range")
        if len(self.names) and np.any(self._upper - self._lower <= 2 * boundary_tolerance):
            raise ValueError("Boundary tolerance must resolve every nuisance interval: width > 2 * tolerance")
        default = self._lower + 0.5 * (self._upper - self._lower)
        signal_strength, x0 = self._parameters(signal_strength, dict(zip(self.names, default)) if initial is None else initial)
        cache = {}
        best = None
        iterations = 0

        def objective(x):
            nonlocal best
            key = tuple(map(float, x))
            if key not in cache:
                if len(cache) >= max_evaluations:
                    raise _ProfileBudgetExceeded
                value, gradient = self._value_gradient(signal_strength, np.asarray(x))
                cache[key] = (value, gradient)
                if np.isfinite(value) and (best is None or value < best[0]):
                    best = (value, np.asarray(x).copy(), gradient.copy())
            return cache[key]

        def callback(_):
            nonlocal iterations
            iterations += 1

        optimizer_success, optimizer_status, message = False, None, ""
        status = "optimizer_not_converged"
        try:
            # Monotonic nonnegative templates make the upper corner a feasibility
            # certificate: if its mean is zero in a populated bin, every point is.
            upper_value, _ = objective(self._upper)
            if not np.isfinite(upper_value):
                status, message = "impossible", "A populated bin has zero expectation everywhere within nuisance bounds"
            elif not self.names:
                status, optimizer_success, message = "no_nuisances", True, "Fixed likelihood; no nuisance parameters"
            else:
                start_value, _ = objective(x0)
                if not np.isfinite(start_value):
                    x0 = default
                    objective(x0)
                objective(self._lower)
                # SLSQP backtracks away from zero-mean populated-bin endpoints.
                # L-BFGS-B can report relative-objective success without moving
                # when its first trial point has infinite Poisson NLL.
                opt = minimize(objective, x0, jac=True, method="SLSQP",
                               bounds=list(zip(self._lower, self._upper)), callback=callback,
                               options={"maxiter": int(max_iterations), "ftol": 1e-14})
                objective(opt.x)
                optimizer_success, optimizer_status, message = bool(opt.success), int(opt.status), str(opt.message)
        except _ProfileBudgetExceeded:
            status, message = "budget_exhausted", "Joint value/gradient evaluation budget exhausted; returning best finite point"

        if best is None:
            x = self._upper.copy()
            projected_norm = None
            lower_active = upper_active = ()
        else:
            _, x, gradient = best
            # Tolerance is absolute in the dimensionless normalization coordinates.
            lower_mask = x - self._lower <= boundary_tolerance
            upper_mask = self._upper - x <= boundary_tolerance
            projected = gradient.copy()
            projected[lower_mask & (gradient >= 0)] = 0
            projected[upper_mask & (gradient <= 0)] = 0
            projected_norm = float(np.max(np.abs(projected))) if len(projected) else 0.0
            lower_active = tuple(name for name, active in zip(self.names, lower_mask) if active)
            upper_active = tuple(name for name, active in zip(self.names, upper_mask) if active)
        converged = bool(optimizer_success and projected_norm is not None and projected_norm <= gradient_tolerance)
        if status == "optimizer_not_converged" and converged:
            status = "converged"
        evaluation = self.evaluate(signal_strength, dict(zip(self.names, map(float, x))))
        return JointProfileResult(analysis_id=self.spec.analysis_id, evaluation=evaluation, dataset_hash=self.spec.dataset_hash,
                                  converged=converged, status=status,
                                  optimizer_success=optimizer_success, optimizer_status=optimizer_status,
                                  optimizer_message=message, iterations=iterations,
                                  evaluations=len(cache), max_evaluations=int(max_evaluations),
                                  active_lower_bounds=lower_active, active_upper_bounds=upper_active,
                                  projected_gradient_inf_norm=projected_norm,
                                  gradient_tolerance=gradient_tolerance, boundary_tolerance=boundary_tolerance)

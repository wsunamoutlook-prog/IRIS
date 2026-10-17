"""Theory-independent Poisson experiment likelihood with shared parameters.

Inputs are selected expected COUNTS, not amplitudes or cross sections. Templates
may be 2-D histograms flattened in C order, or explicitly coarsened sample totals.
Exclusive tagging probabilities are affine functions, never inferred by assuming
independent vetoes. No experiment is promoted to an official reproduction here.
"""
from __future__ import annotations

from typing import Literal
import numpy as np
from pydantic import Field, model_validator, field_validator
from scipy.optimize import minimize, nnls
from scipy.special import gammaln, xlogy

from .schemas import Strict, digest
from .joint_likelihood import GaussianAuxiliary, _number, _vector, _identifier

EXPERIMENT_VERSION = "experiment-poisson-shared-transfer-1.1.0"


class Parameter(Strict):
    name: str
    lower: float = Field(ge=0)
    upper: float = Field(gt=0)
    initial: float
    role: Literal['signal', 'background', 'tagging']

    _id = field_validator('name', mode='before')(_identifier)

    @field_validator('lower', 'upper', 'initial', mode='before')
    @classmethod
    def finite(cls, v):
        return _number(v, 'Parameter')

    @model_validator(mode='after')
    def bounds(self):
        if not self.lower <= self.initial <= self.upper or self.lower >= self.upper:
            raise ValueError('Parameter requires lower <= initial <= upper and lower < upper')
        return self


class ObservedBins(Strict):
    name: str
    event_sample_id: str
    counts: tuple[int, ...] = Field(min_length=1, max_length=100000)
    selection_id: str
    binning_id: str

    _ids = field_validator('name', 'event_sample_id', 'selection_id', 'binning_id', mode='before')(_identifier)

    @field_validator('counts', mode='before')
    @classmethod
    def integers(cls, v):
        from numbers import Integral
        if not isinstance(v, (list, tuple, np.ndarray)) or np.ndim(v) != 1:
            raise ValueError('Counts must be a vector')
        if any(isinstance(x, (bool, np.bool_)) or not isinstance(x, Integral)
               or not 0 <= x <= 2**53-1 for x in v):
            raise ValueError('Counts must be nonnegative integers, not floats or booleans')
        return tuple(int(x) for x in v)


class Fraction(Strict):
    offset: float
    coefficients: dict[str, float] = Field(default_factory=dict)

    @field_validator('offset', mode='before')
    @classmethod
    def finite_offset(cls, v):
        return _number(v, 'Fraction offset')

    @field_validator('coefficients', mode='before')
    @classmethod
    def finite_coefficients(cls, v):
        if not isinstance(v, dict):
            raise ValueError('Fraction coefficients must be a mapping')
        return {_identifier(k): _number(x, 'Fraction coefficient') for k, x in v.items()}


class CountComponent(Strict):
    name: str
    normalization: str
    # Already integrated over each bin, exposure and all non-tagging selections.
    expected_counts: dict[str, tuple[float, ...]]
    # Empty: counts already include tagging. Nonempty: a complete exclusive
    # partition; counts are per unit normalization before this partition.
    fractions: dict[str, Fraction] = Field(default_factory=dict)
    source: str

    _ids = field_validator('name', 'normalization', 'source', mode='before')(_identifier)

    @field_validator('expected_counts', mode='before')
    @classmethod
    def arrays(cls, v):
        if not isinstance(v, dict):
            raise ValueError('Expected counts must map samples to vectors')
        out = {_identifier(k): _vector(x, 'Expected counts') for k, x in v.items()}
        if any(a < 0 for x in out.values() for a in x):
            raise ValueError('Negative expected counts are invalid; no clipping is applied')
        return out


class LinearGaussianAuxiliary(GaussianAuxiliary):
    """External observations of A theta, with covariance in observable units.

    Names label observations, not parameters. No fitted event statistic may be
    recycled as an independent observation. The source and independence of this
    auxiliary must be declared by the analysis that constructs it.
    """
    parameter_coefficients: tuple[dict[str, float], ...]
    source: str

    _source = field_validator('source', mode='before')(_identifier)

    @field_validator('parameter_coefficients', mode='before')
    @classmethod
    def rows(cls, value):
        if not isinstance(value, (list, tuple)):
            raise ValueError('Auxiliary coefficients must be a sequence of mappings')
        out = []
        for row in value:
            if not isinstance(row, dict) or not row:
                raise ValueError('Each auxiliary row needs parameter coefficients')
            parsed = {_identifier(k): _number(v, 'Auxiliary coefficient') for k, v in row.items()}
            if not any(parsed.values()):
                raise ValueError('A zero auxiliary row cannot constrain a parameter')
            out.append(parsed)
        return tuple(out)

    @model_validator(mode='after')
    def row_count(self):
        if len(self.parameter_coefficients) != len(self.names):
            raise ValueError('Auxiliary coefficient rows must match observations')
        return self


class ExperimentSpec(Strict):
    analysis_id: str
    inference_tier: Literal['synthetic_test', 'approximate_recast']
    observations_kind: Literal['synthetic', 'real']
    representation: Literal['sample_totals', 'binned_s1_log10_s2']
    data_source_hash: str
    samples: tuple[ObservedBins, ...] = Field(min_length=1, max_length=32)
    parameters: tuple[Parameter, ...] = Field(min_length=1, max_length=64)
    components: tuple[CountComponent, ...] = Field(min_length=1, max_length=64)
    auxiliary: GaussianAuxiliary | None = None
    linear_auxiliary: LinearGaussianAuxiliary | None = None
    sample_independence: Literal['conditionally_independent_disjoint_event_samples']
    count_convention: Literal['bin_integrated_counts_exposure_and_selection_applied_once']
    assumptions: tuple[str, ...]

    _ids = field_validator('analysis_id', 'data_source_hash', mode='before')(_identifier)

    @model_validator(mode='after')
    def contract(self):
        if (self.observations_kind == 'synthetic') != (self.inference_tier == 'synthetic_test'):
            raise ValueError('Real and synthetic observations cannot exchange inference tiers')
        if self.observations_kind == 'real' and not self.assumptions:
            raise ValueError('A real-data approximation must declare its assumptions')
        names = [s.name for s in self.samples]
        ids = [s.event_sample_id for s in self.samples]
        params = {p.name: p for p in self.parameters}
        if len(set(names)) != len(names) or len(set(ids)) != len(ids):
            raise ValueError('Duplicate sample name or event identity would double count data')
        if len(params) != len(self.parameters) or len({c.name for c in self.components}) != len(self.components):
            raise ValueError('Parameter and component names must be unique')
        if sum(len(s.counts) for s in self.samples) > 100000:
            raise ValueError('At most 100000 bins')
        used = set()
        for c in self.components:
            if c.normalization not in params or params[c.normalization].role == 'tagging':
                raise ValueError('Component normalization must name a signal/background parameter')
            used.add(c.normalization)
            if set(c.expected_counts) != set(names):
                raise ValueError('Each component must explicitly cover every sample, including zeros')
            if any(len(c.expected_counts[s.name]) != len(s.counts) for s in self.samples):
                raise ValueError('Template bins must match observations')
            if c.fractions:
                if set(c.fractions) != set(names):
                    raise ValueError('Tagging partition must cover every exclusive sample')
                if not np.isclose(sum(f.offset for f in c.fractions.values()), 1, rtol=0, atol=1e-12):
                    raise ValueError('Exclusive fraction offsets must sum to one')
                keys = {k for f in c.fractions.values() for k in f.coefficients}
                for k in keys:
                    if k not in params or params[k].role != 'tagging':
                        raise ValueError('Transfer references must name tagging parameters')
                    if abs(sum(f.coefficients.get(k, 0) for f in c.fractions.values())) > 1e-12:
                        raise ValueError('Exclusive fraction coefficients must sum to zero')
                used |= keys
                for f in c.fractions.values():
                    v = f.offset + sum(a*params[k].initial for k, a in f.coefficients.items())
                    if not 0 <= v <= 1:
                        raise ValueError('Initial point violates exclusive tagging probabilities')
        if used != set(params):
            raise ValueError('Unused or undeclared parameters')
        if self.auxiliary and not set(self.auxiliary.names).issubset(params):
            raise ValueError('Auxiliary references undeclared parameters')
        if self.linear_auxiliary:
            referenced = {k for row in self.linear_auxiliary.parameter_coefficients for k in row}
            if not referenced.issubset(params):
                raise ValueError('Linear auxiliary references undeclared parameters')
        return self


class ExperimentLikelihood:
    def __init__(self, spec: ExperimentSpec):
        self.spec = ExperimentSpec.model_validate(spec.model_dump(mode='python'))
        self.names = tuple(p.name for p in self.spec.parameters)
        self.index = {n: i for i, n in enumerate(self.names)}
        self.lower = np.array([p.lower for p in self.spec.parameters])
        self.upper = np.array([p.upper for p in self.spec.parameters])
        self.initial = np.array([p.initial for p in self.spec.parameters])
        self.counts = np.concatenate([s.counts for s in self.spec.samples]).astype(float)
        self.constant = float(gammaln(self.counts+1).sum())
        self.saturated_constant = float(np.sum(self.counts-xlogy(self.counts, self.counts)
                                               +gammaln(self.counts+1)))
        self.slices = {}; start = 0
        for s in self.spec.samples:
            self.slices[s.name] = slice(start, start+len(s.counts)); start += len(s.counts)
        self.terms = []; self.fraction_rows = []; self.fraction_offsets = []
        for c in self.spec.components:
            for s in self.spec.samples:
                f = c.fractions.get(s.name, Fraction(offset=1))
                row = np.zeros(len(self.names))
                for k, v in f.coefficients.items(): row[self.index[k]] = v
                self.terms.append((self.slices[s.name], self.index[c.normalization],
                                   np.array(c.expected_counts[s.name]), f.offset, row))
                if c.fractions:
                    self.fraction_rows.append(row); self.fraction_offsets.append(f.offset)
        self.F = np.array(self.fraction_rows).reshape(-1, len(self.names))
        self.offsets = np.array(self.fraction_offsets)
        self.aux_indices = np.array([], dtype=int); self.aux_precision = np.empty((0, 0))
        self.aux_observation = np.array([]); self.aux_constant = 0.
        if self.spec.auxiliary:
            a = self.spec.auxiliary
            self.aux_indices = np.array([self.index[n] for n in a.names])
            cov = np.array(a.covariance); cov = (cov+cov.T)/2
            self.aux_precision = np.linalg.inv(cov); self.aux_observation = np.array(a.observation)
            self.aux_constant = float((np.linalg.slogdet(cov)[1]+len(a.names)*np.log(2*np.pi))/2)
        self.linear_A = np.empty((0, len(self.names)))
        self.linear_precision = np.empty((0, 0))
        self.linear_observation = np.array([]); self.linear_constant = 0.
        if self.spec.linear_auxiliary:
            a = self.spec.linear_auxiliary
            self.linear_A = np.zeros((len(a.names), len(self.names)))
            for i, row in enumerate(a.parameter_coefficients):
                for name, coefficient in row.items():
                    self.linear_A[i, self.index[name]] = coefficient
            cov = np.array(a.covariance); cov = (cov+cov.T)/2
            self.linear_precision = np.linalg.inv(cov)
            self.linear_observation = np.array(a.observation)
            self.linear_constant = float((np.linalg.slogdet(cov)[1]+len(a.names)*np.log(2*np.pi))/2)
        self.dataset_hash = digest({'source': self.spec.data_source_hash,
                                    'samples': [s.model_dump(mode='json') for s in self.spec.samples]})
        self.likelihood_hash = digest(self.spec.model_dump(mode='json'))

    def _vector(self, values):
        if set(values) != set(self.names):
            raise ValueError('Provide each declared parameter exactly once')
        x = np.array([_number(values[n], n) for n in self.names])
        if np.any(x < self.lower) or np.any(x > self.upper):
            raise ValueError('Parameter outside declared bounds')
        fractions = self.offsets+self.F@x
        if np.any(fractions < 0) or np.any(fractions > 1):
            raise ValueError('Invalid exclusive tagging probabilities')
        return x

    def _compute(self, x):
        mu = np.zeros_like(self.counts); jac = np.zeros((len(mu), len(x)))
        with np.errstate(over='raise', invalid='raise'):
            residual = x[self.aux_indices]-self.aux_observation
            aux = float(residual@self.aux_precision@residual/2+self.aux_constant)
            linear_residual = self.linear_A@x-self.linear_observation
            linear_aux = float(linear_residual@self.linear_precision@linear_residual/2+self.linear_constant)
            aux += linear_aux
            for sl, j, template, offset, row in self.terms:
                fraction = offset+row@x
                mu[sl] += x[j]*fraction*template
                jac[sl, j] += fraction*template
                jac[sl] += template[:, None]*x[j]*row
            if np.any(mu < 0) or not np.all(np.isfinite(mu)):
                raise ValueError('Invalid expected counts')
            if np.any((mu == 0) & (self.counts > 0)):
                return float('inf'), np.zeros(len(x)), mu, aux
            # Near the saturated model, avoid subtracting O(10^4) log terms
            # to optimize changes of O(10^-12). This is algebraically the same
            # Poisson NLL, with constants retained, not a likelihood reweighting.
            positive = self.counts > 0
            deviance_half = mu.copy()
            n = self.counts[positive]; m = mu[positive]
            delta = (m-n)/n; near = np.abs(delta) < .5
            terms = np.empty_like(n)
            terms[near] = n[near]*(delta[near]-np.log1p(delta[near]))
            terms[~near] = m[~near]-n[~near]+xlogy(n[~near], n[~near]/m[~near])
            deviance_half[positive] = terms
            poisson = float(deviance_half.sum())+self.saturated_constant
            ratio = np.divide(self.counts, mu, out=np.zeros_like(mu), where=mu > 0)
            grad = jac.T@(1-ratio)
            grad[self.aux_indices] += self.aux_precision@residual
            grad += self.linear_A.T@self.linear_precision@linear_residual
        if not np.isfinite(poisson+aux) or not np.all(np.isfinite(grad)):
            raise ValueError('Nonfinite likelihood calculation')
        return poisson+aux, grad, mu, aux

    def evaluate(self, values):
        x = self._vector(values); nll, _, mu, aux = self._compute(x)
        parts = {}
        for s in self.spec.samples:
            sl = self.slices[s.name]; n = self.counts[sl]; m = mu[sl]
            v = np.sum(m-xlogy(n, m)+gammaln(n+1))
            parts[s.name] = dict(observed=int(sum(s.counts)), expected=float(m.sum()),
                                 expected_bins=m.tolist(), poisson_nll=float(v) if np.isfinite(v) else None)
        return dict(status='finite' if np.isfinite(nll) else 'impossible', nll=float(nll) if np.isfinite(nll) else None,
                    parameter_values=dict(zip(self.names, map(float, x))), samples=parts, auxiliary_nll=aux,
                    evaluator_version=EXPERIMENT_VERSION, dataset_hash=self.dataset_hash,
                    likelihood_hash=self.likelihood_hash, inference_tier=self.spec.inference_tier,
                    representation=self.spec.representation, global_pvalue=None,
                    full_LZ_likelihood=False, assumptions=self.spec.assumptions,
                    linear_auxiliary_prediction=dict(zip(self.spec.linear_auxiliary.names,
                        map(float, self.linear_A@x))) if self.spec.linear_auxiliary else {})

    def profile(self, fixed=None, *, max_evaluations=1200, max_iterations=400, gradient_tolerance=2e-5):
        """Bounded deterministic profile; no asymptotic significance is assigned."""
        fixed = dict(fixed or {})
        if not set(fixed).issubset(self.index): raise ValueError('Unknown fixed parameter')
        if type(max_evaluations) is not int or not 3 <= max_evaluations <= 10000:
            raise ValueError('Profile budget must be an integer in [3,10000]')
        if type(max_iterations) is not int or not 1 <= max_iterations <= 5000:
            raise ValueError('Invalid iteration budget')
        if not np.isfinite(gradient_tolerance) or gradient_tolerance <= 0:
            raise ValueError('Invalid gradient tolerance')
        base = dict(zip(self.names, self.initial)); base.update(fixed); x0 = self._vector(base)
        free = np.array([i for i, n in enumerate(self.names) if n not in fixed], dtype=int)
        if not len(free):
            e = self.evaluate(base)
            return dict(status='fixed_evaluation', converged=e['status']=='finite', evaluation=e,
                        optimizer_evaluations=0, result_evaluations=1, kkt_residual=None)
        cache = {}; best = None; exhausted = False
        class Budget(Exception): pass
        def calc(z):
            nonlocal best
            key = tuple(z)
            if key in cache: return cache[key]
            if len(cache) >= max_evaluations: raise Budget()
            x = x0.copy(); x[free] = z
            f = self.offsets+self.F@x
            if np.any(f < 0) or np.any(f > 1):
                v, g = float('inf'), np.zeros(len(free))
            else:
                v, gfull, _, _ = self._compute(x); g = gfull[free]
                if np.isfinite(v) and (best is None or v < best[0]): best = (v, x.copy(), g.copy())
            cache[key] = (v, g); return v, g
        F = self.F[:, free]
        offset = self.offsets+self.F@x0-F@x0[free]
        constraints = []
        if len(offset):
            constraints = [dict(type='ineq', fun=lambda z: np.r_[offset+F@z, 1-offset-F@z],
                                jac=lambda z: np.vstack([F, -F]))]
        starts = [x0[free]]
        # A second feasible start guards against false optimizer success at a
        # zero-signal/neutron boundary; no random or unbounded restarts.
        alternate = x0.copy()
        for i in free:
            if self.spec.parameters[i].role != 'tagging':
                alternate[i] = min(self.upper[i], max(self.lower[i], x0[i]*.8+.05))
        starts.append(alternate[free])
        optimizer_records = []
        try:
            for start in starts:
                r = minimize(lambda z: calc(z), start, jac=True, method='SLSQP',
                             bounds=list(zip(self.lower[free], self.upper[free])), constraints=constraints,
                             options={'maxiter': max_iterations, 'ftol': 1e-11})
                optimizer_records.append(dict(success=bool(r.success), status=int(r.status),
                                               message=str(r.message), iterations=int(r.nit)))
                calc(r.x)
        except Budget: exhausted = True
        if best is None:
            return dict(status='no_finite_profile_point', converged=False, evaluation=None,
                        optimizer_evaluations=len(cache), result_evaluations=0,
                        optimizer_records=optimizer_records, global_pvalue=None)
        _, x, grad = best; normals = []; active = []
        for j, i in enumerate(free):
            unit = np.eye(len(free))[j]
            if x[i]-self.lower[i] <= 1e-7:
                normals.append(unit); active.append(self.names[i]+':lower')
            if self.upper[i]-x[i] <= 1e-7:
                normals.append(-unit); active.append(self.names[i]+':upper')
        for k, f in enumerate(self.offsets+self.F@x):
            if f <= 1e-7: normals.append(F[k])
            if 1-f <= 1e-7: normals.append(-F[k])
        stationarity = grad.copy()
        if normals:
            A = np.array(normals).T
            multipliers, _ = nnls(A, grad, maxiter=10000)
            stationarity -= A@multipliers
        kkt = float(np.max(np.abs(stationarity)))
        converged = not exhausted and any(r['success'] for r in optimizer_records) and kkt <= gradient_tolerance
        return dict(status='converged' if converged else ('budget_exhausted' if exhausted else 'optimizer_not_converged'),
                    converged=bool(converged), evaluation=self.evaluate(dict(zip(self.names, x))),
                    optimizer_evaluations=len(cache), result_evaluations=1, max_evaluations=max_evaluations,
                    optimizer_records=optimizer_records, active_bounds=active, kkt_residual=kkt,
                    gradient_tolerance=gradient_tolerance, global_pvalue=None)

# Differential evolution for LZ approximate reinterpretation

The `lz-event-de` entry point optimizes the continuous parameters of an already
specified model hypothesis. It reuses the round12 likelihood and rate kernel
without changing their physics domain or experimental interpretation.

| Model option | DE coordinates | Other quantities |
|---|---|---|
| `free_isoscalar` | log10(m_chi/GeV), delta/keV | cp=cn; total strength profiled analytically |
| `free_Z_ratio` | log10(m_chi/GeV), delta/keV | cp/cn=-(1-4sin²thetaW); total strength profiled analytically; no Higgsino annihilation assumption |
| `fixed_higgsino_1080` | delta/keV | mass1080GeV and weak couplings fixed |
| `free_pn_angle` (optional) | log10(m_chi/GeV), delta/keV, angle | cp=g sin(angle), cn=g cos(angle); overall g profiled |

The optional angle covers signed p/n interference and pure-proton/neutron
limits without a singular cp/cn optimization coordinate. Its range
[-pi/2,pi/2] removes the unobservable common sign of a single real O1 amplitude.
This option is not part of the default round13 production run. The high-q
phenomenological Helm model and its physical limitations are unchanged.

## Objective and nuisance assumptions

The objective is the same approximate extended negative log-likelihood:

`NLL(alpha,theta) = alpha*N_unit(theta) - log(alpha*intensity_unit(248,theta))`.

For a free overall signal strength, the unconstrained optimum is1/N_unit.
The implemented analytic profile projects this optimum into the declared
coupling domain: `g=sqrt(cp²+cn²)` lies in[1e-12,1e-3]GeV^-2 by default.
Thus `alpha_hat = min(max(1/N_unit, (gmin/gref)²), (gmax/gref)²)`.
These are search bounds, not measured exclusions, a prior distribution or a
guarantee of UV validity. Boundary hits are reported. The shape-only NLL is
also recorded and differs from the profiled extended NLL by1 only when the
normalization optimum is interior. Higgsino weak couplings are never profiled.

The analytic normalization profile is valid for the current single-signal,
background-free surrogate objective. If a genuine external likelihood or
background likelihood depends on that coupling, its combined optimum must be
computed jointly; the single-event alpha_hat cannot be carried over unchanged.

One halo and one response scenario are selected per run. The optimizer cannot
adjust an assumed efficiency or halo scenario to improve the fit. These are
separate sensitivity runs unless calibrated nuisance likelihoods become
available. The current external upper limits remain scope-checked annotations,
not fabricated Gaussian terms or part of the optimized objective. A published
veto on a point is not a determination of the constrained optimum over all
couplings. Full-data likelihood and nuisance inputs remain the documented
future boundary in `LZ_RECAST_AND_FULL_DATA_INTERFACE.md`.

## Bounded, reproducible optimization

Defaults: SciPy differential_evolution, `best1bin`, Latin-hypercube initial
population, population multiplier6, at most45generations, seeds1701/2903,
mutation(0.5,1), recombination0.7, `updating=deferred`, one worker, no polishing.
The stopping rule uses population objective standard deviation <=1e-4 with
relative tolerance0, avoiding dependence on an arbitrary additive NLL constant.
The hard total budget is6000forward calls, including verification and retries.

Compatible historical grid points are explicitly identified, re-evaluated and
used as x0. Different restart seeds generate independent populations around
the same grid-informed anchor; these are not blind, independent discoveries.
Every proposed coordinate, generation, cache hit, and physics call is recorded.
Each physics call is charged durably before invocation. No resume mode restores
spent budget, and an existing output directory is rejected. Exact floating-point
cache keys are local to one model/scenario in this run. No old cache is read.

Positive-support candidates use composite Gauss integration with all isotope
kinematic endpoints and halo branch changes explicitly split into panels no
wider than5keV. Orders8and16are compared.
Relative count/intensity tolerance is1%, with no absolute floor that could
hide errors in a tiny spectrum later rescaled to one event. The allowed NLL
difference is0.003. A bounded order32retry is allowed. An unresolved numerical
problem aborts that optimizer run and is recorded as numerical failure, never
as physical exclusion. Analytically absent kinematic support returns infinite
NLL without calling the rate kernel. Each restart winner is checked once more
at double quadrature order.

The first DE run used unbounded normalization and fixed energy grids. It
exposed a runaway normalization near the escape cutoff and four unresolved
integration failures. It remains archived at
`benchmarks/lz_round13_de_20260917`; no failure was converted to an exclusion.
The endpoint-aware version has independent scalar/adaptive checks of these
failure cases and a separate evaluator identity.

Scores from both restarts are compared with a predeclared NLL tolerance0.01.
Agreement does not establish parameter identifiability or a global optimum.
SciPy convergence, integration verification, restart agreement, proximity to
parameter boundaries, and applicable external exclusions have separate fields.
Reaching maxiter is reported even when a usable finite solution is returned.

DE is an optimizer, not a posterior sampler. Population scatter is not a
confidence interval. No toy calibration or LLM calls are made; global_pvalue
remains null. The new search policy has version`lz-differential-evolution-1.1.0`;
the integration evaluator is`lz-endpoint-gauss-recast-1.0.0`. The underlying
rate/likelihood formula remains that of`lz-one-candidate-helm-recast-1.0.0`.
Each run records source, config, data, baseline-file and source-snapshot hashes.

SciPy reference:
https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.differential_evolution.html

## Commands

From `/Users/sunwenrong/Desktop/AI WIMP/dm_discovery`:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m dm_discovery lz-event-de \
  --config configs/lz_event_de.yaml \
  --output benchmarks/lz_de_next
```

The output directory must be new. Optional parameter choices are checked against
the nominal call budget before any run begins. Structure selection, symmetries,
operator content, and external constraint applicability remain separate from
continuous parameter optimization.

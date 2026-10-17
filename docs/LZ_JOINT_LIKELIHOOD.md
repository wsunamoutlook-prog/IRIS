# LZ candidate and XENON1T joint likelihood

Notation is explicit: `L_int` (or LaTeX `\mathcal L_int`) is a Lagrangian
density, `Lik(D | theta)` is a likelihood, and `NLL = -log(Lik)` is minimized.

## Implemented analysis

The new `lz-joint-fit` command reuses the round12 natural-xenon O1 rate and
round13 endpoint-aware Gauss integration. This is a Helm/SHM research model,
not the official LZ nuclear model. Available coupling hypotheses are equal p/n
or the fixed weak neutral-current ratio. Both have free mass, nonnegative
splitting and a common nonnegative strength `a`, with `cp,cn = sqrt(a)*cp,cn_ref`.
This is a nucleon-EFT hypothesis, not an upstream Higgsino or mediator model.

Mass, splitting, p/n ratio, xenon isotope inputs, halo and coupling strength are
the same in both experiments. The first version uses a fixed, explicit static
halo scenario, not exposure-weighted time dependence or independently fitted
halo parameters per experiment. Detector nuisance correlations are not invented.

For fixed shape, `lambda_LZ(y)=a*h(y)` and `mu_LZ=a*A`.
Two alternative modes are evaluated separately:

* `conditional_candidate`: `NLL_LZ = log(A)-log(h(248))`.
  Count information is conditioned away. A fitted strength of zero is possible
  because this is a limiting conditional density; it explains no event rate.
* `assumed_one_event_benchmark`: `NLL_LZ = a*A-log(a)-log(h(248))`.
  This assumes exactly one signal event in the specified sample and negligible
  background. `count_information=assumed`, never `verified`. It is not the
  collaboration's event-level likelihood or a discovery test.

These modes must not be multiplied: they reuse the same candidate. Future
official three-sample LZ data replaces the corresponding term. The old
`official_bundle` placeholder remains fail-closed; no unvalidated payload is used.

## Candidate response assumptions

The first version deliberately retains a global proxy:

`K(y,pass | E) = prefilter_acceptance * Normal(y;E,sigma) * I(y in assumed_window)`.

This is internally normalized consistently: `mu` integrates precisely the same
kernel used for the event density. The constant is a prefilter acceptance,
not the published total efficiency. No digitized efficiency is multiplied in.

The default window `[5.4,269.9] keV` is an *assumed reconstructed-energy window*.
The paper's corresponding true-energy 50%-efficiency crossings do not establish
that scalar sample. Neither its complete count nor negligible background has
been verified. The Gaussian width `sqrt(23^2+23^2) keV` is an assumed response
scenario derived from the error summary, not a calibrated transfer matrix. It
does not also carry a fitted energy-shift nuisance. Integrals cover the full
kinematically allowed true-energy support, including migration from above the
assumed observation window.

## Real XENON1T component

The adapter verifies SHA256 for the real 1 tonne-year SR files at upstream commit
`e4632582c5e17187c29f04f8bede7ed09c10c79d`. XENONnT forecast/toy tables are not read.

* Migration: 277 true bins on `[0.875,70.125] keV`, 80 reconstructed bins on
  `[0,60] keV`. Matrix orientation is true x reconstructed; it includes selection.
* Unit coupling spectra are integrated in each true bin, multiplied by the
  1 tonne-year exposure exactly once, then folded by the matrix.
* Each bin has 101 signal points from 0 to 3 expected events.
* Entries are `q_r=-2 log(profile Lik_r / best binwise Lik_r)`. The adapter uses
  `NLL_X1T = sum_r [q_r(s_r)-q_r(0)]/2`. The zero reference is fixed across models.
  It does not use upstream's additionally model-rezeroed full limit curve.
* ER mismodelling and its normalization are profiled in the released compression;
  most other nuisance parameters are fixed upstream. No second background model,
  duplicate calibration term, or recoverable full detector covariance is claimed.
* Signal table overflow is unsupported, not extrapolated or called exclusion.

### Missing response outside the table

The physical rate is also integrated below and above the true-energy table.
`outside_true_count` is the number of omitted *true* recoils, not a prediction
of selected events. Since `P(pass)<=1`, it bounds the sum of missing selected
counts under any detector response. When all such additions remain inside the
published likelihood grid, the maximum absolute table slope gives

`|delta NLL_X1T| <= max_abs_NLL_slope * outside_true_count`.

`require_bounded_response` accepts a fixed prediction only if this bound is at
most the predeclared 0.01 NLL tolerance. This is a numerical bound within the
published statistical representation, not a detector calibration.
This bound concerns the NLL value at the reported common strength. When omitted
true counts are nonzero, it does not certify the position of the optimum under
every possible completion of the missing response. In particular, zero-strength
conditional fits have zero omitted signal at that point; they still provide no
event-rate explanation or full-response exclusion contour.

The explicitly named `table_support_only_assumed` scenario also computes fits
when that bound fails. These fits describe only the signal generated inside the
table and condition on neglecting outside contributions. They do **not** establish
compatibility with the full XENON1T dataset. `full_response_joint_nll=null` and
`response_status=unsupported_missing_response` retain this limitation. The same
policy is used for all compared models; no experiment is silently dropped.

At high splitting, all true recoils can lie above 70.125 keV. A zero contribution
from the tabulated part then means the supplied response has no coverage of that
model, not that XENON1T has excluded or accepted it. The external event-rate
level diagnostic is independently checked for coverage, even when a shape-only
best fit happens to have a=0 and therefore no omitted counts at that one point.

## Optimization and outputs

DE optimizes log10 mass and splitting. An exact finite one-dimensional inner
profile enumerates the common-strength knots from all bins. Between knots the
external NLL is affine; the one-event stationary point is
`a=1/(A_LZ + external_NLL_slope)` when inside that interval. Strength zero is
allowed only in the conditional mode. Coupling and table boundaries are reported.

There are no arbitrary experiment weights. The prototype unknown-background
count helper implements `Pois(n | s+b), b>=0` and is tested against numerical
profiling, but is not used on real old-LZ/PandaX events without a signal selection
model. Published exclusion curves and pure-Higgsino solar constraints are not
added as invented Gaussian measurements for generic O1.

Every fixed point includes both LZ modes, component NLLs, expected counts, a
`mu_LZ=1` diagnostic normalization and an external-only fixed `DeltaNLL=1.35`
level. This number is **not** labeled 90% CL. A level that hits a coupling or
table boundary is `not_bracketed`; an unvalidated response gives no full-response
maximum rate. `global_pvalue=null`, toys=0, LLM calls=0.

Forward-call reservations are fsynced before physics. Gauss 8/16 estimates are
compared, with at most one order32 retry; winners get doubled-order verification.
Failures stop rather than becoming exclusions. The source/data/config/version
identities, raw published tables, source snapshot, proposals, cache predictions
and forward calls are saved. Each output directory must be new. No historical
cache or statistical search calibration is reused; no resume is implemented.

## Commands

From `/Users/sunwenrong/Desktop/AI WIMP/dm_discovery`:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/round14_joint_check.py --output benchmarks/joint_check_next
.venv/bin/python -m dm_discovery lz-joint-fit --config configs/lz_joint_response_audit.yaml --output benchmarks/joint_response_audit_next
.venv/bin/python -m dm_discovery lz-joint-fit --config configs/lz_joint_candidate.yaml --output benchmarks/joint_fit_next
```

The candidate configuration explicitly selects table-support-only sensitivity
analysis. The response-audit configuration uses the stricter policy, fixed points
and no DE. Preserve validation logs before refreshing them when retaining a
previous source state's report.

## Sources

* LZ candidate, efficiency and full three-sample likelihood:
  https://arxiv.org/html/2609.02823v1
* XENON1T compressed likelihood, nuisance handling and q convention:
  https://arxiv.org/html/2210.07231v1 (equations 17--19)
* Released code:
  https://github.com/XENON1T/xenon1t_approximate_nuclear_recoil_likelihood
* Old LZ published data inventory:
  https://arxiv.org/html/2312.02030v2#A2
* PandaX candidate release: https://pandax.sjtu.edu.cn/node/500

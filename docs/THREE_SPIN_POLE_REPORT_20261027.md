# Explicit scalar poles in the three-spin search — 2026-10-27

This work adds a finite, constructive tree-pole sector to the existing
amplitude-first A/B/C/D coordinator. It does not reconstruct a Lagrangian,
change experimental inputs, start a paid provider, submit a cluster job or
edit the technical note. The evaluator is `deterministic-evaluator-0.28.0`.

## Implemented scope

The three interaction classes are contact-only (C), pole-only (P), and their
coherent sum (CP). The new term has the exact denominator `M_phi^2-t`; no finite
Taylor expansion replaces it. At most two scalar t-channel mediators have log
masses in 0.01–1000 GeV, with separately declared dark and p/n endpoint
coordinates. Dirac endpoints allow scalar and pseudoscalar bilinears. Complex
scalar DM uses its scalar density, and complex massive vector DM uses its
polarization-I density. Each mediator residue factorizes through its common
dark endpoint. It is not an arbitrary collection of four S/P residues.

See [the full normalization and parameter definition](THREE_SPIN_POLE_RUN_20261027.md).
The endpoint coordinates are finite normalized search coordinates, not universal
physical coupling bounds. Their products have a rescaling degeneracy. A common
fitted amplitude normalization scales the full C+P amplitude.

The contact catalog, existing finite matching/unitarity gates and incoming-state
population convention are retained. Matching passes the exact t dependence to
the same nuclear-density dispatcher as contact terms. Contact-pole, pole-pole
and p/n interference are included before detector folding. Unknown exchanges
produce a capability failure instead of falling back to a different nuclear
model. No massless, s/u, general vector-mediator or loop sector is newly enabled.
Generic spin-coordinate counts 4/16/36 do not imply that all these directions
have acquired arbitrary pole residues or a complete UV interpretation.

## Search integration

- The CLI defaults to `--interaction-space contact_pole`. Explicit `contact`
  retains the control grammar; old checkpoints are not migrated.
- C supplies numerical parameter batches. A/B/D include pole masses and
  endpoint coordinates in DE. D receives no memory or provider calls.
- The initial spin allocation remains one third each. Forced slots cycle C/P/CP
  by spin and kinematic branch, including one/two-pole blocks. At least 25% of
  post-startup proposal slots remain forced exploration.
- Pole parameters survive compact transport, worker evaluation, recorded
  feedback and resume. Relationships distinguish exchange changes from contact
  changes. A local difference in fitted q is not a causal or universal law.
- Historical `active_terms`/contact-cardinality memory fields continue to count
  contact constructions. Pole slots are recorded separately; these are not a
  total independent-parameter count or number of distinct physical theories.
- Current-source contact inventory and pole benchmark certificates are required
  before physical search dispatch. Source/config changes invalidate reuse of
  old score/checkpoint contracts.

## Verification completed

Evidence root: `benchmarks/three_spin_pole_20261027/`.
Source fingerprint: `cc92e494f004544aa3e6c426164b8171386ff7fde03a3cbb323ec5bd8ab2e2dd`.

| Check | Actual result | Interpretation |
|---|---|---|
| Independent full-spin Weyl Born calculation | 108 points; maximum relative error 8.3563e-16; tolerance 2e-10 | Finite point-particle reference for the registered exchanges, not detector validation |
| Inverse-channel relation | Maximum relative error 4.0784e-16 | Checked elastic and ±100 keV transition controls |
| Exact fixed-t conversion into the same nuclear response | 648 comparisons; maximum relative error 8.8043e-14; tolerance 2e-10 | Coherent response regression; it shares the nuclear density input and is not an independent many-body calculation |
| Native finite NR matching | 18/18 controls pass; largest relative remainder 0.02753335 | Approximately 2.75%, below the inherited 10% finite matching gate; not machine-precision agreement with relativistic scattering |
| Recomputed contact capability inventory | 221 passing and 100 unsupported spin/branch entries | Unsupported entries remain masked capabilities, not physical exclusions |
| Targeted regression | 166 passed in 46.90 s | Transport, graph, memory, DE, workers, resume, legacy regressions |
| Full repository regression | 1702 passed, 0 failed, 0 skipped, 1099.08 s | Same source fingerprint as all new benchmark receipts; includes the historical 500-round mock test |
| A/B/C/D mock workflow | 54 rounds and 432 point slots per arm; 216 rounds / 1728 points total | Each arm has 18 C, 18 P, 18 CP; 18 proposals per spin; no measured search-quality claim |
| Resume | Idempotent in all four mock arms | No duplicated work after completed-run resume |
| Post-startup exploration scheduling | 36 forced slots in 144 policy-only slots | Tests the 25% floor, not additional physical scoring |
| Real API calls | 0 | Mock responses are scripted protocol fixtures |
| Documented CLI command | 27 additional C-arm mock rounds / 216 points, two workers | Completed; no API calls; separate from the four-arm workflow above |

The initial sandbox-only multiprocessing test could not create local worker IPC;
the same tests passed with the permission needed for worker processes. The first
fixed-control script failed because its own serial output directory had not
been created. That benchmark setup was corrected and rerun into `forward_v2`,
preserving the failed attempt. Neither issue is a physical rejection.

The full regression suite passed after the fixed LZ controls finished. Their
original receipt explicitly preserves that ordering. `delivery.json` binds the
passed suite and fixed controls to the same unchanged source; copies of all
final validation logs are in `validation_final/`. This is an engineering and
finite-control pass, not an official LZ reproduction or global theory-space
certificate.

## Frozen-input LZ controls

`forward_v2/summary.json` reports a passed fixed-control check. All comparisons
use `m_DM=1000 GeV`, `delta=+300 keV`. P and CP use one mediator at 10 GeV with
the explicit endpoint coordinates in the saved native cards. They are chosen
validation examples, not optimized proposals or new best fits.

| Spin | Previous fixed contact control q | Pure pole q | Contact + pole q |
|---|---:|---:|---:|
| 0 | 5.8527236073 | 7.9696919935 | 7.4532861968 |
| 1/2 | 5.8527236073 | 7.9696919936 | 7.4532861968 |
| 1 | 5.8527236073 | 7.9696919935 | 7.4532861968 |

These columns have different chosen currents and coefficients: the differences
are **not evidence that adding a propagator improves an otherwise identical
model**, nor a spin preference. A 10 GeV mediator is already close to a contact
limit at xenon recoil momenta. The three old contact q values reproduce with
exactly zero reported difference. Independently recomputed fermion P and vector
CP controls in fresh worker ledgers also have zero reported q difference, within
the predeclared 2e-5 tolerance. The serial fixed controls have 9 scored and 6
numerically unresolved points; two scored points were then recalculated in
workers. No signal parameter scan or global-significance calibration was done.

Event, effective dataset, background, detector kernel, auxiliary/template,
nuclear-density and unitarity-policy hashes all agree with the previous
`ABCD_three_spin_20261025/fixed_response_v1/eft2024_moments` control contract.
The dataset hash and full predicted-bin feedback remain in `forward_v2`.
The effective dataset hash is
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.

### Concrete light-mediator limitation

At 1 GeV and 0.1 GeV, all three tested spin controls return
`numerical_unresolved`, with q and reward null. At 1 GeV the scalar control
reaches an angular reconstruction remainder 3.02e-7 at kinetic energy 0.3 GeV
and Jmax=12.5; the fermion control reaches 6.42e-7 at 0.5 GeV and Jmax=16.
Both exceed the unchanged 2e-7 tolerance even though quadrature itself converges.
The lighter 0.1 GeV controls also fail angular reconstruction. These failures
occur in the declared broader unitarity check, not in the exact propagator or
the finite fixed-t nuclear comparison.

Consequently this is a usable but limited pole integration: **general
light-mediator scoring is not completed**. The next numerical task is to
increase/control the partial-wave tail, for example using an analytic pole
projection or an adaptively certified J truncation, while retaining the energy
domain and physical bound. Reducing the check energy or loosening its tolerance
to make a point pass would not resolve this issue.

## Reproducible commands

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m benchmarks.three_spin_joint_inventory_20261025 --workers 2 --output benchmarks/contact_inventory_next
.venv/bin/python -m benchmarks.three_spin_pole_checks_20261027 --output benchmarks/pole_certificate_next
.venv/bin/python -m benchmarks.three_spin_pole_forward_20261027 --certificate benchmarks/pole_certificate_next --output benchmarks/pole_forward_next
.venv/bin/python -m benchmarks.three_spin_pole_workflow_20261027 --output benchmarks/pole_workflow_next
```

Use fresh output directories. The fixed-control driver also has an explicit
option for diagnostics alongside the still-running full suite. It records
whether validation was current at completion; that option does not authorize a
parameter search. Production searches always enforce the current validation.

## Remaining limits

Light mediators can make the finite partial-wave angular reconstruction fail.
Their allowed construction range is not a guarantee of numerical acceptance.
Unresolved points must retain null q and a numerical-failure explanation, not a
physical exclusion. Thresholded matching and finite energy/J checks do not
prove global S-matrix consistency.

The LZ likelihood remains `approximate_recast`. Selected extreme ER/EC tails,
rare-isotope nuclear information and complete official detector uncertainties
are not supplied by this theory extension. `global_pvalue=null`. Neither these
mock tests nor fixed controls establish a better physical candidate or a new
DM discovery. No previous ranking is overwritten or compared across changed
response versions.

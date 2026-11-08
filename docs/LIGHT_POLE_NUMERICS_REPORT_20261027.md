# Light-mediator pole numerical repair — 2026-10-27

## Result and boundary

The six previously unscored spin-0/Dirac/spin-1 controls at mediator masses
1 and 0.1 GeV now pass the unchanged full gate and receive LZ likelihood scores.
All 24 final fixed forward controls score, including 0.01 GeV poles,
contact/pole interference, elastic and dark-state transitions. This is a
numerical recovery in the **registered massive scalar t-exchange** sector,
not a new claim to cover arbitrary mediator spins or loops. External spin 1
still uses the registered polarization-I scalar vertex.

Version: `deterministic-evaluator-0.28.1`. Source: `7c958c7491d38088fa1cd20d5de50fe819edc9df7e3682fa6e116c65059cef8f`.
The old source snapshot and rolling validation logs are retained under
`benchmarks/light_pole_numerics_20261027/before/`, with a SHA-256 manifest.
Old score caches/certificates are invalid under the new evaluator/source.
No cluster job, real API request, search-budget change, or data update occurred.

## Why the old calculation failed

The old angular expansion ended at J=16 for fermions and J=12.5 for bosons.
Light t exchange is sharply forward-peaked and needs many more partial waves.
At 1 GeV the integral itself could be accurate to about 1e-14 while angular
reconstruction still failed: increasing quadrature nodes alone cannot repair
a missing angular tail. Extending the factorial Wigner formula is also unstable.

Preserved-evaluator replay, m_DM=1000 GeV, delta=+300 keV, proton, kinetic
energy 0.5 GeV; reconstruction acceptance remains 2e-7:

| External spin family | Mediator [GeV] | Old reconstruction error | Resolved error | New Jmax |
|---|---:|---:|---:|---:|
| scalar | 1.0 | 1.195e-05 | 8.877e-13 | 32.5 |
| scalar | 0.1 | 1.233e+00 | 3.417e-10 | 256.5 |
| fermion | 1.0 | 6.423e-07 | 1.718e-12 | 32.0 |
| fermion | 0.1 | 1.086e+00 | 3.421e-09 | 256.0 |
| vector | 1.0 | 1.803e-05 | 1.199e-12 | 32.5 |
| vector | 0.1 | 1.346e+00 | 3.427e-10 | 256.5 |

The replay used the preserved old implementation. The final implementation
also combines exactly equal-mass pole residues before bounding the tail;
it does not merge nearby unequal masses. Replay rows are diagnostic controls,
not independent amplitude references or additional searches.

## Numerical method and unchanged physics

For z=cos(theta), D=M_phi^2-t=d+B(1-z), with d>0 and B=2 p_in p_out.
A helicity entry has h_ab(z) P(z)/D, where
h_ab=[(1-z)/2]^(a/2)[(1+z)/2]^(b/2), a=|mu_in-mu_out|,
b=|mu_in+mu_out|. Contact entries omit D. Known finite numerators are reduced
to Chebyshev polynomials and checked at separate full-spin points. The degree
budget is bounded; this is numerical coordinate reduction, not fitting a new F.

Stable orthonormal Jacobi recurrences evaluate Wigner d; backward Cauchy
continued fractions integrate 1/D exactly as a rational function, with a
doubled-depth convergence comparison. Numerator polynomials act through the
tridiagonal Jacobi multiplication matrix. No small-t propagator expansion,
artificial width, absolute-value response repair, or arbitrary clipping is used.

With eta=acosh(1+d/B), the Chebyshev propagator tail after L is bounded by
2 exp[-eta(L+1)] / [sqrt(d(d+2B)) (1-exp(-eta))]. The numerator coefficient
l1 norm gives a uniform amplitude envelope; multiplying its Frobenius norm by
sqrt(beta_in beta_out)/(16 pi) bounds every omitted partial-wave operator norm.
The tail certificate is conditional on the separately checked finite numerator;
it is not an arbitrary-function or symbolic algebra completeness certificate.

J adapts up to 4096/4096.5. The original four pointwise-relative angular tests
are unchanged. Added endpoints include forward-sensitive angles. At an exact
symmetry zero only the added endpoint test uses absolute error normalized to
the full angular amplitude, because a relative error at zero is undefined.

**Unchanged:** |eigenvalue| <= 0.5; all 21 energy nodes up to 0.5 GeV; declared
minimal forward/inverse coupled channels; quadrature 2e-8, Hermiticity 2e-8,
reconstruction 2e-7, physical-bound comparison 1e-10. The native preliminary
audits and final shared gate both use this resolver. Contacts without registered
poles keep their old route. Continuous energy, additional particle channels and
all-order unitarity remain uncertified.

## Independent and repeated checks

- 24 low-J references: independent Weyl Born matrices,
  spin-generator matrix exponentials for Wigner rotations and adaptive
  logarithmic-angle quadrature. Maximum relative error
  **3.4790e-12**, tolerance **2e-9**.
- 36 mixed two-pole/contact angular controls: all spins,
  elastic/endo/exo, mediator 0.01/0.1/1/10 GeV. Maximum full-spin reconstruction
  error **2.8644e-10**. This reconstruction is a
  self-consistency check, distinct from the independent low-J reference.
- 9 complete energy/channel audits (42 points each):
  norm 0.499 passes, 0.501 is physically rejected. Wrong inverse amplitudes
  are rejected; insufficient J or numerator precision stays numerical failure.
- High-J values through J=4096 checked against 60-digit Jacobi references;
  Cauchy moments against separate quadrature; tested mass edges 1 and 100000 GeV
  and delta=-200 MeV/+1 MeV in the amplitude gate only (not halo-event claims).
- Born/matching recertification: 108 independent matrices,
  error 8.3563e-16;
  648 fixed-t contact equivalences,
  error 8.8042e-14, sharing the nuclear bank.
  These are not independent nuclear-many-body or detector validation.
- The three-spin contact admission inventory is regenerated for this same
  source: `{'passed_finite_matching': 221, 'unsupported_physics': 100}` finite catalog/branch outcomes. Unsupported
  matches remain unscored. Use `contact_inventory_final` with `born_matching_v2`
  as the contact inventory and pole certificate for subsequent physical runs;
  old certificates are intentionally stale.
- Final focused tests: 48 passed; earlier focused runs and their logs retained.
  Full final repository validation: **1750 passed,
  0 failed, 0 skipped**.
- A/B/C/D mock workflows: 216 rounds,
  1728 mock point evaluations, zero API calls. Pause/resume,
  three-spin allocation, C/P/CP and 25% exploration checks pass. Mock scores
  do not demonstrate real agent search quality.

## Frozen-data likelihood comparison

Event data, effective dataset, background, detector response, auxiliary/template
inputs, nuclear bank and unitarity policy hashes compare equal to the prior
three-spin run. Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.

All entries below are fixed m_DM=1000 GeV, delta=+300 keV controls with the
previously declared couplings, and the same profiled signal normalization and
background model. They are not DE optima. Contact and pole columns have
different prescribed currents/coupling ratios, so differences between columns
are not evidence that adding a pole improves the best achievable fit.

| Family | Old contact q | Pole 10 GeV q | Pole 1 GeV q | Pole 0.1 GeV q | Pole 0.01 GeV q |
|---|---:|---:|---:|---:|---:|
| scalar | 5.852723607 | 7.969691993 | 7.963780649 | 7.823807833 | 7.782627927 |
| fermion | 5.852723607 | 7.969691994 | 7.963780649 | 7.823807833 | 7.782627927 |
| vector | 5.852723607 | 7.969691993 | 7.963780649 | 7.823807833 | 7.782627927 |

Maximum change in previously scored controls: 0.0000e+00 (tolerance 2e-5).
Three light controls were recomputed on fresh worker ledgers; maximum q
difference 0.0000e+00. All six previously unresolved light controls now
score. Full cards and profiled parameters are retained in the forward ledgers.
LZ remains **approximate_recast**, `global_pvalue=null`; no background-tail
uncertainty or experimental-release gap is repaired by this numerical change.

## Remaining numerical limit

Two opposite-residue light poles can still cause extreme coherent cancellation.
Exactly identical scalar/vector poles cancel before the tail bound. Nearly
identical unequal masses can still demand excessive precision; the fermion
native amplitude guard can reject even an exact cancellation before projection.
Diagnostics explicitly include relative mass offsets 1e-6 and 1e-12 near 10 MeV.
Increasing J alone does not repair subtraction loss. These cases remain
`numerical_unresolved` with q/reward null, not exclusions. General cancellation-
stable multi-pole products/divided differences need a separate validated
construction; no precision gate was relaxed to make these cases pass.

## Files and reproduction

Implementation: `src/dm_discovery/pole_partials.py`; dispatches in
`unitarity_gate.py`, `scalar_space.py`, `spin_one.py`, `f_grammar.py`,
`f_transitions.py`. Focused tests: `tests/test_light_pole_partials.py`.

From the existing project directory, a fresh independent check is:

```sh
.venv/bin/python -m benchmarks.light_pole_checks_20261027 --output benchmarks/light_pole_numerics_next
```

Other executed entry points: `benchmarks.light_pole_replay_old_20261027`,
`benchmarks.three_spin_pole_checks_20261027`, `benchmarks.light_pole_forward_20261027`
(explicit pending-validation mode for fixed diagnostics only),
`benchmarks.three_spin_pole_workflow_20261027`, and
`.venv/bin/dm-discovery validate --config configs/validation.yaml`.
`intermediate_runs.json` distinguishes completed checks from intentionally
interrupted intermediate runs; only final-source passing evidence is used here.

References: [NIST DLMF 18.2](https://dlmf.nist.gov/18.2),
[Jacobi recurrences](https://dlmf.nist.gov/18.9),
[Chebyshev generating functions](https://dlmf.nist.gov/18.12),
[stable high-J Wigner evaluation](https://arxiv.org/abs/2208.03691).

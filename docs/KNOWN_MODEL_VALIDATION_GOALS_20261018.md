# Known-model amplitude validation and finite-scope repair

Continue the existing amplitude-first project. Do not construct a Lagrangian
search, modify experimental data/backgrounds, overwrite historical results,
launch a large search, call paid providers, or claim a complete UV model.

## Baseline and frozen inputs

Baseline Git commit: `5e77dee1d472962c7eca8e13ffb8d535f87714a7`;
evaluator `deterministic-evaluator-0.17.0`. Preserve a source snapshot before
physics changes and increment the evaluator so old cache/resume keys expire.
The existing LZ dataset/background contract remains unchanged (dataset
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`, background
`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`).
This round's independent free-amplitude benchmarks use no experimental data:
`inference_tier=synthetic_test`, `dataset_hash=null`. They are not fits.

## Ordered implementation and acceptance

1. Fix cancellation/pole classification. Distinguish an actual zero propagator
   denominator, numerically unresolved proximity, and a small but resolvable
   denominator. Never invent a width, clip an amplitude, take its absolute
   value, or report numerical failure as physical exclusion. Use stable
   on-shell identities or controlled high precision for registered correlated
   constructions; generic unresolved cancellations must fail explicitly.
   Reproduce the previous light-axion Born failure as a numerical stress test,
   without claiming complete QCD axion or light-DM detector support.
2. Add an explicit finite two-Majorana transition sector for the Higgsino
   neutral-current scattering block. Declare phase, species and reverse-channel
   relations, vector versus axial couplings, mass splitting, and normalization.
   Verify endo/exothermic inverse channels, the diagonal-vector prohibition,
   leading NR matching, and necessary finite-energy partial-wave bounds. Do not
   rename a Dirac card as a complete supersymmetric model. Charged partners,
   elastic electroweak loops, relic abundance and generic UV completion remain
   outside this task unless actually constructed and independently verified.
3. Independently validate one specified scalar, Dirac fermion and massive-vector
   DM tree amplitude; retain Higgsino and dark-photon-mediator controls. Use
   independent spinors/polarizations or analytic traces, full spin matrices,
   dimensions, physical pole residues, F reconstruction where nonsingular,
   forward/threshold checks and matching. Specify nucleon inputs. A successful
   finite benchmark is not a proof of all F-space coverage or all-order unitarity.
4. Run focused regressions, independent physical benchmarks and the full suite.
   Repeat benchmarks with disjoint kinematic grids / higher precision where
   justified. Compare unchanged old predictions and new branches, not a new
   experimental ranking. Preserve all failures and distinguish implementation,
   integration, verification and unsupported scope in the final report.

## Tolerances declared before changes

- Well-conditioned independent full-spin amplitudes and analytic spin sums:
  relative error <=1e-10, using both total-amplitude and diagram-normalized
  residuals; an absolute floor must not turn unresolved zero tests into passes.
- F-coordinate reconstruction: <=1e-8 where the chart is nonsingular; use a
  regular representation at degenerate charts, with explicit status.
- Leading NR coefficients: <=2e-7; scaled transition residual <=1e-4.
  Physical finite-grid leading-NR remainder <=0.1 is a truncation diagnostic,
  not a nuclear uncertainty bound.
- Precision fallback: compare >=80 and >=110 decimal digits, relative <=1e-20
  for resolved nonzero totals; true algebraic zero needs an identity.
- Higgsino normalization: <=1% against the explicitly declared vector-like
  current convention. Preserve the factor-four discrepancy with older papers
  as a documented reference mismatch, not a reason to change a correct current.
- Necessary tree partial-wave bound: |Re eigenvalue|<=1/2 with quadrature and
  reconstruction checks; no complete S-matrix certificate.

## Deliverables and explicit exclusions

Executable fixes and finite Higgsino amplitude route; reusable independent
benchmark; regression logs; source/evaluator provenance; supported/unsupported
table. Complete QCD axion chiral matching and dark-photon DM absorption/atomic
response are deferred. The heavy nuclear-scattering search mass window is not
silently broadened by the light-axion stress test. No data/background edits,
new searches, calibrated significance, or changed experimental conclusions.

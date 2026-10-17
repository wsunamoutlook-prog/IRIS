# Three-spin finite-scope gap closure

Continue the existing amplitude-first project. No Lagrangian search, data or
background changes, historical-output replacement, paid API calls or unlimited
search. Compare alternative unpolarized single-species spins 0, 1/2 and 1.

## Frozen inputs and baseline

Baseline: `benchmarks/three_spin_delivery_final_20261017`. Dataset
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`;
events `77ee32d20a94dae39bb97e89ea7791acf0f45734a02383f5e50351ee1e4e0429`;
background `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
The nuclear model is an explicit separate contract. Never silently replace
the frozen hybrid bank by the all-current bank or omit open Xe isotopes.

## Ordered work and acceptance

1. Audit all three spins. Implement additional spin-one symmetric-polarization
   currents with explicit full-spin amplitudes, leading NR maps and nuclear
   interference, using published one-body results as independent references.
   Generic ranks 4/16/36 are coordinate counts, not a local or nuclear closure
   theorem. Missing intrinsic-current matrix elements remain unscored.
2. Add real-vector crossing constraints in a stated finite sector. Test
   permitted and forbidden amplitudes, inverse channels and elastic/transition
   differences; do not identify real coefficients with self-conjugacy.
3. Implement a finite factorized vector-external-state pole and, if independently
   verifiable, the corresponding declared scalar-pair self-energy loop sector.
   Reuse scalar/Dirac constructions only where the external-state factors and
   normalization actually match. No generic loop or UV-completion claim.
4. Audit general s dependence and higher-velocity terms for all spins. Provide
   explicit unsupported conditions and attempted checks rather than threshold
   substitution. Reuse independently validated branches before inventing new
   parameter menus.
5. Validate before scans: full-spin matching (physical relative tolerance .1;
   scaled limit 1e-4), Hermiticity/crossing, units/Lorentz covariance, independent
   response checks, necessary finite-energy partial waves, frozen detector and
   likelihood regression. Zero from a symmetry identity is different from an
   unsupported or numerically unresolved match.
6. Freeze a bounded comparison policy before running. Same mass/delta window,
   data/background, continuous DE budgets and score definitions across spins.
   Retain baseline candidates; record attempts, unscored reasons, fitted
   parameters and failures. Finalist repeats test numerical stability, not
   statistical significance. No global p-value without full-policy calibration.

## Deliverables

Updated executable theory/response routes and meaningful regression tests;
independent physics benchmark with prior tolerances; bounded three-spin
comparison; exact F/candidate cards; capability/blocker table with evidence.
All new outputs carry source, evaluator and input hashes. Inference remains
`approximate_recast`; local/global p-values remain null. A finite completion is
not a claim about arbitrary F, derivative orders, channels or all energies.

## Frozen follow-up policy before execution

Evaluator 0.17.0; two DE rounds, population 8 and one generation per spin/branch
cell: at most 288 objective evaluations, 70 full audits and 3000 nuisance
starts. Retain and re-evaluate all nine historical best cards first. Mass
500–5000 GeV, elastic delta=0, endothermic 0..400 keV, exothermic -400..0 keV.
Rank-two vector TA/TV and one general contraction, Dirac TT/VA, unchanged
scalar SPVA; common old priors retained, new priors recorded in run contract.
Real-species and scalar-pole/bubble checks are separate fixed-shape controls.
Three fresh nuisance starts for each final branch; q spread tolerance 0.001.
No claim that equal call counts imply equal search completeness across spins.

## Execution subdivision (same frozen search policy)

After the first completed cell, independent spin workers are used to reduce
wall time. The serial directory and interrupted cell are preserved. A completed
cell is reused; an incomplete cell is retried with the same seed and inputs,
with all old attempts counted separately as interrupted diagnostics. The final
policy still has 18 cells / 288 evaluations. Total physical reservations,
including interruption overhead, are separately counted and bounded by 304.
Workers have <=96 policy calls each and <1000 nuisance starts; audit allocations
are 20/15/25 plus the 10 already completed audits (combined <=70). No change of
F prior, data, likelihood, acceptance threshold or candidate selection follows
from observing an intermediate score. Thread counts are restricted for this
8-GB machine; numerical finalist rechecks retain the same tolerance.

The initial worker launch exposed a scalar path-label mismatch (`0.0` versus
`0`) before any campaign was finalized. Those directories are preserved as
interrupted diagnostics. Canonical integer labels for spins 0/1 correct the
resume decision. The bounded physical-reservation ceiling including both
execution interruptions is 320; the scientific policy remains exactly 288
completed-cell evaluations, with all retries reported separately.

## One additional reasoned counterpart (separate from DE)

The retained Dirac endothermic winner is a single X_A N_P structure. The new
regular vector grammar can construct the covariant epsilon(eps_out*,eps_in,k,l)
N_P counterpart, rather than merely rescale a response. Test ONE such card at
the same mass/splitting/pn ratio, with independently rerun matching, detector,
partial-wave and normalization/nuisance fit. No DE calls or new continuous
parameter search. The real-vector even projection is checked for equivalence.
Record it as an additional assistant-reasoned proposal and separate control;
do not silently treat it as a DE result or copy the Dirac likelihood. This
adds at most one full audit (within the total limit 70) and five normal/retry
nuisance profiles unless the existing bounded KKT repair is needed. Global
p-value remains null for the expanded strategy.

Scalar DE completed all six cells. Its first real-species control exposed a
missing explicit `direction='S'` in the control-script constructor (the scalar
schema correctly has no implicit default). Fix that script argument, reuse all
96 completed scalar policy evaluations, and resume only its controls and
nuisance rechecks. Preserve the failed prefix; count its five new completed
finalist audits and all nuisance starts. No physics/source evaluator or
search/data changes, and no extra DE proposals arise from this repair.

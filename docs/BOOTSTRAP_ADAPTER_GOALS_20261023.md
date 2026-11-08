# Correlated F → nuclear adapter and controlled search comparison

Status: completed locally; see BOOTSTRAP_ADAPTER_REPORT_20261023.md and
benchmarks/bootstrap_adapter_comparison_20261023/summary.json. The original
pre-fit protocol is preserved as predeclared_goals.md in that output directory.
The rules below were written before implementation and before viewing new fits.
Continue `bootstrap/amplitude-consistency`; preserve the old main/tag and all
historical outputs. No live API, cluster job, data/background change or note edit.

## Question and scope

Can the independently checked correlated-F construction feed the already
validated nuclear/likelihood route without changing its predictions? Does a
bounded local comparison reduce unsupported proposals or improve fit quality?
Neither outcome is assumed. This is a spin-1/2 integration test; the existing
spin-0/1 production routes are retained, not newly certified by this exercise.

The first adapter accepts a deliberately registered subset of CorrelatedF:

- Distinguishable Dirac states, p/n with the existing common nucleon mass.
- Real diagonal elastic couplings, or real nondegenerate transition couplings
  with both diagonal tree blocks zero. All omitted channel coefficients must
  be exactly zero; extra channels are rejected, never silently dropped.
- Canonical SS, SP, PS, PP, VV, VA, AV, AA, TT contractions, with independent
  p/n coefficients and constant or linear t dressing (nucleon d<=8).
  These are adapter coverage entries, not the full formal theory menu.
- Factorized scalar t exchange from declared S/P three-point vertices, and
  coherent contact/pole sums. No new loop is scored by this adapter yet.
- General s dependence, other derivative/epsilon tensors, arbitrary complex
  transitions, degenerate two-species transitions, additional diagonal channels,
  self-conjugate species and unregistered loops return unsupported explicitly.

The unchanged native compiler must still pass its leading-NR remainder,
transition, numerical convergence, population and finite-energy unitarity gates
at every trial point. A registered structure is not promised to pass at every
mass, splitting or cancellation. No normalized floating-point Ward zeros.

## Construction and verification

Translate H and scalar vertices to the native FCandidate, preserving t sign,
reference scale, target mass, full spin matrices, inverse process and p/n.
Supply an inverse conversion so every DE-evaluated native point can be checked
against the same correlated-F contract. DE may change values, not tensor type,
halo, population, background or analytic sector. Reject unsupported cards before
likelihood evaluation. Keep the old production unitarity policy exactly.

Before scans, verify full-spin identity (relative tolerance 2e-10 with an
absolute 1e-18 floor), matching coefficients (2e-8), forward counts and 2D
response (2e-8), and fixed-card q (absolute 1e-5). Tests include elastic,
endo/exothermic, mixed currents, t dressing, poles, cancellations, forbidden
metadata, zero amplitudes and DE round trips. Distinguish these adapter
equivalence checks from the earlier independent Born benchmarks.

Run the required full validation after the source/tests are final; preserve the
previous validation files before the standard command updates latest logs.

## Predeclared comparison

Use fresh empty memory and seed 20261023, 8 proposals per arm, maximum 25 DE
points per proposal (population 5, 4 generations, deferred updates, no polish).
Maximum 200 points per arm, 400 total, plus separately labelled fixed controls.
Early unsupported outcomes do not get replacement proposals or reused budget.
This small pilot cannot establish a global optimum or statistical superiority.

- Old-style control: independent generic 16-direction masks, each initially
  active with probability 1/2; constant/linear t coefficients.
- New arm: independent switches on the 9 registered regular constructions,
  each initially active with probability 1/2, generating correlated F vectors.
  This changes the proposal measure and typical parameter dimension; report it.
- Common scheduled analytic sectors C, CP, C, P, C, CP, C, P and common branch
  schedule elastic, endo, exo, exo, endo, exo, elastic, endo. This intentionally
  restricts both arms to tree/t-only coverage; it is not an exact replay of the
  old unrestricted C/P/L experiment. Scalar-pole draws are shared controls.
- First 4 proposals uniform, then every fourth proposal uniform (at least 25%
  exploration); other proposals may adapt only to their own scored rewards.
  No historical best card or fitted parameter is used as a seed.
- Mass log10 in [1,100000] GeV; splitting uses existing elastic/endo-fraction/
  exo-asinh branches in [-200000,1000] keV with existing kinematic gates.
- Coefficient/reference/pole ranges and all seeds are persisted before fits.
  Both arms use the unchanged q-minus-structural-cost reward; raw q is also
  reported because the cost is coordinate dependent.

Frozen dataset: 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e.
Frozen background: bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d.
Require equality of nuclear/kernel/auxiliary and unitarity contracts as well.
Results remain approximate_recast, global_pvalue=null, real_api_calls=0.

Save all attempts, DE/physics/profile counts, distinct structures, failures,
parameters, q, reward, elapsed time and reproducibility hashes. Numerical failure
is unscored and is not physical exclusion. Report limitations even if new q is
better. This is a local policy/adapter test, not a demonstration of live LLM
reasoning or full S-matrix bootstrap.

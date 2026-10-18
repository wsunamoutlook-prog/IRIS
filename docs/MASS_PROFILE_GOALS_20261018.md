# Fixed-mass profiles of the three winning amplitude families

## Question and frozen inputs

Does the approximately 1.25 TeV best evaluated point indicate a mass preference,
or a mass/splitting/form-factor degeneracy? Continue amplitude-first. Do not
change observations, detector kernels, background components/constraints, halo,
population assumptions, nuclear responses or historical results. No paid API,
new agent theory search, toys, or significance claims.

Track scalar P, fermion SP and vector I*P, the winning families of the 60-round
campaign. This is a conditional mass profile in these families, not a profile
over every amplitude in the theory grammar. Fit elastic, endothermic and
exothermic branches separately; report the branch envelope as well as each curve.

## Finite scan declared before evaluation

- Fixed masses in GeV: 50, 100, 200, 300, 400, 500, 750, 1000,
  1244.7492554605692, 2000, 3000, 5000.
- In each cell use the same F coordinates: x=-t/(0.25 GeV)^2,
  Fp=G(1+b_p x), Fn=G(a_n+b_n x+i c_n). Profile G through signal strength.
  Bounds b_p in [-3,3], a_n,b_n in [-5,5], c_n in [-2,2]. Elastic
  diagonal amplitudes have c_n=0. This is the same polynomial support as the
  previous winner, with the previously fixed proton slope now optimized.
  It excludes other spin structures, higher powers, independent imaginary
  slopes and the coordinate patch with identically zero proton constant.
- Elastic delta=0. Endothermic delta in [0.01,400] keV, intersected with the
  exact nonempty halo-kinematic range; exothermic delta in [-400,-0.01] keV.
  Closed support is kept distinct from numerical failure and physical exclusion.
- Initial coarse DE: 8 population members, 3 generations, no polish, seeded
  historical shape plus broad points; 32 calls per cell. Shared seeds/starting
  parameter values across spins. All 108 cells are run, not inferred by spin
  equivalence. Use raw signed likelihood improvement q, not complexity reward.
  Include a starting guess preserving v_min at 248 keV relative to the old best
  point, delta(m)=362.8+122*248*(1/1244.7492554605692-1/m) keV; it is only a DE
  start, clipped to the selected branch, and is subsequently freely optimized.
- Then refine the best branch at every mass/spin using 12 members and up to
  7 generations (96 additional calls), including the coarse winner and a new
  seed. Retain coarse candidates. Record convergence, improvements, bound hits
  and unresolved points; a fixed finite budget is not a global optimum proof.
- Background nuisance parameters and signal normalization are profiled with
  the existing frozen likelihood at every scored DE point. Repeat selected
  profiles from independent starts. Keep the finite-energy unitarity ceiling.
- A generic exothermic candidate assumes its incoming heavy population exists;
  this is not an abundance/lifetime prediction.

## Required changes and validation

Lower only the native amplitude-card and transport mass floor from 500 to
50 GeV, with low-mass matching/finite-partial-wave checks and unchanged high-mass
regression controls. Record a new evaluator version/source hash and use fresh
output/cache directories; old numerical results remain immutable.
Run the repository's full validation before scans. Add tests for fixed mass,
branch restrictions, objective sign, resume accounting, frozen contracts and
low-mass matching. Compare all event/background/kernel/nuclear hashes to the
60-round campaign. A failure is unscored, never an artificial exclusion.

## Delivery and interpretation

Save the protocol, immutable parameter points and profiles, best native cards,
all mass/branch/spin results, plots, optimization diagnostics, exact executable
command and a report. Separate DE calls, physical evaluations and profiles.
All outputs: approximate_recast, official_reproduction=false,
global_pvalue=null. Likelihood-difference curves are descriptive; do not turn
them into calibrated mass confidence intervals or discovery significance.

## Numerical execution amendment, before completed scan cells

The first native-solver pilot was stopped for runtime diagnostics and preserved
as mass_profile_pilot_native_20261018, including unknown interrupted reservations.
It is not counted as a completed mass scan. The production run keeps the same
grid, DE budgets, physics audits and likelihood. It reuses the existing
replace_signal engine update and rescales nuisance optimization coordinates by
the diagonal Fisher curvature. This changes neither model nor objective,
constraints, observations or physical-coordinate KKT tolerance. A real frozen
likelihood check returned NLL 577.7802912970 (scaled, 12 evaluations) versus
577.7802912986 (native, 77 evaluations). The native solver remains the independent
verification reference and a fallback. Preserve both solver audit artifacts.

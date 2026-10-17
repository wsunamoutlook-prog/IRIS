# Spin-zero / spin-half amplitude-first comparison

Written before implementation and new fits, 2026-10-15 (America/New_York).

## Scientific contract

- Continue this project; preserve old results. No Lagrangian construction, spin-one
  implementation, external messages, provider calls, or new experimental inputs.
- Add distinguishable massive scalar states, including elastic and unequal-mass
  transitions. Construct the full spin-resolved scalar--nucleon amplitude from four
  covariants, with coefficient expressions inherited from the finite F AST.
  No assumption of P/C/CP; self-conjugate/crossing-special species are not automatic.
- Explicitly separate generic external-state completeness from local-grammar
  coverage, leading NR matching, nuclear-response coverage and numerical evidence.
  Unsupported cancellation/higher-current directions receive no reward.
- Reuse the frozen LZ observations, measured-EC background, atmospheric spectra,
  evaluated neutron spectra, control samples, gain nuisance and NR detector law.
  Primary comparison: neutron_tagged; joint_SM is a finalist robustness check.
  Hash-check unchanged dependencies before reusing numerical banks under a new
  evaluator version. Never silently reuse obsolete search/likelihood results.

## Physics and validation

Use metric +---, ubar u=2m, q delivered to the target. A convenient scalar chart is
2 mbar ubar{1,i gamma5}u and ubar{slash(k),slash(k) gamma5}u, k=p1+p3.
Each chosen covariant has dimension 2 by this explicit normalization, so its F
has dimension -2. This is a convention, not a universal dimension of spin bases.
Verify generic rank, inverse-channel Hermiticity, Lorentz trace identities, mass
dimensions and scalar spin averaging independently. Derive leading NR coefficients
and test exact unequal-mass matrices, including both signs of delta and elastic.
Do not obtain an inelastic implementation merely by changing v_min.

Test partial waves with half-integer J for scalar--nucleon scattering, quadrature
refinement and amplitude reconstruction. Impose the resulting finite-energy tree
bound on the fitted normalization; do not claim all-channel unitarity/UV completion.
Both spins use the same finite energy domain. Existing pole/loop framework remains
intact but this comparison searches bounded polynomial contact F functions only.

Predeclared numerical gates: Hermiticity/trace/rank reconstruction <=1e-8;
scaled leading matching <=1e-4; physical-domain free-nucleon NR remainder <=10%
(not a nuclear error bound); partial-wave refinement <=2e-8 and reconstruction
<=2e-7; accepted response-weight quadrature change <=1e-5; profile KKT <=5e-5;
restart NLL agreement <=1e-3; independent NLL reconstruction <=1e-8.

## Finite comparison and search policy

Before running DE, save exact family definitions, bounds, populations and seeds.
Use identical mass, delta, p/n and polynomial-shape bounds for the two spins.
Include scalar S/P/axial and mixed structures, matched spin-half controls and the
historical spin-half leader. No claim of exhaustive optimization or all-amplitude
coverage. Scalar vector-current leading degeneracy and unresolved cancellations
must be tested/reported rather than hidden in a menu.

Use at least two bounded DE runs with different seeds on real data. No hand edits
to ranks. A trial's provisional score is not a physical result until matching,
unitarity-normalization and profile gates pass. Report raw likelihood improvement,
free parameters and the explicitly chosen complexity cost separately; reward is
not a p-value or posterior. The equal-budget tests do not imply equal physical
coverage of the two spins.

Hard total ceilings: 1600 DE objective calls, 4000 profile starts, 5000 objective
evaluations per profile, 80 full finalist physics audits, at most 8 null toys.
Record attempts/reservations before work, including failures; no reset-on-resume.
No real API/LLM calls. This is assistant-designed, deterministic search.

## Small false-positive experiment

Specify a finite pilot policy before inspecting toy outcomes. Apply that identical
policy to real data and each background-only Poisson pseudoexperiment, including
both spins, continuous DE optimization and nuisance refits. If a smaller policy
than the main study is used, report it as a separate experiment and do not attach
its calibration to the larger search. Auxiliary observations may be held fixed
only with the conditional interpretation explicit. Record generating nuisance
values, seeds, failed fits, each toy's selected spin and maximum statistic.
No meaningful small-p inference from a handful of toys: global_pvalue=null and
local_pvalue=null. Report exceedance counts and the sampling-resolution limit.

## Deliverables

Source and meaningful independent physics/likelihood tests; validation before scans;
immutable run contracts, trails and source/data fingerprints; observed comparisons
and background robustness, parameter shifts and degeneracies; small conditional
null study; clear plots distinguishing spin 0, spin 1/2 and background; report with
remaining data/physics blocks and an executable reproduction command.

## Bounded refinement amendment, before refinement execution

The broad runs have only one DE generation; several leaders remain the common
initial point. To avoid presenting this as sufficient parameter optimization,
after both broad seeds finish select the best scored family of EACH spin by the
same reward rule. Run one additional DE with 12 population members and 3
generations (48 calls per spin), unchanged global bounds and identical jitter
scales/seeds on shared parameters. Initialize around each leader plus shared
reference points (including the historical kinematics, applied to both spins).
Archive the parent-results hash and exact populations before either refinement.
Audit two unique finalists per spin. This adds at most96 DE calls and4 full
physics audits, within the original hard ceilings. Expected total DE calls640.
This data-informed refinement is explicitly outside the smaller pilot calibration.
The original broad run contracts and results remain immutable.

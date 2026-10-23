# Twenty-round local CPL check

## Question and fixed contract

Run 20 mixed-spin proposals through the current contact/pole/registered-loop
policy and actual frozen LZ evaluator. Compare the best q and reward with
historical controls, without injecting their cards or memory into the search.
This is a bounded offline policy/DE experiment, not a live LLM-quality test.
Data, background, response, halo, unitarity and source remain unchanged.
Unsupported and numerical outcomes are not physical exclusions.

## Predeclared search

- Fresh seed 20261023 and empty memory; exactly 20 proposal attempts, including
  unsupported constructions and null draws. Do not redraw failures.
- Existing three_spin_cpl policy and its local warmup of four uniform rounds;
  thereafter one in four attempts is forced uniform, others use current-run
  empirical rewards. Independent 1/2 direction switches in uniform draws.
- Existing 4/16/36 charts, seven requested C/P/L subsets, degree <= 2,
  coefficient intervals, pole/loop registries and physical gates unchanged.
- DE population 10, four update generations, at most 50 points per admitted
  candidate. Four local workers with deferred updates. Early convergence of a
  population of unsupported points is not physical or optimizer success.
- At most 1000 DE/physical evaluations for the 20-round screen. Profile
  reservations and actual objective calls are counted separately.
- No cluster, paid API, toys, data adjustment or historical initialization.

## Separate diagnostics

1. Re-evaluate the three historical q~8.874 cards with the current source and
   frozen contract; tolerance |delta q| <= 1e-4. Also replay the former live
   q~8.081 control. These are controls, not discoveries.
2. Remove only the small historical imaginary coefficient to measure the
   restriction to real F in the new proposal grammar. Re-express supported
   controls in generic coordinates where exact, keeping normalization effects
   explicit. Do not pretend the vector I tensor has a polynomial chart map.
   The separate scalar real-F control also probes splitting offsets
   -20, -10, +10 and +20 keV at fixed mass/F, to measure local sensitivity;
   these diagnostic points are not additional discovered candidates.
3. If the screen yields scored candidates, refine its best one for at most
   200 additional DE points within the same support and bounds, from its own
   best parameters. Count this separately from 20 proposals. It tests finite
   optimizer budget, not global convergence.
   This later refinement can use eight local workers with the same ordered
   deferred updates; the screen remains on four workers. Worker count does not
   alter the ordered DE point semantics or add evaluations.
4. Audit attempt counts, admitted constructions, scored candidates, independent
   supports, DE dimensions/outcomes, input/source identities and completed-run
   resume. Diagnose representation/coverage versus parameter optimization and
   distinguish q from reward. Report conditional approximate_recast only,
   global_pvalue=null.

## Execution record

Run the repository validation before scans, then the local runner
`benchmarks/three_spin_cpl20_20261023.py`. Preserve all prior output directories.
No physics-code change is planned; a genuine failure must be documented and
fixed with a new source/version contract before any affected rerun.

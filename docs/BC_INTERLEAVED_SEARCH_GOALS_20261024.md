# B/C interleaved structure search and evidence memory

## Authorized scope

Update the local B/C workflow, retaining amplitude-first construction, the frozen
data/background, parameter domains, nuclear matching, unitarity and likelihood.
B keeps agent seeds plus DE; C keeps direct agent parameter batches. Both default
to q optimization. Reward remains a separately recorded diagnostic. Do not deploy,
restart cluster jobs, call paid providers, overwrite old results, or change A/D.

## Sampling contract

- Replace exhaustive single-term-then-multiterm warmup by 24 interleaved startup
  proposals. For a full inventory, K strata are 1, 2--3, 4--8, and 9--Kmax.
  Each stratum receives six startup slots; each kinematic branch receives two
  slots per stratum. Truncate empty strata for small test inventories explicitly.
- Startup and forced exploration ignore learned weights. Draw K uniformly inside
  the scheduled stratum, then draw support uniformly without replacement.
  This is uniform conditional on a stratum, not uniform over every possible model.
- After startup, each consecutive four proposal slots includes one mandatory
  exploration slot. Rotate its K stratum and branch coverage. Failed proposals
  consume their slot; do not get stuck waiting for enough successful singles.
- Other slots permit weighted suggestions, novel combinations and revisits.
  Single-term scores never impose a zero probability on combinations. Continue
  the existing >=25% broad allocation in B's initial DE population and C's
  direct parameter batch, independently of structure exploration. DE descendants
  are not uniform exploration draws. Log scheduled versus actual support and
  active nonzero terms.

## Layered memory and combination feedback

- Preserve every full point/result, but select context with explicit categories:
  global q champion; related multi-term successes and counterexamples; constituent
  singles; matched combination/ablation or relative-sign comparisons; recent
  points; separate capability/numerical/physical failures.
- Reserve context slots for multi-term evidence when it exists, report unavailable
  categories honestly, and retain all current bin diagnostics. Respect the
  existing byte limit including receipt/schema/wire overhead; no silent bin loss.
- Recognize evaluated pairs with matched branch, mass and splitting. Compare
  added/removed terms, sign/relative-coefficient changes and unchanged shared
  coefficients. A missing term is zero, not an unknown coefficient. Do not call
  an uncontrolled multi-parameter comparison a causal effect or an interference
  measurement. q differences are not additive or calibrated significances.
- Supply concrete legal within-support ablation/sign-probe guidance to the agent;
  all actual probe points remain in the declared B/C budget and pass the same
  validation/evaluator. B may further optimize seeds; preserve the actual seed
  comparisons rather than substituting their DE descendants.
- Pair evidence must contain both measured endpoints and their immutable hashes.
  Unscored endpoints yield inconclusive feedback, never a negative physics score.

## Compatibility and acceptance

Dense C batches need more than shared tensor names: 75 independently repeated
coefficient vectors can still exhaust the output limit. Extend only the new C
wire protocol with one complete base row and explicit per-row coordinate/value
overrides. Every row is exactly defined; no interpolation, invented points,
hidden optimization or extra API calls. Validate finite numbers, unique bounded
integer indices and the final full proposal. Test lossless round trips and the
full live-provider adapter with an offline transport. Retain the old protocol in
the historical deployment scripts. Output truncation remains possible and must
still be recorded as a known unscored proposal, not a physical failure.

Version the new policy/config contract; reject silent old-checkpoint migration.
Retain an explicit legacy policy for reproducible controls. Snapshot current
local files before editing. Reuse the proven compact C transport and bounded
feedback behavior in the new path; do not rewrite historical deployment scripts.

Tests must cover full-inventory startup branch/K allocation, >=25% forced
exploration under extreme weights and proposal failures, B/C identical scheduling,
layered memory under many single-term winners, matched and mismatched comparison
pairs, complete bin-map retention, budgets, compact C encoding, and checkpoint
resume without duplicate work. Run local B/C mock workflows through startup and
adaptation; clearly label synthetic scores and make zero API calls. Run relevant
regressions and the project validation suite. No claim of improved physical q or
agent learning quality follows from software tests.

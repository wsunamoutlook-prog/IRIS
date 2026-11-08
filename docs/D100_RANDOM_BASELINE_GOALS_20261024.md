# D: frozen random + DE baseline (2026-10-24)

## Authorized scope

Run a new D arm: 100 random proposal slots, 100 parameter-point attempts per
constructed proposal, at most 10,000 attempts, 8 CPUs, 32 GB and 72 hours.
No API calls, no mock-provider calls, no cross-candidate memory, no historical
winner seeds, no extra refinement stage. Preserve A/B/C and the paused old
random500 campaign. Record all attempts, including unsupported and failed ones.

## Sampling fixed before evaluation

Preserve `random.md` and the pure `draw` function in
`benchmarks/contact_random500_20261024.py`: seed 2026102401, independent
SeedSequence([seed, index]), elastic/endo/exo cycling (34/33/33 slots).
For each branch-allowed coordinate, independently activate it with probability
1/2; choose its allowed polynomial degree uniformly; draw p/n coefficients in
[-4,4], initial log10(m/GeV) uniformly in [0,5], and the existing branch-specific
splitting coordinate uniformly in its range. Empty or invalid draws retain
their slot and are not replaced. Precommit all 100 candidate records and hashes
before any likelihood call. No scores or diagnostic memory enter this sampler.

This is uniform independent coordinate switching, not uniform support size or
uniform physical theories. It tends to produce dense combinations. B/C's current
single-structure coverage warmup has a different prior: this comparison tests
whole search policies, not solely the causal effect of adding memory.

## Shared physics and budget

Use exactly A/B/C's production source, expanded spin-1/2 Dirac contact inventory,
`ContactNuclearEvaluator`, `consistent_gcn_contacts` O3/O12 responses, data,
background, halo, normalization profile, reward and finite-domain unitarity.
No added spin, pole, loop, nuclear response or parameter range. The reference
source hash is 2927355ba0a61956f887991edf46d2d39aaedf0f24e19716a22d578dceb0aee1;
dataset 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
background bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d.

DE uses population 25, 3 generations, deferred updates, no polish, 8 workers.
Its first point is the candidate's random initial point; all remaining initial
points are broad random draws. Within-candidate DE uses its objective, as in A/B;
there is no reuse of previous candidates' parameters or scores. If DE terminates
early, complete that candidate's allocation with independently seeded broad
points, marked `budget_fill`, as in the current equal-budget A/B protocol.
Use the same ceiling for physics and nuisance profiling as A/B/C. Invalid
proposals receive no invented evaluations, so 10,000 is a ceiling. Cached results
are exact replay within this run only; checkpoint bookkeeping is not learning.

## Gates, resume and reporting

Run full current-source validation plus D sampler/budget/failure/resume tests.
Check production and frozen-input hashes on cluster. Prepare an isolated D
project and run directory; do not edit A/B/C source, jobs, output or credentials.
The D batch job explicitly unsets API credentials. Completed rounds and ledger
results are immutable; a clean stop resumes at the next round. Unknown unfinished
work blocks for inspection, never grants free budget or silently retries it.

Record best q and reward separately, parameter-point attempts, actual physics
calls, profile cost, branch/support coverage and failure categories. Numerical
failure and missing response remain null scores, not physical exclusions. All
results are `approximate_recast`, `global_pvalue=null`; no global optimum or
discovery significance is implied. No additional winner-refinement budget is
authorized by this D request.

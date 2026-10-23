# Profile convergence and bounded campaign recovery

## Authorized scope

Diagnose the 900 GeV, delta = 346.958510970564 keV fermion benchmark
that returned `numerical_unresolved` in both serial and eight-worker execution.
Keep all experimental data, background templates, constraints, response inputs,
halo assumptions, amplitude grammar, unitarity policy, and the 500-proposal /
500-API-call ceiling unchanged. Preserve the failed October 19 deployment.

## Required evidence

1. Retain the old profile records and reproduce the failure with its actual
   warm starts, bounds, gradients, termination message and KKT residual.
2. Fix the numerical cause without relaxing the declared convergence tolerance,
   silently adding evaluations outside the budget, or changing the likelihood.
   Check the recovered result from independent starts and against nearby points.
3. Keep numerical nonconvergence unscored (`q = reward = null`), distinct from
   a physical rejection. Candidate-level failures must reach memory and allow
   subsequent proposals. Unknown worker/provider outcomes and a failed shared
   null fit remain infrastructure/global blockers, with no blind retries.
4. Separate serial/parallel execution equivalence from all-candidates-scored
   in startup certification. Require valid successful controls for every spin,
   plus matching typed failure behavior; never pass an all-failed benchmark.
5. Run focused regression tests, full validation, and a fresh cluster
   serial/eight-worker benchmark before live calls. Version the numerical
   evaluator and use fresh source/cache/run identities.
6. Resume the authorized mixed-spin campaign in a new output directory (the
   failed deployment made no live API calls), preserving the existing search
   policy, 25% exploration, optional family reflection, DE budget and API budget.
   Record actual scheduler IDs and verified stage; submission is not completion.

No claim of official LZ reproduction, physical exclusion from numerical
failure, or calibrated discovery significance is permitted.

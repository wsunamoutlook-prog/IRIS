# D random baseline: deployment record

The user authorized D as a 100-proposal random baseline with the same current
physical configuration and point budget as A/B/C, without memory.

## Fixed comparison

- Expanded spin-1/2 Dirac local-contact space; branch-eligible inventories of
  45 elastic / 39 endothermic / 39 exothermic redundant construction coordinates.
- Current `deterministic-evaluator-0.26.0`, `ContactNuclearEvaluator`,
  `consistent_gcn_contacts`, with the same data/background/halo/unitarity/reward
  as the running A/B/C experiment. No new physical approximations were introduced.
- 100 precommitted random slots; population 25 and three DE generations per
  constructed proposal. Independent broad `budget_fill` points complete an
  early-terminated DE allocation to 100, matching A/B's equal-budget option.
- Maximum 10,000 parameter attempts, 10,000 actual physics calls and 70,003
  nuisance-profile calls; profile calls and objective evaluations are not the
  same as parameter-point attempts. No extra top-five refinement stage.
- No API or mock-provider calls, memory, warm-started historical winners or
  adaptation of future proposals. Exact within-run caches/checkpoints prevent
  duplicate work; within-candidate DE still uses its objective as intended.

## Precommitted draw

The sampler is the unchanged pure sampler from `contact_random500_20261024.py`,
seed 2026102401. The old evaluator and old random500 results are not imported.
The first 100 proposals are exactly the first 100 of that fixed random protocol,
now evaluated with the current nuclear response and equal-budget completion.

All 100 are syntactically constructed. They include 34 elastic, 33 endothermic
and 33 exothermic draws, 100 distinct support/branch/degree keys, and support
sizes 12--30 (mean 20.73). These are not 100 established independent physical
models or 100 guaranteed scorable fits. Bernoulli(1/2) coordinate switches favor
large support sizes. B/C's current single-coordinate coverage warmup differs;
D versus B/C compares whole policies, not only memory or optimizer choice.

## Verification

- Production source unchanged:
  `2927355ba0a61956f887991edf46d2d39aaedf0f24e19716a22d578dceb0aee1`.
- The existing full regression for exactly this source passed 1,608 tests;
  another full validation was launched locally during D preparation (its final
  outcome is recorded separately when available).
- Five D-specific local tests passed: identical frozen physics/budgets, immutable
  random prior, 100-round/10,000-point synthetic accounting, failure continuation,
  no provider calls, boundary resume, history integrity, and retained empty draws.
- An initial synthetic test had a fixture cache key that omitted its artificial
  candidate-dependent outcome label. The fixture key was corrected; no production
  physics, cache policy, experimental input or prior result was changed.
- D's own cluster job checks its dependency environment, hashes of 5,707 deployed
  files, the D-specific tests and the existing O3/O12 fixed-forward platform
  benchmark before entering the actual random scan.

These synthetic coordination checks are not independent physics validation and
are not experimental fits. The existing independent matching and frozen-forward
certificates are retained and source-checked.

## Slurm submission and artifacts

Submitted at 2026-10-24 19:46:20 UTC, job **7905009**, 8 CPUs, 32 GB, 72 hours.

- Project: `/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260/project_D`
- Run: `/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260/run_D`
- Logs: campaign `scheduler_logs/D-7905009.out` and `.err`
- Local evidence: `benchmarks/D100_deployment_20261024/`
- Plan: `plan/cold_manifest.json`; coverage: `plan/coverage.json`
- Submission: `submission.json`; initial gates: `local_preflight.json`
- Source: `benchmarks/abc_d_random_20261024.py`
- Batch entry: `cluster/random_D100.sbatch`

A/B (7903737 / 7903738) and resumed C (7904704) were not edited, stopped or
restarted. The paused old random500 campaign remains paused. D uses a new source
snapshot and run directory, without any reused signal-score cache.

Results remain `approximate_recast`, with `global_pvalue=null`. Maximum q,
reward, completed proposals and successful fits must be reported separately.
A submitted/running Slurm job is not evidence that all 100 fits have completed.

## Verified live start

At **2026-10-24 19:49:23 UTC**, D was RUNNING on node1618 with 8 CPUs.
Its five regression tests passed on the compute node (24.70 s), the 5,707-file
manifest passed, and both O3/O12 fixed-forward checks passed (maximum relative
bin-array error 1.65e-15, profiled-q difference 7.24e-11). The job had entered
`expanded_random_001`: 25 parameter attempts reserved, 13 completed, 21 physical
calls reserved and 13 completed, one shared null profile completed, zero API
calls. No candidate was yet fully completed; no D best-fit result is claimed.
A/B/C remained RUNNING with their original job IDs and resource allocations.
See `D100_live_start.json` and `D_regression_7905009.xml` in local evidence.

The Linux precommitted plan is retained as `cluster_cold_manifest.json`
(SHA256 `063871a75c311c7cde920292f25a51292cdff7b8e2de8e9cf948216cb4166d56`).
All supports, polynomial degrees, coefficients, masses and raw splitting
coordinates match the local plan. Six compiled exothermic delta values differ
by floating-point rounding in the coordinate transformation (maximum
7.28e-12 keV, relative 1.80e-16). Since candidate identities enter the DE seed,
a common seed alone is not a promise of identical cross-platform trajectories.
Use the stored Linux plan and pinned runtime for exact replay; no plan was
changed after scoring began. Details: `platform_plan_comparison.json`.

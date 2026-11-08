# A DE400 repair and new campaign — 2026-10-30

## Scope

The user authorized 100 new A proposals with a 400-attempt allocation per
accepted structure (40,000 attempts maximum), using the existing Sonnet 5.5
provider and eight CPUs. This is a separate cold-start campaign. Historical A
results are retained; C and automatic-monitoring settings are not changed.
Goal: `A_DE400_GOAL_20261030.md`.

## Implemented

The prior finite invalid-point sentinel could satisfy SciPy's convergence
criterion when the entire population was unscorable. The new small adapter
retains that sentinel and all mutation/selection logic but requires at least
one scored point before population convergence can be reported. The top-level
result now exposes `optimizer_status`, qualified `DE_converged`, and the solver
success flag. Unsupported, numerical and physical rejection outcomes retain
their separate labels and null q/reward.

An initial infinity-sentinel prototype was rejected by the budget regression:
the locked SciPy solver treats an all-infinite population as uninitialized and
reevaluates it. It is not part of the final implementation. The final adapter
uses the locked SciPy internal solver through a narrow convergence override;
future SciPy upgrades must rerun the trajectory/budget regressions.

The new A runner has population 25 and 15 generations, deferred updates and no
polish: 25 initial points plus up to 375 trial points. Initialization is still
one agent seed and 24 broad points. Genuine flat scored populations can stop
early; remaining attempts are explicitly `budget_fill`, not agent/DE proposals.
The existing fixed structure schedule, its 25 exploration slots per 100
proposals, and spin allocation are preserved. This is deeper A optimization;
it does not add adaptive structure learning or import old fitted champions.

The new runner requires an explicit proposal count and immutable protocol.
Resume rejects changed budgets, schedules or source. Deployment records each
Slurm ID immediately and forbids blind duplicate submissions. A dependent
search cannot begin unless its own full validation, matching, pole and fixed
forward checks pass and are bound to the correct source, output and budget.

## Verification

- 35 targeted regressions passed, including no-scored populations, genuine
  scored convergence, q-vs-reward conflicts and the initial A400 integration.
- 23 related driver/transport/preparation regressions passed.
- The final A400-specific suite passed 9 tests, including all-spin exact
  serial/parallel agreement, 400-attempt accounting, saved-result replay,
  partial submission receipts, and prevention of duplicate jobs. This overlaps
  the earlier suites and must not be summed as independent tests.
- With the same offline proposal and random seed, A400's first 100 evaluated
  point records exactly match A100; the extra points continue the trajectory.
  This is a synthetic correctness check, not evidence of better experimental q.
- The first complete validation finished all 1,834 cases: 1,833 passed and one
  legacy-output-schema assertion failed because of the new diagnostic fields.
  That assertion now explicitly checks the additive fields and still compares
  every pre-existing field/trajectory exactly with the saved baseline. All 50
  related tests passed after this synchronization. The fresh final validation
  passed all 1,834 tests with complete coverage, zero failures and zero skips
  in 782.60 seconds, under `logs/validation_runs/20261030T073513Z_d523d9df`.
  The first failed report is retained and is not used as a deployment pass.
- All local gates passed. The immutable gate is
  `benchmarks/A_DE400_20261030/a_de400_local_gate_20261030.json`, SHA-256
  `e3f9f375e88dbd0990a933af3dca3dc41eb7afeeaa455ed08151f6dfa2af684d`.
  Submission succeeded in an isolated checkout; its own fresh cluster gates
  must pass before any new A provider request is sent.
- Fresh local matching passed on the final source: 221 finite controls passed
  matching and 100 remain explicitly unsupported, with every constructed
  inverse relation checked. The frozen 100-slot A schedule is identical.
- Fresh pole checks passed: 108 independent Born/inverse comparisons and 648
  nuclear-response comparisons, using the existing tolerances. These are
  fixed numerical controls, not new searched models or experimental evidence.
- Fresh fixed-forward checks passed for spin 0, 1/2 and 1, including nonzero
  pre-profile normalization, partial waves, and separate event/auxiliary q
  contributions against the frozen reference. Existing comparison tolerances
  are unchanged. These three controls are outside the search budget and used
  zero external API calls.

Evidence is under `benchmarks/A_DE400_20261030/`; the first failing local logs
are retained alongside the corrected passing runs. A sandbox restriction on
Unix process-pool sockets was separately resolved by running the authorized
offline tests with the required local process permissions.

## Cluster submission

Verified at 2026-10-30 07:52:10 UTC (03:52:10 EDT):

- Preparation `8122006` is RUNNING on `node2327`, with eight allocated CPUs.
  Its fresh full validation is running against the final source, under
  `logs/validation_runs/20261030T075149Z_b6239634`; no completion is claimed.
- The unique search `8122007` is PENDING (Dependency), requests eight CPUs
  and 72 hours, and requires `afterok:8122006`. It will not launch if its
  preparation fails. No A400 experimental score is available at this check.
- Isolated checkout:
  `/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/project_A_de400_20261030`.
- New output:
  `/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/run_A_de400_20261030`.
- The verified submission and one-time status evidence are saved locally as
  `benchmarks/A_DE400_20261030/submission.json` and
  `benchmarks/A_DE400_20261030/submission_verification.json`. The remote receipt
  SHA-256 is `ae5914ea36673deee36f2d7bce706cf59827e9d37d35a7f85953f3e0275bcb10`.
- Frozen parent deployment and every patch byte were verified before submission.
  No old A/C job or result was modified and automatic monitoring was not enabled.

## Scientific interpretation

Only two search-source files differ from the frozen deployed parent:
`unified_agent.py` and the new `scored_de.py`. No evaluator, data, background,
response or unitarity threshold changed. Evaluator remains
`deterministic-evaluator-0.28.2`; current source hash is
`bf5c41093c3148ac13173310e03ae7295befb98208e2fe58334b040ff5f5452c`.
All eventual experimental scores remain `approximate_recast`, with
`global_pvalue=null`, and q/reward must be paired from the same candidate.

The completed historical A used evaluator 0.28.1, so a new leaderboard cannot
attribute every difference solely to the 100-to-400 budget change. Even 400
attempts can be shallow in the largest parameter spaces; improved q and global
optimality are not guaranteed. Proposal failures consume the 100-call budget,
so 100 proposals need not yield 100 completed physical batches.


## One-time status — 2026-10-30 11:23 EDT

Preparation 8122006 completed successfully, including all 1,834 tests, related
regressions, matching/pole/fixed-forward and source/output-bound preparation.
Search 8122007 is running on node1909 with eight CPUs. Ledger and immutable
point-file hashes confirm 20 closed 400-point batches (8,000 attempts), with
21 real provider responses and no provider/format failures. Round 21 had
18/400 attempts completed at this snapshot (8,018 cumulative completions).
Of the closed attempts, 5,526 were scored, 2,467 unsupported, and seven
numerically unresolved. Five batches had no scored points; they used their
400 attempts and correctly did not claim DE convergence. Numerical failures
and unsupported points are not physical exclusions.

The best q and best reward are the same candidate, r0005_p0163: q =
9.053053925033964, reward = 8.703053925033965, spin 1/2, endothermic,
mass 361.5503746662939 GeV. The q contributions are 8.96750675719197
from event bins and 0.08554716784219174 from auxiliary constraints.
This is approximate_recast, global_pvalue=null, evaluator
`deterministic-evaluator-0.28.2`, dataset hash
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
The snapshot and source/input provenance are saved under
`benchmarks/A_DE400_20261030/snapshot_20261030T152328Z.json`.
This was a user-requested one-time check; automatic monitoring remains disabled.


## One-time status — 2026-10-31 02:18 EDT

SSH was renewed by the user. Search 8122007 remains RUNNING on node1909,
with eight allocated CPUs. No restart, code change or automatic monitor was
performed. Journal hash-chain and champion point-file hashes were verified.
There are 51 received real provider responses, 50 closed proposal rounds,
49 completed 400-point physics batches and 19600 closed attempts.
Round 51 had 164/400 attempts completed at the snapshot, bringing cumulative
completed attempts to 19,764. Round 38 was rejected for stale round/memory hash,
with no physical batch and no refunded provider budget. There were no provider
transport failures or process crashes in this query.

Closed outcomes: 12,611 scored, 6,702 unsupported and 287 numerical_unresolved;
nine completed physical batches had no scored points. These are kept distinct
from physical exclusions. This query does not diagnose or repair the numerical
failures and does not alter sampling or tolerances.

The highest q candidate is r0049_p0369, spin 0, endothermic, mass
351.30616472465204 GeV: q=9.08985443205097, paired reward=8.33985443205097.
Its event contribution is 8.986548785976492 and auxiliary contribution 0.10330564607459536.
The highest reward remains a different candidate, r0005_p0163, spin 1/2,
endothermic: reward=8.703053925033965, paired q=9.053053925033964.
Both use deterministic-evaluator-0.28.2, dataset hash
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`, inference tier approximate_recast,
global_pvalue=null. Evidence: `benchmarks/A_DE400_20261030/snapshot_20261031T061830Z.json`.

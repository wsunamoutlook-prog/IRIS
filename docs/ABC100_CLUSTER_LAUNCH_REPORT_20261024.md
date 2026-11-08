# A/B/C real-agent cluster launch — 24 October 2026

## Current execution

All three replacement jobs were confirmed **RUNNING**, with real
`claude-opus-5-5` responses received and physical evaluations started.
This is a launch report, not a completed search comparison.

| Arm | Active Slurm job | Parameter policy | CPU / RAM / wall limit |
|---|---:|---|---|
| A | 7903737 | Legacy proposal context; one agent seed, then DE | 8 / 32 GB / 72 h |
| B | 7903738 | Joint structure/coefficient memory; six agent seeds, then DE | 8 / 32 GB / 72 h |
| C | 7903739 | Joint memory; 75 direct agent points + 25 broad points; no parameter DE | 8 / 32 GB / 72 h |

Campaign root on Oscar:
`/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260`.
Each arm has its own `project_A/B/C` source and `run_A/B/C` output directory,
memory, ledger and score cache. No historical winning seeds were supplied.
The existing random-search job **7884438** remains running and was not changed;
its 8 CPUs are additional to the 24 CPUs requested for this comparison.

## Budget and comparison contract

The authorized allocation is 100 proposal calls and at most 10,000 parameter
attempts per arm, with 100 attempts per valid proposal. A/B use population 25
and three DE generations (100 including initialization). Early DE termination
is followed by broad draws to fill that valid proposal's allocation; these are
recorded as `budget_fill`, not optimizer offspring. C receives 75 direct points
and 25 coordinator draws. Profiling signal normalization/background nuisance
parameters remains common to all arms, including C.

An invalid proposal consumes its API call, but receives no fabricated parameter
evaluations or q/reward. Therefore equal ceilings do not guarantee equal actual
work. The status reader reports both quantities; comparisons must use actual
point counts, successful physics evaluations, wall time and failure categories.
No automatic extra API calls are authorized to make up invalid proposals.

At the saved startup snapshot, A/B had each received one valid real response.
C's first response supplied 14 points rather than the required 75. The validator
rejected it with null q/reward, recorded an interface error and returned the
reason to memory. C's second response supplied 75 points and entered physical
evaluation with 25 broad points. This demonstrates recovery from that observed
proposal error, not evidence of improved scientific search quality.

The current B/C policy first enumerates single-structure coverage. Its first
100 proposals remain in that warmup; this pilot does **not** test mature adaptive
multi-term structure learning. A/B/C also differ in priors and memory, so they
are policy-package comparisons, not an isolated causal test of DE. CPU placement
can differ across nodes; report Slurm accounting rather than treating allocated
CPU × wall time as actual CPU usage.

## Frozen physics and scope

All arms use the expanded spin-1/2 Dirac contact space, with 48 redundant regular
construction coordinates and the current matching-eligible subset. This is not
a claim of 48 independent SCT basis elements. The old nine constructions are
retained. No new spins, physical poles or loops were added to this campaign.
Data, backgrounds, O3/O12 responses, normalization profiling, reward and the
finite-energy coupled-channel unitarity gate are shared and unchanged.
Missing responses and numerical failures remain distinct from physical failures.

- Source fingerprint:
  `2927355ba0a61956f887991edf46d2d39aaedf0f24e19716a22d578dceb0aee1`
- Dataset hash:
  `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`
- Background hash:
  `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`
- Evaluator: `deterministic-evaluator-0.26.0`
- Experimental inference tier: `approximate_recast`; `global_pvalue=null`.

## Validation and startup repair

1. Current-source full validation: **1608 passed, 0 failed, 0 skipped**.
2. Focused campaign/parallel regression: **44 passed** locally and in each
   initial Linux job.
3. Independent matching inventory: **1440 identity checks, 0 failures**.
4. Three 100-round mock campaigns: **300 mock proposals / 30,000 parameter
   attempts**, zero real API calls; pause/replay and budget accounting checked.
5. Long-memory stress: history compaction retains full latest bin feedback,
   best/latest full cards and immutable history hashes; omissions are explicit.

The initial jobs 7903644/7903645/7903646 stopped during startup **before paid
generation**. Their O12 fitted signal strength differed between macOS and Linux
by 1.0800e-7 relatively, exceeding a 2e-8 comparison intended for the forward
calculation. Both background fits satisfied the unchanged KKT criterion, and
q differed by only 7.2305e-11. The original failed outputs are preserved.

A separate platform verifier now distinguishes deterministic forward observables
from the last digits of optimized parameters. It checks recoil weights, all 49
gain-node two-dimensional probability arrays, fixed-parameter expected counts
and NLL, reference counts, q and KKT. It also evaluates both platforms' fitted
parameter vectors on the same engine. No physics, data, background or optimizer
convergence criterion was relaxed. Ten tests for this verifier passed locally
and in each replacement job. All three replacement platform checks passed:

| Quantity | O3 discrepancy | O12 discrepancy |
|---|---:|---:|
| Recoil weights, relative L1 | 5.38e-16 | 2.96e-16 |
| All gain-node probabilities, relative L1 | 1.37e-15 | 1.65e-15 |
| Fixed-parameter expected bins, relative L1 | 1.02e-16 | 9.17e-17 |
| Fixed-parameter NLL, absolute | 0 | 0 |
| Profiled q, absolute | 6.98e-11 | 7.23e-11 |
| Two fitted solutions' NLL, absolute | 3.48e-11 | 3.63e-11 |

These are fixed regression controls, not discoveries by the current agent.

## Evidence and read-only status

Local evidence is in `benchmarks/abc100_deployment_20261024/`:

- `submission_recovery.json`: current job IDs, budgets and immutable plan;
- `submission.json`: preserved initial startup jobs;
- `full_validation_final/validation_summary.json`;
- `matching_final/summary.json`, `matching_inventory.json`;
- `mock100_final/summary.json`, `long_context_stress_final.json`;
- `platform_reference/`, `platform_tests.xml`, `cluster_O12_preflight.json`;
- `startup_observation.json`, `verified_live_start.json`.

Cluster platform evidence is under each
`project_<arm>/benchmarks/abc100_platform_verified_<job>/summary.json`.
To read search progress from an authenticated cluster shell:

```sh
abc_root=/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260
module load python/3.13.5-dz6t
PYTHONPATH="$abc_root/project_A/src:$abc_root/project_A" \
  "$abc_root/project_A/.venv-cluster/bin/python" \
  "$abc_root/project_A/cluster/abc100_status.py" "$abc_root"
squeue -j 7903737,7903738,7903739 -o '%.18i %.24j %.9T %.10M %.10l %.6C %.30R'
```

Report best q and best reward separately, along with curves against calls,
parameter attempts, completed physics evaluations and elapsed time. No final
ranking or global significance is available at launch.

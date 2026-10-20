# Whole-point DE parallelism

The execution-only baseline described here is retained for comparison. The
latest prepared cluster entry point now uses
`configs/unified_live500_de500_explore25_parallel8_sol61_20261019.json`; see
[the mandatory exploration policy](EXPLORATION_QUOTA_USAGE_20261019.md).

The parallel entry point is the existing `dm_discovery.unified_campaign`, configured
with `configs/unified_live500_de500_parallel8_sol61_20261019.json`. It evaluates
up to eight complete parameter points concurrently: matching, population,
finite-energy unitarity, nuclear/detector forward response and background
profiling. An API proposal and its feedback remain sequential between rounds.
The historical `cluster/parallel8.sbatch` only parallelizes unitarity energy
points and must not be nested inside this runtime.

## Search contract

* `de_workers=8`, `de_updating=deferred`; 25 population members, 19 generations,
  maximum 500 DE evaluations per continuous candidate. The last group in a
  generation may not occupy all eight workers.
* Deferred updates use the previous complete generation for mutation. The
  serial reference uses `de_workers=1, de_updating=deferred`. It follows the
  same trajectory for the same seed; historical immediate-update DE follows a
  different trajectory. Do not resume an immediate-update checkpoint as if
  these were identical algorithms.
* The agent cannot alter this execution/budget contract. It still selects
  allowed amplitude structure, coefficient expressions, parameters, bounds and
  seeds. The coordinator alone calls the provider and writes memory/checkpoints.
* Parent-owned reservations cover all DE, physics and nested profile calls.
  Simultaneous identical physical points share one calculation. Completed work
  is reused; unknown in-flight outcomes stop without automatic retry. A broken
  or timed-out worker is an infrastructure failure, never a physics exclusion.
* `de_worker_timeout_seconds=3600` limits time from submission to return within
  a generation, including queue/startup/ledger waits. Complex slow points can
  stop the batch under this operational bound; the bound is not a physics cut.
* Runtime PID/timing records are saved in `parallel_execution.jsonl`, outside
  the deterministic feedback. Shared, hash-verified response arrays are read
  only. Their regenerable `parallel_forward_arrays/` cache is excluded from
  Git; all scientific work/results and budget journals remain ordinary files.

No formula, input data, background, halo, unitarity tolerance or reward is
changed by this execution mode. The evaluator physics version remains 0.21.3;
the source/config hashes prevent silent reuse of older search contracts.
LZ inference remains `approximate_recast`, with `global_pvalue=null`.

## Local checks (no API)

```sh
.venv/bin/python -m pytest -q tests/test_parallel_de.py
.venv/bin/python benchmarks/de_parallel8_20261019.py \
  --output logs/de_parallel8_physical_next
```

The benchmark output must be new. It compares eighteen fixed physical points
(two batches of eight fermion points, one scalar and one vector) in two execution modes with
fresh ledgers. Exact equality applies to returned scientific values and total
work accounting. Timings are separate and include cold worker/array setup in
the first eight-point parallel measurement. The warm batch uses different
physical points, so saved scores cannot masquerade as a speedup. It is not an experimental search or
independent physical validation, and does not measure live-agent latency.

## Prepared cluster entry point

`cluster/de_parallel8.sbatch` requests 8 CPUs and 32 GiB. It runs the full
validator, a fixed-point execution/speed benchmark on that allocation, and
preflight before any provider request. Each worker uses one numerical-library
thread and one serial unitarity evaluator. There is no 8-by-8 process nesting.

For a future explicitly authorized launch on deployed current sources:

```sh
sbatch --output=EXISTING_LOG_DIRECTORY/slurm-%j.out \
  cluster/de_parallel8.sbatch ABSOLUTE_PROJECT_PATH NEW_CAMPAIGN_OUTPUT 3 0
```

The positional values `3 0` stop after at most three proposal rounds and do not
auto-submit a continuation. Paths are placeholders to fill for that deployment.
An authorized private credential source must already be configured through
`DM_OPENAI_ENV_FILE` or the process environment; never store it in this repo.
The new configuration has a distinct analysis ID. The paused 28-round campaign,
its stop marker, historical configs and results stay unchanged. Creating this
script does not submit a job or authorize any new paid call.

# Whole-point DE parallelism: implementation and evidence

## Delivered scope

The unified LangGraph evaluator now supports true generation-level DE point
parallelism. Up to eight processes independently execute the full existing
amplitude-to-likelihood pipeline. The coordinator retains proposal generation,
ordered DE updates, work reservations, feedback and checkpoints. No physics,
data, background, halo, population law, unitarity tolerance or reward was changed.

The prepared config is
`configs/unified_live500_de500_parallel8_sol61_20261019.json`: 25 population
members, 19 generations, at most 500 points per candidate; at most 500 proposals
and 250000 total DE points. `de_updating=deferred` is explicit. The historical
immediate-update algorithm remains available but has a different trajectory.
Serial-deferred and parallel-deferred runs are the relevant exact comparison.

`unified_ledger.py` now separates reservation/completion so workers can request
nested physics/profile work through coordinator-owned pipes. Concurrent copies
of a point share the original physical result. Kind counts, profile units and
completed profile statistics are maintained incrementally, eliminating repeated
whole-history scans from reservations/counter reporting. Reopening a ledger
still verifies all recorded completed artifacts; that startup work is not
eliminated or included in the small fixed-point throughput claim.

`parallel_forward.py` saves the exact existing forward arrays and attaches them
as read-only memory maps with checked hashes. It does not approximate the
detector response. This prevents eight private copies of the large response
arrays. Derived array caches are ignored by Git; worker processes cannot write
the common work journal or use API credentials. The single null-background fit
is reused across workers. Worker loss, timeout or unknown work stops execution
without an automatic paid retry or a physical-exclusion label.

## Fixed physical replay

Final evidence: `logs/de_parallel8_20261019/physical_final/certificate.json`,
`scientific_results.json`, `fixtures.json`, the two independent work journals,
and `parallel/parallel_execution.jsonl`.

Eighteen fixed amplitudes were evaluated in each execution mode, with identical
frozen inputs and fresh ledgers: sixteen fermion mass points in two batches of
eight, one scalar and one vector control. These are existing P/SP/polarization
density times P examples near the previously fitted point, not a new search or
an independent validation of nuclear/detector physics. Scalar/vector controls
check equality, not eight-worker speedup at those spins.

| Fixed workload | Serial | Eight-worker execution | Ratio |
|---|---:|---:|---:|
| First 8 fermion points, including cold runtime/array preparation | 66.066 s | 20.321 s | 3.251 |
| Next 8 distinct fermion points, already initialized workers | 72.319 s | 14.048 s | 5.148 |
| Single scalar control | 8.963 s | 10.222 s | not a parallel throughput test |
| Single vector control | 9.112 s | 9.234 s | not a parallel throughput test |

All 18 points scored in both modes. Every returned scientific value matched
exactly, including q, fitted parameters, matching/response audits, unitarity,
population, and feedback references. The two ledgers each recorded 18 DE calls,
18 physical calls, 31 profile starts (including retries), 1509 profile objective
evaluations, and zero unresolved work. Eight different worker PIDs were observed.
There were zero API calls and zero toys. This is a local 8-CPU measurement on
an 8-GiB machine, not a promised cluster or whole-campaign speedup. Population
size 25 leaves a partially occupied final group; variation in point costs,
generation barriers, ledger I/O and provider latency remain serial/imbalance
costs. The 500-proposal experimental campaign has not been run under this mode.

The first exploratory ten-point replay is retained under `physical_replay/`.
It had exact output/counter agreement and a measured 2.086 ratio, but two low-
mass controls were unsupported by the existing forward evaluator. Therefore its
`all_scored` acceptance condition correctly failed. The final fixed grid was
declared before comparing execution modes and uses the supported region; no
physics gate or tolerance was relaxed. Early test logs also retain a sandbox
IPC permission failure and a corrected floating-point rounding mistake in the
typed-failure fixture. Neither was treated as a physical result.

## Validation and operational state

Targeted test evidence before the final budget-edge assertion:
`logs/de_parallel8_20261019/focused_tests.log`: 163 passed, one unrelated
500-round test deselected, in 30.74 s. Tests cover all-spin exact deferred DE
trajectories, a 500-point mathematical DE run and replay, mixed mock feedback
and pause/resume, concurrent deduplication, shared profile budgets, typed
failure classes, unknown worker outcomes, and read-only array corruption
checks. Synthetic fixtures do not establish experimental search quality.

Full current-source validation passed: **1260 passed, 0 failed, 0 skipped**,
in 798.16 s. This includes the 500-round mock orchestration/resume check and
the final generation-budget edge assertion. All six offline preflight checks
passed with the same eight-worker settings and an explicitly substituted mock
provider; no live credential or model access was tested. Source hashes in the
validator and final physical replay match exactly. Evidence is saved in
`logs/de_parallel8_20261019/summary.json`, `validation_summary.json`,
`full_validation.log` and `offline_preflight.json`. No cluster job was submitted,
no GitHub push was made in this implementation task, and no stop marker was removed. `cluster/de_parallel8.sbatch` is prepared with 8 CPUs,
32 GiB, the current validator and an on-allocation fixed-point speed/equality
test before paid calls. The default three-round allocation does not auto-resume.
Old scripts/configs/checkpoints and the paused 28-round campaign are preserved.

Physics evaluator: `deterministic-evaluator-0.21.3`.
Current source fingerprint:
`5a5fba64d1e69acea80ac580d40acd1db5659743adf2cfba3e240302ef00468d`.
Dataset:
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Background:
`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
Inference remains `approximate_recast`, `global_pvalue=null`.

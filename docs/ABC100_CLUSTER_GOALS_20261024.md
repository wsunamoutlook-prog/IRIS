# Real-agent A/B/C cluster comparison (2026-10-24)

## Authorization and fixed plan

The user authorized three concurrent real-agent jobs, 8 CPUs per job, 100
proposal calls per arm and 100 parameter-point attempts per valid proposal:
10,000 points per arm, 30,000 total, at most 300 Claude generation requests.
Use the existing authorized `claude-opus-5-5` transport and private credential
file. No historical winner seeds; memories and caches are isolated per arm.
Leave every existing Slurm job untouched. Request 72 hours and 32 GB per arm.

## Comparison

- A: preserve the old expanded-contact proposal prior/context and DE algorithm.
  Extend its round envelope to 100 without changing historical schemas/runs.
- B: joint structure/parameter seeds and relationship memory, then DE.
- C: the same joint policy/memory, direct agent parameter points, no DE.
- A/B: population 25, three generations = 100 point attempts. A supplies one
  seed; B supplies six seeds plus 19 broad initial points.
- C: one call supplies 75 distinct points on one support/degree pattern; the
  coordinator supplies 25 broad points. No hidden extra proposal calls.
- If DE stops early, fill the remaining allocation with independently drawn
  broad points; label these `budget_fill`, not DE offspring. This equal-budget
  campaign option does not change legacy optimizer defaults.
- Invalid proposals consume a proposal call but receive no invented points or
  score. Point failures consume attempts, and capability/numerical failures
  remain separate from physical rejection. Unknown API outcomes are not retried.
  Thus 10,000 is the common authorized ceiling, not a guarantee of valid fits.

All arms use the expanded spin-1/2 Dirac contact inventory, current O3/O12
responses, identical experimental/background, halo, normalization profiling,
reward and finite-domain unitarity. No new spins, poles/loops, data or backgrounds.
The existing B/C single-coverage warmup is retained: the first 100 proposals
mostly cover individual structures; this is not yet a test of adaptive
multi-term structure learning. A/B/C compare policy packages, not an isolated
causal ablation of optimizers.

## Gates and outputs

Run current-source full validation, independent matching inventory, 100-round
mock/replay budget checks, and frozen-input checks before paid search. Use new
isolated cluster source directories and immutable contracts. Record best q and
best reward separately versus proposals, parameter attempts, successful physical
evaluations and elapsed time; report failures, API usage and Slurm CPU accounting.
Coordinator CPU time alone is not total computational cost.

Results remain `approximate_recast`; `global_pvalue=null`. Do not claim discovery,
global optimality or statistical superiority from a single search seed.

## Pre-launch long-memory correction

A realistic 99-round history plus the full per-bin map exceeded the legacy
300 kB context ceiling. The new wrapper retains the old context whenever it
fits; on overflow it removes repeated historical encodings, retains full cards
for the best/latest scored result and all current bin arrays, and references
every returned historical record by its immutable round-file hash. If further
history selection is necessary, omitted counts are explicit. The old proposal
module is unchanged. This bounded-memory fallback is part of the A campaign
protocol and must be disclosed when comparing it to earlier short runs.

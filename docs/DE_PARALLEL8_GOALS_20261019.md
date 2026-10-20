# Eight-worker DE evaluation: goals and acceptance

The user requested real parallelism because per-proposal parameter fitting is
too slow. The old adapter parallelizes unitarity energy points only; the DE
objective, forward response and likelihood remain serial. This work instead
dispatches independent points of a DE generation to at most eight processes.
Keep amplitude-first physics, data, background, halo, rewards, unitarity and
population checks unchanged. No paid API requests, cluster restart or change
to the paused historical campaign is authorized by this implementation task.

## Algorithm and execution contract

* Retain the historical immediate-update serial DE path. Add explicit deferred
  generation updates for real point parallelism, including a one-worker
  deferred reference. Immediate and deferred DE have different trajectories;
  do not call this a byte-identical continuation of the historical search.
* The next parallel configuration retains 25 members and 19 generations
  (maximum 500 points per proposal) and the existing total/API budgets.
  Worker count is an execution choice, never an agent-controlled parameter.
* One coordinator owns all work reservations, results, feedback and checkpoint
  writes. Workers evaluate physics and nested profiles; they never write a
  shared ledger or call a provider. Reserve before dispatch, reuse completed
  work, deduplicate concurrent identical physics, and preserve unknown work
  without automatic replay. Never multiply profile budgets by worker count.
* Initialize frozen inputs per worker, share the single fitted background-null
  reference, limit numerical libraries to one thread per process, and do not
  nest the old eight-worker unitarity pool inside each new worker.
* Keep ordered DE outputs independent of completion order. Separate physical
  rejection, unsupported physics, numerical failure and infrastructure failure.
  Audit timings and process identities outside deterministic scientific memory.

## Validation

1. Actual spawned-worker tests: bounded budgets, nested profile accounting,
   concurrent deduplication, typed failures, incomplete work, deterministic
   deferred trajectories, mixed-spin mock feedback and pause/resume.
2. Execute the 500-point budget on a mathematical fixture; no claim of new
   experimental fits or search quality from that test.
3. Compare serial-deferred and eight-worker evaluations of a bounded, fixed
   set of existing physical candidates spanning all three spins, using fresh
   ledgers and identical frozen inputs. Predeclare exact equality for returned
   scientific results; if it fails, diagnose rather than relax tolerances.
   Record cold/warm timings and measured speedup, not a promised factor of 8.
4. Full current-source validation before any new experimental search. Prepare
   a cluster entry point and explicit configuration; do not submit a job.

Historical configs, sources and evidence are retained. New output directories
and contracts are required. Keep `approximate_recast` and `global_pvalue=null`;
parallelism supplies no new physical validation or significance calibration.

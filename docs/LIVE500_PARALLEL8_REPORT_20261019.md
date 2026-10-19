# Eight-CPU execution validation and cutover

The eight-CPU compute-node benchmark passed. Scientific formulas, inference
scope, data/background, DE sequence and cumulative API budget are unchanged.
This accelerates pure unitarity point calculations within one candidate; it
does not run eight agents or eight simultaneous DE proposals.

## Recorded benchmark

Job 7620703 ran on node1818 with eight allocated CPUs and eight observed worker
PIDs. Test/benchmark API calls: zero. The first benchmark (7620584) stopped on a
missing output-directory initialization before any full fit; it is preserved.
The corrected harness creates each separate replay ledger explicitly.

| Same-host calculation | Serial seconds | Eight-worker seconds |
|---|---:|---:|
| Saved spin-0 unitarity audit | 5.662 | 4.178 (includes pool startup) |
| Saved spin-1/2 unitarity audit | 5.030 | 0.786 |
| Saved spin-1 unitarity audit | 9.677 | 1.833 |
| Live candidate unitarity audit | 7.729 | 1.564 |
| Complete live evaluator replay 1 | 25.224 | 17.137 |
| Complete live evaluator replay 2 | 24.625 | 18.939 |

All four complete audit reports and both complete evaluator results were exactly
equal, including fitted parameters, q, finite-domain feasibility and binwise
feedback. The live replay has q=6.705359270859844 in both modes. Full-evaluator
warm speedup was 1.300, corresponding to about 23% less wall time; this is a
small timing experiment, not an eightfold end-to-end speedup or a forecast for
every future candidate. Background profiling and other work remain serial.

Thirteen execution-adapter tests passed locally and on the cluster. A separate
seven-case local check matched elastic and exothermic branches of all three
spins, above-bound physical rejection, and the previously observed live
partial-wave reconstruction failure. Numerical failure stayed numerical; no
physical exclusion was invented to obtain a score.

## Provenance and execution boundary

- Scientific source: `2384c3f19833df26231d4acb18b2fed4d03fd977f439bba700d778d5194bb5df`.
- Final execution adapter: `db30ed9f46bb88bd68ebcf5d0a062bc97909fe821bda0560e8cafc0014b73bb3`.
- Evaluator: `deterministic-evaluator-0.21.1`.
- Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
- Inference: `approximate_recast`; `global_pvalue=null`.

Evidence: `logs/parallel8_20261019/parallel8_trial_v2_20261019/`, including
`certificate.json`, the fixture snapshot, all audit outputs, fresh replay
ledgers and worker timing records. Adapter files are separately snapshotted;
the original scientific contract has not been modified. Version-one failure
and corner-case evidence are retained in the parent evidence directory.

Old one-core job 7601761 received a STOP_AFTER_ROUND marker only after the
certificate had passed and been checked against the live scientific contract.
At that request, 27 rounds were complete and round 28 was in progress. This is
a controlled boundary stop, not cancellation of an in-flight paid call.
## Verified cutover

The full local validator passed **1121 tests in 614.44 seconds**, with zero
failures/skips. Its scientific source hash remains the original run hash.

Job 7601761 subsequently completed with scheduler exit `0:0`. Its driver
recorded operator stop code 76 after saving round **28**. At the boundary,
28 real API calls were recorded and the work ledger had zero unresolved entries.
The original scientific contract was verified byte-for-byte unchanged.

The consumed stop marker, pre/post-boundary summaries, original contract and
submission record are retained under the remote `runs/parallel8_cutover_20261019/`
and copied locally. Eight-CPU continuation **7621302** was submitted at
2026-10-19 20:34:23 UTC, resuming after round 28, within the existing cumulative
500-call cap. The initial scheduler state was PENDING (Priority), eight CPUs.
The batch performs compute-node validation/preflight before entering the parallel
campaign. Submission alone is not evidence that round 29 has run.

The continuing driver retains 50-round/time-bounded allocations and checkpoint
continuation. It records new runtime manifests under
`runs/live500/execution_runtime/`; the physics work journal and scientific
contract are preserved. The unrelated modified-gravity job was not changed.

Final scheduler check: job 7621302 is **RUNNING on node1811 with eight CPUs**,
started at 20:34:46 UTC. At this snapshot it is performing its compute-node
full validation before the campaign entry point; round 29 is not yet claimed
complete (or started). It proceeds automatically to same-contract resume if
validation/preflight/certificate checks pass. No additional approval is needed.

## User-requested pause — supersedes the preceding continuation status

At 20:36:31 UTC the user explicitly requested a pause. A persistent stop marker
was written and job 7621302 was cancelled during startup validation, before
round 29. Slurm confirmed CANCELLED. All 28 completed rounds and 28 real API
calls are preserved. No further DM continuation was queued. Do not remove the
stop marker or resume without a new user instruction to continue.

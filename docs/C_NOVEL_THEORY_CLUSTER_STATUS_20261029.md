# Novelty-first C continuation: submitted 2026-10-29

## Latest verified update — 2026-10-30 02:19 UTC (October 29, 22:19 EDT)

Original C **8108833** remains running. At 02:12 UTC its immutable records
showed **45 real calls, 20 closed thousand-point batches**, and round 45 in
progress (37 points at that snapshot). Round 44 finished 584 scored / 416
unsupported points with no proposal-format error. Round 45 also returned a
valid real response. Highest closed q remains **8.868772853908467**, with the
same candidate's reward **8.368772853908467** (round 36); highest reward is
**8.43002799315891**, paired q **8.78002799315891** (round 18).

Monitoring reproduced two exact-transition root-bracket failures. A minimal
numerical fix passed focused/related tests and independent high-precision
kinematics; one recovered card passes matching, another still fails its
unchanged 0.10 threshold. No new likelihood result is claimed. Evaluator 0.28.2
invalidates old physics cache identities while preserving charged history.
See `C_TRANSITION_BRACKET_REPAIR_REPORT_20261030.md` for precise scope/evidence.

Isolated **8113865** is validating `project_transition2` with its own current
source hash; **8113866** is pending dependency for `run_C_transition2`. The
preparation will request an old-round boundary pause only after all full tests
and fresh physics checks pass, then verify/migrate the actual final checkpoint.
It has not sent a pause signal yet. Do not restart or duplicate these jobs.
Superseded preparation 8113713 / unstarted dependent 8113714 were cancelled
because a verified Slurm Command/argv display difference would reject the old
target guard. The corrected receipt/script/source guard passed against the real
job. Original C was unaffected. Final receipt: `transition2_submission.json`.

Results remain `approximate_recast`, `global_pvalue=null`; budget, data,
background, response, unitarity and sampling policy are unchanged. Round 44
had 16 actual agent points and round 45 had 18; labelled coordinator refills
must not be reported as agent-selected points.

## Latest verified update — 2026-10-30 01:31 UTC (October 29, 21:31 EDT)

Preparation **8108832 COMPLETED exit 0**, elapsed 1:34:39. Its own 1773 main
tests, fresh 38/21/16/17 related suites (overlapping), matching/pole/fixed controls,
complete ledger verification, migration and pre-provider startup check passed.
The passed preparation binds run_C_flatrows3 and continuation_checks/8108832.

Continuation **8108833 is RUNNING**, 8 CPUs, started at 21:10 EDT. Real proposal
**44 returned successfully** from claude-sonnet-5-5 in 24.73 seconds, with no
schema rejection or format failure, and entered physical evaluation. At the
01:31:30 UTC sample, it had finished **205/1000 point attempts**: 112 scored,
93 unsupported. Sampled unsupported points fall outside the frozen response
window or exceed the fixed leading-NR remainder tolerance; their q/reward are
null and they are not physical exclusions. No threshold or input was changed.

There are now 44 consumed/completed provider calls, at most 56 remaining.
There are still 19 closed physical batches; round 44 is incomplete. Total
completed point attempts at that sample are 19205, not 20 completed batches.
Best closed q remains round 36: 8.868772853908467, paired reward 8.368772853908467.
Best reward remains round 18: 8.43002799315891, paired q 8.78002799315891.

Transport recovery is not proof of good agent sampling: the model supplied
only **16 explicit unique points** in this call. Existing flexible-row handling
labels 734 additional points as coordinator uniform refill, on top of the 250
baseline exploration points. These are not 1000 agent-selected points. No
new interpolation, fabricated agent points, or sampling-policy change was made.
Monitor this count and resulting efficiency in subsequent calls.

Evidence: benchmarks/novel_theory_20261029/monitor_20261030T013130Z.json.
Inference remains approximate_recast; global_pvalue=null. A is unchanged.

---

## Latest verified update — 2026-10-29 23:35:53 UTC

After a known service-side schema compilation rejection at real proposal 43,
C 8102556 stopped without evaluating that proposal. Its charged call and all
history are preserved. Final transport/context repair passed 92 local tests
and the actual 43-round-history offline preflight (750 mock points, zero API
or physical calls). See C_GRAMMAR_SIZE_REPAIR_REPORT_20261029.md.

The valid deployment is now **project_flatrows3**: preparation **8108832** is
RUNNING on node1905 with 8 CPUs; the sole C continuation **8108833** is PENDING
on successful preparation. Intended output is **run_C_flatrows3**, continuing
from **44** after all current checks and migration. Full validation is not yet
reported passed. Receipt: flatrows3_submission.json; monitor:
monitor_20261029T233553Z.json in benchmarks/novel_theory_20261029/.

Closed search: **43 calls / 19 physical batches / 19000 points**, with at most
57 proposal slots remaining under the original caps. Best q is round 36,
**8.868772853908467**, paired reward **8.368772853908467**. Best reward is round
18, **8.43002799315891**, paired q **8.78002799315891**. No new scientific score.
Inference remains approximate_recast, global_pvalue=null. A is not restarted.

project_flatrows1 and project_flatrows2 failed only offline context-capacity
preflight, with no jobs/API calls; their receipts remain. Do not restore them,
or the superseded feedback/namedcoords deployments. The final guide uses
shared numeric index tables and the already-listed ordered supports, with exact
inverse validation; complete bins/constraints remain and bounds are unchanged.

---

## Latest verified update: 2026-10-29 21:35 UTC (17:35 EDT)

Preparation **8102555 COMPLETED, exit 0**, after 1:23:00. The NEW full suite
passed all 1773 tests, with exact coverage and no failures/skips; related
38/21/16-test suites, fresh matching/pole/fixed controls, complete historical
result verification, checkpoint migration and the round-43 offline request
check also passed. The passed preparation binds `run_C_feedback2` and
`benchmarks/continuation_checks/8102555/{inventory,poles,fixed}`.

The sole continuation **8102556 is RUNNING on node1927**, started at 21:33 UTC,
8 CPUs and 72 hours. It is still performing its own startup verification:
at this snapshot there is no round-43 context or new provider reservation.
Real totals remain 42 calls / 19 full batches / 19000 points. Best q is
8.868772853908467, paired reward 8.368772853908467; no new fit is claimed.
Source, experimental inputs, thresholds, and remaining original budget are unchanged.

The full checkpoint is 14.7 GB; repeated startup ledger construction is audited
in `../benchmarks/novel_theory_20261029/speed_audit_20261029T210158Z.json`.
No performance patch or verification bypass was applied. Direct SSH to the new
compute node was denied; gateway and Slurm statistics remain accessible, so this
does not require a new Duo login. `scontrol` confirms 8 allocated CPUs despite
the prolog's `CPUs: 1` task display. Monitor actual calls/results, not just Slurm
RUNNING. Evidence: `monitor_20261029T213450Z.json` in the benchmark directory.

## Latest verified update: 2026-10-29 20:11 UTC

Active staging is **project_feedback2**: preparation **8102555 RUNNING**,
dependent C **8102556 PENDING**, output `run_C_feedback2`. The previous 8101578
passed 1773 tests but failed on an inherited inventory output directory; 8101579
never started paid continuation. The current repair guarantees recent error
feedback survives memory pressure and creates fresh job-specific check outputs.
Real-history offline request verification passed; complete NEW preparation is
still required. Parent boundary remains 42 calls / 19 batches / 19000 points.
See `C_MANDATORY_REPAIR_FEEDBACK_REPORT_20261029.md` and
`../benchmarks/novel_theory_20261029/feedback2_submission.json`.
Do not resume superseded feedback1 or namedcoords2 pending search.
Older status snapshots below are historical.

## Latest verified update: 2026-10-29 19:35 UTC

The active deployment is now **project_namedcoords2**. Full validation job
**8101578** is RUNNING on node1806 (8 CPUs); the single C continuation
**8101579** is PENDING on its successful completion (8 CPUs, 72 hours),
with output `run_C_namedcoords2`. Receipt:
`../benchmarks/novel_theory_20261029/namedcoords2_submission.json`.

Parent `run_C_novelty4` finished round 42 after a graceful USR1 maintenance
pause: **42 paid calls, 19 complete batches, 19000 completed points**, with
a closed ledger. Slurm exit75 is the documented boundary pause, not a physics
crash. The named-coordinate transport repair passed 58 local related tests
(20 overlapping final subset checks). Its NEW complete validation and
matching/pole/fixed-forward checks remain required before live continuation.
Original budget, scientific inputs, thresholds, 1000 points/structure and
25% exploration remain unchanged. A is not restarted.

Best q: **8.868772853908467**, paired reward **8.368772853908467**, round 36.
Highest reward: **8.43002799315891**, paired q **8.78002799315891**, round 18.
See `C_NAMED_COORDINATE_REPAIR_REPORT_20261029.md` for evidence and scope.
Jobs 8101216/8101217 were superseded before paid search for the context-budget
addition; do not resume them. All snapshots below are historical.

**Superseded scheduler snapshot below.** The latest isolated deployment is
`project_novelty4`: validation **8090360** running on node1820; C continuation
**8090361** pending successful validation, retaining the original checkpoint and
remaining budgets. Validation now runs eight workers. All 13 historical input
failures passed on retry after restoring missing local-original fixtures; the
full suite is still in progress. See
`PARALLEL_VALIDATION_REPORT_20261029.md` and
`../benchmarks/novel_theory_20261029/novelty4_submission.json`.

The user authorized resumption after local validation. The new deployment is
isolated from the completed A run and the stopped historical C output.

## Latest verified scheduler state

At 04:51 EDT on 2026-10-29:

| Job | Purpose | State | Resources / time limit |
|---|---|---|---|
| 8089893 | Full validation, matching/pole/fixed-model checks, checkpoint migration | RUNNING on node1811 | 8 CPUs, 32 GiB, 4 hours |
| 8089894 | Real Sonnet 5.5 novelty-first C continuation | PENDING, dependency on successful 8089893 | 8 CPUs, 32 GiB, 72 hours |

This snapshot does not mean real proposals have resumed yet. The search starts
automatically only after successful validation. A failed validation cancels the
dependent job; it must be investigated rather than bypassed.

## Preserved allocation and history

- Parent: `/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/run_C_transport6`.
- New project: `/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/project_novelty1`.
- New output: `/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/run_C_novelty1`.
- Continue at round 25, preserving the existing 24 proposal reservations and
  10,000 attempted parameter points, including failed-output records.
- Original caps remain 100 proposal calls and 100,000 parameter attempts. At most
  76 additional calls remain. Although 90,000 points remain under the point cap,
  76 remaining proposal slots permit at most 76,000 further 1000-point batches;
  failed earlier calls are not refunded or replaced with extra paid calls.
- Each newly selected structure receives 1000 attempts; at least 25% structural
  exploration and 25% broad parameter points. Old structure keys remain visited.
- Provider remains `anthropic:claude-sonnet-5-5`, using the previously authorized
  project credential file. No key is saved in this report or upload.
- A is not restarted. Previous data, background, response and unitarity are unchanged.
- This is a warm continuation with a new structural policy, not a fresh cold
  start and no longer the previous fixed matched-structure A/C comparison.

## Deployment checks and safeguards

Local deployment tests: 12 passed. Two targeted migration/boundary-pause tests
also passed after the final driver adjustment; these overlap the 12, not extra
independent coverage. Remote upload verification passed for 3477 manifest files.
Source fingerprint: `f427b816112636a5358d803b468eedd38b738c474165fd9489d9be654b163a41`.

The validation job runs the required full validation command, targeted workflow
tests, regenerated three-spin matching inventory, independent pole controls and
the unchanged fixed forward calculation. It verifies the old experiment contract,
then clones the closed checkpoint into the new output. It also builds and checks
the first new context using the actual historical memory without any provider
call, and checks that the production startup contract agrees before allowing the
search dependency to run.

The driver reads its preserved allocation from the checkpoint. Driver and
transport hashes are part of the new immutable protocol. A scheduler signal
requests a pause before the next proposal, preserving completed work and avoiding
another call at the time limit. Authentication or unknown transport outcomes still
halt; duplicate parameter rows alone do not invalidate a whole batch.

Validation and migration perform no paid API calls. The new run has no new
scientific result at this recorded snapshot. Existing inference remains
`approximate_recast`, evaluator `deterministic-evaluator-0.28.1`,
`global_pvalue=null`; see the prior report for frozen input hashes.

Evidence: `benchmarks/novel_theory_20261029/novelty1_submission.json`,
`novelty1_patch.json`, `deployment_tests.xml`, `continuation_tests.xml`.

Scheduler logs live under the campaign's `scheduler_logs/` directory:
`C_novelty_check_8089893.{out,err}` and `C_novelty_8089894.{out,err}`.

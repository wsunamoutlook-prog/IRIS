# A/C SM200 deployment status

Current verified snapshot: **2026-11-09T06:25:23.523016+00:00 / 2026-11-09 00:25:23 CST**.
Protocol `AC-SM200-context-budget-5` passed 367 fresh operational tests locally
and 367 on the cluster. Migration 8654292 completed successfully, preserving
original A1–93/C1–46 history, checkpoint state, scientific identity and charged
budgets. Preparation and migration made zero paid calls and physical scores.

A8654293/C8654294 resumed. A94/C47 actual context hashes equal reconstruction
from the original SQLite checkpoints. All scientific values and retained history
match the JSON-history preflight. A's verified scoreboard byte-count annotation
differs by 30 bytes because JSON and SQLite preserve different dictionary order;
each byte count was independently recomputed, and all remaining fields match.
C47 was charged and skipped for an invalid explanation envelope; C48 returned a
valid proposal and is evaluating new points. All 2869
C47 diagnostic bins reconstruct exactly; its wire size is 286095 bytes.
At this snapshot, A closed 93 rounds / 34000 attempts;
C closed 47 rounds / 40000 attempts.
No shared or per-arm context stop exists. No standing monitoring automation was
restored. This is an observed snapshot, not a guarantee of future progress.

At 06:25:23 UTC, A94 had completed 183/400 new attempts and C48 76/1000.
Over the preceding 264.58 seconds, sampled Slurm CPU counters imply 87.2% and
97.4% utilization of the eight allocated CPUs in A and C. C48 supplied 750
distinct native-validated rows plus 250 baseline exploration points, with no
fabricated or refilled agent points. See the
[runtime measurement](../benchmarks/AC_SM200_context_budget_20261108/runtime_cpu_progress_20261109T062538Z.json).

See [context repair](AC_SM200_CONTEXT_BUDGET_REPORT_20261108.md),
[live proof](../benchmarks/AC_SM200_context_budget_20261108/live_context_repair_verified_20261109T062243Z.json) and [snapshot](../benchmarks/AC_SM200_context_budget_20261108/context_budget_v2_status_20261109T062538Z.json).

## Previous snapshot (historical record)

Latest on-demand query: **2026-11-08 05:27:13 UTC / 00:27 EST**.
Both jobs have stopped. C8518148 failed at C47 context construction: the
fixed contract plus complete diagnostics needed **280770 bytes**, exceeding
its internal **276000-byte** allowance. No C47 provider request was made.
C wrote the shared STOP at 2026-11-08 01:57:42 UTC and exited with code 1 at
01:57:54 UTC (November 7 20:57:54 EST). A8518147 completed A93, then exited
with the controlled boundary code 75 at 02:07:19 UTC (21:07:19 EST).
This is an unresolved context-budget infrastructure failure, not a numerical
physics rejection or a new physical exclusion. This requested status check
and GitHub publication did not repair, restart or resubmit either job.

A closed 93 rounds / 85 DM batches / 34000 parameter attempts. C closed
46 rounds / 40 DM batches / 40000 parameter attempts. All reserved work in
the snapshot is completed; no partial journal tail exists. A has completed
54/54 categories and is in adaptive selection; C's last-start context records
39/54. The 200-proposal budgets have not been exhausted. Monitoring and
automatic interventions remain inactive; no next check is scheduled.

Closed best q improved to **A75=10.388241173843653** and
**C42=9.118293228415041**, both `dm_plus_background / reference`.
A75: Dirac fermion, exothermic, mass 595 GeV, delta -172.02006177882527 keV,
one contact block, no poles. C42: spin-1 complex transition, endothermic,
mass 360 GeV, delta +313.40464511250144 keV, one contact term and one pole.
The records contain canonical optimized cards, not proposal seeds.
Scores use deterministic-evaluator-0.30.1, dataset
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`,
`approximate_recast`, global_pvalue=null. They are conditional search results.

Evidence under `benchmarks/AC_SM200_20261103/`:
`proposal_skip2_status_20261108T052730Z.json` and
`closed_best_A75_C42_20261108T052832Z.json`. The latter includes scheduler
accounting and exact original round-file SHA-256 values.

## Earlier on-demand check, November 7

**Monitoring stopped by user request at 2026-11-07 08:59 UTC / 03:59 EST.**
The A/C cluster jobs were left unchanged to run independently. No pause,
cancellation or restart was sent. No further active-chat checks are scheduled;
the status below is the last observed snapshot, not a claim of continuing
monitoring. No standing automation exists.

Latest on-demand query: **2026-11-07 17:55:00 UTC (12:55 EST)**. **A8518147/C8518148
RUNNING**, eight CPUs each, using `project_proposal_skip2 / proposal_skip_campaign2`.
Current progress: **A65 147/400 points, C36 768/1000**, cumulative
23347/29768 completed attempts. Since the prior full snapshot (9.06 hours),
10734/12300 attempts completed; measured allocation utilization was 82.1%/88.8%
of eight CPUs. Both current provider replies succeeded; C36 contains 750
distinct explicit rows plus 250 broad points, no refill. No shared STOP or
boundary pause exists. Invalid replies A51, A61 and C30 were charged and
skipped; both arms continued. This check did not alter or restart either job.

Closed rounds are A64/C35 (58/29 full DM batches). A completed all 54 categories
and entered adaptive selection at A60. A60 and A62–64 freely selected high-q
exothermic contact categories and tested different operators; A62 reached
q=10.120786169281928. A65 is a retained mandatory exploration slot. C remains
in initial category coverage at 29/54. Completed categories do not establish
exhaustive amplitude or parameter coverage.

Closed best q: A8=10.26058503819013 (unchanged); C33=9.100369671254157,
improved from C14=8.971997962391924. C33's winning canonical candidate is
spin-1 endothermic DM, mass 350 GeV, splitting +311.09255273326835 keV,
with two scalar-t mediator exchanges at 200 and 100 GeV and no contact terms.
Both best candidates use `dm_plus_background` with the same `reference`
background scenario. Canonical winner cards, full score records and provenance
are in `closed_best_A8_C33_20261107T175556Z.json`. A's post-coverage choices are
in `status_detail_20261107T175556Z.json`.

Direct node memory audit at 17:56 UTC: A/C cgroup totals were 29.06/31.77 GiB
against 32 GiB limits. Anonymous memory was 4.13/4.32 GiB and file cache
24.66/27.13 GiB. C recorded 336 memory-limit events; both jobs had zero OOM
and OOM-kill events. Optional memory.pressure is unavailable on these nodes.
Evidence: `proposal_skip2_memory_20261107T175622Z.json`.

Validation 8517558 passed 327 tests; migration 8518146 completed and preserved
all closed history, checkpoint state and charged budgets with zero paid calls
or candidate scores during preparation. Source and copied ledgers were fully
verified; actual live startup reverified them before new provider work. The
1976-test scientific validation and controls are explicitly reused because
source, inputs and environment are unchanged. Evaluator:
deterministic-evaluator-0.30.1; dataset:
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
approximate_recast, global_pvalue=null.

Evidence: `proposal_skip2_status_20261107T175512Z.json`,
`bare_wrapper_live_transport_20261107.json`, and
`bare_wrapper_cluster_evidence_20261107/`, under benchmarks/AC_SM200_20261103.
Use `take_proposal_skip2_snapshot_20261107.py` for a future requested check.
Active-chat monitoring is stopped; there is no next check due. No standing
automation was created. Full best candidates: `closed_best_A8_C33_20261107T175556Z.json`.

## Earlier boundary switch

Latest query: **2026-11-07 04:04:15 UTC (November 6, 23:04 EST)**. Old
**A8491485/C8491486 RUNNING**, finishing A26 (190/400 points) and C16 (952/1000)
after requested graceful boundary signals. Completed cumulative attempts are
8590/11952. Closed best q: A8 10.26058503819013; C14 **8.971997962391924**,
an improvement over C6 8.880984557248667. C15's bare JSON with empty XML prefix
was automatically skipped; there is no shared STOP.

The isolated framing extension passed **327 local and 327 fresh cluster tests**
(local 319 related + 8 continuation tests), and the exact C15 raw reply passes
all native schema/parameter/structure checks with 750 distinct points offline.
No physical scoring or provider replay was performed. New validation 8517558
completed; migration **8518146** waits for both old arms to close; new searches
**A8518147/C8518148** wait for migration. This is an authorized planned boundary
switch to `project_proposal_skip2 / proposal_skip_campaign2`, not yet a claim
that new searches have started. Immutable historical results and mutable
checkpoint/journal isolation are preserved. Physics source, dataset, evaluator,
budgets and 54-category policy are unchanged. Evaluator 0.30.1; dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
approximate_recast, global_pvalue=null.

Use `take_proposal_skip2_snapshot_20261107.py` for the new deployment and
`take_proposal_skip_snapshot_20261106.py` for the finishing parent, both under
benchmarks/AC_SM200_20261103. The active chat continues monitoring and repair.

## Earlier live confirmation

Latest query: **2026-11-07 03:25:31 UTC (November 6, 22:25 EST)**.
**A8491485/C8491486 RUNNING**, eight CPUs each, under
`project_proposal_skip1 / proposal_skip_campaign1`. Recovery 8491484 passed
the actual-history preflights without provider calls or physical evaluations.
A has 23 closed rounds, 19 complete DM batches, 7824 completed DE attempts and
is evaluating A24. C has 13 closed rounds, 10 complete DM batches and 11000
completed direct attempts; all 1000 C14 points have returned. A24/C14 provider
responses succeeded. No new STOP exists. A22's native scalar/vector-pole
endpoint rejection was charged and skipped automatically; A23 then completed
391 scored / 9 unsupported and A24 began. No retry or budget refund occurred.

Closed best q remains A8=10.26058503819013, C6=8.880984557248667. Evaluator
deterministic-evaluator-0.30.1; dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
approximate_recast, global_pvalue=null. Evidence:
`proposal_skip1_status_20261107T032535Z.json` and
`proposal_skip_cluster_evidence_20261106/campaign/`. Active-chat checks are
scheduled by the agent at 30-minute intervals; next due 03:55 UTC. No standing
automation was created.

## Earlier November 6 preparation snapshot

Latest query: **2026-11-07 01:40:37 UTC (November 6, 20:40 EST)**. Current
deployment is `project_proposal_skip1 / proposal_skip_campaign1`. Offline
preflight recovery **8491484 RUNNING** on node2326; **A8491485/C8491486 PENDING**
on its success. New proposal policy passed 303 local and 303 cluster regression
tests. The unchanged scientific source, inputs and environment allow explicit,
hash-verified reuse of the prior complete 1976-test physics validation and
controls; this is not a new execution of those 1976 tests.

Both complete clone receipts preserve A19/C12, A6400/C9000 parameter attempts,
all charged budgets and the original checkpoint state. Preparation 8483001
exhausted its one-hour walltime after cloning, during offline startup checks.
Its unstarted dependent jobs were canceled and replaced. The two-hour recovery
runs the frozen preflight functions in parallel and makes no real API calls.
Scientific source/evaluator/dataset and 54-category-first search are unchanged.
Evaluator: deterministic-evaluator-0.30.1; dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
approximate_recast, global_pvalue=null. Live search restart is not yet claimed.
The user authorized active-chat monitoring every 30 minutes and repairs;
no standing automation was created. Evidence: `proposal_skip1_status_20261107T014041Z.json`,
`preflight_timeout_recovery_submission_20261106.json`, and
`docs/AC_SM200_PROPOSAL_SKIP_REPORT_20261106.md`. Query current state with
`benchmarks/AC_SM200_20261103/take_proposal_skip_snapshot_20261106.py`.

## Earlier November 5 snapshot

Latest one-time query: **2026-11-05 21:15:12 UTC (16:15 EST)**. **Search has
resumed. A8408005 and C8408006 are RUNNING**, eight CPUs each, elapsed 1:21:34.
Preparation 8408004 passed 1976 full tests, 282 related tests (overlap not summed),
all matching/pole/fixed-forward/SM controls and exact ledger/checkpoint migration
with actual-history startup preflight. No shared STOP exists. A explicitly
logged continuing after the two unscored A11 numerical results.

Actual A12/C8 provider calls resumed successfully; latest A14/C9 provider
responses are successful with no format/provider failure. A: 13 closed rounds,
10 closed DM batches, 4367 completed DE attempts (A14 367/400). C: 8 closed
rounds, 6 closed DM batches, 6444 completed direct attempts (C9 444/1000).
Latest closed A13 is 396 scored/4 unsupported; C8 is 905 scored/95 unsupported.
Best closed leaders remain A8 q=10.26058503819013 and C6 q=8.880984557248667.
Evaluator deterministic-evaluator-0.30.1; dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
approximate_recast, global_pvalue=null. Current project/base remain
project_numerical_skip1/numerical_skip_campaign1. Recurring monitoring is off.
Evidence: `numerical_skip1_status_20261105T211514Z.json` under
benchmarks/AC_SM200_20261103.

## Earlier preparation snapshots

Latest one-time query: **2026-11-05 18:45:33 UTC (13:45 EST)**. Preparation
**8408004 RUNNING** on node1802, eight CPUs. Environment and all 4266 immutable
files verified; fresh full validation is running, with 882/1600 parallel-phase
tests completed and no recorded test failures. This is not completion of the
full validator or subsequent physical controls/migration. **A8408005 and
C8408006 remain PENDING (Dependency)**, with no new real provider call.
Evidence: `numerical_skip1_status_20261105T184533Z.json`.

Latest authorized repair: **2026-11-05 18:44:21 UTC (13:44 EST)**. The user
requested skipping all recorded numerical-unresolved values and auditing
analogous pauses. The operational policy now covers all evaluator stages,
including SM and background-only routes, with null scores and immutable
evidence checks. **282 local related tests passed**, zero failures/skips.
Both original A11 failures qualify; scientific source/evaluator/inputs and
all budgets are unchanged. Full details:
`docs/AC_SM200_NUMERICAL_SKIP_REPORT_20261105.md`.

Current project/base: **project_numerical_skip1 / numerical_skip_campaign1**.
Preparation **8408004 PENDING (Priority)**; A **8408005 PENDING (Dependency)**;
C **8408006 PENDING (Dependency)**. Fresh cluster validation and migration have
not started, and there have been no new real provider calls. Successful
preparation will release A12/C8; do not submit another pair. Recurring
monitoring remains disabled.

The authoritative closed parent is A11/C7 in `unitarity_skip_campaign1`:
11/7 charged provider calls and 3200/5000 completed parameter attempts, with
all reservations settled. C7 finished 923 scored / 77 unsupported, with no
numerical or provider fault and no new leader. Parent leaders remain A8
q=10.26058503819013 and C6 q=8.880984557248667. Parent outputs and STOP are
preserved. Evaluator deterministic-evaluator-0.30.1; dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
approximate_recast, global_pvalue=null. Evidence:
`submission_numerical_skip1.json`, `numerical_skip_parent_boundary_20261105.json`,
`numerical_skip1_status_20261105T184421Z.json` under benchmarks/AC_SM200_20261103.
Use `take_numerical_skip_snapshot_20261105.py` for the current deployment.

## Earlier snapshots (superseded by the deployment above)

Latest one-time query: **2026-11-05 08:39:06 UTC (03:39 EST)**. Preparation
**8384288 COMPLETED exit0**, elapsed 1:14:06. This deployment passed **1976 full
tests and 248 related tests** (overlap not summed), fresh matching/pole/fixed-forward
and SM checks, full ledger/checkpoint migration and actual-history startup
preflight. Real A11 and C7 provider requests returned successfully, with no new
provider/format failure. A's log confirms `continuing_after_unscored_unitarity_points`
for the inherited A10 point before starting A11.

**A8384289 has paused again at its completed A11 boundary (expected exit75).**
A11 completed 400 attempts: 335 scored, 63 unsupported and 2 numerical_unresolved.
The shared STOP was published at 08:34:18 UTC. Point r0011_p0259 is the already
allowed unitarity/amplitude_numerics category. Point r0011_p0185 has the same
coherent-cancellation exception, but the evaluator records it under generic
physics_or_profile/numerical_unresolved without optimizer_action, so the narrow
unitarity-only continuation policy does not accept it. A local diagnostic using
the exact saved card reproduces NumericalAmplitudeError at
unified_evaluator.audits -> f_grammar.candidate_audit line203 -> FCandidate.matrix
-> coherent_sum. This is the earlier spin-matrix consistency audit, before the
shared unitarity gate or likelihood fit; it is not a new API/JSON or KKT failure.
No physical exclusion or score was assigned. This query did not broaden the
policy, change the numerical algorithm, resubmit jobs or enable monitoring.

**C8384290 remains RUNNING**, 8 CPUs, finishing C7. It has completed 357/1000
current-round attempts at this snapshot, for 4357 completed / 4400 reserved
attempts cumulatively. C7 returned exactly 750 distinct agent points plus 250
exploration points, no refill. Its next proposal will be blocked by the shared
STOP after the current batch; no manual cancellation was performed.

Charged proposal calls: A11 / C7. Closed proposal rounds: A11 / C6. Completed DM
parameter batches: A8 (3200 DE attempts) / C4 (4000 attempts), plus C7 in progress.
Closed leaders remain **A8 q=10.26058503819013 / reward=9.960585038190128** and
**C6 q=8.880984557248667 / reward=8.630984557248667**. Their immutable point
artifacts, physics result hashes, feedback hashes and ledger entries were
cross-verified. Both retain evaluator deterministic-evaluator-0.30.1, dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
approximate_recast and global_pvalue=null; source is unchanged at
d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3.

Evidence under benchmarks/AC_SM200_20261103:
unitarity_skip1_status_20261105T083907Z.json,
unitarity_skip1_fault_detail_20261105T083619Z.json,
a11_failure_stage_diagnostic_20261105T083727Z.json,
unitarity_skip1_winners_verified_20261105T083842Z.json.

Latest authorized repair: **2026-11-05 07:01 UTC (02:01 EST)**. The user requested
continuation past unitarity points instead of pausing both searches. The new
operational policy retains numerical_unresolved/null q and reward for classified
unitarity numerical failures and proceeds to the next point/round. Physical
unitarity rejections already continued. All other fault handling and physical
thresholds remain unchanged. Details are in
`docs/AC_SM200_UNITARITY_SKIP_REPORT_20261105.md`.

New isolated deployment **project_unitarity_skip1 / unitarity_skip_campaign1**:
preparation **8384288 RUNNING**, A **8384289 PENDING (Dependency)**,
C **8384290 PENDING (Dependency)**, each 8 CPUs; search limits 72 hours.
**248 local related tests passed**, with no failures/skips; the original sandbox
worker permission failures were preserved and the same full suite rerun.
New cluster full validation, fresh controls and checkpoint migration are still
pending completion. No new real API request has been sent. Continuations start
only after successful preparation, at **A11/C7**, with original budgets/history.
Recurring monitoring is not enabled.

Parent A8376547 and C8376548 both reached the normal guard pause (exit75), with
all reservations completed. A10: 7 closed DM batches / 2800 DE attempts;
C6: 4 closed DM batches / 4000 attempts. C6 returned 750 explicit unique points
plus 250 exploration points and finished 966 scored / 34 unsupported, with no
numerical or format fault. Parent closed leaders are A8 **q=10.26058503819013 /
reward=9.960585038190128**, C6 **q=8.880984557248667 /
reward=8.630984557248667**; values are paired per candidate. Dataset, evaluator
and scientific source remain as recorded below; approximate_recast and
global_pvalue=null. Receipts: `submission_unitarity_skip1.json`,
`unitarity_skip_parent_boundary_20261105.json`, and
`unitarity_skip1_status_20261105T070116Z.json` in benchmarks/AC_SM200_20261103.

Latest one-time query: **2026-11-05 06:37:39 UTC (01:37 EST)**. A8376547
has exited at the configured repair boundary (Slurm FAILED, expected exit75);
C8376548 remains RUNNING with 8 CPUs while finishing its current batch. The
shared STOP_AC.json was published by A10 at 05:58:52 UTC. No new proposal may
start after that boundary. No jobs, source files or configurations were changed
by this query, and recurring monitoring remains disabled.

A has 10 charged and closed proposal rounds, 7 closed 400-attempt DM batches,
and 2800 completed DE attempts. A10 has 326 scored, 73 unsupported_physics and
one numerical_unresolved point. C has 6 charged/returned real provider calls,
5 closed proposal rounds and 3 closed 1000-attempt DM batches. C6 is still
open at 824/1000 completed attempts, for 3824 completed and 3900 reserved point
attempts cumulatively. C6 supplied exactly 750 distinct valid agent points plus
250 exploration points, with no refill. A10 and C6 have no new provider or
format error. Historical rejected proposals remain charged.

The new failure is A10 point r0010_p0202: scalar elastic S+V contact amplitude,
mass 2487.756420126996 GeV. Its neutron unitarity check at kinetic energy
3.1622776601683795e-05 GeV reports amplitude_numerics: "Coherent cancellation
unresolved at declared precision; use a correlated stable construction".
q/reward remain null for that point; this is not a physical unitarity exclusion
and is not a profile-optimizer or JSON-format failure. The original card,
round and point-file hashes and failure record were retained for diagnosis;
no numerical repair or threshold change has been applied in this query.

Closed-round leaders are unchanged: **A8 q=10.26058503819013 /
reward=9.960585038190128**, **C5 q=8.761288806801758 /
reward=8.511288806801758**. Both q and reward maxima select the same respective
candidate. The incomplete C6 batch is not counted as complete or included in
these leaders. Source d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3,
evaluator deterministic-evaluator-0.30.1, dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
inference tier approximate_recast, global_pvalue=null. The existing deployment
validation remains 1976 full and 211 related tests passed (overlapping counts),
with matching/pole/fixed-forward/SM checks passed; that does not certify every
subsequent search point numerically resolvable.

Evidence in benchmarks/AC_SM200_20261103:
fence1_status_20261105T063543Z.json,
fence1_fault_detail_20261105T063643Z.json,
fence1_status_20261105T063740Z.json. Earlier snapshots follow unchanged.

Latest one-time query: **2026-11-05 05:45:55 UTC (00:45 EST)**. Both jobs remain
RUNNING with 8 CPUs each: A8376547 / C8376548. No new STOP marker or scheduler
error. A has 9 closed proposal rounds, 6 completed DM batches and 2400 completed
DE attempts; round10 has a provider reservation and is awaiting its returned
record at this snapshot. C has 5 closed proposal rounds, 3 completed DM batches
and 3000 completed direct-point attempts; round6 is awaiting its provider return.
Provider reservations/closed results: A10/9, C6/5. Reserved points equal completed
points at this snapshot. These counters include all inherited charged work.

New paired q/reward leaders: **A8 q=10.26058503819013 /
reward=9.960585038190128**, **C5 q=8.761288806801758 /
reward=8.511288806801758**. For those same candidates, A q_bins=8.664798636891517
and q_aux=1.5957864012986072; C q_bins=8.62445581351822 and
q_aux=0.1368329932835053. The difference in total q is mainly the auxiliary
contribution, while event-bin contributions are close. Both candidates use the
same reference background and paired null; no cross-background ranking is used.

New completed batches: A8 362 scored / 38 unsupported; A9 351 scored /
49 unsupported; C5 970 scored / 30 unsupported. None of these three completed
batches has numerical_unresolved, provider_failure or validation_error. Unsupported
points are not claimed as physical exclusions. The A7 format failure remains
historical and charged. This query made no job/configuration changes and did not
resume recurring monitoring.

New winner work-result hashes, feedback hashes and points-file hashes were
verified against immutable rounds and the charged ledger. Evidence under
`benchmarks/AC_SM200_20261103/`: `fence1_status_20261105T054556Z.json`,
`fence1_round_detail_20261105T054626Z.json`,
`fence1_winner_verified_20261105T054757Z.json`. The earlier inspection used the
wrapper hash for a reference that hashes its nested feedback; that diagnostic
is preserved, and the corrected comparison follows unified_evaluator.py.
There is no run-integrity failure. Results use evaluator
deterministic-evaluator-0.30.1, dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
approximate_recast, global_pvalue=null.

Earlier dated snapshots follow.

Latest verified state: **2026-11-05 05:06:52 UTC (00:06 EST)**. The JSON framing
repair is deployed in **project_fence1 / fence_campaign1**. Preparation
**8376546 COMPLETED exit0**; **A8376547 and C8376548 RUNNING**, 8 CPUs each,
72-hour limits. Fresh **1976 full tests and 211 related tests passed** (overlap
not summed), plus matching/pole/fixed-forward/SM controls, complete ledger
verification, closed-history migration and actual-history startup checks.

**Real Claude Sonnet 5.5 calls A8 and C5 succeeded**, with no new provider or
format error. A8 has completed **93/400** DE attempts; C5 has completed
**7/1000** attempts. C returned exactly **750 distinct valid agent points**,
plus the original 250 exploration points, without refill. Both current batches
remain open. Total charged calls A8/C5; closed DM batches A4/C2; completed
attempts A1693/C2007; reserved attempts A1700/C2100. The old A7 failure stays
charged and unscored. Remaining original proposal slots are A192/C195.

No new STOP marker or scheduler error was observed. Old jobs remain stopped;
no duplicate run or recurring monitor was created. Authoritative submission:
`benchmarks/AC_SM200_20261103/submission_fence1.json`. Do not resubmit it.
Evidence: `fence1_status_20261105T050653Z.json`,
`fence1_live_api_20261105T050646Z.json` and
`fence1_receipts_20261105T050226Z/` under the same benchmark directory.
Report: `docs/AC_SM200_JSON_FENCE_REPAIR_REPORT_20261105.md`.

Closed-round leaders remain A4 **q=9.542383424780382 / reward=9.242383424780382**
and C4 **q=8.67346078555579 / reward=8.42346078555579**. These preserved results
precede this repair. Scientific source d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3,
evaluator deterministic-evaluator-0.30.1, dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
inference tier approximate_recast, global_pvalue=null. Physical inputs and
thresholds are unchanged.

The dated entries below are historical snapshots, not the current status.

Latest verified continuation: **2026-11-05 04:06:57 UTC**. New isolated project
**project_fence1 / fence_campaign1** has been submitted. Preparation **8376546**
is pending (Priority); A **8376547** and C **8376548** are pending afterok
8376546, 8 CPUs / 72 hours each. No new paid calls yet. Authoritative receipt:
`benchmarks/AC_SM200_20261103/submission_fence1.json`. Never resubmit this receipt.

The exact A7 complete JSON fence is now accepted, followed by unchanged strict
schema/native validation. **211 local related tests passed**. The first local
sandbox attempt had 209 passes and two multiprocessing PermissionErrors; that
failed record is retained, and the full suite passed with process creation
permitted. Fresh cluster full validation and matching/pole/fixed DM/SM checks,
complete ledger verification and exact A7/C4 migration are still required.

Old A8336013/C8336014 remain stopped at expected repair boundaries (exit75).
A has 7 charged proposals / 4 completed DM batches / 1600 points; C has
4 charged proposals / 2 completed DM batches / 2000 points. Resume A8/C5,
remaining 193/196 proposal slots, no replay/refund of A7. A's round4 winner is
q=9.542383424780382 / reward=9.242383424780382; C's round4 winner is
q=8.67346078555579 / reward=8.42346078555579. These are preserved historical
results, not effects of this transport repair. Source remains d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3,
evaluator0.30.1, frozen dataset7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
approximate_recast, global_pvalue=null. No recurring monitoring is enabled.
Manifest: ba5e24db948193586f37e3f886b0304655622f0d1ba5724fc5828a9d385fd2ae.

The dated records below describe previous deployments, not the current state.


Latest verified state: **2026-11-04 11:50:39 UTC (06:50 EST)**. The repair is
submitted in **project_validation1 / validation_campaign1**. Preparation
**8336012 RUNNING** on node1844 (8 CPUs); A **8336013** and C **8336014** are
**PENDING(Dependency: afterok:8336012)**, 8 CPUs and 72 hours each. Environment and
all 4241 manifest files passed checks; fresh full validation has started for
source d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3,
evaluator 0.30.1. Fresh validation is not yet passed, and the preparation receipt
and new A/C outputs do not yet exist. No new API request has been made.

Final frozen-source local related suite: **182 passed, zero failures/errors/skips**.
Original-cluster numerical repair job 8335389 COMPLETED exit 0, retaining the
same NLL and evaluation count while meeting the original KKT tolerance. Exact
source/input checks, actual-history outbound checks and read-only complete
parent-ledger verification passed. New full validation, fresh matching/pole/
fixed DM/SM comparison, strict copied-checkpoint migration and production
startup checks are still prerequisites. Old 1967 passes are not new validation.

Search totals remain **A: 3 charged proposals, 1 completed 400-point batch;
C: 2 charged proposals, 0 physical batches/points**. A best is the same candidate
q=7.3468379459336575 / reward=7.0968379459336575 (q_bins=6.425119905832449,
q_aux=0.9217180401011351), original evaluator 0.30.0, frozen dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
approximate_recast, global_pvalue=null. C q/reward remain null. Continue only
from A4/C3, retaining A197/C198 remaining proposal slots and all old work.
No recurring monitoring has been resumed. Old prompt1 jobs stay stopped.

Authoritative receipt: benchmarks/AC_SM200_20261103/submission_validation1.json.
Manifest SHA-256: 2383c21eefb0624d035f81b5174fa7b4d9c053245e943b4ffae01d43d9c86486.
Evidence: status_validation1_20261104T115039Z.json and
AC_SM200_VALIDATION_RECOVERY_REPORT_20261104.md. Do not resubmit if the receipt
already exists; investigate any genuine failure without bypassing checks.


Latest verified search state: **2026-11-04 11:21:26 UTC (06:21 EST)**.
Preparation **8333551 COMPLETED exit 0**, with fresh 1967 full tests, related
regressions, matching/pole/fixed DM/SM and startup checks passed. Real API
requests were accepted in both arms. **A 8333552 and C 8333553 are paused
(exit 75)** under the authorized shared fault policy; no search is running.

A proposal 3 completed its first 400-point DE batch: 397 scored, two unsupported
by the frozen response, one numerical_unresolved. Same best candidate:
**q=7.3468379459336575, reward=7.0968379459336575**; q_bins=6.425119905832449,
q_aux=0.9217180401011351. C proposal 2 supplied 750 distinct native-valid points
but an empty required companion_prediction; its entire proposal was rejected
before physics. Thus C has **zero completed physical batches and q/reward=null**.
C published STOP_AC.json first; A finished its active batch and then paused.
Cumulative charged slots remain **A 3 / C 2**, point attempts **A 400 / C 0**.

The two diagnosed faults are under repair. Native prompt string bounds were
omitted by the former schema simplifier; the prompt now restores them, without
filling or accepting the old invalid envelope. The A solver discarded a terminal
point with an exactly tied float NLL and a lower KKT residual. Original-cluster
reproduction job 8335344 confirmed the terminal residual 4.960727042657709e-5
meets the unchanged 5e-5 threshold whereas the retained point was
5.043818798178279e-5. The prospective repair preserves NLL, all tolerances and
finite budgets; new full deployment validation is still pending. Local focused
checks passed 54 prompt and 18 solver tests (separate suites). No new paid call,
refund, old-result edit or automatic monitoring. Current scores use evaluator
0.30.0, dataset 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
approximate_recast, global_pvalue=null. Evidence: status_prompt1_20261104T112126Z.json,
prompt_constraints_actual_response_20261104.json, profile_cluster_diagnostic_20261104/.


Latest one-time query: **2026-11-04 09:56 UTC (04:56 EST)**. Preparation
8333551 is still RUNNING, elapsed about 3:21, with the fresh validation summary
marked `running` for source 9345031b6ca4f1421173c5f38c0c9ad865a03951266cb0aca4ce9c1d5a68eb27.
A 8333552 and C 8333553 remain PENDING(Dependency). The scheduler log is in the
parallel test phase; its displayed 99% is not completion of all validation
stages. Scheduler stderr is empty, but a final passing summary is absent.
No preparation/continuation receipt or new A/C output directory exists yet.
There are no new real API calls or physical batches. Original usage remains
A 2 / C 1 proposal slots, zero physical points, q/reward null. No code, jobs or
automation changed. Evidence: `status_prompt1_20261104T095600Z.json`.

Latest one-time query: **2026-11-04 09:52:51 UTC (04:52 EST)**. The second
transport repair is submitted in isolated `project_prompt1` / `prompt_campaign1`.
Preparation **8333551 RUNNING** on node1849, eight CPUs; A **8333552** and
C **8333553** are **PENDING(Dependency)** on its success, eight CPUs and 72 hours
each. Environment checks report no errors; manifest/startup checks precede the
fresh full validation. The new validation summary and preparation receipt do
not exist yet. No new API call has occurred and neither output directory exists.
Do not treat the preceding deployment's 1967 passes as this deployment passing.

The final local related suite passed **220 tests**, with zero failures/errors/
skips. Actual closed-checkpoint migration and A3/C2 request/startup preflights
passed with zero API/physics calls. Requests omit `output_config.format`, carry
the full wire schema in the bounded prompt, and retain strict local JSON, type,
field and native validation. Live acceptance and valid model output remain
unverified. All scientific inputs, thresholds, structure/sampling policies and
original budgets are unchanged; cumulative slots remain **A 2 / C 1**, physical
batches/points **0 / 0**, and q/reward **null**. No recurring monitoring resumed.

Authoritative receipt: `benchmarks/AC_SM200_20261103/submission_prompt1.json`.
Immutable manifest: 4228 files, SHA-256
`2dfbb993cfd43c4660b73e6672b10d0cba228b0481dc7d6e2b334dfac12daf73`.
Science source remains
`9345031b6ca4f1421173c5f38c0c9ad865a03951266cb0aca4ce9c1d5a68eb27`;
evaluator `deterministic-evaluator-0.30.0`. Parent `schema_campaign1` is preserved;
never restart its failed A/C jobs. Evidence: `status_prompt1_20261104T095251Z.json`,
`prompt_json_submission_result_20261104.json`, `prompt_json_related_v1.xml`,
`prompt_json_actual_preflight_v2.json`. See the prompt-JSON repair report for
the repeated live failure that prompted this change.

Latest one-time query: **2026-11-04 09:37:24 UTC (04:37 EST)**. Preparation
8331608 COMPLETED exit 0 at 09:02:50 UTC after 36:20. Fresh validation passed
all 1967 tests (zero failures/skips), related tests, matching/pole/fixed DM/SM
checks, exact history migration and startup checks. The subsequent A 8331609
and C 8331610 both FAILED exit 2 at 09:03:52 UTC: the service rejected the
new nullable-array schemas with the SAME compiled-grammar HTTP 400. Thus the
first transport repair did not solve server compatibility. Queue is empty.
Both requests were already in flight when C first published STOP_AC.json.

Complete downloaded ledger/result hashes confirm cumulative charged provider
slots **A 2, C 1**, all closed, zero unresolved work and zero point/physics/profile
reservations. Both arms have zero physical batches; q/reward remain null.
The new archive is prompt_repair_parent_20261104/parent.tar, SHA-256
92e15541001a40ec325b52521a9c8c7de7d10d96b93af9af5623a65b374fa26c.
Do not restart schema_campaign1. Prompt-JSON repair is in local validation;
see docs/AC_SM200_PROMPT_JSON_REPAIR_GOAL_20261104.md. It omits the API format
schema, while retaining a complete schema in the bounded prompt and strict
local parsing/type/field/native validation. It has not been live-validated.
Evidence: status_query_20261104T093724Z.json and downloaded closed checkpoints.

Latest one-time query: **2026-11-04 08:47:24 UTC (03:47 EST)**. Preparation
8331608 remains RUNNING after about 21 minutes; A/C remain PENDING(Dependency).
Parallel completion remains 1589/1591 while the long offline 500-round graph
test runs. There are no recorded failed reports and stderr remains empty.
Between 08:37:55 and 08:47:24, cumulative batch CPU increased from 17:45 to
27:13 (568 CPU seconds in 569 wall seconds), with additional recorded disk I/O.
This supports continued computation, not completed validation or live-provider
success. Real usage remains A 1 / C 0 charged requests; zero physical search
batches or points, q/reward null. No changes to code, jobs or automation.
Evidence: `status_query_20261104T084653Z.json`, `validation_cpu_20261104T084724Z.json`.

Latest one-time query: **2026-11-04 08:37:55 UTC (03:37 EST)**. Preparation
8331608 remains RUNNING; A 8331609 and C 8331610 remain PENDING(Dependency).
Fresh validation has completed 1589/1591 parallel tests with no recorded failed
test reports. The pending pair is the 500-slot offline graph test (previous
successful call duration 1399.15 s) and its following contract check (0.009 s).
The internal-pool phase and downstream related/physical controls are not yet
complete. Slurm recorded 17:45 CPU time at about 11 minutes elapsed, with
6491588 KiB MaxRSS; no scheduler error output. This is not proof that the live
API accepts the repaired schema. No new provider request or physical batch has
started: cumulative A/C charged calls remain 1/0, batches and points 0/0,
q/reward null. No code, job or automation changes in this query. Evidence:
`status_query_20261104T083708Z.json`, `validation_progress_20261104T083755Z.json`.

Status as of **2026-11-04 08:26:52 UTC (03:26 EST): isolated schema repair
submitted; fresh cluster validation RUNNING**. Latest authoritative submission:
`benchmarks/AC_SM200_20261103/submission_schema1.json`. Preparation **8331608**
started on node2351 at 08:26:30 UTC with eight CPUs. A **8331609** and C
**8331610** are PENDING(Dependency), both afterok:8331608, eight CPUs and 72 hours.
Project: `/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_schema1`.
Active base: `/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/schema_campaign1`.
Parent: `repaired_campaign1`; its outputs, checkpoints and STOP_AC.json are preserved.

The parent preparation **8317518 completed with 1967 full tests passed**, zero
failures/skips, related regressions and fresh matching/pole/fixed DM/SM controls.
Then A **8317519 failed with exit 2**: its first real request received the known
HTTP 400 `compiled grammar is too large`. The service rejected the output schema
before model generation or physics. C **8317520 exited 75** on the shared fault
marker before its first request; this was the required peer pause, not a physics
crash. These old jobs must not be restarted.

Current total real usage remains **A: 1 charged API slot, C: 0; both: 0 completed
physics batches and 0 search points**. Both q/reward are null. A's failed round
is not a completed physical group. New output directories do not exist yet;
migration follows successful fresh validation. A will continue at proposal 2
with 199 slots remaining, C at proposal 1 with 200. No refund or replay.

The transport-only repair has 89 related local passes and a final overlapping
33-test focused pass. Exact downloaded A/C checkpoints passed migration,
next-context decoding and startup checks with zero API/physics calls. Fresh
cluster validation and actual server acceptance are **still pending**. The
parent's 1967 passes do not establish that this new deployment has passed.
Science source, evaluator, data, background, thresholds and sampling are unchanged.

The new manifest SHA-256 is
`25f9b8b3b75d8f6377c12c6dc4dee934d29f0432ff4c8a02b5071d493b7c4147`;
all 4222 immutable files were verified before submission. Evidence:
`monitor_query_20261104T080421Z.json`, `schema_repair_stage_20261104T082602Z.json`,
`monitor_schema1_20261104T082628Z.json`, `control_schema1_20261104T082652Z.json`.
The first scontrol query used an unsupported comma-separated job argument;
individual queries succeeded. This was a query syntax error, not a job failure.
Full repair evidence: `docs/AC_SM200_SCHEMA_REPAIR_REPORT_20261104.md`.

08:28 UTC follow-up: 8331608 has entered fresh full validation run
`20261104T082658Z_20c8f5c2`, source 9345031b..., status running. The tail shows
60% of the parallel phase; that is not 60% of all required validation stages.
Scheduler stderr is empty. A/C still wait on Dependency and neither new output
exists. Evidence: `monitor_schema1_20261104T082800Z.json`.

## Earlier deployment history (not current search progress)

Initial validation 8316770 exposed missing historical fixtures;
the two dependent search jobs 8316771/8316772 were held before they could start,
then all three were cancelled for a full fresh validation after repair. These
IDs must not be restarted or resubmitted blindly. Diagnostic job 8317110
reproduced all 19 observed failures as `FileNotFoundError`; the XML and partial
full-validation evidence are preserved. Recheck 8317352 passed 14 cases and
identified five remaining failures sharing the same transitive historical
response dependency. That entire verified input contract was then completed.
Final recheck **8317476 completed with all 19 cases passed**, no skips or errors.
At that fixture-repair boundary there had been zero real API calls or search
batches; the later single A rejection is accounted for above.

The parent runtime manifest is revision 4, SHA-256
`309fc1928155cdcf7748bdf19b685690c2c79a6dfcf9c276c14b279f0f1844df`.
All 4214 immutable files passed verification at 02:22 UTC. This includes 648
additional existing historical validation fixtures (383176204 bytes). Of those,
171 were copied from an existing cluster deployment only after matching their
local hashes; 472 were transferred in a 16106039-byte compressed archive and
five transitive dependencies in a separate 5133456-byte archive. All were
verified individually. No previous input bytes or scientific source changed.

An earlier manifest correction moved the *initial bundled local validation
receipt* to `deployment_local_evidence/initial_validation_summary.json` in the
immutable inventory. The generated `logs/validation_summary.json` is bound only
after fresh successful validation by `logs/ac_sm200_preparation.json`.
The original archive/manifest and revision 2 remain preserved. Five local
regressions verified output mutability and continued rejection of changed
scientific inputs, source identities and archived evidence.

Reconnection evidence: `connection_preflight_20261104T015057Z.json` and
`remote_environment_preflight.json` under the local campaign evidence directory.
The old A job 8122007 completed with exit 0; old C 8203038 has historical exit 75.
Neither old campaign was restarted or modified.

## Authorized configuration

- Exact provider: `anthropic:claude-sonnet-5-5`; existing private credential
  `/users/wsun47/.anthropic_env`, read only by the search process after validation.
- Deployment root: `/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103`.
- Project: `DEPLOYMENT_ROOT/project_schema1`; active base `DEPLOYMENT_ROOT/schema_campaign1`.
  Independent outputs `ACTIVE_BASE/run_A` and `ACTIVE_BASE/run_C`.
- Each arm: 200 proposal/API slots, including failed calls. A has at most 80000
  point attempts (400-point DE per DM batch); C at most 200000 (750 explicit
  agent points plus 250 exploration points per DM batch, no refill).
- SM process card: one explicit point plus bounded nuisance fits. Background
  and research-only rounds do not use DM points. No additional SM/DM quota.
- Agent-selected structures, three spins, 54-category DM startup coverage and
  at least 25% structural exploration. No historical winning parameters imported.
- Eight CPUs and 32 GiB per job; search allocations at most 72 hours. One
  preparation job gates both A/C jobs with `afterok` and invalid-dependency kill.
- Existing science source/evaluator/inputs/thresholds remain frozen. q/reward
  are paired within each background scenario; process q/reward remain null.
  `approximate_recast`, `global_pvalue=null`.

## Completed local checks

The evaluator 0.30.0 acceptance remains valid for source
`9345031b6ca4f1421173c5f38c0c9ad865a03951266cb0aca4ce9c1d5a68eb27`:
1967 full tests, matching/pole controls, three fixed DM forward controls and
three real-input SM profiles passed in `benchmarks/SM_processes_20261103/`.
This turn changes only operational/deployment files outside the scientific
source fingerprint, not physics or the validated tests under `tests/`.

- 18 new operational tests passed: exact limits, charged failures, A/C graph
  resume, first-fault preservation, numerical/unknown outcome handling, missing
  input separation, peer stop, and duplicate/unknown Slurm submission protection.
- 57 related tests passed outside the local IPC sandbox. This includes the 18,
  not an additional 57 unique tests. The preceding sandboxed run had 53 passes
  and two `Worker process lost: PermissionError` failures. Failed XML and the
  original error summaries are preserved; no test or tolerance was weakened.
- Actual transport code checked A and C first/200th cold contexts, DM proposals,
  and neutron process cards with mock replies. C's 750 points decode exactly.
  Largest tested outbound message: 80724 bytes; schema: 4157 bytes. Zero API
  calls and no physical search in these transport tests.
- Both Slurm scripts pass shell syntax checking. The delivery archive carries
  3566 hashed code/input/evidence files, plus its manifest. It contains no local
  environments, credentials, prior run outputs or migrated search checkpoints.

Local receipts and archive: `benchmarks/AC_SM200_20261103/`.
`delivery_plan.json` binds the archive, manifest, local test receipts and exact
budget/model. `archive_verification.json` verifies every tar member and the
scientific source fingerprint reconstructed from archive bytes.

Subsequent deployment-only repair evidence is also in that directory:
`manifest_output_repair_plan.json`, `manifest_output_regression.json`,
`manifest_output_remote_transport_v2.json`, `input_diagnosis.xml`,
`input_repair_cancellation.json`, `fixture_repair_inventory.json`,
`fixture_reuse_audit.json`, and `fixture_apply_recheck_transport.json`.
The transitive correction and final passing recheck are recorded in
`fixture_transitive_delivery.json`, `fixture_transitive_apply_transport.json`
and `input_recheck2_passed.xml`. The corrected builder includes the historical
fixture directories and the input contract's transitive dependencies.
The original `delivery_plan.json` and `submission.json` describe the first
attempt and are historical receipts, not proof of current validation success.

## Fault policy

`cluster/ac_sm200_20261103.py` preserves the existing evaluator and A/C context
policies. Before another proposal, its guard checks the last immutable round,
full point-artifact hash, numerical/unknown outcomes and unclassified domain
errors. Provider, serialization, numerical or infrastructure faults publish
`BASE/STOP_AC.json` atomically. The other arm finishes any in-flight batch and
stops before another request. Unknown work is never automatically replayed.
Physical rejections, population absence and declared missing capabilities are
not treated as implementation faults. Neither thresholds nor scores are changed.

Slurm/operator signals pause at a batch boundary. There is no auto-retry,
auto-submission or restored Codex recurring monitor. Exit 75 is a preserved
boundary pause; inspect its marker/reason rather than treating it as a crash.
Repair and continuation require reviewing the saved evidence and retaining
the original source/config/budget contract, or an explicitly validated migration.

## Next verification

1. Read `submission_schema1.json` and the newest query receipt before any action.
   Do not submit another A/C pair. All prior jobs are historical; the failed
   A call remains charged. Recurring monitoring remains disabled.
2. Inspect 8331608's fresh `logs/validation_runs/<new run id>` and actual pytest
   progress/errors. The parent 1967-test pass is not proof of this job's success.
3. Require the complete fresh validation, related regressions, matching/pole,
   fixed DM and fixed SM checks. Preparation must bind the active campaign base,
   `benchmarks/AC_SM200_checks/8331608`, source 9345031b..., and the new manifest
   25f9b8b3.... Then exact parent ledger/checkpoint migration and both actual
   next-context/startup checks must pass. `continuation_prepared.json` must bind
   this base and preparation. Only then may dependents load the credential.
4. Verify actual provider reservations/results and completed physical batches
   in the active output paths. Slurm RUNNING alone is not real API success.
5. Require actual server acceptance; offline wire round trips cannot establish
   it. Only the exact known A first-round rejection is acknowledged for resume.
   All other faults remain subject to the shared stop policy.
6. A diagnosed fault pauses further proposals using the shared marker in the
   active base. Preserve immutable records and charged budgets while repairing.

Do not repeat the local full suite without a source change. Do not call old
fixed-schedule A launchers, use old C continuation scripts, reset a failed call,
or restore the previously disabled monitor as part of this submission.

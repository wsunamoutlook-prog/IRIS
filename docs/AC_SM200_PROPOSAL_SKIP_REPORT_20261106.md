# A/C continuation after invalid proposals

**Monitoring stopped at 2026-11-07 08:59 UTC / 03:59 EST** after the user's
instruction to stop watching and let the jobs run. A8518147/C8518148 were left
unchanged; no pause, cancellation or restart was sent. The scheduled next
active-chat check was removed. No standing automation was created. The
08:51 snapshot below remains the last observed cluster state.

**Requested status check at 2026-11-07 08:51:19 UTC / 03:51 EST:** both jobs
remain running. A36 has 213/400 completed attempts, C23 has 468/1000;
cumulative totals are 12613/17468. Category coverage is 31/54 and 17/54.
C22 returned a complete prose response without JSON or 750 explicit points;
it was charged and skipped automatically, with no score or retry. The exact
response fails the current parser as expected; this is not a framing defect.
C23 supplied 750 distinct valid explicit rows and is computing normally.
No runtime change or restart was needed. Raw files and hashes are retained in
`proposal_skip_actual_C22_20261107T085159Z/`; status evidence is
`proposal_skip2_status_20261107T085125Z.json`. Best q remains A8 10.26058503819013
and C14 8.971997962391924, both with the same reference background and the
unchanged scientific identity below.

**Regular check at 2026-11-07 05:30:38 UTC / 00:30 EST:** A8518147/C8518148
continue running, eight CPUs each. A27/C17 closed successfully; current A28
has 297/400 completed attempts and C18 has 16/1000, cumulative 9497/13016.
The interval added 609/978 attempts, with 78.1%/88.6% allocation utilization.
No new stop, pause, format error or provider failure is present; both current
provider replies succeeded. C18 retained 750 distinct explicit rows plus 250
broad points. Closed best q remains A8 10.26058503819013 and C14
8.971997962391924 with the unchanged scientific identity below. Evidence:
`proposal_skip2_status_20261107T053042Z.json`. Next check due 06:00 UTC.

**Live deployment confirmed at 2026-11-07 05:00:32 UTC / 00:00 EST.**
Project/campaign `project_proposal_skip2 / proposal_skip_campaign2` is now
evaluating new points in **A8518147/C8518148**, eight CPUs each. A27 has 88/400
completed attempts (8888 cumulative), C17 has 38/1000 (12038 cumulative).
Both real provider replies returned successfully using **SM-prompt-JSON-5**;
C retained all 750 distinct explicit agent rows plus the original 250 broad
points, with zero refill. No new STOP or provider/format failure is present.
The transport mode is verified in the actual request audit records, not inferred
from Slurm RUNNING alone. Evidence: `bare_wrapper_live_transport_20261107.json`
and `proposal_skip2_status_20261107T050039Z.json`.

Validation 8517558 passed 327 tests. Migration 8518146 completed successfully,
fully verifying both source and copied ledgers, exact SQLite boundaries and
next contexts. It preserved A26/C16, 8800/12000 completed attempts and every
charged call; no historical proposal was replayed. All receipts and old/new
contracts are archived under `bare_wrapper_cluster_evidence_20261107/`.
The earlier complete 1976-test scientific validation is still explicitly reused
with source/input/environment/evidence verification, not reported as a fresh run.
Current closed best q: A8=10.26058503819013, C14=8.971997962391924.
Full candidates and scientific identity are saved in
`closed_best_A8_C14_20261107.json`. Active-chat monitoring continues every
30 minutes (next due 05:30 UTC); no standing automation was created.

At **04:04 UTC on November 7**, the independent wrapper extension passed all
**327 fresh cluster tests** in job 8517558. Project `project_proposal_skip2` and
campaign `proposal_skip_campaign2` are frozen under manifest
`307b14033382ed07e8b9bfede2cc40ae4dd6c83903e9b624cff782622d76d677`.
Migration 8518146 and searches A8518147/C8518148 are queued. The old arms
8491485/8491486 received graceful round-boundary pause signals only after these
checks passed; they are finishing A26/C16. The migration waits for both complete
boundaries, preserves every charged call and point, and never replays C15.
Immutable work result files are hard-linked into independent output directories;
mutable journals, contracts and SQLite checkpoints are separately copied.
Both source and target ledgers are fully verified. Actual-history wire checks
reuse that verified ledger, and live startup verifies it again. No repeated
preflight ledger loads or additional physics computations are introduced.
Evidence: `bare_wrapper_boundary_switch_20261107.json` and
`bare_wrapper_cluster_evidence_20261107/project/`.

Update at **2026-11-07 03:55 UTC (November 6, 22:55 EST)**: both arms continue.
A25 has 370/400 returned attempts, 8370 cumulative; C16 has 638/1000, 11638
cumulative. Closed A best remains q=10.26058503819013. C14 improved the closed
C best from 8.880984557248667 to **8.971997962391924** (reward 8.646997962391925).
The current evaluator/dataset/tier below remain unchanged. C15 was charged and
automatically skipped for a format error. Its complete bare JSON was prefixed
with two empty XML-style tags. Offline inspection found 750 distinct points
passing the unchanged native validators after removing only that prefix.

The local framing extension now accepts one complete unfenced object surrounded
by incidental text, with strict duplicate-key, number, schema and native
validation retained. Multiple objects, incomplete fences and ambiguous payloads
are still rejected. The exact unmodified C15 response passes offline replay;
no values or missing points are repaired. 319 related tests plus 8 continuation
tests pass. An isolated project_proposal_skip2 is being staged for cluster
validation while the current A/C search continues. No historical call will be
refunded or replayed during the planned round-boundary switch.

Live confirmation at **2026-11-06 22:25 EST / November 7 03:25 UTC**:
**A8491485 and C8491486 RUNNING**, eight CPUs each. Offline recovery 8491484
passed. A has 23 closed rounds, is evaluating A24, and has completed 7824
parameter attempts (1424 new since the parent). C has 13 closed rounds and
11000 completed attempts, including all 1000 points of C14 (2000 new).
Both current provider replies succeeded. No shared stop exists. The A22
native scalar/vector-pole endpoint rejection was charged and automatically
skipped; A23 then completed 391 scored / 9 unsupported points and A24 began.
This directly confirms the new continuation policy on real cluster work.
Closed best q values remain A8 10.26058503819013 and C6 8.880984557248667.
Current monitoring is active in this chat, with the next regular check due
03:55 UTC. No standing automation was created.

Earlier preparation snapshot:

At 2026-11-06 20:40 EST, offline preflight recovery 8491484 is running on
node2326 with a two-hour allocation. Preparation 8483001 passed **303 fresh
cluster tests, 0 failed, 0 skipped**, then completed both historical clones,
but its shortened one-hour allocation expired during subsequent preflight.
No new provider or point work was reserved. The replacement verifies both
complete clone receipts and runs the unchanged frozen preflight functions in
parallel. Original unstarted A/C jobs were canceled; replacement A8491485 and
C8491486 depend on successful recovery. Live computation is not yet claimed
by this snapshot. Cluster test, readiness, validation-origin and manifest
artifacts have been retrieved with byte hashes under
`benchmarks/AC_SM200_20261103/proposal_skip_cluster_evidence_20261106/`.

The user authorized tolerating minor output errors and resuming both arms while
preserving physics. The active driver now records a known returned, unscored
invalid proposal, retains its charged call, supplies diagnostic feedback and
advances. It no longer stops both arms for that condition. The C context pause
and provider format-error callback have also been removed for this deployment.
Known output truncation, an empty completed reply or multiple final text blocks
are rejected proposals rather than unknown transport outcomes. The original
200-call budgets still bound repeated failures.

One complete JSON code block may have incidental surrounding prose/XML. No
surrounding text is executed; multiple payloads remain ambiguous and rejected.
No numbers, point counts, schema fields or physics constraints are repaired or
relaxed. The exact archived C12 reply now decodes losslessly to 750 distinct
points and passes the original native schema, bounds and structural validators
in an offline replay. No provider or physical scoring calls were made by that
replay. Historical C12 remains charged and unscored; continuation starts at C13.

Final local regression: **303 passed, 0 failed, 0 skipped**. It covers repeated
invalid replies followed by valid evaluation, native bounds rejection without
scoring, cross-arm independence, budget preservation, resume without duplicate
work, numerical-result continuation and unchanged-physics validation reuse.
The final frozen run supersedes retained preliminary runs. The cluster has
independently passed the same operational regression before either live arm starts.

The prior complete **1976-test** scientific validation and matching/pole/fixed
forward/SM controls are explicitly reused only after checking source, input,
environment and evidence hashes. This is not reported as a fresh execution of
those physics tests. New preparation records include physics_validation_origin.
Unknown provider outcomes, infrastructure failures and artifact corruption
remain stopping conditions. Existing unscored numerical failures still skip.

Deployment: project_proposal_skip1 / proposal_skip_campaign1 under
/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103.
Parent: project_numerical_skip1 / numerical_skip_campaign1, unchanged.
The closed parent contains A19/C12 charged proposals, A6400/C9000 point attempts,
and no unfinished reservations. The new run retains its history/checkpoint and
starts A20/C13. No failed attempt is refunded or repeated. Eight CPUs per arm,
54-category coverage, A DE400 and C 750+250 remain unchanged.

Manifest SHA-256:
0a6c2f20b1468b3f7d0b99351e7b0371907a1f808810fc60deae5566aa22feb1.
Scientific source:
d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3.
Evaluator: deterministic-evaluator-0.30.1. Dataset:
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e.
Inference tier: approximate_recast; global_pvalue=null.

Evidence is in benchmarks/AC_SM200_20261103: proposal_skip_parent_boundary_20261106.json,
proposal_skip_actual_C12_20261106/, proposal_skip_actual_replay_20261106.json,
proposal_skip_related_frozen_20261106.xml, proposal_skip_plan_20261106.json,
submission_proposal_skip1.json and timestamped proposal_skip1_status snapshots.

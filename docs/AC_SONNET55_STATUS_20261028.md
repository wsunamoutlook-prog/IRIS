# Sonnet 5.5 A/C deployment record — 2026-10-28

## User-selected experiment

Provider: official Anthropic Messages, exact `claude-sonnet-5-5`. The existing authorized Claude credential passed a read-only model lookup. No OpenAI credential is used or changed.

| Arm | Structures/proposals | Parameter attempts per proposal | Total parameter cap | Proposal-call cap | CPUs | Slurm time |
|---|---:|---:|---:|---:|---:|---:|
| A | 100 | 100: agent seed + DE | 10,000 | 100 | 8 | 72 h |
| C | 100 | 1000: 750 explicit agent points + 250 broad points | 100,000 | 100 | 8 | 72 h |

The matched structural schedule, degrees, pole slots and scientific inputs remain fixed across arms. C has ten times A's physical budget, and different memory/optimization; this is not an equal-budget superiority claim. Each batch receives feedback only after all its points finish. No numerical point is manufactured by interpolation. No DE runs inside C. Both start with empty arm-local search memory. Shared background-null initialization is not a historical signal seed.

## Implementation and tests

Only the unified C envelope/parser/dispatch changed in core source: `joint_policy.py`, `three_spin_policy.py`, `joint_search.py`. Other source files, including all physics, detector, background, nuclear and unitarity code, match the pre-change snapshot. The old OpenAI deployment is retained separately.

The cluster defaults to 1024 file descriptors. A 1000-point queued dispatch could exhaust that limit and include excessive queue time in worker timeouts. C therefore dispatches ten fixed chunks of 100 through the same worker pool, without changing points, budgets, order labels or feedback timing.

The Sonnet adapter uses lossless compact row overrides, bounded streaming, exact-model checks and private credential parsing. It retains final text/usage, discards thinking, requires explicit stream completion and makes no hidden retries. Known malformed/truncated proposals consume their slot but score no points. Unknown transport outcomes stop dispatch for inspection. Numerical and missing-response failures remain distinct from physical rejection.

Focused final protocol tests: **16 passed**, including a 750-point, 52-direction expanded proposal through the real graph, exact 1000-point accounting, ten dispatch chunks, and resume without duplicate reservations. Streaming/HTTP error sanitization tests also passed. These use mock physics/provider replies and do not measure live search quality.

Full source validation passed: **1757 tests**, zero failed/skipped, in 865.77 seconds. Validated source: `a12be98b3ad331a21a8f2e4e2175f4aaacbb5f183385ef6d2d6419f06e7e66ba`. This does not upgrade the experimental inference tier or validate live-provider search quality.

Three local fixed numerical controls passed, one per spin, including nonzero reference signal counts and partial waves. These are numerical deployment controls, not search discoveries or independent experimental validation. The same frozen experiment hash was retained.

The code archive SHA-256 was checked after upload: `a0fabae9f1c274e264df2bd4d7cfa3861814589d1c13adb54196886bb0673f9a`. Linux preparation job **8044670** completed successfully in 5m23s with 8 CPUs: 3446-file manifest verified, **77 protocol tests passed**, current-source matching/pole checks passed, and all three fixed numerical controls agreed with local values at the declared tolerance. The experiment hash was unchanged. Preparation sent zero generation requests.

## Live submission

Official model lookup passed again before submission. At 2026-10-28 03:39:43 EDT the following jobs started:

| Arm | Slurm job | Allocation | Limits |
|---|---:|---|---|
| A | 8044783 | 8 CPUs, 32 GB | 72 h; 100 proposal calls; 10,000 parameter attempts |
| C | 8044784 | 8 CPUs, 32 GB | 72 h; 100 proposal calls; 100,000 parameter attempts |

Both startup manifests passed. The initial status snapshot contained zero completed proposals and no best score; subsequent progress must be read from the live journals. This submission is not evidence that 100 structures completed. Credential contents are absent from the saved submission/configuration records.

Local deployment evidence: `benchmarks/AC_sonnet55_20261028/cluster_evidence/` (submission record, preparation receipt, 77-test XML, and shared structural schedule).

## Live startup issue and transport continuation

Live startup exposed failures not reproduced by the mocks: A's first four responses reached its 8192-token output ceiling; C's first two responses failed compact validation. The original adapter did not retain the detailed compact parsing exception or final wire text, so their exact C formatting defects cannot be reconstructed from those saved receipts. No physics scores were produced by those six proposals, and all six calls remain charged against the original budgets. C's third response **passed** and entered its full 1000-point physical batch.

A paused at a round boundary (Slurm exit 75 is the explicit pause code). C was asked to pause after its current valid batch; it is not killed mid-computation. The repair raises A's output cap to 32768, clarifies that A emits exactly one DE seed and C emits 750 explicit rows, preserves final JSON text and detailed bounded format diagnostics, and requests a boundary pause on another transport-format failure. It does not alter physical or numerical rejection rules.

Local repair tests: 7 passed, plus the explicit checkpoint-fork test passed. One earlier sandboxed attempt had two IPC PermissionError failures; both passed when subprocess IPC was permitted. The fork test preserves the old contract/journal, copies memory and SQLite state, and continues without repeating paid reservations or resetting point budgets. Core source remains `a12be98b3ad331a21a8f2e4e2175f4aaacbb5f183385ef6d2d6419f06e7e66ba`.

Isolated repair project: `/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/project_transport2`. Linux transport-only verification job: **8045122**. Continuations will use `run_A_transport2` and `run_C_transport2`; C's continuation must depend on the original C job ending at its saved boundary. No old result or paid-call record is overwritten.

The Linux repair verification passed: 3450 manifest files checked and 6 targeted tests passed (the two unchanged large dispatch/runner tests had already passed in the 77-test gate). Continuations were submitted as **A 8045138** and **C 8045139**. A is running; C's continuation is queued with `afterany:8044784` and additionally requires a clean saved boundary before copying the checkpoint. The original C job 8044784 continues its already accepted third batch.

Latest checked live evidence: A's continuation preserved four prior paid reservations, received a valid fifth Sonnet response (919 reported output tokens), and reserved its first 25 DE attempts. C has three completed provider calls; its third batch's saved population contains exactly **750 agent + 250 broad = 1000 points**, with 400 point attempts reserved and 320 completed in the snapshot. These are partial progress counts, not a completed-round score. No best q is reported from this snapshot.

For subsequent status reads, use `run_A_transport2` for A. Use `run_C` until `run_C_transport2` is created, then use the continuation. Do not add the parent and copied child counters: the child already includes every parent reservation. The total cap remains 100 provider calls per arm, A 10,000 parameter attempts and C 100,000 attempts.

Frozen experiment hash: `7f11b13224cc5bf3ecaf10aefcf061907175d12c866d30bd46cc19b5afaab792`.

Outputs remain `approximate_recast`, `global_pvalue=null`. Report q_bins and q_aux separately and compare cumulative best q versus actual attempted/scored points and elapsed time.

Remote base: `/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028`.

Submission helper after all gates: `cluster/submit_ac_sonnet_20261028.py`. Status reader: `cluster/ac100_status_20261028.py` with the Sonnet remote base. These read/write only the new run and retain immutable configuration/checkpoint identities.

## Status verified 2026-10-28 15:16 EDT

Read-only SSH query after reconnect; no jobs were restarted or settings changed. The user's Slurm queue was empty.

| Arm | Slurm outcome | Recorded proposals | Proposals entering physics | Parameter attempts | Scored points | Best q |
|---|---|---:|---:|---:|---:|---:|
| A | 8045138 completed, 8h30m12s | 100 | 93 | 9300 | 5372 | 9.562245552961713 |
| C | 8045139 paused with explicit exit 75 | 4 | 1 | 1000 | 915 | 8.227787457346722 |

A used all 100 provider calls. Rounds 1–4 were initial output truncations; 29, 46 and 47 failed memory-hash validation. The 9300 evaluated points comprised 5372 scored, 3779 unsupported-physics and 149 numerical-unresolved outcomes. Unsupported/numerical outcomes are not physical exclusions. Counts refer to proposals, not distinct physical theories.

C's original job 8044784 completed its third 1000-point batch and paused after 1h01m32s. Its continuation retained that work, then stopped after proposal 4: the final JSON contained **900 override rows instead of the required 750**. The response ended normally (`end_turn`, 36542 output tokens), so this was a row-count violation, not token truncation, wall-time expiry or a physical rejection. Proposal 4 contributed zero physics points. C has consumed four provider calls in total; its third batch contains 915 scored and 85 unsupported points. The saved pause file's generic `allocation_soft_limit` reason is less specific than the actual format-failure receipt; do not report this as a Slurm time limit.

A's winner is round 58: complex scalar transition, endothermic, single `s0_V` contact direction with degree-one t dressing, mass 2486.472263914683 GeV and delta +168.7185865677746 keV. q_bins=7.865673996511185, q_aux=1.6965715564505874; the science-sample contribution alone is 7.082480499009981. Reward is 9.262245552961712. The fitted hard-gate norm is 1.5459418155434534e-6 below 0.5 in the declared minimal-nucleon tree channels and sampled energy domain; this is not a full S-matrix or continuous-energy certificate. Use `best_q.card` for the optimized coefficients: the round's top-level `selected` field contains the initial proposal, not the DE optimum.

C's only valid batch is round 3: spin-1 elastic, single `s1_H20` contact direction, best mass 168.51071116987976 GeV; q_bins=6.848602847596076 and q_aux=1.3791846097504603. Comparing A's 93 valid proposals to C's one does not measure relative search quality. No global significance is calibrated; inference remains approximate_recast, global_pvalue=null.

Local snapshot: `benchmarks/AC_sonnet55_20261028/status_20261028_1516/` contains A's completed summary/winner, C's completed batch and the row-count failure receipt. C requires an output-count repair before continuing under its existing budget; this status query did not perform that repair or resubmit.

## C transport3 repair and continuation (2026-10-28)

Goal and boundaries were recorded before implementation in
`docs/C_SONNET_COUNT_REPAIR_20261028.md`. The C wire now has 15 mandatory named
blocks, each with 50 mandatory named row slots. Missing/extra blocks or slots,
duplicate JSON keys and legacy unconstrained row arrays are rejected. Ordered
flattening preserves all explicitly proposed values and feeds the original
decoder/physics validators. No row is truncated, interpolated or replaced by DE.
Round and memory hash are bound to the request schema.

An isolated known format failure is recorded, consumes its proposal slot and
advances with feedback. Three consecutive transport-format failures pause with
their own reason; a successful decode resets that counter. Unknown transport
outcomes still stop without automatic retry. No physics or unitarity rule changed.

Local verification: **10 passed in 48.54 s**. Linux verification job **8064493**:
**10 passed in 86.49 s**, 3454 deployment files checked, zero generation requests.
Tests include lossless 750-point decoding, reordered keys, malformed counts,
invalid indices, stale metadata, continuation after one bad reply, consecutive
failure handling, the actual 1000-point graph and chained checkpoint preservation.
The real historical 900-row response was replayed and rejected without scoring.
Core source is unchanged at
`a12be98b3ad331a21a8f2e4e2175f4aaacbb5f183385ef6d2d6419f06e7e66ba`;
the earlier 1757-test full validation still matches those exact physics sources.

Separate deployed source: `project_transport3`. Separate output:
`run_C_transport3`, cloned from the clean `run_C_transport2` boundary. Migration
verified **four existing provider reservations and 1000 parameter attempts**,
retained work/memory/SQLite and the prior transport2 migration records, and changed
only the declared transport driver identities. Total C budget remains 100 calls
and 100000 possible attempts; 96 call slots remained at continuation. A is not
resubmitted or edited.

C continuation **8064544** started at **15:34:46 EDT**, with 8 CPUs, 32 GB and
72-hour wall limit. Its model remains `claude-sonnet-5-5`, output cap 65536.
The first new live proposal is round 5; submission/startup alone does not verify
its live format acceptance. The completed best C score at this boundary remains
q=8.227787457346722. All results remain approximate_recast, global_pvalue=null.

Evidence: `benchmarks/AC_sonnet55_20261028/transport3_local_tests.{log,xml}` and
`benchmarks/AC_sonnet55_20261028/transport3_evidence/` (Linux tests/preparation,
submission and preserved budgets, historical wire replay, static schema audit).

## Live grammar rejection and transport4 correction

Transport3 job 8064544 reached proposal 5 but the provider rejected the schema
with HTTP400 `invalid_request_error`: "The compiled grammar is too large, which
would cause performance issues." No new parameter points were produced. This
was a known server rejection, not an unknown transport outcome or a physics
failure. Proposal slot 5 is retained as consumed; its complete failure record is
saved in `transport3_evidence/0005_schema_rejection.json`. The original 1000
attempts and q=8.227787457346722 remain unchanged. This is why passing local JSON
tests alone was not reported as verified live acceptance.

Transport4 uses **5 x 5 x 5 x 6** required leaves, at most six keys per object,
instead of the much wider 15-by-50 object grammar. Each leaf is the same explicit
numeric override array; there are still exactly 750 agent points. No physical
point is synthesized or dropped. The raw JSON schema is 3531 bytes. This reduces
grammar complexity but live provider acceptance still requires observation.

A narrowly guarded recovery helper permits only this diagnosed, completed HTTP400
schema failure. It copies the closed run, retains all five failed/successful call
reservations and 1000 attempts, and appends a new checkpoint via LangGraph's
public `update_state` API to start round 6. The old memory and result records are
unchanged; unknown outcomes and unresolved ledger work cannot take this path.
The remaining call count is 95, under the original 100-call total.

Final local tests: **11 passed in 47.98 s**. Linux job **8064634**: **11 passed
in 99.17 s**, 3457 manifest files verified, no generation requests. The first
recovery-test attempt exposed a test-fixture provider-identity mismatch; it was
corrected to resume with the same provider identity, and both the focused recovery
test and final full protocol tests passed. Physics source and all existing
full-validation hashes are unchanged. New source/output names are
`project_transport4` / `run_C_transport4`; transport2/3 evidence and A remain intact.

Transport4 continuation job **8064722** started at **15:48:16 EDT**, 8 CPUs,
32 GB, 72 hours. Its migration receipt verifies `next_round=6`, five preserved
provider reservations and 1000 preserved attempts. At this startup checkpoint,
live acceptance of the new grammar is still pending; this job ID supersedes the
blocked transport3 job for future status queries. Submission and Linux test
records are in `benchmarks/AC_sonnet55_20261028/transport4_evidence/`.

## Transport5: final bounded-block protocol

The provider rejected transport4's fully expanded 750-leaf grammar too, with
the same known HTTP400 at round 6. It generated no new parameter points and its
reservation remains in the ledger. Do not report either expanded grammar as
supported by the live provider.

The final transport represents 30 mandatory blocks (5 outer keys x 6 inner
keys). Each contains 25 explicit override rows. The provider schema enforces
block structure and numeric types; **local validation enforces exactly 25 rows
per block and 750 rows overall**. It is deliberately not claimed that the API
enforces array length. All original parameter/physics validators remain in
force. No oversized output is silently truncated and no missing point is filled
in by interpolation or an extra generator. Known isolated format errors enter
feedback and advance; three consecutive format errors pause for investigation.

Local protocol verification: **11 passed in 45.88 s**. Linux verification job
**8065198**: **11 passed in 96.03 s**, 3460 deployment files checked, zero provider
generation calls. Physics source, data, backgrounds, unitarity and original
point/call ceilings are unchanged. New deployment/output are `project_transport5`
and `run_C_transport5`; source/output revisions 2--4 remain preserved.

The continuation preserves six provider reservations and the same original 1000
parameter attempts, resumes at round 7, and retains 94 of the original 100
proposal slots. The two known server schema rejections were not retried or
removed from history. Tests and the sixth-round rejection record are saved in
`benchmarks/AC_sonnet55_20261028/transport5_evidence/`.

### Live acceptance verified

Final C job **8065271** started at **16:00:15 EDT** (8 CPUs, 32 GB, 72 h).
Round **7** completed a real `claude-sonnet-5-5` response at approximately
16:03 EDT: **30 blocks, all exactly 25 rows, 750 explicit agent points**.
Receipt: `format_error=null`, `known_output_failure=null`, consecutive format
failures reset to zero; reported usage 142403 input and 23770 output tokens.
The saved initial population contains exactly **750 agent + 250 broad = 1000**
points and passed graph proposal validation. This is live provider/integration
evidence, not just a mock test or successful job submission.

The following snapshot had seven completed provider reservations, 1100 parameter
attempts reserved and 1033 completed, including the original 1000; 33 new attempts
had returned and the batch was still running. These counts do not imply every
point passed physics or received a score. The last completed best q remains
8.227787457346722 until a new completed round is reported. No comparison of search
quality is claimed from this interface repair. The exact final wire, receipt,
population and submission records are saved in `transport5_evidence/`.

For future status, query **run_C_transport5 / Slurm 8065271**. A remains the
completed run_A_transport2. Do not sum parent/child ledgers: all old reservations
are included in the continuation. Frozen experiment hash remains
`7f11b13224cc5bf3ecaf10aefcf061907175d12c866d30bd46cc19b5afaab792`;
inference remains approximate_recast, global_pvalue=null.
# Flexible block-count continuation — 2026-10-28 16:45 EDT

User-authorized fix: 25 is now a per-block target, not an exact rejection rule.
Unequal blocks totaling 750--1500 rows are accepted at the count gate. With
oversupply, a reproducible pre-score selection retains 750 explicit agent points
and the existing 250 broad points. All supplied rows are validated; paired probe
endpoints and raw/evaluated label mappings are retained. No physics gates changed.

Local 25+1 and cluster 26 tests passed. Isolated source `project_transport6`;
continuation Slurm **8067115**, 8 CPUs / 72 hours, PENDING on **8065271**.
The parent is finishing round 9 before a safe pause. New production transport
has not yet run. Total limits remain 100 proposal calls / 100000 point attempts,
including all inherited failures and evaluated points. Completed A is untouched.

Actual round-8 raw output has 759 points: count now passes, but separate illegal
degree-zero derivative coefficients still fail. Historical results were not
rewritten or rescored. See `C_FLEXIBLE_ROW_COUNTS_REPORT_20261028.md` and
`benchmarks/AC_sonnet55_20261028/transport6_evidence/` for the regression and
continuation evidence. Best completed C q at 16:45:56 remains 8.227787457346722.


# C coordinate transport repair, 2026-10-29

## Evidence and unchanged science

The running C continuation had nine malformed proposals among the seventeen
closed new proposals at 19:11 UTC. Four put nonzero values in forbidden
degree-zero derivative slots; two returned 95 base coordinates where 97 were
required; three exceeded the existing coefficient/mass bounds. Some failed
rows contain further problems after their first reported failure. These are
transport errors, not physical exclusions. The raw requests/responses remain
immutable on the cluster. Six representative cases are also saved locally in
`benchmarks/novel_theory_20261029/named_coordinate_evidence.tar.gz` and audited
in `named_coordinate_evidence_audit.json`.

The old guide described contact coordinates only, and appeared only when
support was forced. The provider now receives a named base point, complete
coordinate maps for every displayed frontier entry, explicit pole offsets,
fixed-zero slots and bounds read from the existing schemas. The adapter maps
names to the SAME flat coordinate vector without changing any value. Numeric
row overrides, structural novelty, relationship references, deduplication and
labelled uniform refill keep their prior meanings. Invalid rows still reject
the proposal; no clipping, missing-value filling or derivative-order changes.

The guide is included before bounded memory selection, then moved into the
outbound wire instructions. It is not appended after the context is already
full. This prevents a new guide from causing an oversized request. Full latest
bin diagnostics remain mandatory; existing bounded historical-memory selection
accounts for the guide. The old matched A/C transport is unchanged.

Scientific source fingerprint remains
`714ad665ebb34b772b5d880a785fa7a4904cb81835532f3dc30c30a987e9fb2f`.
The cluster driver/transport hashes change explicitly in the continuation
contract and deployment manifest. Evaluator `deterministic-evaluator-0.28.1`,
dataset/background/kernel and unitarity are unchanged. Inference remains
`approximate_recast`, `global_pvalue=null`.

## Verification

Initial sandboxed local regression: 54 passed, three failed because process
workers hit `PermissionError` before scoring. The exact suite with required
process permissions then passed all 57 tests. After adding context-capacity
accounting, the related suite passed **58 tests**; the final named-coordinate
subset passed **20 tests** after the final wording clarification. These counts
overlap. Artifacts: `named_coordinate_tests.xml`,
`named_coordinate_tests_unsandboxed.xml`, `named_coordinate_final_tests.xml`,
`named_coordinate_final_prompt_tests.xml` in the benchmark directory.

Checks cover all three spins and C/P/CP, large mixed-degree supports, exact
round trips, unchanged invalid-point rejection, relationship labels, no fabricated
agent points, context budgeting, real provider payloads using an offline transport,
and history/ledger-preserving migration and resume. Six historical invalid
proposals remain invalid; no old outcome was rewritten. These tests do not
establish future real-model compliance or learning quality.

## Safe pause and continuation

USR1 requested a pause after the current complete batch. Job **8090361**
finished round 42 and exited with the driver's documented status 75;
Slurm labels this `FAILED`, but `boundary_pause.json` records
`paused_at_round_boundary`, reason `scheduler_signal`. This is a deliberate
maintenance pause, not a numerical or physical crash.

At 19:26 UTC the parent has **42 consumed provider calls**, **19 complete
1000-point batches**, and **19000 reserved/completed points**. Provider,
point, physics and profile ledger reservation/completion counts agree.
Best q remains **8.868772853908467**, paired reward **8.368772853908467**,
round 36 (spin 1, exothermic contact plus scalar pole). The highest reward
remains the round-18 candidate's **8.43002799315891**, paired q
**8.78002799315891**. No new scientific fit is claimed by this repair.

The first isolated staging (`project_namedcoords1`, validation 8101216 and
pending search 8101217) was superseded before a paid continuation started,
to include the explicit context-capacity protection. Both jobs were cancelled;
partial logs and staging files are retained. This cancellation was caused by
the additional transport fix, not low CPU or a quiet but progressing test.

The final isolated staging is `project_namedcoords2`, with intended output
`run_C_namedcoords2`. The verified submission receipt is authoritative for
its job IDs. It requires complete validation, targeted workflow/transport
tests, matching inventory, pole controls, unchanged fixed-forward controls,
then a closed-checkpoint migration and actual-memory offline payload check.
Only a successful preparation permits a single real continuation.

Original caps remain 100 calls and 100000 points, including all failures:
58 call slots remain, so at most 58 further 1000-point batches (58000 points)
can be attempted within this call budget. The old 19000 points and 42 calls are
not reset. Each job uses 8 CPUs; continuation limit is 72 hours. A is untouched.

Verified 19:35 UTC: final preparation **8101578** is running on node1806,
with eight validation workers started; C **8101579** is pending on successful
preparation. Current deployment validation is not yet reported as passed.
Receipt: `benchmarks/novel_theory_20261029/namedcoords2_submission.json`.

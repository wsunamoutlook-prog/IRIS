# A7 JSON framing repair and SM200 continuation

Verified at **2026-11-05 05:06:52 UTC (00:06 EST)**: preparation 8376546
completed successfully (exit 0). Both live jobs are running, and real external
Claude Sonnet 5.5 calls A8/C5 have returned successfully. A8 has completed
93/400 DE attempts; C5 has completed 7/1000 parameter attempts. Both batches
are still open. No new provider/format failure or campaign stop marker was
observed. This verification uses provider results and the charged work journal,
not merely Slurm status or offline startup messages.

## Fault and repair

A7 returned one complete JSON Markdown code block. Its enclosed object passed
the original strict schema, theory and parameter validation in an offline replay.
The old transport rejected the first backtick before parsing the proposal.
C completed round 4 and paused under the shared campaign fault policy.

The prompt-JSON adapter now accepts either bare JSON or a single complete
`json` code block, then applies the unchanged strict parser and native checks.
It does not remove surrounding prose, combine blocks, repair JSON, fill missing
values or relax theory/parameter validation. C still requires 750 explicit,
distinct valid agent points and adds only the original 250 exploration points.

The migration acknowledges only the archived A7 incident, bound to the original
context, response, round, provider result, contract and complete ledger hashes.
A7 remains charged and unscored. Its response is not replayed as new work.
Unknown/new failures retain the shared pause behavior.

## Verification

- Local related suite: 211 passed, zero failures/errors/skips. The earlier
  sandbox attempt (209 passes and two process-creation PermissionErrors) remains
  archived; the full suite was rerun successfully with process creation allowed.
- New cluster full validation: 1976 passed, zero failed/skipped, coverage complete.
  The parallel phase contains 1600 tests and the internal-pool phase 376 tests;
  these constitute the 1976 total.
- New cluster related suite: 211 passed, zero failures/errors/skips. This overlaps
  other validation and is not added to the full-suite test count.
- Fresh matching, pole, fixed-forward DM comparison and SM-profile controls all
  passed for the exact deployed scientific source.
- The preserved A7 response passes the repaired production transport and original
  native validators offline, with zero provider calls and zero physical scoring.
- Full parent and copied WorkLedger result verification preserves the charged
  work, immutable round histories and closed checkpoint state.
- Actual-history startup checks passed at A8/C5 without consuming any API or
  physical work. The A request contained 154226 bytes; C contained 129625 bytes.
- The subsequent real A8/C5 calls used `SM-prompt-JSON-3`, reported
  `source=external_anthropic_messages`, `transport_attempted=true` and
  `response_received=true`, with null provider/format errors. C supplied exactly
  750 distinct valid agent rows; refill and fabricated-agent-point counts are zero.

Validation run:
`project_fence1/logs/validation_runs/20261105T040728Z_1303e1f9`.
Fresh controls: `project_fence1/benchmarks/AC_SM200_checks/8376546/`.
Full-suite wall time: 1783.693 seconds. Unsupported official reproduction and
other pre-existing inference limitations remain explicit in the validation report.

## Deployment and inherited budget

Remote base: `/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103`.
New project/campaign: `project_fence1` / `fence_campaign1`.
Parent: `project_validation1` / `validation_campaign1`.
Authoritative submission: `benchmarks/AC_SM200_20261103/submission_fence1.json`.

| Job | ID | Allocation |
| --- | --- | --- |
| Validation and preparation | 8376546 | 8 CPUs |
| A continuation | 8376547 | 8 CPUs, 72 hours, afterok:8376546 |
| C continuation | 8376548 | 8 CPUs, 72 hours, afterok:8376546 |

At migration A retains 7 charged proposals, 4 closed DM batches and 1600 DE
attempts, leaving 193 of its original 200 proposal slots. C retains 4 charged
proposals, 2 closed DM batches and 2000 point attempts, leaving 196 slots.
The next rounds are A8/C5. A retains 400 DE attempts per DM batch. The old jobs
remain stopped; no duplicate run or recurring monitoring was created.

The preparation job finished after 00:53:57. A8376547 and C8376548 started at
approximately 05:01:39 UTC on node1918 and node1928 respectively, each with 8
CPUs. At the latest snapshot, A has 8 charged/completed provider calls and 1693
completed DE attempts (1700 reserved); C has 5 charged/completed provider calls
and 2007 completed point attempts (2100 reserved). The inherited closed batch
counts remain A4/C2 until the active batches finish. Remaining proposal slots
are A192/C195. All earlier failures and work remain charged.

## Scientific identity and evidence

Scientific source (unchanged):
`d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`.
Evaluator: `deterministic-evaluator-0.30.1`.
Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Inference tier: `approximate_recast`; `global_pvalue=null`.
Deployment manifest (4249 verified files):
`ba5e24db948193586f37e3f886b0304655622f0d1ba5724fc5828a9d385fd2ae`.
Experimental inputs, background, response, unitarity and other physical thresholds
are unchanged.

Evidence under `benchmarks/AC_SM200_20261103/` includes
`a7_json_fence_offline_repair_20261105.json`,
`a7_fence_migration_replay_20261105.json`,
`json_fence_related_final_20261105.xml`,
`json_fence_local_permissions_20261105.json`,
`submission_fence1.json` and timestamped `fence1_status_*.json` snapshots.
Successful preparation, migration, full validation and physical-control receipts
were copied byte-for-byte, hashed and indexed in
`fence1_receipts_20261105T050226Z/`. First real resumed calls are documented in
`fence1_live_api_20261105T050646Z.json`; first confirmed physical progress in both
arms is `fence1_status_20261105T050653Z.json`.

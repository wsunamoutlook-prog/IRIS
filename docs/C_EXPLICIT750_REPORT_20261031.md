# C: 750 explicitly supplied LLM parameter points

User request: the LLM itself should select the 750 non-exploration points. The previous novelty C contract allowed short responses and labelled coordinator uniform refill. This opt-in continuation removes that refill permission.

## Behavior

- For each accepted structure the LLM must explicitly supply 750 distinct valid parameter points, through the existing named-base plus flat sparse-row format. Each retained point is decoded from the response; no generated grid, interpolation, executable model code or fabricated LLM provenance.
- Exactly 250 additional broad-exploration points retain the existing seeded sampler. There is no DE or within-batch score feedback in C. Future proposals can use this C run's existing results and complete diagnostic feedback.
- Harmless oversupply up to the existing 1500-row ceiling is validated in full, deduplicated, and sampled down to 750 supplied points before any physics score. No extra parameter attempts are created.
- Both transport and graph validation enforce the strict requirement. Insufficient unique points, truncation or invalid proposals are charged and recorded. The strict driver pauses before another provider reservation, including across restart, instead of silently substituting random points or repeatedly consuming calls.
- Existing parameter bounds, forced structure exploration, physical gates, experimental inputs and evaluator version remain unchanged. Legacy C and A behavior retain their old policy unless this opt-in is selected. This does not establish that LLM-chosen points improve q.

## Validation

Final local run: **164 passed** in `benchmarks/C_explicit750_20261031/related_final.xml`; 31 new explicit-point tests plus legacy transport, coordinates, feedback, context, continuation, novelty, A400 and shared A/C regressions. Counts are from one run and are not added to earlier overlapping runs.

Coverage includes scalar/fermion/vector, contacts/poles/mixed structures, underflow/duplicates/oversupply, immutable supplied values, illegal degree-zero derivatives and bounds, output truncation, graph-level rejection, charged failure without retry, exact 750 agent plus 250 broad provenance, preserved historical journal and exhausted-budget refusal. Earlier failing runs remain on disk: fixture errors were corrected; the old parallel test required process permission and passed on rerun outside the restrictive process sandbox. No physical tolerance or production rejection rule was relaxed.

The flat response schema and 65536-token output ceiling are unchanged. Local responses are mocks: **zero real API calls and zero physical fits** in these regression checks. Real strict-response compliance remains to be verified after deployment gates.

## Deployment and scientific scope

Parent: `project_context1`, `run_C_context1`, Slurm `8118704`. Original source `0d26ac0760ecc2e25725ed6b5aed26ca00885099315ad312dc487e936572a22c`. Original C remains running during validation; A is untouched. Only `src/dm_discovery/joint_policy.py` changes within `src`, with exact before/after hashes and unchanged remaining scientific source checked at staging and migration. Only the listed driver/test/deployment files are overlaid; unrelated local A changes are not copied.

Target: `project_explicit750_20261031`, `run_C_explicit750_20261031`. Fresh complete validation, relevant regressions, matching/pole/fixed-forward checks precede the parent boundary signal. The current complete checkpoint and full WorkLedger result hashes must verify before the sole dependent continuation can run. Actual historical context is tested offline before a real request. Old records are preserved.

Budget: the original **100 provider proposals / 100000 point attempts**, including all previous failed calls. No refund, budget reset, new campaign, A restart or automatic monitoring. If the original budget is exhausted first, no strict continuation is started. An undersupplied strict response pauses after charging that one call; it does not trigger another paid call.

Evaluator: `deterministic-evaluator-0.28.2`; dataset hash `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`; inference tier `approximate_recast`, `global_pvalue=null`. q/reward from historical results are not rewritten or claimed as an effect of this policy.

Deployment receipt and fresh validation status are recorded separately in `benchmarks/C_explicit750_20261031/`. No successful cluster validation or real 750-point response is claimed by the local test result.

## Verified submission at 2026-10-31T23:27:37.089166+00:00

Preparation job **8192875 RUNNING** on node2335, 8 CPUs; unique continuation **8192876 PENDING (Dependency)**, 8 CPUs/72 hours. Original C 8118704 and A400 8122007 remain RUNNING. No pause signal has been sent by this client; the preparation job can send it only after all fresh checks succeed. New source hash `8951f4c25d9cf29008b4a2afc8f03331196db88337923761fd78b2c576a3c905`.

Preliminary offline check used 91 immutable closed rounds and the round-92 context: 278978 outbound bytes, 2712-byte schema, 15464-byte mock reply with 750 exact points; complete diagnostic maps preserved. Zero real API calls / zero physical fits. The final migration uses the actual later closed boundary and retained ledger, not this preliminary round number.

The full cluster validation and first real strict 750-point response are **not yet confirmed** at this handoff. Submission and dependency state are verified in `submission.json` and `submission_verified.json`. Automatic monitoring remains off.

## Boundary-wait timeout recovery (2026-10-31 23:48 EDT)

Job 8192875 passed the complete 1825-test current-source validation, 38/21/16/17/40/44/31 related checks (overlapping), and current-source matching/pole/fixed-forward checks. It then timed out after its 10800-second wait for parent 8118704. The parent remained computing round 93, which started before the pause signal, and no later provider request was observed. This was an orchestration wait timeout, not a failed test or physics crash. Original dependent 8192876 was cancelled without starting. Its traceback, the completed-gate hashes and Slurm states are preserved under `benchmarks/C_explicit750_20261031/`.

Recovery changes no validated source, sampling policy, physical input or budget. A separately deployed finalization guard rechecks the exact successful gate hashes, full 1825-test coverage, all related XML results and three physical check summaries. It requires the parent's expected FAILED/75:0 boundary exit, then runs the original remaining checkpoint migration, complete WorkLedger validation, actual context mock and startup preflight. Unexpected parent exits block continuation. It sends no additional USR1 signal and never clones an existing output. Twelve local recovery-guard tests passed.

Replacement finalization **8203037** depends on `afterany:8118704`; unique replacement C continuation **8203038** depends on successful finalization. This removes the separate 3-hour polling timeout without cancelling the active batch. Original 8192875 gates are explicitly reused after verification; they are not described as newly rerun tests. Source remains `8951f4c25d9cf29008b4a2afc8f03331196db88337923761fd78b2c576a3c905`. New files live outside the validated project in `recovery_explicit750_20261101`. Latest receipt: `recovery_submission_20261101.json`, verified by `recovery_verified_20261101.json`. Automatic monitoring remains off; no real explicit750 request is yet confirmed.

Single-query progress at 2026-10-31 23:45 EDT: A400 completed 94 physical batches / 37600 points, with proposal 97 at 328/400 points (97 charged calls). C completed 65 physical batches / 65000 points, with proposal 93 at 896/1000 (93 charged calls). A max-q pair: q=9.130731461976893/reward=8.580731461976892 (round77); its max-reward pair: reward=8.703053925033965/q=9.053053925033964 (round5). C max-q pair: q=9.697451600823115/reward=8.597451600823115 (round52); its max-reward pair: reward=8.635582651937966/q=8.885582651937966 (round61). Both best-point files and the ledger hash chains were verified. No new provider/format error since the previous snapshot; C round93 has one numerical_unresolved point, not a physical exclusion.

## One-time status at 2026-11-01 01:10 EST (06:10 UTC)

Automatic monitoring remains off. A400 job 8122007 completed normally (exit 0): 100 charged proposals, 98 closed 400-point physical batches, 39200 attempts. Proposals 38 and 58 were rejected for stale round/memory hash, so they did not create physical batches. Its max-q and max-reward candidates are unchanged.

Parent C job 8118704 closed round 93 and exited 75 at the requested boundary, as confirmed by boundary_pause.json and Slurm. All 93 provider reservations and 66000 parameter reservations are completed: 66 closed 1000-point batches. Round 93 finished with 836 scored / 163 unsupported / 1 numerical_unresolved; its best pair is q=8.695391049789805, reward=6.595391049789805. C max-q and max-reward candidates remain unchanged.

Finalizer 8203037 is running; unique continuation 8203038 is pending its success. The completed explicit_points_20261031_continuation.json at 06:02:19 UTC preserves 93 charged proposals and 66000 points, with next_round=94 and seven proposal slots left. Current source remains 8951f4c25d9cf29008b4a2afc8f03331196db88337923761fd78b2c576a3c905. Full validation and physical gate evidence were reverified; 3707 deployment files passed the manifest check. Actual round-94 context/startup preflight is not yet confirmed. The project still contains inherited round-47 preparation summaries: those are stale, not proof of new preparation success. No round-94 context exists and no real explicit750 provider call is claimed. Slurm CPU and disk-read counters increased between two samples; no new stderr was observed. No job or sampling changes were made in this check.

Evidence: benchmarks/C_explicit750_20261031/status_once_20261101T060937Z.json and finalization_status_20261101T060942Z.json. Both ledger hash chains and the best-candidate point files verified. Dataset 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e, evaluator deterministic-evaluator-0.28.2; approximate_recast, global_pvalue=null.

## One-time status at 2026-11-01 02:51 EST (07:51 UTC)

Finalizer 8203037 completed exit 0 at 07:14:20 UTC after 3:02:28. The current-source preparation now correctly binds run_C_explicit750_20261031, checks directory 8192875 and source 8951f4c25d9cf29008b4a2afc8f03331196db88337923761fd78b2c576a3c905. Full-ledger migration, actual round-94 historical-context mock and startup preflight passed; the mock supplied 750 points and made zero API or physical calls. Unique C continuation 8203038 started at 07:14:37 UTC on node1814, 8 CPUs. It remains RUNNING in startup integrity verification. Deployment manifest checked 3707 files; no new stderr. Slurm CPU increased from 26:14 to 26:26 across samples.

The newly migrated run ledger independently verifies 93 completed provider calls and 66000 completed parameter attempts / 66 closed physical batches. No real round-94 provider reservation, context or physical work exists at this snapshot. Seven authorized provider slots remain. Do not claim actual 750-point LLM compliance based on the mock. A400 remains completed: 100 calls, 98 physical batches / 39200 attempts. Both ledger chains and best-point hashes verified; max-q/max-reward pairs remain unchanged.

Evidence: status_once_20261101T075113Z.json and startup_status_20261101T075057Z.json in benchmarks/C_explicit750_20261031. The sstat warning for completed A job 8122007 reflects unavailable live step statistics, not a new job failure. No code, job or policy was changed; automatic monitoring remains off. Scientific identity remains dataset 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e, deterministic-evaluator-0.28.2, approximate_recast, global_pvalue=null.

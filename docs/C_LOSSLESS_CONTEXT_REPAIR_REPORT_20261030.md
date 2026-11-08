# C complete diagnostic context repair — 2026-10-30

**06:52 UTC monitor update:** the NEW source completed all1825 full-validation tests (1583 parallel and242 internal-pool cases), with exact coverage, zero failures/skips and unchanged source. Preparation8118703 is still RUNNING onnode1807/8CPU, currently in related regressions; fresh matching/pole/fixed-forward, full ledger verification, migration and startup checks remain required. Sole continuation8118704 is still PENDING(Dependency), and no round47 API call has been made. Budget remains46 real calls /22 closed batches /22000 attempts. Ignore the copied transition2 preparation JSON until a fresh record binds run_C_context1. Evidence: monitor_20261030T065218Z.json. No jobs, signals, API calls or physics fits were initiated by this monitor.

## Confirmed failure

Job 8113866 completed real proposal 46 and its 1000 parameter attempts before failing in the context node for round47. The mandatory context needed276763 bytes; the existing allowance is276000 within the300000-byte transport cap. No round47 request was reserved or sent. This is a representation overflow, not a physical exclusion, provider rejection, or fitting failure.

The immutable round46 batch contains879 scored /121 unsupported /0 numerical_unresolved attempts. Its paired best is q=5.593089989361488 and reward=5.1930899893614875. It contains31 explicit agent points,719 coordinator refill points and250 baseline exploration points. The refill points are not agent-selected points.

The complete campaign boundary remains46 real calls and22 complete thousand-point batches=22000 attempts. Failed past calls remain charged. The maximum remaining proposal count is54. Overall best q remains the round45 candidate q=8.888139186072067, reward=8.388139186072067, evaluated under0.28.1. The separate best reward remains round18 reward=8.43002799315891, q=8.78002799315891. Inference remains approximate_recast with global_pvalue=null.

Evidence: `benchmarks/novel_theory_20261029/monitor_20261030T055906Z_failure.json`, `round47_context_overflow_evidence.json` and the read-only reconstructed `round47_context_fixture.json`.

## Repair

The diagnostic maps were already columnar. The new opt-in C encoding retains the same flat indices, shapes, edges, numeric precision, provenance and bin contents:

- Repeated included/observed entries use a default value and explicit indexed exceptions. Every index in0..length-1 remains represented, including empty and excluded bins.
- nll entries identical to the same sample's expected array reference that array, with all differing entries explicitly preserved. This is exact equality of encoded values, not a physical approximation.
- Expected, residual and delta_q arrays remain explicit. A strict inverse restores the original provider-view hash and exact JSON representation. The existing provider-view rounding is unchanged; full-precision artifacts remain untouched.
- No scored diagnostic yet is still represented by null. An initial local regression exposed this case; it was fixed before deployment and all affected tests were rerun.

The real round47 diagnostic object shrinks from168572 to117206 compact bytes, saving51366 bytes without dropping a field/bin or altering a value. The300000 cap, transport/receipt reservations, memory selection rules, structure policy, sampling distribution and proposal/point budgets are unchanged. Historical A/B callers do not opt in.

Only `src/dm_discovery/joint_context.py` changes among scientific source files. The strict migration certificate binds its exact before/after hashes and rejects all other source changes. Evaluator0.28.2, physics caches, data, background, response and unitarity thresholds remain unchanged.

New source hash: `0d26ac0760ecc2e25725ed6b5aed26ca00885099315ad312dc487e936572a22c`.
Context file before: `140c0218a275e9b6e41b022a21eae1f1078cb52618625c36a9c940d509d37497`.
Context file after: `44e599035861a04cceb23ee5011a9fb86885786958acbf2f0909a5cc7ec37eb3`.

## Verification and deployment state

117 tests passed in the final combined local regression (`lossless_related_final.xml`). This includes25 core encoding tests, all-spin/contact/pole/mixed large-frontier outbound checks, strict boundary validation, a mock failure at the next context followed by migration/resume, and existing named-coordinate/mandatory-feedback/schema/numeric migration and campaign regressions. These are offline checks; no API calls or new physical fits were used. Earlier focused counts overlap and must not be added.

Isolated project_context1 / run_C_context1 was submitted from the closed project_transition2 / run_C_transition2 parent. Actual46-round outbound preflight passed:280736 sent bytes,2712-byte schema, all bins exactly reconstructed, errors41/39/38 preserved,750 mock points decoded,0 API/0 physics calls. Validation/preparation job8118703 and its sole dependent continuation8118704 are recorded in context1_submission.json. At06:26:32 UTC,8118703 was RUNNING onnode1807 with8CPUs and8118704 PENDING(Dependency); fresh current-source validation was still running. Required full validation, related regressions, fresh matching/pole/fixed-forward checks and full WorkLedger result hashes must all pass before continuation at47. No old C/A restart or parent pause signal is needed. Do not count the parent1800-test result as this new deployment's validation.

The exact submitted IDs and subsequent state will be recorded in context1_submission.json and the monitor records. The new representation does not guarantee model legality or improved q, and does not change the separate A/C setup audit recommendations into an authorized sampling-policy change.


## One-time status — 2026-10-31 02:20 EDT

User-requested read-only check after automatic monitoring was disabled. Job
8118704 is RUNNING on node1807, eight CPUs; its own preparation 8118703
completed successfully. The current process continued past the inherited
`prepared_not_started` summary and inherited boundary-pause marker; those
files are stale and are not the running status.

Verified journal hash-chain and champion point-file hashes: 70 provider
reservations/completions, 69 closed proposal rounds, 44 closed thousand-point
physics batches (44,000 attempts). Round 70 had 524/1000 attempts completed
(44,524 cumulative completions) at the snapshot. Since round47, round60 was
rejected for an invalid or duplicate sampling-weight key; later rounds
continued. Closed outcomes are 22,933 scored, 20,379 unsupported, and 688
numerically unresolved. Unsupported/numerical outcomes remain distinct from
physical exclusion. No job, code, budget or monitoring setting was changed.

Best q: r0052_p0576 (round 52, scalar/exothermic),
q=9.697451600823115, paired reward=8.597451600823115. Event-bin contribution
8.198563481887293, auxiliary contribution 1.4988881189357866; origin is broad,
not an explicitly agent-selected point. Best reward is a different candidate,
r0061_p0002 (round 61, scalar/exothermic, explicit agent point):
reward=8.635582651937966, paired q=8.885582651937966.

Both winning points are from the current evaluator epoch,
`deterministic-evaluator-0.28.2`, source `0d26ac0760ecc2e25725ed6b5aed26ca00885099315ad312dc487e936572a22c`,
dataset `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`; approximate_recast, global_pvalue=null.
Evidence: `benchmarks/novel_theory_20261029/c_progress_once_20261031T062057Z.json` and
`c_status_once_20261031T062017Z.json`. Automatic monitoring remains disabled.

# A/C unitarity point continuation

Update **2026-11-05 08:39 UTC**: preparation8384288 passed all 1976 full tests,
248 related tests, fresh controls, ledger/checkpoint migration and startup
preflights. Both A11 and C7 made successful real API requests. The original A10
unitarity failure was explicitly passed by the new continuation rule. A11 then
completed all 400 points and paused for a second coherent-cancellation entry
point: r0011_p0185 arises in f_grammar.candidate_audit's preliminary spin-matrix
consistency check and is stored as physics_or_profile/numerical_unresolved.
The current narrowly classified unitarity policy does not cover this stage.
Local traceback reproduction confirms the source; it is not a profile/KKT or
provider failure. The other A11 numerical point, r0011_p0259, is covered by the
existing unitarity rule. C7 is still finishing 1000 points (357 done at08:39),
and will obey the shared stop at the next boundary. No new policy/source changes
or submissions were made by this query. Full details and evidence filenames are
in AC_SM200_CLUSTER_STATUS_20261103.md. The initial submission snapshot follows.

2026-11-05 07:01 UTC. The user's instruction supersedes the previous whole-campaign
pause policy for classified unitarity numerical failures. The operational patch
is submitted in `project_unitarity_skip1 / unitarity_skip_campaign1`:

- Preparation **8384288 RUNNING**, 8 CPUs, node2329.
- A continuation **8384289 PENDING (Dependency)**, 8 CPUs, 72-hour limit.
- C continuation **8384290 PENDING (Dependency)**, 8 CPUs, 72-hour limit.

The new full validation and fresh controls are **not yet passed** at this
snapshot. The successful older 1976-test validation is not used as proof of new
preparation success. No new real provider call has been made by this repair.
After successful full validation, related regressions, matching/pole/fixed-forward
and SM checks, complete WorkLedger verification, checkpoint migration and actual
history/startup preflight, the unique dependent jobs will resume A11 and C7.
Recurring monitoring remains disabled.

Physical unitarity rejections already rejected the point and continued. The
unnecessary stop was caused by the outer policy treating every
`numerical_unresolved` result as a whole-campaign fault. A10's original point
`r0010_p0202` is unresolved coherent cancellation in the neutron unitarity test,
code `amplitude_numerics`, not proof of physical unitarity violation.

The new policy continues only for immutable, hash-verified, unscored
`numerical_unresolved` results whose failure stage is `unitarity` and code is
`amplitude_numerics`, `partial_wave_not_converged` or `unresolved_threshold`.
It requires the original failure classification/reason, null q and reward, and
`optimizer_action=reject_parameter_point`. The number of such results must match
the immutable round's outcome count. Missing evidence, changed hashes, unknown
codes, other numerical stages, invalid proposals and provider/infrastructure
faults still stop. No physical exclusion, score, retry or budget refund is
manufactured. The original numerical failure remains in history.

No scientific source, evaluator, experimental input, background, response,
unitarity threshold, theory inventory or sampling policy changed. A retains
400 DE attempts per DM structure; C retains 750 distinct explicit agent points
plus 250 exploration points, with no refill. Agent structure choice, 54-category
coverage and at least 25% structural exploration remain unchanged.

The verified parent boundary is A10/C6: A has 7 completed DM batches and 2800 DE
attempts; C has 4 completed DM batches and 4000 attempts. All work reservations
are closed. Charged provider calls are A10 and C6, including historical failed
calls. Continuation retains the original 200-call-per-arm caps and 80000/200000
point caps. Previous outputs and checkpoints are preserved in the parent.

Validation evidence: **71 focused tests passed**, followed by **248 related tests
passed**, zero failures or skips (the suites overlap; do not sum them). The first
sandboxed related run had 246 passes and two worker `PermissionError` failures;
those results were retained. The same complete suite passed with worker
communication permitted, without test or tolerance changes. Both actual parent
protocols and the saved original A10 failure were checked against the new rule,
with zero API calls and zero physical scores. Deployment compares every listed
parent/new file hash and allows only the declared operational protocol change.

Scientific source:
`d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`;
evaluator `deterministic-evaluator-0.30.1`; dataset
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`;
inference tier `approximate_recast`, `global_pvalue=null`.
New deployment manifest SHA256:
`92881eeccf027acfd141ea133a1ec4e8e20a7a4de14585f66c3df4911c5f1dc2`.

Evidence under `benchmarks/AC_SM200_20261103/`: `submission_unitarity_skip1.json`,
`unitarity_skip_plan_20261105.json`, `unitarity_skip_parent_boundary_20261105.json`,
`unitarity_skip_actual_point_check_20261105.json`,
`unitarity_skip_related_final_20261105.xml`,
`unitarity_skip_local_permissions_20261105.json`,
`unitarity_skip1_status_20261105T070116Z.json`. Original failure details remain in
`fence1_fault_detail_20261105T063643Z.json`.

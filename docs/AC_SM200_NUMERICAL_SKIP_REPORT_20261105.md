# A/C numerical-point continuation repair

**Resume verified 2026-11-05 21:15:12 UTC (16:15 EST).** Preparation 8408004
passed 1976 full tests and 282 related tests (overlapping suites, not summed),
all matching/pole/fixed-forward/SM controls, ledger/checkpoint migration and
actual-history preflight. A8408005 and C8408006 are both RUNNING with eight CPUs,
elapsed 1:21:34. A's log explicitly confirms continuing after the two unscored
A11 numerical results. Actual real provider calls resumed at A12/C8 and have
now returned successfully through A14/C9. No shared STOP exists.

A has 13 closed proposal rounds, 10 closed DM batches and 4367 completed DE
attempts including 367/400 in A14. C has 8 closed rounds, 6 closed DM batches
and 6444 completed point attempts including 444/1000 in C9. Latest closed A13
has 396 scored/4 unsupported; C8 has 905 scored/95 unsupported. Best completed
rounds remain A8 q=10.26058503819013 and C6 q=8.880984557248667 under the
unchanged scientific identity recorded below. Evidence:
`benchmarks/AC_SM200_20261103/numerical_skip1_status_20261105T211514Z.json`.

## Earlier preparation snapshots

Update **2026-11-05 18:45:33 UTC (13:45 EST)**: preparation 8408004 is now
RUNNING on node1802 with eight CPUs. Environment and all 4266 immutable files
passed checks; fresh full validation is running (882 of the 1600 parallel-phase
tests completed, no recorded failures at this snapshot). Later validation
phases and fresh physical controls remain pending. A8408005/C8408006 still
wait on Dependency. No new real provider call or migrated search batch yet.
Latest evidence: `numerical_skip1_status_20261105T184533Z.json`.

As of **2026-11-05 18:44:21 UTC (13:44 EST)**, the repaired operational code is
deployed in `project_numerical_skip1`, with new output base
`numerical_skip_campaign1`, under
`/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103`.
Preparation **8408004 PENDING (Priority)**; A **8408005 PENDING (Dependency)**;
C **8408006 PENDING (Dependency)**. Fresh cluster validation has not started,
and this deployment has not made any real provider call. Submission is not
evidence of successful validation or resumed search.

## Resulting behavior

Every recorded evaluator result with status `numerical_unresolved`, diagnostic
reason and null q/reward can now be skipped without pausing the whole campaign.
The old restriction to three codes at the unitarity stage is removed. Audited
routes include preliminary amplitude arithmetic and forward calculations,
unitarity/partial waves, profile/KKT convergence, fit-feedback reconstruction,
shared H0 failures, SM process fits and background-only fits. Entire unscored
batches continue to the next proposal. No scientific formulas, thresholds,
scores or experimental inputs changed.

The DM route verifies the full immutable point artifact and numerical count.
SM/background routes have no point artifact; the new guard verifies their
complete saved round, route-specific point count and absent winners. Failures
stay in history and feedback; null scores, consumed attempts and charged calls
are retained. There is no point retry, refund, manufactured score or physical
exclusion. Missing result evidence, unknown/lost work, corrupt artifacts,
unclassified implementation faults and provider/invalid-proposal errors remain
fatal. The bare placeholder for a failed worker cannot pass the skip check.

## Verification and continuation

- **89 focused tests passed**, then **282 related tests passed**, no failures,
  errors or skips. These suites overlap and must not be summed.
- End-to-end synthetic A/C tests cover background and SM numerical failures,
  consecutive entirely unscored DM batches, serial/two-worker execution, the
  exact 400/1000-point allocations, no ranking of unscored points, and restart
  with unchanged journals and no repeated proposal calls.
- Both immutable original A11 failures pass the new guard without modification:
  `r0011_p0185` at `physics_or_profile` and `r0011_p0259` at `unitarity`.
- Parent A11/C7 has fully closed reservations and hash-verified journals. A
  retains 11 charged calls and 3200 DE attempts; C retains 7 calls and 5000
  direct attempts. Both old outputs, checkpoints and the shared stop remain.
- The new preparation requires full current-source validation, related tests,
  fresh matching/pole/fixed-forward/SM controls, full WorkLedger verification,
  exact checkpoint migration and actual-history offline startup checks. Only
  its successful completion releases the single dependent A12/C8 pair.
- Original 200-call caps and 80000/200000-point caps remain. A stays DE400 and
  C stays 750 explicit agent points plus 250 exploration points. Eight CPUs per
  job and 72-hour search limits remain; recurring monitoring is disabled.

Scientific source:
`d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`;
evaluator `deterministic-evaluator-0.30.1`; dataset
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`;
inference tier `approximate_recast`; `global_pvalue=null`.
Deployment manifest SHA256:
`b01c9c01b613c15677329840ffa01429a92a81c9d76f69ed364c29c4dd599643`.

Evidence is under `benchmarks/AC_SM200_20261103/`:
`numerical_skip_focused_20261105.xml`,
`numerical_skip_related_final_20261105.xml`,
`numerical_skip_route_audit_20261105.json`,
`numerical_skip_actual_point_check_20261105.json`,
`numerical_skip_parent_boundary_20261105.json`,
`numerical_skip_plan_20261105.json`, `submission_numerical_skip1.json` and
`numerical_skip1_status_20261105T184421Z.json`.

For subsequent read-only status queries, use
`benchmarks/AC_SM200_20261103/take_numerical_skip_snapshot_20261105.py`.
Do not resubmit the old jobs or treat old preparation successes as this
deployment's result. Inspect the new queue and evidence before any continuation
action.

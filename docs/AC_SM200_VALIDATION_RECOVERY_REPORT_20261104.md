# A/C SM200 native-text and terminal-fit recovery

The last verified production deployment passed 1967 complete tests and fresh
matching, pole, DM and SM controls, then both real model requests were accepted.
A proposal 3 completed 400 DE attempts (397 scored, two unsupported, one numerical
unresolved). C proposal 2 supplied 750 distinct native-valid explicit points, but
its empty required companion_prediction invalidated the envelope before physics.
Both jobs exited 75 at the required shared fault boundary. These failures are
retained, charged, and do not count as additional successful physical batches.

A's first completed batch has q=7.3468379459336575 and
reward=7.0968379459336575 for the same spin-1 elastic contact candidate.
q_bins=6.425119905832449 and q_aux=0.9217180401011351. These are original evaluator
0.30.0 results on dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
approximate_recast, global_pvalue=null. C has no scored batch in this new campaign.

## Root causes and minimal changes

The plain-JSON prompt reused a provider-schema simplifier that removed native
minLength/maxLength constraints. The receiver correctly rejected the empty text.
The prompt schema now derives the original rationale/companion bounds directly
from Choice, states them explicitly, and checks them before native decoding.
No fields are filled, repaired, trimmed or accepted from the old rejected reply.
The existing model, 750 explicit C points, 250 exploration points, DE400,
structure choice, category coverage, memory selection and budgets are unchanged.
The provider still receives no compiled output schema and there is no API retry.

The A numerical failure was independently reproduced in original-cluster job
8335344. The old solver kept the lowest float NLL point using strict '<', then
ignored an exactly equal-NLL terminal point with better stationarity. The old
retained residual was 5.043818798178279e-5; the terminal residual was
4.960727042657709e-5, already below the existing 5e-5 acceptance threshold.

Isolated job 8335389 tested the repair on the same card, frozen forward tensor,
likelihood, gradient and warm start. It retained the terminal solution at exactly
the same NLL 590.6686059216956 and the same 12 objective calls. No physics or
acceptance tolerance changed. A terminal candidate may replace an unconverged
best only if its NLL is no greater and its original KKT residual is smaller.
The finite evaluation limit still applies. Already-converged selections are
unchanged. The frozen likelihood source module itself remains byte-identical.

Numerical identity changes to deterministic-evaluator-0.30.1 and
kkt-preserving-terminal-tie-2. Exact source pair:
9345031b6ca4f1421173c5f38c0c9ad865a03951266cb0aca4ce9c1d5a68eb27 ->
d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3.
Only profile_refinement.py, unified_evaluator.py and __init__.py change under src;
the source fingerprint also includes the new solver regression test. Old results
and caches remain preserved. Copied derived forward-array caches are regenerated
because their metadata binds the old profile policy. No historical fit is
silently relabelled as a new-evaluator result.

## Continuation and evidence

Read-only full WorkLedger reconstruction verified every completed result hash:
A provider3/de400/physics399/profile444; C provider2/points0; no unknown work.
Both checkpoints are at context nodes for A4 and C3. The new migration accepts
only the exact original contract hashes, round hashes, closed counts and source
pair. It preserves every failed round, copied checkpoint history and charged
reservation. The C inner explicit-point guard also requires this exact reviewed
receipt; other malformed replies continue to pause. Caps remain A200/C200
proposal slots, A80000/C200000 point attempts. Remaining slots are A197/C198.
No automatic monitoring is enabled.

Local focused checks: 54 prompt tests, 18 solver/recovery tests, 20 migration
boundary/control tests. These overlap the later related suite and must not be
added to its count. Actual-history request-only checks retain the failed rows:
A4 is 98992 outbound bytes, C3 is 110187 bytes, and C's 750 mock points decode
exactly. These checks made zero API calls and zero physical scores; they are not
production startup verification or evidence of future model legality.

The first broader local run recorded 178 passes and three failures. One guard
correctly rejected an operational source file edited during that test; two
multiprocess tests stopped with worker PermissionError under the local sandbox.
The failed XML is preserved. The source was frozen and the entire related
suite passed all 182 tests with local process communication permitted (zero
failures, errors or skips; validation_recovery_related_final_20261104.xml). No failed test
is skipped or counted as a pass. Fresh full cluster validation, unchanged-value
fixed-control comparison, full-ledger migration and real startup preflight are
required before either new dependent search starts.

Evidence is under benchmarks/AC_SM200_20261103: status_prompt1_20261104T112126Z.json,
prompt_constraints_actual_response_20261104.json,
profile_cluster_diagnostic_20261104/, validation_parent_boundary_20261104.json,
validation_source_pair_certificate_20261104.json,
validation_actual_context_preflight_20261104.json and the named JUnit XML files.


## Submitted deployment

At 2026-11-04 11:50:39 UTC, preparation 8336012 is RUNNING on node1844 with
8 CPUs, fresh validation status running for the new source. A8336013/C8336014
are PENDING(Dependency), each 8 CPUs/72 hours. All 4241 immutable deployment
files and environment pins passed verification. The new manifest SHA-256 is
2383c21eefb0624d035f81b5174fa7b4d9c053245e943b4ffae01d43d9c86486.
Project project_validation1, output base validation_campaign1, parent
prompt_campaign1. No new API call, physics batch or recurring monitor has
started. All fresh checks and actual-checkpoint startup gates must pass before
A4/C3 dispatch. Authoritative receipt submission_validation1.json; snapshot
status_validation1_20261104T115039Z.json. The earlier failed tests and original
search results remain preserved. Do not blindly resubmit or restart old jobs.

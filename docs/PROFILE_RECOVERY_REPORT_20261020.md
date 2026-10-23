# Profile convergence repair and campaign recovery

## Failure established from the original cluster records

Job 7636312 completed all 1293 then-current tests, but its execution benchmark
returned one `numerical_unresolved` point among 18 fixed points in each mode.
The point was the fermion SP amplitude at mass 899.9999999999998 GeV and
delta 346.958510970564 keV. Serial and eight-worker scientific outcomes and
counters were exactly equal. The original `all_scored` startup condition failed,
so the job exited before credentials, API preflight or any live proposal.
Job 7636313 was consequently cancelled. The new 500-slot campaign had zero calls.

The first failed profile used 82 objective evaluations. SLSQP reported
successful termination, but the independently checked KKT infinity norm was
5.614974929457617e-5, exceeding the unchanged acceptance tolerance 5e-5.
The next two attempts each used 12 evaluations and returned exactly the same
NLL (578.3335978543632) and KKT residual. They were continuations with the same
function-value stopping tolerance, not three independent initial conditions.

The dominant free residual was the prompt-neutron partition nuisance
`lambda_PN`. Its fitted value was 0.05000000561497493; the small displacement
from its nominal constrained value produces a measurable gradient in a stiff
direction even though the NLL changes negligibly. This is a mismatch between
the optimizer's function-value stopping test and our required gradient test,
not evidence of a nonunitary amplitude, a negative rate or physical exclusion.
Mac and Linux trajectories differ at floating-point precision: the original
Mac retry could already recover this point. The Linux three-attempt failure
is retained verbatim rather than claimed to reproduce identically on macOS.

Original profile/certificate records are copied under
`logs/profile_recovery_20261020/old_cluster/`; their source, data and background
identities are preserved.

## Numerical change

Evaluator 0.21.4 uses three bounded objective tolerances, 1e-10, 1e-12 and
1e-13, retaining the same KKT requirement of 5e-5. Each attempted continuation
still reserves at most 5000 objective evaluations. Actual calls and all
termination/KKT diagnostics are saved. No score is granted on failure.

The solver was extracted into `src/dm_discovery/profile_refinement.py`.
The frozen `lz_ec_measured.py` implementation, its response and likelihood
formulas, inputs, constraints and checksum remain unchanged. The extraction
preserves the Xe124, atmospheric compatibility and neutron compatibility
normalization locks. A regression compares its default-precision result with
the original solver, including all scientific outputs.

The unified physics/profile cache identities include the numerical policy.
The evaluator version and source identity also change. No historical cache,
ranking, old failed deployment or scientific input was overwritten.

## Fixed-point results

The local recovery used three starts: the fitted null, the saved Linux point,
and the nominal nuisance values. All pass the original KKT criterion:

| Start | NLL | KKT infinity norm |
|---|---:|---:|
| Null warm start | 578.3335978545301 | 6.43646e-6 |
| Original Linux point | 578.3335978543631 | 7.32186e-6 |
| Independent nominal values | 578.3335978965486 | 4.30530e-5 |

NLL spread is 4.21854e-8 against a predeclared agreement tolerance 1e-6.
The recovered local q is approximately 7.74654, with selected signal count
approximately 0.970976. These are a fixed-point recovery, not a new optimum,
new significance or a new search. The result remains `approximate_recast`;
`global_pvalue=null`.

Data hash: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Background hash: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
Both match the original cluster certificate exactly.

The local staging artifact is
`benchmarks/profile_recovery_20261020_local_v2/diagnostics.json`.
Its source hash predates the final added regression tests; it is not relabeled
as a run of the final source. The final-source Linux regression has now passed
in job 7659002. It exactly reproduced the original failure at ftol = 1e-10
(82 evaluations), then the unchanged plateau at 1e-12 (12 evaluations).
At 1e-13 it converged in 80 evaluations with KKT = 2.3122014303211813e-7
and NLL = 578.3335978534582. Starting from the saved failed point reaches the
same result. The independent nominal start gives KKT = 3.5461951897403634e-6
and NLL = 578.3335978543558, a spread of only 8.976712706498802e-10.
The finite-difference partition gradient is 5.616129783447832e-5 versus the
analytic 5.614974929457617e-5. Input hashes again match exactly.
Evidence: `logs/profile_recovery_20261020/cluster_status_20261020T1351Z.json`.

## Candidate failures and search continuation

`profile_kkt_not_converged` is a structured numerical outcome with
`q=null`, `reward=null`, per-attempt diagnostics and an explicit instruction
that it is not physical exclusion. It reaches agent memory. The optimizer's
internal invalid-point sentinel is not stored as a physical score.

Execution certification now checks exact scientific values, typed outcomes,
counters and frozen hashes, plus scored controls for each spin. `all_scored`
is informational. All-failed controls, missing spin controls, nonfinite scores,
unknown work or serial/parallel disagreement still fail.

The live smoke gate verifies accounting and delivery of either scored-fit or
typed-failure feedback. It can continue after unsuccessful candidate proposals
without pretending they were scored. Lost worker outcomes, provider failures,
changed contracts, missing feedback and the separate three-malformed-proposal
streak still require inspection. A failed shared null is not a candidate failure.

## Validation and deployment

- Focused final regression: 76 passed, one long test deselected because it is
  included in the separate full validator.
- Final-source local full validation: **1303 passed, zero failed/skipped**, in
  900.00 seconds; this includes the 500-round offline mock orchestration test.
  Evidence: `logs/profile_recovery_20261020/full_validation_summary.json`
  and `full_validation.log`.
- Refinement and smoke-gate subset: 17 passed (overlaps the preceding count).
- Mock regression explicitly verifies a numerically unsuccessful first
  candidate, persisted failure feedback, pause/resume, and two later scored
  candidates; zero real API calls.
- Reassessing the original fixed-point records with the new execution policy
  passes equivalence while preserving the one numerical failure as unscored.
- Fresh cluster full validation and parallel certification are separate from
  the completed local checks; see the timestamped deployment status logs.

Final source hash:
`882185c6bf5d7c06baf6fd43b187fe4c390e91e0acf69ff7581b61b95c6705eb`.
Cluster root:
`/oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/project_runtime`.
Reference assets are reused read-only; mutable source, main dependency
environment, logs, caches and campaign output are separate from the old run.

Recovery smoke job: **7659002**, eight CPUs.
Dependent feedback gate: **7659003**.
The first job verifies the recovered point, full suite and parallel benchmark
before the first paid request. After three live proposal slots, the gate can
submit 50-round continuations within the unchanged cumulative cap of 500
proposals / 500 API calls. Search settings, 25% exploration, optional family
reflection, data and backgrounds remain unchanged. Submission is not evidence
that live proposals have started or finished.

At 2026-10-20 09:56 EDT (13:56 UTC), job 7659002 was RUNNING on node1814
with eight allocated CPUs, and its Linux profile regression had passed.
Cluster full validation was in progress; no live campaign summary or paid
proposal existed yet. Job 7659003 was waiting on its dependency. The automatic
continuation is installed, rather than requiring another manual submission.
Latest observed evidence: `logs/profile_recovery_20261020/deployment_status.json`.

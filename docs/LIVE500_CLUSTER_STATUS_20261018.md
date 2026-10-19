# Live 500 preparation status — 2026-10-18

## Progress snapshot — 2026-10-19 16:52 UTC

Recovery job 7599751 and gate 7600101 both completed successfully. The gate
passed under `feedback-integrity-2` and submitted continuation job **7601761**,
confirmed RUNNING on node1838. Eleven rounds are saved; graph trace has reached
the round-12 validate node and that round is being processed. The `paused` field in
the last saved summary is the round-boundary checkpoint, not a stopped Slurm job.

Completed-slot outcomes: six scored candidates, three native-validation
rejections, one numerically unresolved candidate, one unsupported-matching
candidate. Rejected rounds 7 and 8 did not stop the run; round 9 was parsed but
could not score its s-dependent matching, and rounds 10 and 11 scored.
The last completed-round accounting reports eleven successful real Responses
calls, no provider failure/unknown work, 272 DE reservations, 269 physics
reservations and 246 profile starts. Round 12's provider response has also
returned (trace reached validate); the eleven-call summary predates that round.

Best saved candidate is round 11, `r11_neutron_scalar_quadratic_transfer`:
spin-1/2 Dirac transition, neutron SS contact with quadratic momentum-transfer
dressing and zero proton coefficient. Mass=5000 GeV is at the proposal's upper
search boundary, delta=+163.264537 keV, signed q=5.6044603, reward=5.3544603,
fitted selected signal count=5.6008405. The declared finite coupled-channel tree
gate passed (fitted norm 8.82295e-5 versus limit 0.5). This is a conditional
candidate with profiled normalization, not a determined DM mass or UV identity.
All six scored candidates were spin-1/2; no spin comparison is established.
Inference remains `approximate_recast`, `global_pvalue=null`; q is not a
calibrated discovery significance. Frozen hashes and evaluator are unchanged.
Evidence snapshot: `logs/live500_progress_20261019_165250/`.

Latest operational policy update (2026-10-19): the user correctly distinguished
candidate rejection from run failure. The original gate's zero-invalid-proposal
rule was overly restrictive. Policy `feedback-integrity-2` now accepts rejected
candidates with intact accounting and next-round feedback. It still rejects
unknown work, provider failures, configuration/source mismatches and missing
feedback. The driver still stops on three consecutive malformed proposals;
ordinary physics/numerical failures and poor fits do not stop the campaign.
Recovery job **7599751** was confirmed running. Revised gate **7600101** was
submitted with `afterok:7599751` and `kill-on-invalid-dep`, initially pending.
It checks six completed rounds and, if operational checks pass, submits the existing
50-round continuation chain within the original 500-call cap. The original
gate report remains blocked historical evidence; it is not overwritten.
New gate tests: 7 passed locally (1.85 s), 7 passed on the cluster (4.69 s).
Read-only replay of the first three saved rounds passes the new operational
policy despite the preserved round-2 rejection. The evaluator/source hash is
still `2384c3f19833df26231d4acb18b2fed4d03fd977f439bba700d778d5194bb5df`.
Policy hashes and prior gate scripts are preserved in
`logs/live500_gate_policy_20261019/`. No live API call was made by gate tests.

Earlier verified checkpoint (2026-10-19, after SSH reconnect): initial job
**7593489 completed** and the cluster full validator passed **1121/1121**.
Three real `gpt-6.1-sol` responses were received. Gate **7593525 blocked**
automatic continuation because one proposal failed native validation. No
50-round continuation was submitted. The run is paused at round 3, not complete.

| Round | Outcome | Meaning |
|---|---|---|
| 1 | Dirac elastic SS; 40 DE evaluations scored | Best normalization was zero, signed q = -2.0463630789890885e-11 (numerical zero), reward = -0.15000000002046365. No improvement over the frozen background. |
| 2 | Native validation rejected scalar contact under `MajoranaTransition` | This is an implementation/species-sector restriction, not an exclusion of every possible Majorana scalar transition. No fit was performed. |
| 3 | Registered endothermic vector exchange; all 16 evaluated points unresolved | At the saved 0.5 GeV unitarity-grid point, J<=16 angular reconstruction error was 1.3867500468183567e-6 versus required 2e-7. No physical rejection or score is assigned. |

All three proposals selected the spin-1/2 family; the mixed-spin grammar was
available, but this tiny sample provides no spin-0/spin-1 comparison. Round 3
explicitly corrected the round-2 schema failure. Round-2 and round-3 context
hashes match the full preceding saved memories, and both include complete fit
diagnostics. This verifies feedback delivery, not good search performance.

Accounting: 3 real API calls / 500; 0 mock calls; 0 provider failures;
0 unresolved work-journal entries; 56 DE reservations, 54 physics reservations,
47 profile starts, 2294 profile objective evaluations. The 16 numerical
failures above are known completed outcomes, distinct from unknown work.
Reported tokens: 232943 input + 1849 output = 234792. All are retained;
failed proposals are not refunded or removed from the budget.

Reviewed recovery: preserve the source/configuration/data/background/thresholds
and run artifacts. Continue at most three further slots (4--6), with automatic
continuation disabled, so the agent receives the numerical failure evidence.
An offline single-point projection probe may diagnose truncation, but must not
change round-3 ranking or count as a full unitarity certificate. Local evidence:
`logs/live500_initial_smoke_20261019/`. Submission status is recorded below.

Recovery allocation **7599751** was submitted for at most three additional
rounds, `continue_jobs=0`, same output/configuration; initially `PENDING`.
It runs the existing environment/validator/preflight before resume. No source
or threshold change was used to bypass the gate; the earlier gate remains
blocked evidence. The wrapper's manual inspection route is being used.

Offline diagnostic at the saved round-3 proton point (kinetic grid energy
0.5 GeV, original card, reference normalization): Jmax=16 reconstruction
error 1.38675e-6; Jmax=20 error 3.28629e-8 with 128 quadrature nodes and
3.28613e-8 with 256 nodes. The largest computed reference eigenvalue was
8.03349e-10. This supports truncation as the cause at this point. It is not
a convergence/tail certificate for every angle, energy or fitted normalization.
The production evaluator remains capped as originally validated; the diagnostic
does not replace any saved score. Report and script are in the evidence folder.

The entries below preserve earlier preparation and repair checkpoints; their
zero-call statements describe those earlier times, not the current run.

- Source/test fingerprint: `12588981bc1b662c5836b0adda37f7d584ab5a59ac389122288fdd65bf2b494f`.
- Full local validator: 1121 passed, 0 failed, 0 skipped, 591.51 seconds.
- Targeted controller/provider tests: 40 passed, 2 deselected, 4.42 seconds.
- The full suite includes uninterrupted 500-slot synthetic orchestration,
  completed-run resume without extra calls, chunked resume, provider budget,
  explicit reasoning/service settings, bad-proposal stopping and time limits.
- Local frozen-input preflight passed all checks except local credential
  presence. The API key deliberately remains on the cluster.
- Brown SSH/Duo access was established on login010. Observed Slurm account:
  `default`, batch QOS `normal`; Python module `python/3.13.5-dz6t`.
- An independent Python environment was created at
  `/oscar/scratch/wsun47/aimplitude_live500_20261018/project/.venv-cluster`.
- The user explicitly authorized reuse of
  `/users/wsun47/Modify_GR/.openai_env`. Its observed mode is 0600 and it is
  owned by the user. It has not been modified, copied or printed.
- A read-only `GET /v1/models/gpt-6.1-sol` using that credential returned
  `gpt-6.1-sol`. This verifies that lookup, not completed inference quality.
- Subsequent SSH transport disconnected during file transfer/dependency setup;
  rsync reported unexpected EOF. Partial files are retained for safe recovery.
- No Slurm job has been submitted and no paid generation has been attempted.
  The initial three live proposal slots are still part of, not additional to,
  the final 500-call contract. Reconnect before resuming deployment.

Dataset hash:
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Background hash:
`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
The physical evaluator is unchanged; inference is `approximate_recast`,
`global_pvalue=null`.

Files: `configs/unified_live500_sol61_20261018.json`,
`cluster/live500.sbatch`, `cluster/README.md`,
`src/dm_discovery/unified_campaign.py`, and
`tests/test_live500_campaign.py`.

Deployment archive prepared locally (not yet uploaded):
`tmp/live500_project_20261018.tar.gz`, 1779624291 bytes, 50690 members.
SHA-256: `542484dee631d78930c9c6bfcf3232fd017c167e56641c5ee2f8a7eedb672549`.

## Recovery after user reconnect

The later user-confirmed SSH reconnect reached `login009`. The existing
independent virtual environment survived the disconnect: pinned dependencies
were installed successfully and `pip check` reported no broken requirements.
The complete archive upload then finished with exit status 0, and the remote
SHA-256 check returned `OK`. Extraction and editable installation are in
progress. These are deployment steps; the earlier statement of zero paid
generation requests remains true at this checkpoint.

Extraction and editable installation subsequently completed successfully.
The remote source fingerprint equals the local validated fingerprint above,
and the evaluator is `deterministic-evaluator-0.21.1`. The first Slurm
allocation was submitted as job **7578313**, initially `PENDING`. It runs
the full validator and preflight before up to three real proposal rounds,
with automatic continuations disabled for this first inspection.

- Project: `/oscar/scratch/wsun47/aimplitude_live500_20261018/project`.
- Campaign: `/oscar/scratch/wsun47/aimplitude_live500_20261018/runs/live500`.
- Scheduler log:
  `/oscar/scratch/wsun47/aimplitude_live500_20261018/runs/scheduler_logs/slurm-7578313.out`.

Submission is not evidence of successful live proposals or finished physics
fits. Those results are recorded separately when available.

Job 7578313 started on `node1933`. A read-only model lookup from that
allocated compute node succeeded for `gpt-6.1-sol` (zero generation calls),
confirming compute-node connectivity as well as the earlier login-node
check. The full validator is running before the campaign starts.

## First cluster validation outcome and repair

Job 7578313 stopped before preflight/provider execution: 1081 tests passed,
4 failed and 36 raised setup errors, in 1425.59 seconds. The 40 unsuccessful
tests reduce to two deployment omissions: Astropy was not installed in the
main environment, and `.venv-wimpydd/bin/python` was absent. The successful
long-run mock fixture reached all 500 rounds. No real generation requests
were made and no live campaign output was initialized.

The complete failed report and JUnit evidence are preserved locally under
`logs/live500_cluster_7578313/`. These failures are environmental, not
physical exclusions. The initial shorthand about missing reference data
was corrected after examining the exception messages.

The main lock now records the locally used `astropy==7.2.2`,
`astropy-iers-data==0.2026.10.5.1.0.7`, and `pyerfa==2.0.1.5`.
`cluster/bootstrap.sh` installs both environments. The legacy archive needs
Python 3.10 because it imports `inspect.getargspec`; the cluster's exposed
3.11+ modules cannot replace that interpreter. A managed Python 3.10.19
will be installed inside this project's ignored `.runtime` directory.
`cluster/check_environment.py` now checks both pinned environments before
the costly test suite and before credentials are loaded. Its local check
passed. A new full local validator is running under the revised lock.

SSH expired after the failed job. The user explicitly reconnected, and
the new master (pid 38306) was verified. Updated deployment files were
transferred and the cluster bootstrap repair was started. There are still
zero paid generation requests at this checkpoint. The original archive and
failed validation remain preserved; this repair does not change physics,
data, backgrounds, constraints, reward, or the 500-request authorization.

The bootstrap repair completed successfully: main Python 3.13.5 and isolated
legacy Python 3.10.19 both pass dependency checks. Compute allocation
**7593471** then reran all tests in `test_cross_scale.py`,
`test_lz_fermi_joint.py` and `test_pipeline.py`: **78 passed in 35.32 seconds**.
The revised source/dependency fingerprint is
`2384c3f19833df26231d4acb18b2fed4d03fd977f439bba700d778d5194bb5df`.

Repaired initial job **7593489** has been submitted with the original
three-round limit and the same untouched 500-call configuration. It runs a
new complete validator before any generation. A separate automatic smoke
gate has been prepared so remaining calls can continue without relying on
an open desktop session. It checks live transport, parsing, scoring and
next-round fit feedback; it does not change the scientific evaluator.
Its three synthetic positive/negative tests passed in 1.27 seconds. The gate
must itself be submitted and its scheduler ID recorded before claiming
automatic continuation is arranged.

Gate job **7593525** was then submitted with `afterok:7593489` and
`--kill-on-invalid-dep=yes`; Slurm reports it waiting on that dependency.
`flock` is present, and the gate's three offline tests also passed in the
deployed Linux environment (5.33 seconds). A read-only model lookup from the
replacement node2346 succeeded for `gpt-6.1-sol` without generation calls.

The full local validator under the revised dependency lock finished:
**1121 passed, 0 failed, 0 skipped in 616.97 seconds**. Evidence:
`logs/live500_full_validation_dependencies_20261019.log`. The cluster's
fresh complete validator is still in progress; the 78-test repair run does
not substitute for that full run. All real calls remain conditional on its
success and all subsequent continuation calls on the smoke gate.

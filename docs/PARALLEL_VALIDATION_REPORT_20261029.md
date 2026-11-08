# Parallel validation deployment

**Status update (2026-10-29 20:11 UTC):** namedcoords2 passed all 1773 tests,
then its preparation failed because `benchmarks/novelty_inventory` was inherited
from the prior deployment. New preparation **8102555** in `project_feedback2`
uses job-specific benchmark directories and includes mandatory proposal-error
feedback. It is running its own complete validation; dependent C is **8102556**.
The scientific source hash is unchanged. See
`C_MANDATORY_REPAIR_FEEDBACK_REPORT_20261029.md`; do not confuse an individual
test-suite pass with a successful full preparation.

**Status update (2026-10-29 19:35 UTC):** novelty4 full validation ultimately
passed 1773 tests (zero failures/skips), followed by preparation and real C
search. After nine new malformed proposals, C was paused safely after round 42
for a coordinate-transport repair. The new isolated namedcoords2 validation
is job **8101578**; dependent C is **8101579**. It must independently complete
the full required checks. See `C_NAMED_COORDINATE_REPAIR_REPORT_20261029.md`;
older pending/running statements below describe their original snapshots.

## Diagnosis and change

The earlier Slurm job requested 8 CPUs, but `cli.validate` launched ordinary
pytest without parallel scheduling and captured its output until completion.
Node inspection showed its pytest process at approximately 96% of one CPU.
The production C point evaluator already uses its configured 8-process pool;
that algorithm, its scores and paid-call/parameter budgets have not changed.

`validate --workers 8` now uses pinned pytest-xdist 3.8.0 / execnet 2.1.1 with
work-stealing scheduling. Independent tests run on eight pytest workers. Files
whose tests configure worker pools or launch nested validation/subprocess work
run in a separate serial-pytest phase, retaining their own internal parallelism.
The current plan contains 66 independent-test files and 13 nested-pool files.
The file partition is exhaustive and disjoint; files are not skipped to make
the validation faster. CPU count is explicit and bounded by Slurm allocation
and process affinity. BLAS/OpenMP thread counts remain one per worker.

The scheduling option follows the [pytest-xdist documentation](https://pytest-xdist.readthedocs.io/en/stable/distribution.html).
Pinned wheels are installed in an isolated `.validation-packages` overlay in
the new deployment, leaving the old scientific Python environment unchanged.

Each phase streams output and records collected/finished test node IDs, worker
IDs and durations. Missing/duplicate coverage, worker failure, test failure or a
changed source fingerprint prevents a passing result. Timestamped reports live
under `logs/validation_runs/`; the latest summary becomes `running` immediately,
so a stale earlier pass cannot authorize a new search.

## Local checks

`benchmarks/novel_theory_20261029/parallel_validation_tests.xml`: four tests passed.
Serial and eight-worker fixtures both report 34 tests, 33 passed and one explicit
skip; all eight workers appear in progress records. Other checks cover allocation
limits, exact two-phase partitioning, failed assertions remaining failures, and
source mutation invalidating an otherwise passing run.

`parallel_deployment_tests.xml`: six passed, including those four and the existing
checkpoint-budget migration and scheduler-boundary resume checks. These counts
overlap and must not be added. The fixtures verify orchestration, not physics,
AI learning performance or a measured eightfold speedup.

## Cluster replacement and missing test fixtures

Old pending search 8089894 was cancelled. Serial validation 8089893 was gracefully
interrupted and retained its partial report: 890 passed, 12 failed before the
interruption. All 12 reported failures were missing historical test assets,
including the old signal-kernel NPY files, input-contract/migration records and
a feedback fixture. Those exact existing local files were added to the isolated
deployment with SHA-256 verification; current analysis data/background/kernel
files were not replaced. The partial report is preserved locally as
`benchmarks/novel_theory_20261029/interrupted_serial_pytest.log`.

Some historical benchmark paths were symlinked to older deployments. Staging now
materializes only the patched path inside the new directory; it never writes
through those links into old projects. Tar safety filtering remains enabled.

The input manifest previously pinned `logs/validation_summary.json`, although
validation regenerates it. Only this derived output was removed from immutable
input hashes. The production entry still requires a passed current-source
validation summary plus verified preparation and scientific contract.

Deployment hash checks passed for 3586 files. Source fingerprint:
`714ad665ebb34b772b5d880a785fa7a4904cb81835532f3dc30c30a987e9fb2f`.

The replacement project is
`/oscar/scratch/wsun47/aimplitude_ac100_sonnet55_20261028/project_novelty2`.
At 05:27 EDT on 2026-10-29, validation job **8090207** was running on node1935,
and search **8090208** was pending on its successful completion. The search keeps
8 CPUs, 72 hours, Sonnet 5.5, the original checkpoint and the remaining original
budgets. It continues from round 25 into `run_C_novelty2`; A is not restarted.
Submission receipt: `benchmarks/novel_theory_20261029/novelty2_submission.json`.

## Fixture-complete replacement and observed worker use

The first parallel run collected 1531 tests in its parallel phase and completed
1529 before being stopped. Its progress records contain all eight worker IDs
`gw0` through `gw7`; node process inspection independently showed eight pytest
worker processes. Most tests finished quickly, leaving the sequential 500-round
mock test as a long tail. The worker count proves dispatch, not continuous 800%
CPU utilization or an eightfold end-to-end speedup.

The complete event stream records 13 failed call/setup events; an early log-tail
inspection showed only `test_cached_input_corruption_detected`. The old
input-contract JSON refers indirectly to `latent_both.npz` and
`source_snapshot_manifest.json`, which were also absent from the deployment.
No assertion or integrity check was relaxed. The source local historical input
check passed; its complete 21-file dependency list was extracted and compared
against the remote copy. The two missing files were restored byte-for-byte in a
new isolated project. All 21 dependency hashes, the historical verifier, and the
expanded deployment manifest passed before submission. Evidence is in
`benchmarks/novel_theory_20261029/fixture_retry_preflight.json` and
`historical_fixture_dependencies.json`.

Jobs 8090207 and 8090208 were cancelled after retaining the streamed partial
report. The latest project is `project_novelty3`, with the same source fingerprint
as novelty2. Validation **8090276** and dependent search **8090277** were submitted
on 2026-10-29. At the initial queue check, validation was pending on priority and
search was pending on its successful completion. Receipt:
`benchmarks/novel_theory_20261029/novelty3_submission.json`.

The intended search output for that retry was `run_C_novelty3`, resuming the same original closed
checkpoint and original remaining budgets. No new paid calls were made by this
repair. Old scientific inputs/results and both earlier failed/partial validation
records remain intact. The new full validation has not yet been reported as
passed; its dependent search could not start until all checks succeeded.

The complete failure-event audit also identified missing old EC gain arrays,
alternative EC shapes, a response provenance manifest and a historical signal
fixture. These are required by historical tests even though the current search
uses only a subset. Novelty3 jobs were cancelled before a paid search started.
The complete targeted dependency manifest now contains 176 files, with 82 missing
files restored from the existing local repository (32 MB compressed). Existing
remote files were compared and were identical; no input was substituted by a
different response. The latest staging script creates `project_novelty4`, checks
all hashes, loads the historical response and all explanation scenarios, then
requires all 13 previously failing tests to pass before starting full validation.
See `historical_complete_manifest.json`, `historical_complete_patch.json`, and
`cluster/c_fixture_complete_prepare_20261029.sbatch`. Full validation remains
mandatory; the targeted retry does not replace it.

Final deployment preflight passed for **3678** manifest entries, including all
176 historical dependencies and loading every historical explanation scenario.
Latest jobs are **8090360** (8-CPU validation, running on node1820) and **8090361**
(8-CPU/72-hour C continuation, pending successful validation). The 13 previously
failing tests **all passed** on the cluster in 22.38 seconds, after which full
validation started and logged `created: 8/8 workers`. Evidence:
`novelty4_submission.json`, `fixture_complete_preflight.json`, and
`historical_retry.xml` under `benchmarks/novel_theory_20261029/`.
This is the current deployment; novelty1/2/3 jobs are historical and no longer
authorize or run a search. Full validation and independent forward checks remain
in progress at this snapshot.

A read-only 3.02-second `/proc` CPU-time sample on node1820 observed eight active
pytest workers, individually using 95.1--99.4% of one CPU and **784.7% combined**
(about 7.85 cores). This verifies actual use during that interval, not just eight
allocated slots. It is not a whole-job average. Raw evidence:
`benchmarks/novel_theory_20261029/eight_worker_cpu_sample.json`.

To run this validation locally on an eight-CPU allocation:

```sh
.venv/bin/python -m pip install -r requirements-validation.lock
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml --workers 8
```

## Limits

Full cluster validation is still required; the local checks alone do not certify
its result. Some single tests, notably the sequential 500-round mock/resume test,
have internal state dependencies and cannot be split without changing what they
test. Setup, filesystem work, the final remaining long test and API waiting can
also leave CPUs idle. Eight worker processes do not promise permanent 800% CPU
usage. No test count, iteration count or physics tolerance was weakened.

No new physical fit is claimed here. Production remains `approximate_recast`,
evaluator `deterministic-evaluator-0.28.1`, `global_pvalue=null`; the experimental
contract and best physical results are unchanged by this scheduling revision.

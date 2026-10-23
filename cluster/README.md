# Brown Oscar: one mixed-spin live campaign

The declared scientific and budget contract is
`configs/unified_live500_sol61_20261018.json`. The goal is
`docs/LIVE500_CLUSTER_GOALS_20261018.md`. All 500 proposal slots share memory.
There is no spin quota and no promise of 500 unique, valid or scored theories.

## Environment and inputs

Use an independent project directory and `.venv-cluster`, with the observed
Oscar module `python/3.13.5-dz6t`. Install `requirements.lock` and then the
project with `pip install --no-deps -e .`. The full validator also requires
the pinned Astropy dependencies in the main lock file and the isolated
`.venv-wimpydd` Python 3.10 environment in `requirements-wimpydd.lock`.
Upload all tracked reference assets;
do not transfer a macOS virtual environment. The batch script performs the
full validator and frozen-input preflight on the allocated compute node.
The current run is a nucleon-amplitude `approximate_recast`; no new high-energy
crossing assumption or experimental data is introduced.

From the cluster, `bash cluster/bootstrap.sh /absolute/project/path` installs
both environments. The legacy Python 3.10.19 interpreter is installed inside
the project's ignored `.runtime` directory using pinned uv 0.9.5; system
Python and other projects are not modified. The archived library imports
`inspect.getargspec`, which Python 3.11+ removed. Do not point this worker at
the main Python 3.13 interpreter. `cluster/check_environment.py` checks both
sets of pinned dependencies before each full validator invocation.
The installer follows [uv's managed-Python interface](https://docs.astral.sh/uv/guides/install-python/).

Set `DM_OPENAI_ENV_FILE` to an explicitly authorized private shell environment
file on the cluster, outside this repository. The script checks its owner and
permissions before loading it. Never put the key in JSON, arguments, logs, Git
or a Slurm script. It is also possible to inherit `OPENAI_API_KEY` directly.
The current user explicitly authorized reuse of
`/users/wsun47/Modify_GR/.openai_env`; that file is not modified or copied.

## First allocation and continuation

From the deployed project directory, after assigning absolute paths to
`project_dir` and `campaign_dir` and creating a sibling `scheduler_logs`
directory, the first allocation is:

```sh
export DM_OPENAI_ENV_FILE=/users/wsun47/Modify_GR/.openai_env
sbatch --output="$(dirname "$campaign_dir")/scheduler_logs/slurm-%j.out" \
  "$project_dir/cluster/live500.sbatch" "$project_dir" "$campaign_dir" 3 0
```

This pauses after three rounds **within the final 500-slot contract**. Inspect
the summary, raw provider outcomes, validated proposals, physics failure types
and fit feedback. Do not change `max_rounds` from 3 to 500 on resume: it is 500
from the start. After the live smoke passes, continue the same output:

```sh
sbatch --output="$(dirname "$campaign_dir")/scheduler_logs/slurm-%j.out" \
  "$project_dir/cluster/live500.sbatch" "$project_dir" "$campaign_dir" 50 1
```

Alternatively, schedule `cluster/after_smoke.sbatch` with an `afterok`
dependency on the three-round job and `--kill-on-invalid-dep=yes`. This
read-only gate requires the declared number of real successful API replies,
no unknown work/provider errors, at least one scored candidate, and scored-fit
diagnostics reaching a later proposal context with the correct full-memory
hash. Native-validation rejections and numerical/physical candidate failures
are allowed: their accounting must match and their reasons must be visible in
the next saved context when one exists. They receive no score; they do not
block continuation merely for having failed. The optional third script argument
sets the inspection round count (default 3; use 6 after the recovery allocation).
Policy `feedback-integrity-2` replaces the initial zero-invalid-proposal rule;
the original blocked gate report is retained. Only then does it submit the
first 50-round continuation. It does not
certify model reasoning quality, convergence or a discovery. Use either this
gate or manual continuation, not both. The gate records `post_smoke_job_id.txt`
and refuses duplicate submissions; failed checks stop for inspection.

The final `1` permits bounded Slurm continuations after clean allocation
boundaries. Each job finishes at most 50 rounds, or stops starting rounds after
20 hours; each allocation requests 24 hours, one CPU and 16 GiB. This is a
serial feedback chain, not 500 concurrent agents. The previous local physics
points took roughly 5--11 seconds, but arbitrary supported amplitudes and
cluster performance can take longer; this is not a runtime guarantee.

Return code 75 means a clean allocation boundary and permits a continuation.
Code 76 means an explicit operator/scheduler signal and does not auto-submit.
Code 2 means blocked/error and does not auto-submit. Any unknown in-flight
work remains reserved; no automatic paid replay. A completed resume sends no
new API requests. An exclusive driver lock prevents two launchers interleaving
rounds in one output. Create `STOP_AFTER_ROUND` inside the campaign directory
to stop at the next round boundary; do not delete work journals to resume.

The unchanged driver also stops after three consecutive native-validation
errors, indicating repeated unusable proposal serialization/species cards.
This is separate from ordinary poor fits, physical rejections or numerical
nonconvergence, which are recorded and followed by the next proposal.

The API has a 500-request cap, 8192 output tokens/request, a 300000-byte context
limit and a 300-second timeout. Input tokens are separately billed. These
limits are not a quoted dollar cap. Model/service settings are explicitly
`gpt-6.1-sol`, medium reasoning and standard (`default`) service. No API tools,
shell execution, automatic retries or background-data editing are available.

## Inspecting results

`summary.json` separates completed slots, scored candidates, validation errors,
reserved/received/successful API requests, reported tokens, DE/physics/profile
work, numerical failures and unknown outcomes. `work.jsonl`, `rounds/`,
`memory/`, `contexts/` and SQLite checkpoints preserve detailed evidence.
The driver's latest allocation report is `<campaign_dir>.job_progress.json`.
Slurm logs and continuation IDs are in the sibling `scheduler_logs` directory.

Passing the 500-round synthetic orchestration test establishes control flow
and budget/resume behavior, not live reasoning quality, physical completeness,
500 distinct models or a discovery significance. `global_pvalue` remains null.

References: [OpenAI model specification](https://developers.openai.com/api/docs/models/gpt-6.1-sol)
and [Oscar batch submission](https://docs.ccv.brown.edu/oscar/submitting-jobs/batch).
# Optional eight-CPU execution adapter (2026-10-19)

**October 20 wall-time and credential update:** The whole-point parallel
`de_parallel8.sbatch` now requests 72 hours (8 CPUs, 32 GiB) and stops starting
new rounds after 68 hours of driver time. For the authorized long continuation,
pass `PROJECT CAMPAIGN_OUTPUT 500 1`: the existing campaign contract still caps
the cumulative run at 500 proposals/API calls. This removes the old 50-round
allocation boundary for that invocation, not the campaign budget. The serial
and historical adapter scripts retain their separate limits described above.
Use the authorized current file `/users/wsun47/.openai_env` through
`DM_OPENAI_ENV_FILE`. When a file is supplied, its contents must supply the key;
the batch no longer falls back to an inherited key. Switching credentials on
a running campaign requires a round-boundary handoff, not just editing a file.
See `docs/CLUSTER_72H_KEY_ROTATION_20261020.md` for the deployment procedure and
the distinction between a queued continuation and a verified live key switch.

**October 20 recovery:** On the first startup for an unverified identity,
`de_parallel8.sbatch` replays the 900 GeV profile regression from three independent
starts, runs full validation and the serial/eight-worker fixed-point comparison.
On continuation, `startup_validation.py` reuses that passed evidence only when
the scientific source, normalized campaign config, frozen inputs, validation
helpers/fixtures, dependency versions and platform identity match. It checks
the actual input hashes and environment on every startup, and verifies the
retained evidence file hashes; a missing, damaged or stale certificate causes
full validation. A changed immutable campaign contract blocks continuation
instead of migrating or resetting it. Failed checks never authorize the API.

Certificates and per-startup decisions are saved under the sibling
`scheduler_logs/startup_validation_cache/` and `scheduler_logs/startup_gate_*.json`.
An existing deployment can import its original passed records with
`--adopt-job ORIGINAL_JOB_ID --deployment-manifest ORIGINAL_UPLOAD_MANIFEST`;
the source snapshot, deployed validation helper hashes, original success
records and current frozen contract must all match. `--reuse-only` checks the
cache without running regression fits, the test suite, the benchmark or API.
Both modes leave the campaign output read only. The normal preflight, driver
resume/ledger checks, full memory, cumulative budgets and every candidate's
physical gates remain unchanged. Patch the on-disk batch script while a job is
running; its next auto-submitted continuation picks up the fix, so the current
candidate need not be interrupted. Tests for this operational helper are in
`cluster/test_startup_validation.py`, outside the immutable scientific source
fingerprint, and run explicitly with pytest.

Evaluator 0.21.4 refines
the optimizer's function tolerance without relaxing the KKT acceptance test
or changing any experimental input. `all_scored` in the execution certificate
is informational; exact typed outcomes, counters and successful controls for
every spin are still required. `feedback-integrity-3` accepts a live smoke
containing only diagnosed candidate failures if their feedback reaches later
contexts with exact accounting. It does not pretend those failures were scored.
Lost work, provider failures, changed contracts and missing feedback still stop.
The separate three-invalid-serialization streak policy is unchanged.
See `docs/PROFILE_RECOVERY_GOALS_20261020.md`.

`parallel8.sbatch` requests eight CPUs and runs the same campaign through
`parallel_campaign.py`. Only the existing pure unitarity energy/nucleon point
calculations are sent to eight spawned processes; DE remains immediate/serial,
and API requests, likelihood profiling and journal writes have one coordinator.
All 42 gate points and all original tolerances are retained. BLAS uses one
thread per process. A CPU allocation alone is not evidence of a speedup.

Before use, submit `benchmark_parallel8.sbatch PROJECT SAVED_SUMMARY NEW_OUTPUT`.
It makes no API requests, runs the adapter regression tests, and compares
serial/parallel reports for all three spins plus two full evaluator replays of
a saved live candidate. It writes an exact-equality/speed certificate. Run the
full scientific validator before resuming (the production batch does this).

The production invocation is:

```bash
sbatch --output=LOGDIR/slurm-%j.out cluster/parallel8.sbatch \
  PROJECT CAMPAIGN_OUTPUT 50 1 NEW_OUTPUT/certificate.json
```

Pass the already authorized private credential file via `DM_OPENAI_ENV_FILE`,
as for the serial batch. Do not place credentials in the repository or logs.
Switch only at a round boundary: create `CAMPAIGN_OUTPUT/STOP_AFTER_ROUND`, wait
for the old job to finish, preserve then remove that marker, and submit the
continuation. Do not run both drivers concurrently or reset the work journal.

The immutable scientific contract and cumulative 500-call cap are unchanged.
The new `execution_runtime/` entries separately record the execution adapter
hash, equivalence certificate, CPU count, worker PIDs, and starting round and
counters. Changing the adapter, scientific source/configuration, or experimental
inputs invalidates the certificate. Unknown worker failures stop at the next
round boundary and never count as a physical exclusion.

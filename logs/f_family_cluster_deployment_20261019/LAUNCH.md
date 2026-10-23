# Mixed-spin F-family campaign: cluster launch

Submitted on 2026-10-19 local / 2026-10-20 01:25:30 UTC.

- Project commit: `18500cf2559cc13bb3d26a2344e617f46e0cd7f8`.
- Source fingerprint: `5bae3ee492a9f679896c2d19146bb10933d79d424f7101ab3f6eb40a9042a5c4`.
- Main job: **7636312**, observed **RUNNING** on `node1835`, eight CPUs and 32 GiB.
- Feedback-integrity gate: **7636313**, pending successful completion of the main job.
- These observations confirm submission/startup, not completed live proposal rounds.

## Locations

Deployment base:
`/oscar/scratch/wsun47/aimplitude_freflect500_20261019_18500cf2`.

Project: `BASE/project`.
Campaign: `BASE/runs/live500`.
Scheduler logs: `BASE/runs/scheduler_logs`.
Deployment/environment/manifest evidence: `BASE/deployment`.

The configuration is
`configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json`.
The main job uses the committed `cluster/de_parallel8.sbatch`. Deployment-only
`check_smoke.py`, `after_smoke.sbatch`, and `submit.sh` adapt the existing tested
feedback-integrity gate to this explicit new configuration and entry point.

## Bounded execution

One mixed-spin campaign, maximum 500 proposal/API slots using `gpt-6.1-sol`,
medium reasoning and standard service. A continuous candidate has at most 500
DE evaluations with eight shared workers. At least 25% exploration remains
mandatory. Optional F-family reflection reviews each completed block of twenty
rounds in the next ordinary response; it adds no API calls.

The first allocation runs environment checks, the full validator, a physical
serial/parallel equality and throughput check, and preflight before any live
proposal. It then stops at three completed proposal slots. The dependent gate
requires real transport, consistent accounting, at least one scored candidate,
and scored diagnostics reaching a later context. It allows known candidate
rejections with intact feedback. A passing gate submits bounded 50-round
continuations within the same cumulative 500-slot contract. A failed gate or
provider/unknown-work error does not launch automatic retries.

Slurm continuations may also end at the driver's wall-time boundary. Operator
or scheduler stop signals remain explicit pauses, not automatic paid retries.
There is no assurance that all 500 proposals will be valid, scored, unique or
completed without intervention.

The previous campaign remains paused at 28 rounds with its stop marker and
original artifacts intact. Its calls remain recorded separately; no old source
checkpoint was migrated to this new grammar/configuration. Other projects and
their jobs were not changed.

## Deployment checks and transfer scope

Both independent Linux environments installed successfully. The deployed source
fingerprint matches the local 1293-test validated source. Seven gate tests also
passed on Linux. The explicit runtime manifest verifies 752 files with zero
mismatches. The read-only offline preflight passed all six checks, including
frozen forward inputs and complete-bin feedback. Full validation will run again
on the actual compute allocation; prior local tests do not replace it.

Original reference asset trees were copied to the new deployment. The subsequent
full historical-log rsync was intentionally interrupted because its remaining
mock histories are not needed to launch. No files were deleted. Current runtime
sources/configuration/benchmark scripts were then separately synchronized and
checksum-verified. Complete historical mock artifacts remain local and in
GitHub. The partial historical-log transfer is not a failed physics result.

Frozen dataset hash:
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Frozen background hash:
`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
Physics evaluator remains `deterministic-evaluator-0.21.3`; inference is
`approximate_recast`, with `global_pvalue=null`.

Credentials are loaded only by the compute job from the previously authorized
private environment file; no key was copied into this deployment or its records.

## Read-only status command

```bash
ssh -S /tmp/aimplitude-wsun47-ccv.sock wsun47@ssh.ccv.brown.edu \
  'squeue -j 7636312,7636313 -o "%.18i %.24j %.10T %.10M %.6C %R"'
```

After the gate passes, its `post_smoke_job_id.txt` and subsequent
`de8_continuation_job_ids.txt` in the scheduler-log directory identify later jobs.
The campaign summary and work ledger provide actual completed rounds and API
counts; submission alone is not evidence of paid calls or scientific results.

Latest confirmed startup: the compute-node environment check passed; the full validator is running. The live campaign directory has not yet been initialized, so no new proposal/API request had started at this observation. Slurm confirms NumCPUs=8 and CPUs/Task=8.

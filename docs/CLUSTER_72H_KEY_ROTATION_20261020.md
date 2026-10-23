# 72-hour allocation and credential rotation

## Authorized scope

The user requested 72-hour allocations and the newer OpenAI credential,
starting at the next round boundary. Continue the existing amplitude-first
campaign; preserve its scientific contract, data, backgrounds, memory,
checkpoints and cumulative 500-proposal / 500-API-call ceilings.

The intended credential source is `/users/wsun47/.openai_env`, whose key was
previously verified to differ from the legacy project file
`/users/wsun47/Modify_GR/.openai_env`. Do not copy, log or modify either key.
Do not stop or modify the separate Modified Gravity jobs.

## Allocation policy

- `cluster/de_parallel8.sbatch`: 72-hour Slurm wall limit, 8 CPUs, 32 GiB.
- Driver soft limit: 244800 seconds (68 hours), checked between rounds.
  The remaining four hours allow startup and the current round to finish;
  this is not a guarantee for an arbitrarily long candidate.
- For this continuation pass `500 1` as the per-allocation round ceiling and
  automatic-continuation flag. The immutable campaign still stops at 500
  cumulative attempts, not 500 additional attempts per allocation.
- A supplied credential file must define `OPENAI_API_KEY` itself; unset an
  inherited key before sourcing it so a missing entry cannot reuse the old key.

## Boundary handoff

1. Verify the active job, campaign identity, current summary, fresh credential
   file permissions and scheduler acceptance of a 72-hour request.
2. Retain the deployed batch script before replacing only that operational
   script. Verify that the startup-evidence helper is already deployed.
3. Submit the continuation held, dependent on successful completion of the
   current job, with `DM_OPENAI_ENV_FILE=/users/wsun47/.openai_env`.
4. Send `USR1` to the old batch shell, which forwards it to the campaign
   driver. Its existing handler finishes the current round, persists state,
   and exits with operator-stop code 76. The batch maps this to success and
   does not submit its own automatic continuation.
5. Release the held successor. Its dependency prevents overlapping drivers;
   it resumes the same output with the new credential and cumulative budget.
6. Verify the previous round completion, successor allocation/time limit,
   continuity of counters, and in-process credential equality without printing
   key material. Queue acceptance alone is not proof that a new-key API
   request has occurred.

## Validation and deployment record

Local preparation is complete. `bash -n cluster/de_parallel8.sbatch` and
`git diff --check` pass. The offline credential-loader, campaign boundary/resume
and startup-evidence tests pass: **41 passed, 1 deselected in 3.22 seconds**.
The deselected test is the full 500-slot mock run, already covered by the prior
scientific validation; this operation does not change scientific source/config.
The focused checks verify replacement of an inherited fake key, refusal to
run when the chosen file has no key, continuation with cumulative budgets,
operator stops and time-limit handling. No real API calls were made by testing.

SSH initially blocked deployment; the user subsequently reconnected.
Deployment was issued at **2026-10-20 21:42 EDT** (2026-10-21 01:42 UTC):

- Existing job: `7661012`, currently finishing round 30. Before the handoff,
  the saved summary contained 29 completed rounds and 29 completed API calls;
  round 30's provider result was already returned.
- New job: `7687182`, `aimplitude-de8-72h`, accepted with Slurm time limit
  `3-00:00:00` and dependency `afterok:7661012`.
- The successor was submitted held with the explicit current credential path,
  then `USR1` was sent to the old batch shell, then the successor was released.
  No candidate was forcibly cancelled and no campaign files were rewritten.
- The deployed operational script was backed up before atomic replacement.
  New batch SHA-256:
  `bfdc95da4d73eec03eda71859e54b823a23ca01aa44e149c86872be83ee9bc26`.
- Scientific contract SHA-256 retained at handoff:
  `38a7ed0587a1167403296837d498aa489f7e8cf740372a0583f3097249105bf1`.
- The existing verified-startup-evidence helper is deployed; a prior reuse
  record matched scientific source
  `882185c6bf5d7c06baf6fd43b187fe4c390e91e0acf69ff7581b61b95c6705eb`.

At **21:42:21 EDT**, old job `7661012` was still running and successor
`7687182` was pending on its dependency. The next proposal is expected to be
round 31 if round 30 completes normally. **A new-key API call has not yet been
verified**; queued-job acceptance is not reported as completed key rotation.

Local submission evidence: `logs/cluster_72h_key_rotation_20261020/submission.txt`.
Remote transition record and the preserved old batch script:
`/oscar/scratch/wsun47/aimplitude_recovery500_20261020_v0214/runs/scheduler_logs/key_rotation_72h_20261020/`.

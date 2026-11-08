# A/C SM-enabled cluster campaign: 200 proposal slots per arm

Explicit user authorization: run A and C on the cluster with real Claude Sonnet
API calls, 200 groups each, and pause for repair if problems occur.

## Frozen experiment and search

- Fresh isolated outputs; preserve all previous A/C runs and budgets. No old
  fitted winners are imported. Do not restart historical jobs.
- Use the validated evaluator 0.30.0 and the agent-selected-structure A/C entry
  semantics, not the historical fixed structural schedule. Both enable the
  existing SM competition/process registry and 54-category DM coverage, with
  at least 25% structural exploration. No new SM/DM quota is imposed.
- Each arm has at most 200 provider attempts, including invalid/failed calls.
  A DM batch has 400 DE attempts; C has 750 explicit distinct LLM points plus
  250 coordinator exploration points, without missing-point refill.
- SM process proposals consume one explicit parameter attempt and bounded
  nuisance profiling. Background/research proposals consume no DM points.
  Thus 200 proposal slots do not promise 200 completed DM batches. Point caps
  are 80000 for A and 200000 for C; no budget refunds or automatic retries.
- Only `anthropic:claude-sonnet-5-5`, using the previously authorized private
  `/users/wsun47/.anthropic_env`. Do not print, copy or rotate the credential.
- Keep all data, frozen response, other background components, auxiliary
  constraints, matching and unitarity thresholds unchanged. Process replacement
  avoids duplicate SM counts. No inference for missing ER/source inputs.
- q/reward stay paired and background-conditional. SM process q/reward remain
  null with sample/auxiliary NLL diagnostics. `approximate_recast`, no global p.

## Deployment and fault handling

- Each job requests 8 CPUs and at most 72 hours. One preparation job gates both
  search jobs on current-source full validation, operational tests, fresh
  matching/pole/fixed-forward/SM controls, and bound source/input/output checks.
- First API requests belong to the 200-slot budgets; no separate paid smoke.
- Provider/format/schema/infrastructure faults and numerical-unresolved batches
  trigger a durable shared stop marker. The peer completes any in-flight batch
  and stops before another proposal. Valid physical rejections and explicitly
  missing capabilities remain unscored and are not automatically called faults.
- Keep completed batches/checkpoints and all reserved work. Unknown outcomes
  must never be automatically replayed. No auto-resubmission loop.
- Slurm/operator signals stop at a round boundary without stopping the other
  arm as if a scientific fault occurred.
- Verify SSH, existing jobs and submission receipts before any submission;
  preserve per-job receipt updates to prevent duplicate submission.
- No restoration of the previously disabled Codex recurring monitor. The
  campaign carries its own fail-stop guard; this turn verifies startup and
  initial progress when authentication and scheduler access permit.

## Acceptance

Retain the passed local 1967-test physics receipt; science source stays frozen.
Test the new operational guard with mock A/C graphs, charged format failures,
numerical faults, missing inputs, peer stop, budgets and resume safety. Run fresh
cluster validation before any live generation. Record source, input and launcher
hashes, exact model, requested limits, preparation/search job IDs, and distinguish
scheduled jobs from actual provider attempts and completed physical batches.

# Live mixed-spin campaign: 500 proposal slots

## Authorization and frozen scientific scope

The user authorized a real OpenAI `gpt-6.1-sol` campaign on
`wsun47@ssh.ccv.brown.edu`, with 500 groups in one mixed-spin search.
Interpret one group as one proposal slot containing at most one amplitude
candidate, followed by bounded differential evolution (DE). Invalid proposals,
duplicates, unsupported physics and numerical failures remain recorded and
consume their slots. 500 slots do not mean 500 distinct or successful theories.
There are at most 500 API requests, including the initial live smoke rounds;
there are no automatic paid retries or extra API smoke calls.

Keep the current amplitude-first scalar, spin-1/2 and vector families, frozen
LZ inputs/background, lifetime/population checks, finite-energy coupled-channel
unitarity hard gate, reward and full-bin feedback. Do not modify theory,
detector, background or physical ranking to make a live proposal work.
The agent chooses structures and F expression ASTs; DE chooses approved
continuous coordinates. There is no executable model output or remote tool use.
Spin is chosen in a shared history, not in three isolated campaigns.

## Bounded execution design

- 500 rounds; one candidate per round; at most 500 Responses API calls.
- Exact requested model `gpt-6.1-sol`; medium reasoning, standard service tier;
  maximum 8192 output tokens/request and 300000 serialized context bytes.
- 8 DE population members, 4 generations: at most 40 objective points per
  candidate and 20000 DE/physics reservations overall. This is exploratory
  optimization, not a convergence or global-maximum certificate.
- At most 60003 profile starts (three per point plus the shared null) and
  300015000 reserved profile objective evaluations, 5000 per start.
- Persist provider requests/results, usage, full memory, physics outcomes,
  profile attempts and checkpoints. Resume must retain all budgets, source,
  configuration, dependency and input hashes. Never replay unknown paid work.
- Test an uninterrupted 500-slot synthetic orchestration and resumed execution
  without sending live requests. Run the full project validator before scans.
- On the cluster: check account/storage/Slurm/dependencies/API credentials and
  compute-node network first. Run the first live rounds within this same
  500-slot contract, inspect them, then continue the remaining budget.
- API/transport errors stop. Repeated local proposal-validation failures stop
  the cluster wrapper for diagnosis rather than wasting all 500 slots.
- Schedule bounded jobs using a persistent output directory, clean round
  boundaries and the existing exclusive lock. Do not perform physics scans on
  a shared login node. Keep credentials outside the repository and logs.

## Reporting and limitations

Report slots, returned proposals, unique candidate identities, scored theories,
DE points, unique physics calls, profile starts, objective calls and API token
usage separately. Preserve every rejected attempt. `approximate_recast` and
`global_pvalue=null` remain unchanged. A larger adaptive search is not a
calibrated discovery statistic or a proof of spin preference.

This document specifies requested work, not completed execution. Cluster access,
account model access and live-provider quality must be established by actual
checks; local mock success must never be labeled a completed live campaign.

## Reviewed smoke recovery, 2026-10-19

The initial gate stopped after three real responses: one scored baseline, one
native-validation failure corrected by the next proposal, and one numerical
partial-wave nonconvergence. Preserve every attempt and the 500-call cap.
After inspecting response/feedback artifacts, run only three further rounds
with automatic continuation disabled. Keep the same contract, source, frozen
inputs, unitarity tolerances and memory. Inspect whether numerical-failure
feedback leads to a scorable candidate before approving operational continuation.
Do not reinterpret the failed gate as passed or numerical failure as exclusion.
An isolated offline diagnostic is not a production evaluator change.

## Continuation policy clarification, 2026-10-19

The user clarified that failed candidates should feed the next proposal rather
than stop the search. Replace the initial zero-invalid-proposal smoke criterion
with `feedback-integrity-2`: preserve and count rejections, verify next-context
delivery of validation/numerical failure reasons, and continue on ordinary
candidate failure. Keep provider/unknown-work errors, source/config mismatches,
budget caps, explicit stops and the existing repeated-malformed-proposal guard.
After recovery rounds 4--6 finish, use the revised operational gate to authorize
the already requested bounded 50-round continuations up to the same 500 total.
No evaluator, data, physics criterion, reward, source hash or saved score changes.

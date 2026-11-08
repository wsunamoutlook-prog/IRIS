# B/C feedback-context recovery — 24 October 2026

## Failure and repair

B job 7903738 stopped after 14 proposal slots; C job 7904704 stopped after
21 slots. Both failed in the context node with `Essential context exceeds
declared byte budget`, before making the next provider call. This was not
a physical rejection, a failed likelihood profile, or an exhausted time limit.

The complete latest science/control diagnostic occupies approximately 169 KB.
Each selected historical point additionally repeated about 7 KB of diagnostic
summary, while relationship and structure lists grew. The previous selector
could not guarantee that its remaining context plus receipt fitted the cap.

The separately hashed coordinator adapter
`benchmarks/abc_bc_feedback_20261024.py` replaces only the uncompiled B/C
context node. All evaluation, proposal validation, memory-writing, graph routing
and budget nodes remain unchanged. The scientific source fingerprint remains
`2927355ba0a61956f887991edf46d2d39aaedf0f24e19716a22d578dceb0aee1`.

## Provider feedback now supplied

- Original grammar, parameter bounds, optimizer allocation, forced-support and
  exploration policy, unitarity rules and experiment contract.
- Current-arm coverage counts, outcome categories, best raw q and best penalized
  reward, identified separately. No historical winners from another run.
- Up to 24 exact parameter points: global best, relevant good/poor examples,
  recent work and distinct failure categories. Dense points may reduce this
  count to fit the bound; the receipt records the selection and omissions.
- Scalar likelihood decomposition at historical points, without duplicating
  their large diagnostic summaries.
- One complete latest diagnostic, including every science/control/empty bin,
  with the existing six-significant-digit display precision and full-precision
  artifact hash. The selection is the best-reward point in the latest scored
  round, not necessarily the historical winner.
- Up to six local relationship comparisons with BOTH actual parameter points
  present and their full-record hashes verified. Supported, contradicted and
  inconclusive comparisons are distinct; none is promoted to a universal law.
- Recent proposal errors and a separate missing-capability queue. Numerical
  failure and unavailable nuclear responses are not physical exclusions.

Selection is deterministic. It uses the full immutable history but sends only
selected evidence. Merely listing a file path does not give this provider file
access. No additional LLM summarizer, tool access or paid calls were introduced.
The primary context leaves transport/schema/receipt headroom within the original
300,000-byte declaration. An oversized mandatory diagnostic still fails safely
before any provider call; the adapter never silently removes bins to fit it.

## Tests and evidence

- Combined local regression: **79 passed**, covering the new feedback adapter,
  C numeric-row transport, existing joint workflow, parallel workers and budgets.
- Final focused regression after checkpoint-guard refinement: **14 passed**.
- 120-round / 600-point stress with the actual B/C bin maps: about **209 KB**,
  24 points and six comparisons; diagnostic hashes unchanged.
- 48-term dense-point stress with actual maps: actual serialized transport
  requests **288,825 bytes (B)** and **289,281 bytes (C)**; ten selected points,
  complete maps, decoded proposals validated, zero real API requests in this test.
- Mock context-node failure/resume retains the old ledger prefix and every
  completed round, with no repeated proposal or point evaluations.
- A's graph is identical; every non-context B/C NodeSpec is retained by identity.
  C continues to use no parameter DE.
- Long graph regression: **100 mock rounds per arm**, 800 synthetic parameter
  points per arm, resumed after the first round. Both finished with zero live
  calls and no unresolved work; the old round/ledger prefix was unchanged.
  Each complete group of four proposals in the adaptive phase retained exactly
  one forced-uniform exploration. This uses a three-structure mathematical
  fixture, not the experimental inventory and not a physical search result.

Detailed receipts and XML results are in
`benchmarks/BC_feedback_recovery_20261024/`.
The previous sandbox-limited validation (1592 passed, 16 worker PermissionErrors)
is retained separately there. It is not a physical or numerical fit failure.
The deployed identical scientific source already has a retained 1608-pass
validation certificate. The new unrestricted local validation also completed:
**1608 passed, zero failed, in 988.98 s**. Its logs, XML and summary are retained
in `full_validation/` alongside the preserved sandbox-only failure record.

## Continuation policy

The original stopped directories are retained. New run directories are
`run_B_feedback_v1` and `run_C_feedback_v1` under
`/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260`.
Copy verification hashes every original file before and after copying. The
read-only checkpoint audit requires the pending node to be exactly `context`.
The live activation receipt records the adapter hash and exact boundary.

B continues at round 15 with 14 used proposal reservations and 1300 parameter
attempts. C continues at round 22 with 21 proposal reservations and 1900 parameter
attempts. Past invalid proposals remain charged against the proposal allowance;
neither API calls nor points are reset. Each arm retains its original ceilings
of 100 proposals and 10,000 points, with eight CPUs and the remaining cumulative
72-hour allowance. A and D are not modified or restarted.

The low-level shared WorkLedger uses the legacy `assistant_file` kind for Claude;
its nested OpenAI-specific API counters are not authoritative for Claude usage.
Use the provider reservation count, saved transport responses and the joint-run
summary's `api_calls_reserved`/`api_transport_attempts`. Zero API calls in the
audit receipts refers to the read-only audit, not the earlier live run.

This is a feedback-version change during an ongoing search, not a fresh cold
start and not a clean fixed-policy ablation. The change must be declared in any
A/B/C/D comparison. Better search quality has not been established by software
tests. Physics, data, backgrounds and q/reward definitions are unchanged;
inference remains `approximate_recast`, with `global_pvalue=null`.

## Verified submission and checkpoint boundary

| Arm | New job | Resume round | Used proposals / points | Remaining wall limit |
|---|---:|---:|---:|---|
| B | 7907011 | 15 | 14 / 1300 | 70 h 43 min |
| C | 7907030 | 22 | 21 / 1900 | 71 h 01 min |

Both jobs were observed RUNNING. The Linux startup suites passed **79/79 in
B (38.19 s)** and **79/79 in C (30.75 s)**. Actual post-resume provider/evaluation
progress is verified separately from job submission and startup tests.

The actual failed-boundary contexts now contain 24 parameter points and six
relationships: B **230,646 bytes**, C **231,764 bytes**, including all latest
bin diagnostics. Both saved graphs were confirmed to have `next=(context,)`
and zero unresolved work reservations before activation.

The original 3,683 B files and 5,296 C files were hashed before and after copying,
and each copy matched. An additional startup check verified all 56 B / 83 C old
contract, round, point, context and provider-result files, plus unchanged ledger
prefixes. These numbers are preservation checks, not theory counts or physics
validation claims.

## Live continuation observed

`cluster_receipts/resume_snapshot_4.json` confirms real replies from
`claude-opus-5-5` for B round 15 and C round 22, neither with a provider failure
or output truncation. Both proposals passed validation and entered physical
evaluation. At that snapshot B had completed 51 new DE points and C 15 new
direct points; neither whole resumed round was yet finished. Old immutable
files and the ledger prefixes remained unchanged. A and D were still running
under their original job IDs.

This verifies actual continuation past the failed node, not just submission.
The search remains in progress; no improvement in the best q is inferred from
startup success or mock tests.

Final read-only snapshot (`cluster_receipts/resume_final.json`): B has completed
15 proposal slots and 1,477 parameter attempts, with its 16th real response
received and evaluation underway; C has completed 22 slots and 2,024 parameter
attempts, with its 23rd real response received. Thus both completed the first
resumed round and built the following feedback context successfully. Best q
remains 8.760463396630257 (B) and 8.781861669967839 (C) in that snapshot. The
old-file and ledger-prefix checks still pass; all four current jobs are RUNNING.

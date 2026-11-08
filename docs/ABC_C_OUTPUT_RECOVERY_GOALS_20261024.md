# C output-truncation recovery

The user authorizes repairing and resuming only C from its existing checkpoint.
A/B, the physical evaluator, data/background, unitarity, search policy, parameter
bounds, 100-call/10,000-point ceilings and 75+25 batch allocation are unchanged.

## Evidence and intended correction

C job 7903739 stopped after three billed proposal responses. Round 1 was a
malformed 14-point proposal; round 2 evaluated 100 points; round 3 returned an
incomplete response with 16,384 output tokens. All three calls count against
the original 100. No failed request is refunded or replayed. The old provider
did not retain stop_reason; exact-length output plus its rejection is evidence
of truncation, while the saved failure alone is not an exact stop-reason record.

Replace repeated per-point JSON field names and structure definitions with a
shared structure table and numeric parameter rows. Expand this wire encoding
losslessly into the existing strict JointProposal before any physical work.
Do not interpolate missing points, invent coefficients, partially score a
truncated response, increase output-token limits, or split one proposal into
unmetered extra API calls. Keep feedback, including all current bin arrays.
Record the supplemental transport version, request/response hashes and script
hashes explicitly while keeping the production source and scientific contract
unchanged. This is a transport repair, not evidence of a better search policy.

## Recovery and validation

- Verify the stopped C journal, results, checkpoint memory and contract hashes.
- Snapshot the stopped run before writing anything. Preserve all old immutable
  artifacts and the original failed summary/checkpoint.
- Add an audited checkpoint transition after the already-recorded round-3
  failure; the next new call is round 4, with 97 calls remaining. Do not replace
  round 3 or recompute round 2. Refuse unknown/unresolved transport work.
- Resume repeatedly without duplicate calls or points. Respect the cumulative
  caps, and keep known malformed/truncated output distinct from numerical or
  physical failures. Future known truncated responses should give feedback and
  consume their call; unknown transport outcomes still stop dispatch.
- Test the compact/full representation equivalence, strict shape/number/bounds
  rejection, real stopped-checkpoint recovery without network, mock failed-
  response recovery, cumulative budgets, and unchanged stored scores/hashes.
- Reuse the already-passed full regression only if the production source is
  exactly unchanged; separately run all new transport/recovery tests locally
  and on Linux before any live continuation.
- Resume C with 8 CPUs and the existing 72-hour resource envelope. Preserve the
  original allocation's elapsed time if a replacement job is required. No A/B
  edits, cancellation, restart, new calls or budget changes.

Inference remains approximate_recast and global_pvalue=null. Invalid proposals
leave the actual physics count below the common ceiling; do not fabricate work
to make the reported count 10,000.

## Additional issue found by the real-checkpoint rehearsal

Round 4's unchanged context builder trims to a whitespace-expanded size of
299,887 bytes, then appends the memory-selection receipt and fails its final
300,000-byte guard. The same complete context before that receipt is only
272,369 bytes in the compact JSON actually sent by the provider. The C-only
deployment adapter therefore makes the coordinator count compact JSON. It
does not change the 300,000-byte limit, remove bin arrays, round numbers, alter
the physical contract, or modify A/B's modules. The final provider size check
still applies after wire instructions are added. Context values remain plain
JSON; the selected memory count may increase within the same byte budget.
During trimming, a 4 kB serialization-size reserve covers the later memory
receipt and wire instructions. This reserve changes only byte accounting, not
the parsed context values; complete current-bin feedback remains mandatory.

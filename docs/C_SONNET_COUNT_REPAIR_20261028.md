# C explicit-point transport repair (2026-10-28)

## Evidence and goal

C proposal 4 returned 900 override rows rather than 750. Its response ended
normally (`end_turn`, 36542 output tokens); it was not a physics rejection or
an output-token timeout. The old transport asked for the count in prose but
its array schema did not enforce it. The runner then paused after one format
failure. Repair both issues, preserving all historical attempts.

## Frozen scope

- C only: 100 total proposal-call slots, four already consumed; continue at 5.
- Each accepted C proposal: 750 explicit agent points plus 250 broad points.
  No DE, interpolation, truncation, or generated replacement points in the agent
  portion. Existing physical validity gates still apply to every point.
- Model `claude-sonnet-5-5`; output ceiling 65536; one request per slot, no
  automatic paid retries. A is completed and must not be resubmitted.
- Physics, data, backgrounds, unitarity, structure schedule, memory, existing
  1000 attempts and original total budgets remain unchanged.
- Inference remains approximate_recast; global_pvalue=null.

## Transport construction

Replace the unconstrained row array with 15 required named blocks, each with
50 required named row slots. Every slot contains the existing explicit numeric
override array. All block/slot keys are mandatory; extra keys are forbidden.
Reuse block definitions to limit schema size. Bind round/memory hash to the
current context. Flatten slots in documented index order, then run the existing
decoder and all graph validators. No schema object may change a parameter value.

This uses object required keys rather than unsupported exact array-length
constraints. Provider schema enforcement is supplemented by strict local
validation, including duplicate-key rejection. Official reference:
https://platform.claude.com/docs/en/build-with-claude/structured-outputs

One known malformed response consumes its slot, contributes no scored points,
and enters failure feedback; continue to the next round. Pause after three
consecutive transport-format failures, with an explicit reason. Unknown
transport/authentication failures retain their existing no-retry stop behavior.

## Validation and continuation

Test lossless 750-point roundtrip, fixed counts, missing/extra/duplicate keys,
bad indices, original 900-row failure, failure streak reset, 1000-point graph
accounting and checkpoint resume. Preserve historical reports and parent runs.
Stage project_transport3 and run_C_transport3 separately. Check unchanged core
source against the existing full validation and rerun transport/graph tests on
Linux before submitting one 8-CPU, 32-GB, 72-hour C continuation. Check the first
new live response and accounting before declaring live repair verified.

## Live schema correction

The first production request with the 15-by-50 schema was rejected by the
provider with HTTP400: "compiled grammar is too large". It produced no response
tokens or physics points; proposal slot 5 remains consumed for conservative
accounting. Local shape tests are not evidence of provider grammar compilation.

Revision 4 changes only the transport tree to 5 x 5 x 5 x 6 mandatory slots,
with at most six keys per object. The number and explicit contents of points
stay identical. Preserve run_C_transport3 and its diagnosed failure; copy it to
run_C_transport4 and append a new LangGraph checkpoint pointing to round 6 using
the public update_state API. Memory and all old reservations remain unchanged.
Only a completed known HTTP400 grammar rejection is eligible for this recovery;
unknown transport outcomes are not retried. 95 proposal slots remain.

## Final transport: bounded blocks, locally enforced exact counts

The provider also rejected the 5x5x5x6 expanded grammar at proposal 6 with the
same known HTTP400. Preserve that request and reservation too. Do not claim
provider-side exact 750-row grammar support.

Revision 5 uses 30 mandatory blocks (5 outer x 6 inner keys), each containing
25 explicit override rows. The provider schema enforces the block keys and
numeric row types; **the existing local parser enforces 25 rows per block and
750 total**, plus all metadata/parameter checks. This is not a server-side array
length guarantee. Blocks are small enough to count explicitly in the prompt;
invalid blocks still produce an unscored proposal, never a truncated batch.
One known format failure advances with feedback; three consecutive failures
pause. No hidden corrective calls, synthesized points or budget increases.

Continue from round 7 with six reservations and 1000 prior point attempts
preserved (94 remaining call slots), using the already tested known-HTTP400
checkpoint recovery. A and every earlier source/output remain unchanged.

# A/C SM200 prompt-JSON repair

The first repair did not resolve the provider incompatibility. Preparation
8331608 passed its fresh complete 1967-test suite, related tests, matching/pole,
fixed DM/SM checks and actual-checkpoint startup preflights. Nevertheless A
round 2 and C round 1 received the exact known HTTP 400 compiled-grammar-size
rejection at 2026-11-04 09:03:51 UTC; both jobs stopped with exit 2. They were
already in flight when the peer fault marker was published. There are no new
physical results. Source 9345031b6ca4f1421173c5f38c0c9ad865a03951266cb0aca4ce9c1d5a68eb27,
evaluator deterministic-evaluator-0.30.0, dataset
7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e.

Full downloaded ledgers validate all result hashes and confirm A two / C one
charged calls, all closed, no unknown work, zero point/physics/profile work.
Archive prompt_repair_parent_20261104/parent.tar has SHA-256
92e15541001a40ec325b52521a9c8c7de7d10d96b93af9af5623a65b374fa26c.
All prior histories, receipts, checkpoints, source snapshots and STOP markers
are preserved. No failed call is refunded or replayed.

## Transport-only change

The opt-in mode sends ordinary Messages JSON text without output_config.format
or tools. The exact wire schema is included in the bounded prompt, along with
instructions requiring one JSON object. Existing model, effort and token caps
remain unchanged. A local finite schema validator rejects wrong types, missing
or extra fields and undeclared enum values before unchanged wire/native physics
validators. There is no fence extraction, coercion, field completion, point
refill or automatic retry. Native nullable values retain the previously tested
zero/singleton array transport encoding.

Official API documentation identifies output_config.format as the optional
structured-output compilation path. Ordinary text responses may be malformed;
the new local gates reject those before physics. This repair removes the
requested grammar compilation path, but does not establish live success.
References: https://platform.claude.com/docs/en/api/messages and
https://platform.claude.com/docs/en/build-with-claude/structured-outputs.

The exact A2/C1 closed-rejection migration preserves original 200-slot budgets,
advancing to A3/C2 with 198/199 slots left. Other errors, unknown outcomes,
unfinished work or changed science/configuration cannot be migrated.

## Validation so far

The final related suite passed 220 tests in 252.49 seconds, including exact
three-spin/contact/pole transport, malformed output refusal and budget-preserving
migration. The earlier 25 focused tests overlap and are not added to that count.
Actual downloaded checkpoints passed migration and startup/next-context
preflights with zero provider or physical calls: A3 outbound 97632 bytes, C2
128776 bytes; C's 750 mock explicit points decoded exactly. Both requests omit
the API format field. Cold first/200th DM and SM contexts also passed.

The initial local replay completed both arm preflights but its report wrapper
looked for a remote-only expected_SM_experiment.json at the local project root.
The v1 copy is preserved. The v2 wrapper reads the downloaded immutable
contract experiment and checks its hash against the parent preparation; it
passed. No scientific input, runtime code or tolerance was changed for this.

At 2026-11-04 09:52:51 UTC the isolated deployment `project_prompt1` was verified
with preparation 8333551 RUNNING on node1849 (eight CPUs). A 8333552 and C 8333553
are PENDING on afterok:8333551, eight CPUs/72 hours each. Authoritative receipt:
`benchmarks/AC_SM200_20261103/submission_prompt1.json`; parent `schema_campaign1`
is untouched. All 4228 immutable files were verified during staging. Manifest
SHA-256: 2dfbb993cfd43c4660b73e6672b10d0cba228b0481dc7d6e2b334dfac12daf73.

Fresh full validation and matching/pole/fixed-forward checks remain required
before live continuation. At that query only the environment check had reported;
the new validation summary/preparation and output directories did not yet exist.
No new API or physics work has occurred. The old deployment's passes are not
claimed for the new one. All scores remain approximate_recast/global_pvalue=null,
and recurring monitoring is off. Query: status_prompt1_20261104T095251Z.json.

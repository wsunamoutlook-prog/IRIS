# A/C SM200 unattended context-capacity repair

The user observed that the campaign stops when monitoring is absent. The
on-demand check at 2026-11-09 03:32 UTC (November 8, 21:32 CST) confirmed no
progress beyond A93/C46. C47 failed before a provider call: mandatory context
needed 280770 bytes, against an internal allowance of 276000 bytes. The
shared stop subsequently ended A at its closed boundary.

Repair scope:

- Represent repeated advisory history and finite matching certificates as
  readable, lossless JSON tables/references. Keep the 300000-byte limit.
- Bound the advisory scoreboard to 8000 encoded bytes / 64 rows, prioritizing
  recent and best results and category/background champions. Report the exact
  retained rounds, omission count and full-history hash. Keep the complete
  on-disk history, native coverage, seen IDs and parameter retrieval unchanged.
- Preserve native operator registry, eligibility, all bounds, category policy,
  every diagnostic bin, provider-view precision, scores and charged budgets.
- Build actual-history preflights with all parameter records and complete
  latest diagnostics; the previous framing preflight passed empty points and
  diagnostics and therefore did not exercise this failure path.
- Keep verified local pre-provider context-capacity failures isolated to their
  affected arm. Unknown provider outcomes and integrity failures retain the
  shared stop; do not silently discard work or retry a paid request.
- Preserve original stopped projects, contracts, journals, checkpoints and
  historical outputs. Stage an isolated deployment and verify continuation.
- Verify the actual C47 payload and late 200-round history sizes, including
  145 distinct dense 48-operator supports, run focused
  and related regressions, then confirm C passes its old stopping point and
  reaches a subsequent context. No standing or periodic automation is created.

Scientific identity remains deterministic-evaluator-0.30.1, source
`d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`, dataset
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`,
`approximate_recast`, global_pvalue=null. Existing 1976-test science validation
may be reused only after unchanged code, input and environment verification;
operational presentation, continuation and actual-context tests must be fresh.

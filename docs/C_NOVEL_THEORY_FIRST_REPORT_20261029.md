# C: new structures before parameter revisits — local verification

## Result and deployment status

Implemented the user's selected allocation: **1000 parameter attempts per
structure**, with cross-round structural novelty enforced. The code is opt-in as
`structure_policy=novelty_first_v1`. A and the old matched A/C protocol retain
their old behavior. No cluster job was submitted or resumed and no paid proposal
call was issued during this revision. The new continuation helper is tested with
mock checkpoints; production migration has not yet been performed.

Goal: `docs/C_NOVEL_THEORY_FIRST_GOALS_20261029.md`.

## What changed

1. A structure key includes spin family, elastic/endo/exo branch, sorted contact
   generator IDs and degrees, and registered scalar-pole count. Existing species
   restrictions remain implicit in the unchanged registry. Names, ordering,
   masses, splitting magnitudes and coefficients do not create a new key.
2. At exploitation rounds the agent receives at most 12 unseen constructions.
   Up to half are one-coordinate edits of high-q within-run parents, with the
   rest drawn independently in cardinality strata. The agent chooses among these
   using the existing structure/coefficient and combination feedback. It then
   supplies parameters for that one structure. This is a bounded frontier, not
   unrestricted invention or a claim that the displayed entries exhaust physics.
3. Every fourth proposal, starting at round 1, forces score-independent uniform
   sampling over the remaining encoded structures in the scheduled spin/branch.
   The existing spin scheduling and evidence requirements for reallocation remain.
4. A previously evaluated structure cannot be revisited while any structure in
   the declared finite universe is unseen. Exhaustion is checked against the
   exact combinatorial count, not an empty displayed frontier. This universe is
   enormously larger than a 100-round run. Keys are construction families, not a
   quotient by all physical identities; redundant or zero-coefficient choices
   must not be called independent discoveries.
5. Each selected structure still receives 1000 attempts: normally 750 agent
   points and 250 coordinator-uniform points. Duplicate full parameter vectors
   become aliases before scoring. The uniform allocation fills the resulting
   shortage, with provenance recorded; no filled point is attributed to the AI.
   All supplied rows still pass numeric and bound checks. Comparison references
   are remapped, and comparisons of a point with its alias are inconclusive.
6. Output errors now retain actionable transport diagnostics in memory. They
   do not count as tested theories or physical exclusions. Completed unsupported
   or numerically unresolved attempts retain their status. Genuine provider/auth
   or unknown-call failures still stop rather than silently consume paid retries.

The supported amplitude grammar is unchanged: C/P/CP, existing constant/linear-t
contact constructions and at most two registered scalar t-channel poles. Loops
remain outside this scoring grammar. Neither the native matching gates nor
unitarity thresholds were relaxed. Search optimizes q; reward remains recorded
as a separate diagnostic.

## Verification

| Check | Result | Evidence |
|---|---|---|
| Legacy and new workflow regression | 151 passed | `benchmarks/novel_theory_20261029/regression_parallel.xml` |
| Final transport, novelty and continuation tests | 37 passed | `benchmarks/novel_theory_20261029/final_targeted.xml` |
| Full-size local mock | 20 rounds, 20 distinct structures, 20,000 attempts | `benchmarks/novel_theory_20261029/mock20_full1000/summary.json` |
| Exploration and allocation | 5 forced exploration rounds; scalar/fermion/vector 7/7/6; every batch 1000 distinct points and at least 250 broad points | `benchmarks/novel_theory_20261029/acceptance.json` |
| Closed-checkpoint migration | Original history, ledger, 1000-point batches and original call/point caps preserved; next round resumes without reset | `tests/test_novel_theory.py::test_migration_preserves_history_and_original_budgets` |

The 37 tests overlap the 151 regression tests; these counts must not be added
as independent coverage. The first sandboxed regression had 10 process-socket
permission failures. The same suite passed when local multiprocessing sockets
were permitted. Both logs are preserved.

The full-size run is a **mathematical mock**, not a physical LZ fit or evidence
that learning improved q. Its identifiers are:

- inference tier: `synthetic_test`; `physical=false`; `global_pvalue=null`;
- dataset: `joint-mathematical-fixture-v1`;
- evaluator version: `deterministic-evaluator-0.28.1` (mock evaluator used);
- executed source: `8da2ef317b0ed90fd55e19085ebed46435d4dd63a385c8ef05ceda51309581f5`;
- final source including additional test assertions:
  `e0908438cc7a5db8b16806f6da1811de7c32cd8650b83f7bd7c567042ceffaba`.

The full-size mock preceded the final resume/transport assertions and associated
driver/prompt fixes. The final 37-test run verifies those later changes. No new
physical best-q or reward is reported from these mock scores.

### Replay of the actual failure

Read-only replay of the three saved real provider outputs succeeded without
another API call:

| Old round | Supplied rows | Distinct retained agent points | Duplicate extras | Resulting broad allocation |
|---|---:|---:|---:|---:|
| 22 | 750 | 728 | 22 | 272 |
| 23 | 750 | 727 | 23 | 273 |
| 24 | 750 | 739 | 11 | 261 |

Evidence: `benchmarks/novel_theory_20261029/real_replay.json` and preserved raw
outputs under `real_transport/`. This replay establishes transport recovery only;
these historical proposals were not scored or retroactively added to results.

## Continuation and limits

`cluster/c_novelty_resume.py` prepares a separate output directory from a closed
checkpoint, preserving prior files, memory and ledger. It changes only the
structural policy and stores the old contract alongside the new one. A physical
migration requires the matching parent source, unchanged non-search physics
modules, full current-source validation, matching inventory and pole certificate.
`cluster/c_novelty_20261029.py --resume` reads the saved allocation rather than
resetting budgets from CLI defaults. Neither helper submits Slurm automatically.

The last inspected old C checkpoint has 24 proposal reservations and ten
completed 1000-point batches. Its original caps are 100 proposal calls and
100,000 parameter attempts. A verified continuation would retain those caps:
at most 76 further proposal slots and 90,000 unused point attempts, without
reclaiming already spent failed-output calls. It would be a warm continuation
under a new search policy, not the old matched A/C comparison or a new cold start.

No new experimental validation is implied. Production remains
`approximate_recast`, with the existing input limitations and
`global_pvalue=null`. Production dataset, background and response are unchanged:

- dataset `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`;
- background `1ab06e42cc51aba39750b2500edb83ed2365d050b1d6474de9effed08e3be860`;
- kernel `c7a68b9a495db4b639a7c97b7fff984920af01406e1f6c6c9961b08a592c2b09`.

Local mock entry point (use a fresh output directory):

```sh
.venv/bin/python -m cluster.c_novelty_20261029 --mode mock --rounds 20 --workers 2 --output benchmarks/novelty_mock_next
```

The remaining unverified step is real-provider selection quality and physical
runtime under this policy. Only a validated production continuation can establish
whether it improves results or reduces wasted wall time on the real experiment.

# Search design repair — 22 October 2026

## Scope and preserved inputs

This implements `SEARCH_REPAIR_GOALS_20261022.md` and the preceding design audit.
It changes proposal instructions, allocation, memory, reward bookkeeping and
the driver lifetime. It does not change the amplitude-first construction,
amplitude evaluation, matching, experimental data, background, profiling
objective, or unitarity policy. No paid API request or cluster deployment was
made. The existing round-100 arrangement was not touched.

The pre-change source, tests and validation records are retained in
`logs/search_repair_20261022/baseline/`. A comparison against that baseline
finds 98 unchanged Python source files. In particular, the AST of
`UnifiedEvaluator._evaluate`, which performs the physical evaluation and
profiling, is unchanged. See `source_change_scope.json` for the full inventory.
Previously uncommitted work, including the note and cluster scripts, is not
part of this repair.

## Implemented changes

| Audit problem | Repair | Evidence |
|---|---|---|
| Provider schemas gave syntax without enough physics | Every proposal now includes momenta, metric, spinor normalization, basis indexing and contractions, dimensional conventions, per-family x/y definitions, species/reverse-channel rules, permitted F grammar, and a scoped scoring map | `agent_physics_contract.py`; schema-parsed ordinary examples; `test_search_repair.py` |
| PP polynomial variants met the 25% quota while other spins/branches were absent | Keep the quota, require exploratory proposals to target the least-scored spin/branch cell, and count native covariant mechanisms separately from F support and parameter cells | `exploration_policy.py`, `search_semantics.py`; collapsed-history regression |
| Many variants of a high-scoring mechanism crowded out other parents | Reserve parents for distinct sectors and native mechanisms before filling remaining places by score; retain inverse-rank weighting | Parent-pool regression with many PP variants and one SP |
| Diverse historical amplitudes disappeared from context | Always send a compact coverage census, then prioritize sector/mechanism representatives; compress generation traces and duplicate metadata before removing cards | Archived rounds 21/41/61/77 replayed within 300,000 bytes, preserving SP round 13's full card and all current bin feedback |
| Reward changed when a parameter was frozen, or a coefficient started at zero | Compute structural cost from the evaluated card; ignore the DE-coordinate subset and seed; combine exact polynomial algebra and identical native covariants | Same trial through free/frozen/zero-seed proposals gives one physical cache call and identical rewards |
| Driver recreated ledger/evaluator/pool every round | One `CampaignSession` holds the run lock and resources across round-boundary checkpoints | Constructor counts, worker PID reuse, stop/resume and corruption tests; two paired timing trials |

The provider still constructs amplitudes from covariants and coefficient ASTs.
The new examples are not historical winners and do not restrict it to a small
interaction menu. Reflection after 20 rounds also receives the coverage
information and is instructed to consider missing sectors even if it declines
to propose a new F family. Validation of new families remains mandatory.

### What “coverage” means

The first census has nine coarse cells: spin 0, 1/2, 1 crossed with elastic,
endothermic and exothermic scattering. Exploration chooses the cell with the
fewest scored candidates; attempted counts break ties. An unsupported or
numerically unresolved attempt does not become a scored point or an exclusion.
Once all nine have a score, alternating exploration slots must also change
native covariant content. Polynomial/parameter novelty continues to be tracked.

These are allocation rules, not completeness proofs. The census does not cover
every species, every coefficient function, every direction of the generic
basis, or every interference pattern. Mechanism identity is based on native
covariants, not a quotient by all on-shell equivalences. Parameter-cell novelty
still tracks mass and splitting rather than the whole coefficient volume.

### Reward definition

For a feasible scored trial, the reward is still

```
reward = q - complexity_weight * C
C = nonzero native covariants + 0.5 * real polynomial slots
    + 4 * exchange blocks + 1 (mass) + 1 (normalization)
    + 1 if delta != 0
```

Fixed and optimized slots are charged alike. Exact polynomial cancellations
and repeated identical covariants are combined before counting; correlated
macros are evaluated after native expansion. Zero initial values cannot reduce
the cost of a later nonzero evaluated coefficient. Feasibility gates remain
hard constraints: no reward can buy acceptance after physical rejection, and
numerical/unsupported outcomes still have no physical score.

This is a declared structural regularizer, not AIC, BIC, a count of identifiable
parameters or a basis-independent measure of physical complexity. In
particular it does not solve all Fierz/Ward/basis-change redundancies. Do not
compare rewards across old and new contracts as if the statistic were unchanged;
compare q separately. The version is `evaluated-structural-cost-2`.

### Persistence and local timing

The durable journal and result files remain authoritative. A real process
restart still checks the entire journal chain and all completed result hashes;
unknown reserved work is never automatically repeated. During a session the
driver checks the journal signature at round boundaries, verifies accessed
cached results, and retains the lock. Source/config/data/provider identities
remain enforced. SQLite checkpoints are reopened at boundaries and the source
fingerprint is still checked; this is not elimination of every per-round cost.

Two 20-round paired runs using the same synthetic objective gave:

| Repetition | Fresh session each round | Persistent session | Ledger/evaluator constructors |
|---|---:|---:|---|
| 1 | 1.826 s | 1.214 s | 20 each -> 1 each |
| 2 | 1.728 s | 1.228 s | 20 each -> 1 each |

Memory and budget counters were identical in all four runs. This establishes
resource reuse and a small local timing improvement. It does not measure the
large live journal, the cluster filesystem, LLM latency or full DE speedup.
Artifacts: `benchmarks/search_repair_runtime_verified_20261022/summary.json`.

## Validation record

Full validation completed with **1311 passed, 0 failed, 0 skipped**, in 766.57 s.
The validated source hash is
`ddcdf6f95c63aaa228efe42b8ee3ef91716375444c4eab563794c392be4c4c9d`.
The new regression file contains eight tests; the full suite also exercises
existing matching, unitarity, parallel DE, family reflection and failure logic.

Commands (from the project root):

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/search_repair_runtime_20261022.py
.venv/bin/python benchmarks/search_repair_20261022.py
```

Validation logs are retained under `logs/search_repair_20261022/`, separately
from the saved pre-change records. Early targeted tests exposed a half-spin
sector parsing bug and missing scalar/vector transition species in the new
mock fixture; these were fixed before full validation. Two existing fixture
expectations were updated for the larger documented grammar and the new
coverage allocation. The first real-evaluator integration attempt completed
the four q controls, then correctly refused a mock provider's default context
budget, which was too small for full LZ bin feedback. The benchmark now uses
the same 300 KB budget as the live configuration. That failed attempt remains
in `benchmarks/search_repair_verified_20261022/`; no physics gate was relaxed.

The final bounded integration artifacts are in
`benchmarks/search_repair_verified_20261022_v2/`. Four historically seeded fixed
cards were replayed with amplitude normalization and background profiled by the
unchanged evaluator. The predeclared absolute tolerance was `1e-4`:

| Control | Replayed q | Difference from pre-repair replay | New reward |
|---|---:|---:|---:|
| Spin 0, endothermic P | 8.87370734546289 | 0 | 8.54870734546289 |
| Spin 1/2, endothermic SP | 8.873707285486262 | 0 | 8.548707285486262 |
| Spin 1, endothermic I–P | 8.873707265189523 | 0 | 8.548707265189524 |
| Live round 68, elastic PP | 8.08131117312405 | 0 | 7.806311173124049 |

These are regressions, not new searches. The first three have cost 6.5, the last
5.5, with weight 0.05. Their q values retain the previous inference limitations.
Each four-control replay used 4 physical evaluations and 9 profile reservations,
with 359 optimizer objective evaluations and no DE/provider calls.

Dataset, background, response-kernel, nuclear-manifest, auxiliary/template and
unitarity-policy identities were asserted equal to the audit. In particular:

```
dataset    7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e
background bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d
```

Two 36-round mock proposal campaigns used the real frozen-data evaluator:
one uninterrupted, the other restarted after round 18. Both completed 36 scored
candidates with zero invalid proposals, exactly 25% admitted exploration, all
nine spin/branch cells scored, and identical memory and counters. Each used
36 fixed-point optimizer evaluations, 9 unique physical evaluations and
10 profile reservations (663 profile objective calls). No paid calls or toys.
The fixed mock points deliberately use simple supported S-type constructions,
mass 1800 GeV and delta 0 or +/-50 keV; they are not searches over the entire
declared physical range or tests of autonomous model creativity.

The separate 12-round, two-worker DE check completed in 296.06 s, with
population 5 and one update generation per round. It completed 120 DE point
evaluations, all scored, covering all three spins; 108 required distinct
physical evaluations. It made 122 profile reservations and 6,563 actual profile
objective calls. There were zero invalid proposals, zero unresolved work
reservations, and exactly 25% admitted exploration. This is deliberately
smaller than the production 500-point candidate budget, with F-family
reflection disabled; reflection remains covered by the full suite's offline
tests. The proposals are scripted, so no search-quality or new-best claim is
made. No paid API calls or toys were used in any of these checks.

Additional offline checks:

- `context_replay_final.json`: old round-21/41/61/77 contexts rebuilt with the
  full archived memory and new instructions; 297,252–299,955 bytes. Every one
  preserves round 13's SP card and the complete current bin map.
- `post_coverage_admission.json`: after the nine-sector fixture, an otherwise
  legal polynomial-only variant is rejected when new covariant content is
  required; a P direction replacing S is admitted. This is admission validation,
  not a fit or evidence that those directions are physically distinguishable.
- `context_500_capacity.json`: a synthetic 500-entry history with 125 distinct
  native three-direction supports fits in 299,855 bytes, sending 25 compact
  entries, 32 mechanism summaries and the full current bin feedback. Counts use
  the complete history. This is a representative size test, not a proof that
  every possible 500-entry history fits; oversized essential context still
  stops explicitly instead of silently dropping physics or bin information.

## Versions and deployment boundary

New evaluator result version: `deterministic-evaluator-0.22.0`.
New proposal grammar: `unified-amplitude-proposal-11`.
New allocation policy: `quarter-exploration-2-physical-coverage`.
These identities invalidate old score/search contracts even though physical q
is intended to remain unchanged. An existing live output directory must not be
silently resumed with the new semantics. Use a fresh campaign or an explicit,
audited migration; this repair does neither on the cluster.

The remaining scientific test is a new, budget-matched real-provider campaign
against controlled baselines. Offline protocol tests cannot establish that an
LLM will find the historical optimum, improve its best q, or discover new
physics. Real-data controls retain `approximate_recast` and
`global_pvalue=null`; no new statistical calibration is claimed.

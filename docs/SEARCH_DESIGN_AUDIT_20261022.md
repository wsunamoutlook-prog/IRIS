# Live search design audit — 22 October 2026

## Scope and result

This is an audit, not a new search campaign. It does not change the live provider,
search policy, evaluator, unitarity gate, data, background, or prior results. The
existing cluster job remains scheduled to stop after round 100. No paid API call,
DE scan, or toy was started for this audit.

**The historical higher conditional likelihood is still attainable by the exact
current evaluator. The live search has failed to cover that part of the declared
space.** This does not establish a global optimum, new physics, or independent
physical validation of the historical candidate.

The coverage snapshot is deliberately fixed at rounds **1–76**, taken from the
downloaded round-77 summary. At the later read on 2026-10-22 15:34:43 UTC, Slurm job
7713158 was RUNNING on 8 CPUs, with 77 rounds complete and a 72-hour allocation.
The round-100 controller was armed. A checkpoint summary's `paused` state is a
round boundary, not evidence that this Slurm job has stopped.

## 1. Controlled replay: old and current candidates under the same evaluator

Four fixed cards were evaluated locally. Masses, splittings, and F coefficients
were retained; amplitude normalization and background nuisance parameters were
profiled using the current engine. The absolute q tolerance was declared as
`1e-4` in `fixed_replay/protocol.json` before evaluation.

| Control | Recorded q | Current replay q | Absolute difference |
|---|---:|---:|---:|
| Historical spin 0, endothermic P | 8.87370734546289 | 8.87370734546289 | 0 |
| Historical spin 1/2, endothermic SP | 8.873707285486262 | 8.873707285486262 | 0 |
| Historical spin 1, endothermic I–P | 8.873707265189523 | 8.873707265189523 | 0 |
| Live round 68, elastic spin 1/2 PP | 8.081311173127688 | 8.08131117312405 | 3.64e-12 |

The historical spin-1/2 control has m=750 GeV and delta=+346.958510970564 keV.
With x=-t/(0.25 GeV)^2 its SP coefficient is

```
F_p/G = 1 - 0.7 x
F_n/G = -1.5473044118666357 + 1.424744058084213 x
        + i 0.012602804456284478
G = 0.07508719952387718 GeV^-2  (profiled normalization)
```

It predicts about 0.9572 selected signal events and saturates the configured
partial-wave bound of 0.5. The current PP control predicts about 2.5363 selected
signal events, with fitted bound about 0.3032. A larger event count is not a
larger likelihood gain: the distribution across observed and empty bins matters.

The gate is the existing **minimal nucleon tree-channel hypothesis**, with the
declared kinetic-energy grid through 0.5 GeV and geometric midpoints. Passing it
does not certify unitarity at arbitrary energies or in undeclared channels.
Historical additional 1 GeV tests must not be replaced by this narrower pass.

All four cards also parse with the current native schemas. The three historical
cards are admitted as new structures by the current round-77 exploration policy.
They were not made legal by changing a gate or loosening a bound.

Audit work counters: 4 physics evaluations, 9 profile reservations, 359 profile
objective evaluations, zero provider calls, zero DE calls, zero toys. These are
fixed-point replays, not four new AI discoveries. The q comparison deliberately
does not compare rewards from different choices of active DE coordinates.

## 2. Confirmed coverage failure

| Through round 76 | Count |
|---|---:|
| Round slots | 76 |
| Candidates entering evaluation | 73 |
| Candidates with at least one scored point | 72 |
| DE point evaluations | 36,050 |
| Scored native support identities | 12 |
| New-structure exploration admissions, including unscored attempts | 13 |
| Admitted exploration fraction | 19/73 = 26.03% |

The 72 scored candidates contain only:

| Spin / process / covariant | Scored candidates |
|---|---:|
| Spin 1/2, elastic SS | 7 |
| Spin 1/2, elastic PS | 6 |
| Spin 1/2, elastic PP | 58 |
| Spin 1/2, elastic SP | 1 |
| Spin 0, spin 1, either nonelastic branch | 0 |
| Multiple simultaneous spin covariants or exchange blocks | 0 |

Round 18 adds one attempted elastic PP*y candidate, all 50 of whose points were
unsupported. Thus there were 59 evaluated PP proposals, of which 58 scored.
All 73 evaluated candidates used the real-coefficient `fermion`/FCandidate
interface; none used `fermion_local`, which supports the complex historical SP
card. Native support identities include changes to polynomial support and are
not counts of inequivalent particle theories or independent discoveries.

Round 13's sole SP trial was elastic, real, and constant in F. It reached
q=5.112144454433974, with mass about 86,634 GeV. It did not test the historical
endothermic complex linear SP candidate and cannot exclude that family.

Two proposals failed native validation (rounds 3 and 17); round 46 had an
authentication error. These failures do not explain the systematic lack of
other spins or branches. Unsupported matching at round 18 was correctly labeled
unsupported, not physical exclusion.

### P1: the exploration quota measures a weaker property than intended

`exploration_policy.py:127–200` accepts either a new native polynomial/exchange
support or a new mass/splitting cell. Hence many PP polynomial variants can meet
the 25% rule without ever changing spin, branch, or nuclear response mechanism.
No rule requires filling missing physical sectors.

Exploitation samples the highest-reward eight distinct support identities and
requires retaining the parent's family, species, branch, and support. All eight
parents in the actual round-77 context are PP: rounds 32, 61, 67, 68, 70, 73, 75,
and 76. This creates an explicit feedback mechanism for the observed collapse:
most future slots must remain PP, while exploration can also remain PP.

DE cannot fix this. `unified_schema.py:134–138` keeps elastic, endothermic, and
exothermic branches discrete. It cannot turn an elastic proposal into an
endothermic one or add another A. Broad mass bounds alone do not cover the
missing physics.

## 3. P1: the provider receives syntax without a sufficient physics guide

The saved initial context contains the JSON schemas and general instructions,
but does not define the 0–15 direction map, the fermion contraction slot rules,
the per-family meanings of x/y, or a machine-readable table of currently
scorable versus unsupported combinations. Most relevant schema properties have
no descriptions. These facts are verified in `raw/round_1.json`, not inferred
from the model's reasoning.

The missing meanings are material. In the fermion implementation,
`y=(s-(mean_dark_mass+m_N)^2)/reference_GeV^2`; in the scalar implementation,
`y=k·l/reference_GeV^2`. Both appear to the provider as the same `op: y` token.
The scalar and vector labels likewise require conventions not captured by their
enum names alone. A schema-valid construction is not necessarily scorable.

`UnifiedResponsesProvider.propose` sends one structured proposal request, with
no file-reading or physics-probing tools. Local artifact paths are explicitly
audit references, not readable attachments. Consequently the provider cannot
independently consult the source, this conversation, or the complete note.
It must infer too much from labels and later error feedback.

This is a deficient agent interface, not evidence that the 4/16/36 generic spin
spaces themselves must be reduced to four interactions. Supply exact
definitions, legal construction examples, supported-channel maps, units,
normalization, and response summaries. Examples should demonstrate syntax and
coverage, not become a fixed menu or silently inject historical best fits.

## 4. P1: reward can improve without improving the amplitude fit

The code explicitly implements a coordinate-dependent search cost, not AIC/BIC:

```
reward = q - 0.05 C
C = number of blocks + 0.5 polynomial slots
    + 4 exchange blocks + number of currently active DE coordinates
```

### Actual live example

| Round | q | Active coordinates | Cost C | Reward |
|---|---:|---:|---:|---:|
| 47 | 8.08111446500834 | 5 | 8.5 | 7.656114465008341 |
| 48 | 8.08111446500834 | 4 | 7.5 | 7.706114465008341 |

The fitted physics identities are identical. Round 48 freezes the mass learned
in round 47 and receives +0.05 reward. Treating a data-selected parameter as fixed
in the next step is not a reduction in how many parameters were learned from
the data. Yet parent selection uses this reward.

### Additional reproducible counterexample

`analyze.py` constructs two legal candidates with the same free coefficient,
bounds, native support, and attainable fitted amplitude. Seeding that coefficient
at zero removes a polynomial slot from `complexity(item)` and gains 0.025 reward
relative to a nonzero seed. Both reach an identical card at the same nonzero
coefficient value. This is a code-level counterexample, **not** a claim that the
live provider intentionally exploited zero seeding.

The cost is evaluated on the proposal item. It is not invariant under equivalent
optimizer setups and does not retain the provenance of formerly fitted
parameters. This should be repaired before comparing rewards across runs or
interpreting rising reward as scientific progress. Preserve raw q and use
structural/provenance-aware complexity, or report a separate fit/complexity
tradeoff. Do not relax physical gates to compensate for this issue.

## 5. P2: memory preserves recent PP fits and loses physical diversity

The round-77 request is 298,819 compact JSON bytes, close to its 300,000-byte cap:

| Section | Bytes |
|---|---:|
| Full residual/bin feedback for one selected fit | 169,345 |
| Sent memory | 79,595 |
| Native grammar | 30,840 |

Only rounds 3, 17, 18, 46, 68, 73, 74, 75, and 76 are present in memory. The SP
trial at round 13 is absent. `bounded_context` preserves the best per
**implementation family** and recent rows; all current scored rows share the
same implementation family. It does not preserve a champion or failure summary
for each physical response/branch. Small old validation/authentication records
can fit after more informative older cards no longer fit.

`fit_feedback.latest_feedback` selects one recent scored fit. The full bin arrays
are genuine and useful, but their presence does not provide a comparative
physical map of what has and has not been explored. The observed memory loss is
proven; whether shorter or differently organized feedback improves this model's
proposals still requires a controlled experiment.

A better bounded view would always retain coverage counts and representative
cards by spin/branch/response, including unsuccessful but underexplored sectors,
with current-best and contrasting residual summaries. Full bin data can remain
available as a separate retrievable or explicitly selected detailed view.

## 6. P2: mock success does not test autonomous search quality

`UnifiedMockProvider` explicitly cycles scalar, fermion_local, vector and
registered fermion examples; `adapt_mock` also constructs novelty when needed.
This tests schema transport, feedback plumbing, hard gates, and resume behavior.
The live provider has no equivalent enforced physics-coverage schedule. Thus
mixed-spin mock success cannot certify mixed-spin live behavior.

Similarly, the every-20-round mechanism asks whether to register a new finite
correlated coefficient family. The actual decisions at 21, 41, and 61 all
declined. Declining is allowed and can be sensible: the native F grammar still
has freedom. But this is not a broad reconsideration of spin, process, or A.
An optional new-family hook is not a stagnation-recovery policy. The historical
control already fits within the current native grammar, so inventing new
analytic primitives is not necessary to reach its q.

## 7. P2: expensive refinement is being allocated before adequate coverage

Each scored candidate used 25 population members and 19 DE generations, for
500 objective points. Of 72 scored candidates, 26 gained less than 1e-9 in q
after the initial population. This does not mean their entire 500-point search
had no improvement over the seed, and it does not prove convergence.

All scored rounds report DE success=false because they reach the fixed iteration
budget. The code uses `tol=0, atol=0`; this is not evidence of 72 failed physics
calculations. It also means a normal population-spread stopping tolerance is not
being used to save repeated refinement work.

The current allocation has spent 36,050 objective evaluations largely on four
elastic bilinear types, not 36,050 independent theories. Consider a declared
coarse-to-refine budget, parameter scaling appropriate to each branch, repeated
starts for genuinely promising candidates, and a bound on repeatedly refining
one response family without a useful q gain. Changes require a new versioned
search protocol and fair equal-budget comparisons, not editing live rankings.

## 8. P1 for throughput: full restart at every round

For completed rounds 64–76, measured medians are:

| Time interval | Median |
|---|---:|
| Successful provider call (76 available calls overall) | 21.66 seconds |
| Sum of logged parallel DE batches per round | 19.01 minutes |
| Context saved to candidate result saved | 19.41 minutes |
| Previous candidate result to next context | 28.90 minutes |

The last interval includes finalization, restart, and preparation. It is measured
from file boundaries; it is not a call-stack profile assigning 100% of the delay
to a single function. Eight workers are recorded during the DE batches.

There is nevertheless a concrete scaling defect in the call chain:

```
unified_campaign.drive: call run(..., pause_after_round=True) for every round
  -> unified_agent._run: construct a fresh WorkLedger and UnifiedEvaluator
     -> WorkLedger.__init__: reread and hash the entire journal;
        for each completed entry, open/read/hash its result JSON
```

At the audit read there were 119,100 completed ledger entries and a
254,796,310-byte journal. Revalidating the growing history every round produces
cumulative quadratic historical work when work per round is roughly constant,
plus many small filesystem operations. Initialization also recreates the
evaluator/pool; the exact time split remains to be profiled.

Retain a driver-lifetime ledger/evaluator/pool with incremental accounting and
round-boundary checkpoints. Preserve full verification on actual restart and
tamper detection; do not simply disable integrity checks. This engineering fix
should not change q, data, gates, or theory coverage and can be separately tested.

## 9. What this audit does and does not establish

Established:

- Higher historical q survives an exact-current-version replay.
- Its cards remain admissible in exploration; no physical-gate rejection explains
  their absence in this campaign.
- Real search coverage is much narrower than the declared mixed-spin framework.
- The novelty/parent rules allow and reinforce this narrowing.
- Reward has both an observed freeze-parameter artifact and a zero-seed artifact.
- Context semantics/diversity and per-round history replay have identifiable gaps.

Not established:

- A new globally optimal theory, an independently validated DM detection, or a
  discovery significance. The inference tier remains `approximate_recast` and
  `global_pvalue=null`.
- That all unvisited amplitudes are scorable or all nuclear-response/loop gaps
  have been closed.
- That a different prompt alone, more reasoning effort, or more rounds under the
  same policy will cure the problem.
- That the API model is worse than an interactive assistant. Historical assistant
  runs inherited promising cards and repeated physical guidance. The current
  provider started with empty run memory. Those are different experiments.

## 10. Recommended order after the existing 100-round checkpoint

1. Freeze the current run as a measured baseline. Preserve raw q, rewards,
   failures, exact proposals, and costs separately.
2. Repair reward provenance and the repeated full-history restart. Use the four
   fixed replays to confirm that these engineering changes preserve physics q.
3. Give the provider a compact physics contract and supported-domain map. Make
   the exploration quota include missing physical sectors, while retaining at
   least 25% total exploration. A coverage cell should distinguish spin, branch,
   and validated response content; polynomial variants alone must not exhaust it.
4. Preserve diverse mechanism-level memory; make the periodic reflection review
   missing sectors and saturation as well as optional F-family extensions.
5. Test separately: historical-seeded regression, blind coverage/recovery, and
   a matched-budget random/space-filling baseline. Keep initial information and
   DE/physics budgets equal when comparing methods. Do not call a seeded replay
   an autonomous discovery or inherit old look-elsewhere calibration.

No item above was silently installed into the running campaign by this audit.

## Reproducibility and files

Evaluator: `deterministic-evaluator-0.21.4`.

```
source:     882185c6bf5d7c06baf6fd43b187fe4c390e91e0acf69ff7581b61b95c6705eb
dataset:    7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e
background: bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d
```

The existing full validation record reports 1,303 passing tests at this source
hash. This audit checked that identity; it did **not** rerun or inflate that test
count. Its new evidence is four fixed physics replays plus deterministic
coverage/admission/reward probes.

Under `benchmarks/search_design_audit_20261022/`:

- `raw/`: downloaded summary and provider contexts; hashes in `offline_audit.json`.
- `replay_fixed.py`, `fixed_replay/protocol.json`, `fixed_replay/summary.json`:
  replay protocol, full results, scope and work counters.
- `analyze.py`, `offline_audit.json`: coverage and executable reward/admission
  counterexamples. Re-run with the existing local environment:

  ```sh
  .venv/bin/python benchmarks/search_design_audit_20261022/analyze.py
  ```

- `performance_readonly.json`: original measured timing boundaries and batch
  durations, from a read-only cluster query.

`replay_fixed.py` deliberately refuses to overwrite an existing replay directory.
Any further replay should use a separately named output; historical evidence
must remain intact.

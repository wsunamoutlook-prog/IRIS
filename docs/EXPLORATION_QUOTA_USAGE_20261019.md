# Dynamic eight-worker search with a mandatory exploration quota

The selected execution mode shares eight DE workers dynamically. It does **not**
reserve two processes for a separate agent. One candidate is proposed at a time;
all eight workers evaluate that candidate's DE population. The next proposal sees
its completed feedback.

## New campaign configuration

`configs/unified_live500_de500_explore25_parallel8_sol61_20261019.json`

- At most 500 proposal calls, one candidate per call.
- 25 DE population members and at most 19 evolution generations: 500 evaluations
  per continuously optimized candidate, including its initial population.
- At most 250,000 DE evaluations in total; no additional API calls for repairs.
- `search_policy=quarter_exploration`; `de_workers=8`; deferred DE updates.
- The earlier configurations and historical output directories remain intact.
- Source/config/version contracts require a fresh campaign, not resume of the
  paused old run. This change does not authorize restarting that run.

## Allocation and feedback

Rounds 1, 5, 9, ... are mandatory exploration slots. Rejected exploration proposals
leave a debt: the next proposal must also explore. Admission-based accounting may
assign additional exploration slots; without a scored parent it also explores.
Thus at least a quarter of attempted proposals is assigned exploration, and at
least a quarter of admitted/evaluated proposals is exploratory. Invalid JSON and
novelty failures consume their proposal budget but do not count as admitted
exploration. Numerical/physics failures after admission are recorded separately;
exploring an unsupported amplitude is an attempted exploration, not a successful
physical result. A campaign may still stop after three consecutive invalid
proposals; repairs are not an unlimited free loop.

For exploitation, group scored candidates by their declared structural signature,
retain the highest reward in each group, and take the top eight groups. A seeded
inverse-rank draw chooses a parent (weights 1, 1/2, ..., 1/8). The provider receives
the fitted parent, its free-coordinate specification, ranking, and ordinary fit
and failure feedback. It can choose new seeds, approved coefficient subsets and
parameter boxes, but must retain that parent's structural support and normalization
mode. New structural mutations go into exploration slots. This does not increase
the reward of a novel amplitude or soften unitarity, lifetime, matching or response
checks. The existing score is still a search score, not a p-value.

## What counts as new

This is novelty **within the new campaign's saved history**, not a claim that a
structure is unknown in the literature or in all historical project runs.

1. **New declared structure:** spin family, species, elastic/endo/exothermic branch,
   and polynomial support in the declared spin coordinates, plus registered
   exchange kind/vertex support. Exact rational arithmetic combines repeated
   polynomial terms. Names, AST reordering, constant magnitude changes, and fixed
   algebraic zero additions do not count. Free coefficient leaves are formal
   variables, so a zero seed does not hide an independently variable direction.
   Canonicalization has a bounded expansion budget; exceeding it is a proposal
   validation failure, not a physical exclusion.
2. **New parameter region of a known structure:** an as-yet unevaluated mass and
   splitting cell. Mass cells have width 0.5 in log10(m/GeV); nonzero splitting
   cells have width 1 in asinh(abs(delta/keV)); signs and exact elastic are separate.
   The seed must enter a new cell and its mass/splitting DE box must stay within
   that cell. Endothermic halo clipping and native model validity still apply.
   Every parameter cell actually evaluated is saved, including unscorable points;
   declaring a large box alone does not mark all its cells as visited.

These cell widths are search-policy resolutions, not detector bins or physical
boundaries. They do not establish coverage of the full coefficient space: DE still
optimizes approved F coefficients, but coefficient-only jitter does not satisfy
this novelty criterion. Structural signatures do not quotient every on-shell,
Ward, crossing, or basis-change identity. Different declared representations can
still describe equivalent physics; they are not counted as independently proven
theories.

The quota is in proposals, not CPU-seconds or valid physics calls. A failed gate
may be cheap; a full response/profile may be expensive. A fixed-point candidate
can use fewer than 500 evaluations. Report actual attempted/admitted/scored counts,
DE evaluations and timings separately. Exploration mitigates premature convergence;
it cannot certify a global maximum or calibrate the look-elsewhere effect.

## Artifacts and verification

- `contexts/round_N.json`: assigned mode, score-ranked parent, known structure IDs,
  recent parameter-cell occupancy and policy instructions.
- `rounds/N_ID.json` and `memory/round_N.json`: admission, novelty class, structural
  ID, visited cells, optimizer diagnostics and ordinary physical failures.
- `summary.json/search_allocation`: attempted versus admitted exploration and
  actual DE evaluations for both modes. Full history, not the compact provider
  view, performs the novelty check. Allocation counts describe committed round
  audits; incomplete in-flight reservations remain separately charged in the work
  ledger and are not silently counted as completed exploration.

Offline replay (20 mock proposals, eight workers, mathematical scores only):

```bash
.venv/bin/python benchmarks/exploration_quota_20261019.py \
  --output logs/exploration_quota_20261019/replay_next
```

The benchmark compares serial deferred DE against eight workers with pause/resume.
It neither evaluates LZ data nor calls a provider. New experimental scans require
current full validation. The cluster remains paused until explicitly restarted.

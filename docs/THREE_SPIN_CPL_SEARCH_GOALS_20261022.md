# Three-spin contact / pole / loop search

## Authorized scope

Continue the amplitude-first project locally. Search spin 0, 1/2 and 1 with
4, 16 and 36 generic on-shell directions respectively. Preserve all historical
results, the frozen dataset/background, halo and existing unitarity contract.
No cluster restart, paid API call, Lagrangian search or experimental retuning.

## Proposal measure

1. Select spin without a named-interaction preference. At initialization each
   generic direction has independent probability 1/2 of being active. There is
   no three-direction cap. Retain the exact all-zero draw as a null control.
2. Draw one of C, P, L, CP, CL, PL, CPL with equal initial probability. This is
   a measure on proposals, not on all amplitudes or on accepted physical models.
3. C uses finite polynomial dressing and, where certified, correlated regular
   constructions. Coordinate denominators must originate from a fixed change of
   representation, not a freely invented propagator. Polynomial contact coverage
   in a generic chart is not all local contact amplitudes.
4. P uses registered on-shell factorized exchanges. Draw independent masses and
   endpoint couplings; correlated residues follow from the construction. Never
   delete compulsory correlated directions to fit a sampled mask.
5. L uses registered fixed-order loop constructions, declared internal masses,
   cuts and subtraction conventions. The existing bubble sectors include their
   associated tree exchange: record this closure explicitly. A loop-only request
   without a supported realization remains unsupported, not silently P+L.
6. For exact mask incompatibility or an unavailable construction, record the
   attempt and precise reason. Do not silently redraw, narrow to SS, label an
   unsupported sector physically excluded, or advertise a numerical projection
   at a few points as an analytic support certificate.
7. After warmup, at least one of each four proposal attempts is drawn from the
   initial exploration measure. Adaptive distributions use this run's evidence
   only. Unsupported/numerical outcomes are diagnostics, not physics rewards.
8. DE optimizes independent continuous coordinates; imposed relations remain
   exact at every point. Keep finite, declared degree/count/parameter bounds.

## Mandatory gates and provenance

Native schema/species constraints, reverse-channel relations, dimensional and
matching checks, loop cuts/perturbativity and the existing finite-energy coupled
unitarity gate apply. Do not claim all-channel/all-energy unitarity. Keep physical
failure, unsupported physics, invalid construction and numerical failure separate.
The current evaluator's scorable subset is smaller than the generic basis.
Changing orchestration must invalidate source-based resume/cache contracts.
Real-data fits stay approximate_recast; global_pvalue remains null.

## Execution and acceptance evidence

- Audit current native constructors and their actual evaluator call chains.
- Add a separate three-spin policy; preserve the historical F16 polynomial mode.
- Integrate compact mock/API proposals, deterministic draws, memory and resume.
- Test masks, three classes, exact construction closure, all three spins, DE
  coordinates, failure continuation, symmetry and unitarity rejection.
- Run repository validation before bounded local real-evaluator smoke checks.
- Report registered/scorable/unsupported sectors separately. Tests of known
  models are coverage probes, not an exhaustive search or a new significance.
- Save source/input hashes, commands, counts and remaining blockers in a report.

## Non-goals / known questions to resolve

No promise that arbitrary masks admit every pole/loop construction. No general
triangle/box/UV-completion claim. No assertion that arbitrary s-dependence or all
36 vector directions have nuclear responses. A construction that cannot pass the
existing evaluator must remain explicitly unscored; do not relax physics gates.

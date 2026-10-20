# Exploration and exploitation: bounded search contract

## Requested change

Retain the amplitude-first evaluator, frozen data/background, hard unitarity gates,
and agent + DE division of labor. Reserve at least one quarter of proposal slots
for exploration. High-scoring structures guide the remaining slots. Keep the
existing maximum of 500 proposals and at most 500 DE evaluations per proposal.
Do not restart the paused cluster campaign or issue API calls during development.

## What must be explicit

- The previous provider instructions encouraged exploration but enforced no quota.
- A CPU worker evaluates a parameter point; that alone does not identify exploration.
- Record assigned mode, accepted novelty, rejected duplicates, and actual DE work
  separately. A failed/invalid exploration proposal is not a successful discovery.
- Identify structures from canonical polynomial support in declared amplitude
  coordinates, species, branch, and registered exchanges; names and small numeric
  coefficient changes do not establish structural novelty. This is not a proof of
  inequivalence under all on-shell identities or basis changes.
- Parameter novelty must refer to a declared finite resolution, not unequal floats.
- Missing physics, numerical failures, and physical rejection remain distinct.
  Exploration does not relax physics checks or add a reward to an invalid point.
- Keep full histories/checkpoints and compare resumed and uninterrupted mock runs.
- Exploration reduces premature convergence risk; no global-optimum guarantee or
  global p-value follows from the quota.

## CPU scheduling decision

The user selected a common 8-worker pool with a hard proposal quota. There are no
dedicated exploration CPUs. All eight workers evaluate each current candidate;
proposal slots, DE evaluations, and CPU time are reported separately.

## Verification

Canonical-support duplicate tests, parameter-region novelty tests, quota/debt
accounting, score-guided parent selection, bounded failure behavior, deterministic
mock feedback, pause/resume, and integration with spawned DE workers. Preserve old
validation evidence before running a new full validation. No experimental claim
can be based on the synthetic policy fixtures.

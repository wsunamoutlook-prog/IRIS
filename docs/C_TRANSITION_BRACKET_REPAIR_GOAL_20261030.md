# C transition-root repair (2026-10-30 UTC)

## Evidence and scope

Round 44 of `run_C_flatrows3` contains two `unclassified_domain_error`
results with SciPy's `f(a) and f(b) must have different signs`. Reproduction
locates both in the exact CM `transition_qv` solver, before a likelihood fit.
The original finite interval was based on the leading-NR root estimate and
does not always bracket the exact root for exothermic transitions.

Preserved evidence: `benchmarks/novel_theory_20261029/round44_bracket_failure_cards.json`
and `round44_bracket_diagnostic.json`. A process-local diagnostic recovered
roots for both cards. One still exceeds the unchanged 0.10 matching-remainder
ceiling (0.908181); the other passes this matching check (0.0833902472).
Neither diagnostic is a full forward evaluation or a new fitted result.

## Required work

1. Keep the old interval and solver settings when it already brackets a root.
   Otherwise expand the interval with a finite numerical budget. Nonfinite
   values, exhausted bracketing or solver failure are numerical failures,
   not evidence that a theory is excluded or physically unsupported.
2. Verify the repaired roots against an independent high-precision energy
   equation, exact conservation/on-shell conditions, inverse channels and
   established elastic/small-splitting cases. Recheck both actual cards with
   the existing matching ceiling, without relaxing it.
3. Version the evaluator and invalidate affected physics cache identities.
   Preserve all original charged points, provider calls and immutable results.
   A future continuation must explicitly record the numerical revision;
   existing transport-only migrations must not silently allow physics edits.
4. Before deployment, complete focused tests, the full required validation,
   fresh matching/pole/fixed-forward checks and complete checkpoint/ledger
   verification in an isolated checkout. Continue only from a closed round
   boundary; no abrupt cancellation of the running batch and no concurrent C.

## Invariants

No changes to data, background, detector response, theory grammar, physical
acceptance thresholds, unitarity bounds, parameter budgets or proposal policy.
No LaTeX edits, new paid probes, credential changes or A restarts. Preserve
100-call/100000-point total caps, all charged failures, 1000 points per
structure, novelty-first search and at least 25% exploration. Results remain
`approximate_recast`, `global_pvalue=null`. Full deployment is not claimed
until its own verification artifacts and Slurm receipts exist.

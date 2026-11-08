# Contact comparison: 100-point screening, top-five 500-point refinement

## User-directed change

Replace 500 DE points for every proposal by at most 100 screening points.
Keep the paired comparison: 20 old-nine and 20 expanded Dirac proposals, with
at most 40 Claude requests TOTAL across the old and replacement jobs. Select
the top five scored proposals **within each arm**, ranked by raw q with a
deterministic candidate-id tie break. Each selected proposal receives at most
500 ADDITIONAL DE points, initialized at its own screening raw-q best point.
Refinement does not request another LLM proposal or change active structures.
Store raw q and regularized reward separately; DE still optimizes the same
reward. If fewer than five proposals can be scored, refine only those available.

## Fixed conditions

Keep amplitude-first grammar, coefficients, masses/splittings, frozen data and
backgrounds, matching, nuclear response, unitarity, current-run memory and
25% exploration rules unchanged. Source/evaluator validation remains mandatory.
The existing current-source cluster regression and independent physics checks
are reused; this change affects only the benchmark coordinator and budget.
No change to production source, physics tolerances, or historical artifacts.

## Budget and transition

- Screening: population 25, 3 generations after initialization = at most 100.
- Refinement: population 25, 19 generations after initialization = at most 500.
- Eight persistent shared workers, deferred updates, no polishing.
- New policy upper bound: 40*100 + 2*5*500 = 9000 DE points.
- Job 7870089 has already evaluated more than 100 points for its first proposal.
  Stop it at its existing safe round boundary; preserve the original output.
  Reuse its verified API reply and numerical journal in a separate continuation.
  Only the first 100 DE points of that proposal enter screening/memory/selection.
  Additional old-policy points remain recorded as legacy work, with separate
  accounting; they must not bias the new top-five selection.
- Carry every API reservation forward. Unknown outcomes cannot be retried.
  Never reset the 40-call budget during migration or resume.
- The first proposal was informed of the old 500-point budget. Record this
  exception; later proposal contexts state 100-point screening and refinement.
- Keep immutable protocol, driver hashes, migration receipts, selection list,
  completed-round receipts and independent winner checks. Resume must not repeat
  completed DE work or API calls. No modification of running source files.

## Verification

Test the exact 100/500 budgets, 100-point-prefix isolation, top-five selection,
warm-start coordinate preservation, carried request cap, and resume without
new calls/work using synthetic fixtures. Preserve the passed full physics
validation fingerprint and verify it on the cluster before continuation.
Unscorable or numerical failures retain null scores; no global significance
claim. Results remain approximate_recast with global_pvalue=null.

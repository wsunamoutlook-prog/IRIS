# B/C bounded feedback and checkpoint recovery

## Authorized scope

Repair the B/C context overflow without changing amplitude grammar, physics,
unitarity, experimental data, backgrounds, proposal/point budgets, or the A/D
jobs. Retain all previously evaluated points and paid calls. Resume B at its
pending context node (round 15) and C at its pending context node (round 22),
subject to verifying the saved checkpoints before submission.

## Diagnosis and design

The 300,000-byte provider context contains one complete latest 2D diagnostic,
but also repeats approximately 7 KB of fit diagnostics in every historical
parameter point. Growing structure and relationship lists can then exhaust the
budget even after the old selector removes most points. This is a context
construction failure, not a failed physical amplitude or failed fit.

Use a deterministic, versioned context builder with these components:

1. Preserve the current physics/parameter contract, proposal schema, optimizer
   allocation, coverage policy and forced exploration rules exactly.
2. Supply bounded global coverage and best-q/best-reward summaries, with source
   point IDs and scores; do not confuse q and complexity-penalized reward.
3. Select relevant good and poor scored points, recent points, and distinct
   capability/numerical/physical failure examples. Historical points contain
   parameters, measured scores, status and provenance, not repeated bin maps.
4. Include the latest complete diagnostic for all science/control samples,
   including empty bins. Never silently discard regions or relabel an
   approximate recast as an official likelihood.
5. Include bounded, evidence-backed local parameter/structure comparisons.
   A single pair is not a general physical rule. Missing responses and numerical
   failures have no physical rejection score.
6. Budget the actual serialized context with transport headroom, select optional
   evidence within the remaining space, and record what was included/omitted.
   Keep immutable full records on disk. Paths alone are not evidence available
   to a provider without tools; selected evidence must be included in its input.

## Integration and preservation

Implement a separately hashed coordinator adapter under benchmarks/ for this
ongoing campaign, replacing only the uncompiled B/C graph's context node.
Keep all other graph nodes and the scientific source fingerprint unchanged.
Retain C's already tested compact numeric-row output adapter. Declare the
feedback-version boundary explicitly; do not present the resumed runs as using
one unchanged feedback policy. No change to D's memory-free baseline or A.

Snapshot stopped B/C run directories before continuation. Audit original
contracts, checkpoint pending nodes, ledger reservations and point hashes.
No checkpoint rewind, work-ledger reset, regenerated history or free API retries.
Continue within the original 100 proposal calls and 10,000 parameter points per
arm, 8 CPUs each, and the remaining cumulative 72-hour allocation.

## Acceptance checks

- Real failed-history reconstruction fits within the declared context bound.
- Long-history/dense-structure stress cases and all-bin diagnostics are retained.
- Exact physics rules, parameter values, failure distinctions and selected
  relationship evidence survive construction; selection is deterministic.
- Mock continuation across checkpoint interruptions does not repeat work.
- A graph/control remains untouched, C still never invokes DE, B retains DE.
- Old completed records remain byte-identical after resume; budgets are not reset.
- Source validation and Linux preflight pass before real continuation.
- Verify the resumed jobs actually pass the failed context nodes; distinguish
  submitted/running/completed and report any remaining blocker honestly.

Inference tier remains approximate_recast; global_pvalue remains null.

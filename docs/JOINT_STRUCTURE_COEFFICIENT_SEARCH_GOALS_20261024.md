# Joint structure–coefficient search: A/B/C protocol

Status: implementation target, written before changes. Date: 2026-10-24.

## Objective and boundaries

Unify the new comparison in an actual checkpointed LangGraph workflow. Preserve
the existing scripts, outputs and v0.1 baseline. Do not alter running cluster
jobs, call a paid provider, push GitHub, change data/background or relax physics.
This task implements and tests the local workflow; mock reasoning is not evidence
that a real agent learns, outperforms DE, or discovers new physics.

The first integration uses the current expanded spin-1/2 Dirac contact inventory,
not the old nine-only menu, and not a claim of complete spin-0/vector/pole/loop
coverage. Keep the current amplitude-first construction, derivative truncation,
coefficient box [-4,4], mass/splitting coordinates, halo and profiled signal
normalization. No coefficient renormalization or new physical prior in this task.

All new A/B/C arms use the same `consistent_gcn_contacts` evaluator, including
the validated O3/O12 responses. Missing Xe124/126 responses remain unscored.
Historical legacy-response results are preserved but are not pooled into new
rankings. O15 is not extended.

## Arms

| Arm | Proposal and memory | Continuous physical parameters |
|---|---|---|
| A | Existing contact context/one seed and original exploration policy | Existing DE initialization/algorithm |
| B | Joint structure/parameter proposals, multiple seeds, related-point retrieval, evidence-backed relationship memory | DE, seeded by the proposed batch plus broad random points |
| C | Same joint schema, feedback, relationship memory and coverage policy as B | Evaluate the exact agent-proposed parameter batch; no DE or hidden physical-parameter optimizer |

All arms retain the same signal-strength and background nuisance profile. C is
not an optimizer-free likelihood. B/C differ in the parameter-search engine;
A versus B also changes proposal/coverage policy and therefore measures a
package of changes, not a pure memory-only ablation. Preserve random.md's
non-adaptive random+DE experiment separately.

## Coverage and proposal policy

- Initial systematic single-term coverage uses every allowed coordinate in each
  kinematic branch; it does not seed historical winners or fitted parameters.
- Following that phase, initially balance K=1..M (branch-specific inventory),
  drawing supports uniformly without replacement within a proposal. No K<=3 cap.
- At least every fourth adaptive proposal is forced exploration. Exploration
  continues balanced coverage over K; remaining proposals may choose K/support
  or revisit a previous structure with new parameters. Every actual support and
  active count is recorded; dormant/zero coefficients are not invented physics.
- B/C may submit bounded positive sampling weights for K and construction
  coordinates, with normalization and an explicit record of how weights were
  used. Forced exploration remains independent of learned weights. Correlations
  can also be expressed by explicit jointly chosen supports and parameter batches.
- At least 25% of B/C initial/evaluation points are coordinator-generated broad
  parameter exploration, separately counted from structural exploration.
- Structured proposals contain numeric data only, never executable expressions.
  Physical bounds, grammar, budgets and frozen experiment are not agent-editable.

## Memory and relationship learning

Keep immutable per-point structure, full parameters, raw q, reward, profile/fit
feedback references and classified failures. Retrieve relevant successful,
unsuccessful and diverse points; do not keep only the latest/winning full card.
Record omission counts and retain the complete on-disk ledger.

Before evaluating a batch, allow an explicit hypothesis predicting a reward/q
ordering for a designated pair of points. Require controlled changes and record
the varied coordinates. Deterministically compare the actual results, attaching
evidence IDs and supported/contradicted/inconclusive status. Unsupported/numeric
failures never become adverse physical evidence. A local supported comparison
is not a universal relation, causal proof, posterior uncertainty or fine-tuning.
Agent prose remains a hypothesis; it cannot overwrite measurements or validators.

## Graph, persistence and accounting

Shared graph: coverage/context -> provider -> schema validation -> batch or DE
evaluation -> feedback/relationship comparison -> durable memory -> next step.
Support continuing the same structure as well as changing structure/K. Save graph
checkpoints and point/request ledgers. Resume must not repeat known paid calls or
completed physical points. Unknown provider/worker outcomes remain explicit.
Ordinary invalid proposals, missing responses and numerical failures do not stop
other candidates; infrastructure failures retain recoverable records.

Each arm has isolated memory, RNG, checkpoints and budgets. Record actual physical
points, profiles, API calls, CPU/wall time, support/K coverage, q and reward
separately. Compare equal point-budget prefixes and report different API cost.
Cost flexibility is not authorization for unbounded calls or a new live run.

## Required validation and deliverables

1. Preserve a checksum manifest/snapshot of affected legacy files before edits.
2. Test cardinality and single-term coverage, signed coefficients/bounds,
   forced exploration, multi-seed DE, exact C-point execution and no-DE behavior.
3. Test evidence-backed relationship updates, failed/unscored comparisons,
   selective memory retrieval, full point preservation and isolation across arms.
4. Run repeated offline mock graph cycles, stop/resume and replay checks with
   durable accounting and no provider calls. Verify feedback changes subsequent
   mock proposals; this proves plumbing only.
5. Run appropriate existing regressions and the project validation. Use a tiny
   fixed physical forward check (no search/API) to verify the new runner uses the
   unchanged evaluator and O3/O12 policy. Preserve all historical reports.
6. Deliver runnable local mock/real-provider entry points with explicit live
   authorization and finite budgets, a report of results and remaining limits.

Scientific outputs remain `approximate_recast`, `global_pvalue=null`; synthetic
workflow checks remain `synthetic_test`. No new best-fit or learning-performance
claim follows from mock tests.

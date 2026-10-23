# Search repair goals — 22 October 2026

## Authorized scope

Implement the findings of SEARCH_DESIGN_AUDIT_20261022.md in the existing
amplitude-first project. Preserve experimental inputs, background, amplitudes,
matching, likelihood q and the existing unitarity policy. Do not deploy changes
into the live campaign or issue paid API requests. Preserve historical results
and the previously arranged round-100 stop.

## Work and acceptance criteria

1. **Physics contract.** Give the provider explicit kinematics, basis and
   contraction conventions, per-family F variables, units, species rules,
   approved parameters, examples, and a scoped support map. Distinguish ability
   to construct an amplitude from ability to score it. Examples are not a fixed
   interaction menu. Do not inject historical winners into blind tests.
2. **Exploration coverage.** Retain at least 25% exploration and introduce
   deterministic, auditable coverage requirements for missing spin/branch
   sectors. Track covariant mechanisms separately from polynomial support and
   parameter cells. Reward-selected parents must retain physical diversity.
   Unsupported and numerical failures never count as scored coverage or physical
   exclusion. Sparse combinations remain legal.
3. **Memory.** Always transmit a compact coverage summary and diverse mechanism
   representatives, alongside measured failures and recent progress. Retain
   complete current 2D bin feedback within the declared context budget; compact
   long optimizer traces before discarding a distinct physical representative.
4. **Reward.** Remove dependence on the current DE parameter subset and initial
   zero coefficients. Complexity must be an explicit structural search prior on
   the evaluated amplitude, with a version and components; it is not AIC/BIC.
   Equal physical cards with different optimizer setups must receive equal
   rewards. Equivalent supported polynomial/block reorderings must agree.
5. **Runtime.** Reuse ledger/evaluator/worker pool within one driver process.
   Keep round-boundary stop/checkpoint handling, locks and durable work budgets.
   Actual process restart must still verify the full journal and stored results;
   unknown paid work must never be retried. Do not disable integrity checks.

## Validation plan

- Save the pre-change source/validation identity and relevant files first.
- Add targeted regression tests for the audited reward counterexamples,
  collapsed-history coverage, semantic physics contract, memory diversity,
  persistent initialization, stop/resume and journal tampering.
- Run the full project validation before bounded mock campaigns.
- Run multiple offline/mock rounds, including deliberately narrow proposals,
  and compare uninterrupted and resumed execution. No live provider calls.
- Replay the four fixed historical/current controls from the audit under the
  new runtime. Predeclare |delta q| <= 1e-4, and verify the dataset/background/
  kernel/unitarity identities match. Report reward changes separately from q.
- Record constructor counts/verification work and a bounded timing comparison;
  do not extrapolate a local speedup to an unmeasured cluster speedup.

## Versioning and reporting

Use new proposal/policy/reward identities and a new evaluator result version to
invalidate score caches. Old contracts must not silently resume with new search
semantics. Keep inference_tier=approximate_recast and global_pvalue=null for real
data replays. Distinguish synthetic protocol tests from those replays, and do not
claim autonomous discovery from mock or historically seeded controls.

Provide an implementation/validation report with exact commands, remaining
limits and whether any deployment occurred. Do not rewrite the note or push to
GitHub unless requested separately.

# C feedback and preparation repair — 2026-10-29

## Findings

The actual cluster A campaign `run_A_transport2` found its highest q at proposal
**58**, q **9.562245552961713**, paired reward **9.262245552961712**. Its previous
57 proposals peaked at q **8.742995251877801**, paired reward
**8.3429952518778**, at round 36. The winning card is spin-0 complex
transition DM, endothermic, one degree-one `s0_V` contact structure, mass
2486.472263914683 GeV and splitting +168.7185865677746 keV. The round's `selected`
seed coefficients are NOT its optimized coefficients; the saved winning native
card is authoritative. Evidence: `A_best_round_audit_20261029.json`.

Five of six inspected immutable historical C provider requests contained no
structure-memory rows and no proposal-error text anywhere in the request.
`bounded_context` admitted these errors after parameter retrieval, allowing the
byte budget to remove them. The six-request subset is evidence of this defect,
not an estimate of its frequency across every call. Audit:
`mandatory_feedback_historical_audit.json`.

Separately, preparation 8101578 completed all **1773** tests with exact coverage,
zero failures and zero skips, plus 38 workflow and 20 transport tests, but then
failed in the inventory benchmark with `FileExistsError`. The copied deployment
already contained `benchmarks/novelty_inventory`. This is a deployment failure,
not a failed physical benchmark, and the preparation must not be called passed.

## Minimal changes

The opt-in C context now contains up to three recent distinct proposal-error
reasons, their source rounds, full-reason/record hashes, and explicit
non-exclusion labels BEFORE optional memory admission. Bounded excerpts are
marked as such. The actual provider request preserves them. Science/control-bin
diagnostics remain complete, and invalid parameters remain rejected unchanged.
The preceding named-coordinate fix is retained.

Preparation writes inventory, pole and fixed-forward outputs under fresh
`benchmarks/continuation_checks/<SlurmJobID>/` directories. The passed preparation
record binds these paths to the exact output checkpoint. Production startup
rejects inherited, mismatched, missing or out-of-project artifacts. Old results
are not overwritten.

The offline request preflight checks journal chaining/pairing and immutable
point-memory hashes without redundantly loading every result file. It explicitly
does not certify the complete result archive: the unchanged production clone and
startup WorkLedger still verify every required result hash before live work.

## Validation and deployment

- Focused coordinate/feedback regression: 27 passed in 52.01 s.
- Related novelty, flexible-row and A/C transport regression: 38 passed in 81.42 s.
- Final feedback/path/journal subset: 16 passed in 5.12 s; overlaps six focused
  tests and supersedes an intermediate 12-test run. Do not add these counts as
  independent physical validation.
- Python compile and shell syntax checks passed.
- Actual 42-round history offline preflight passed: next round 43, all 750 mock
  points parse exactly, errors from rounds 41/39/38 reach the outbound request,
  full bin diagnostics survive, outbound JSON is 274820 bytes. No paid API or
  physical scoring was used by these checks.

The valid isolated deployment is **project_feedback2**, preparation **8102555**,
single dependent C continuation **8102556**, output **run_C_feedback2**. At
20:11:57 UTC preparation was RUNNING on node1817 with 8 CPUs; its parallel phase
had completed 1519 of 1531 tests with no failed events. C was PENDING Dependency.
New full validation, matching/pole/fixed-forward checks and checkpoint migration
remain required; the previous 1773-test pass does not certify this preparation.

Receipt: `../benchmarks/novel_theory_20261029/feedback2_submission.json`.
The old pending 8101579 was held before live execution and subsequently cancelled
after its preparation failed. `project_feedback1` is a superseded staging draft;
its preparation entry was archived as `.sbatch.superseded` to prevent submission
when its slow read-only preflight returns. Its SSH client was stopped. It has no
paid output and must not be resumed. No A job was restarted.

## Preserved scientific and budget boundary

The closed parent remains **42 proposal calls, 19 completed 1000-point batches,
19000 parameter attempts**. Original caps stay 100 calls and 100000 points, with
all failed calls charged. Next intended round is 43; at most 58 calls remain.
Keep 8 CPUs, 72 hours, at least 25% exploration, 1000 attempts per structure,
Sonnet 5.5, and the same authorized credential path. C has not been converted to DE.

Best C q remains **8.868772853908467**, paired reward **8.368772853908467**,
round 36. Highest reward remains **8.43002799315891**, paired q
**8.78002799315891**, round 18. These are existing results, not gains from this repair.

Scientific source hash:
`714ad665ebb34b772b5d880a785fa7a4904cb81835532f3dc30c30a987e9fb2f`.
Evaluator: `deterministic-evaluator-0.28.1`.
Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Background: `1ab06e42cc51aba39750b2500edb83ed2365d050b1d6474de9effed08e3be860`.
Kernel: `c7a68b9a495db4b639a7c97b7fff984920af01406e1f6c6c9961b08a592c2b09`.
Data, response, background, theory space, parameter bounds and unitarity are
unchanged. Inference remains **approximate_recast**, **global_pvalue=null**.

Successful offline transport tests do not guarantee future model compliance,
better search efficiency or a larger q. Those require observing the resumed run.

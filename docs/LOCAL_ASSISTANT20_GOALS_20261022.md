# Fresh-memory local assistant campaign — 22 October 2026

User request: cancel the cluster campaign and test the repaired version locally
for 20 proposals, with the assistant choosing amplitudes rather than a mock or
paid API. Report failures and the best actual scored result.

## Protocol declared before evaluating proposals

- Cancel only Slurm job 7713158. Preserve its existing results; an interrupted
  final round is not a completed candidate or a physical exclusion.
- Use a new output directory and empty search memory. Do not load historical
  candidate cards, fitted parameters, rankings, or previous proposal memories.
  Only current source/schema documentation, frozen experiment inputs and this
  campaign's own feedback may guide the proposals.
- The assistant in this conversation has seen historical results. This is a
  fresh-memory independent-start test, not a formally blinded external study.
- Use the validated 0.22.0 evaluator and the existing data, background, halo,
  unitarity, population and matching rules without changes. Background/null-fit
  starting values internal to the frozen evaluator remain part of that engine;
  they are not historical signal seeds.
- 20 proposal slots, one candidate each; all native spin families remain legal.
  Coordinator-assigned exploration targets and parent constraints are respected.
  Keep at least 25% exploratory admission, and optional reflection every 20
  rounds. Twenty slots need not cover all nine spin/branch cells.
- Each candidate receives population 25 and 19 DE updates: at most 500 point
  evaluations. Up to 10,000 DE and physical evaluations in total. Use 8 local
  workers with one BLAS thread per worker. No cluster computation or API calls.
- Mass domain stays 1--100000 GeV in log coordinates. Choose elastic/endo/exo
  discretely; use the implemented mass-dependent endothermic transform or
  asinh exothermic transform. Parameter intervals and ordinary initial values
  are written into each proposal before its evaluation.
- Start with simple mixtures with independent proton/neutron coefficients and
  finite polynomial F. Add directions or shapes according to current-run
  residuals and failures; do not copy an old winner. A reference scale is a
  coordinate choice, not a mediator mass.
- Keep proposal JSON, current context hashes, rationales, DE feedback, failures,
  and timings. Validation failures consume a proposal slot and are reported;
  unsupported or numerical outcomes are not physical exclusions.
- Report best reward and best q separately, exact amplitude/parameters and
  tested constraints. All experimental conclusions remain approximate_recast,
  global_pvalue=null. This is assistant-guided testing, not a live API benchmark.

No source or physics changes are planned. The existing full validation must
match the source hash before starting; any discovered implementation bug must
be reported and validated separately without silently replacing this run.

## User-approved budget amendment, before formal screening

The incomplete 500-point pilot is preserved in its original directory and is
excluded from formal rankings. The formal search restarts with empty memory in
`benchmarks/local_assistant20_screen50_20261022/run`. The first card is the same
card authored before any pilot feedback; no pilot fitted values are imported.

- Screen 20 proposals with population 25 and one update: 50 DE points each,
  maximum 1000 in total.
- Then select the top three **scored proposal groups by reward**, with q as the
  tie-breaker and earlier proposal index as the final tie-breaker. Related
  structures are not silently deduplicated; their relationship is reported.
- Refine these three with population 25 and 19 updates: 500 points each,
  maximum 1500, using only the formal screening results as starting cards.
- Refinement uses the same coordinate bounds as the selected screened card;
  it is parameter optimization, not three new discoveries.
- Keep screening, refinement and excluded pilot accounting separate.
- No source, data, background, hard unitarity gate or normalizations change.

# Assistant-directed 20 rounds per spin — frozen LZ campaign

## Authorized objective

Run 20 proposal/evaluation/feedback rounds separately for spin 0, spin 1/2,
and spin 1 (60 rounds total). The conversational assistant reads measured
feedback and authors each next proposal. Use the existing assistant-file
LangGraph provider, not the deterministic mock policy and not a paid API.
One amplitude candidate per round; continuous parameters use DE.

## Frozen scope and provenance

- Continue the existing amplitude-first project. No Lagrangian construction,
  physics-source changes, background changes, new data, or historical overwrite.
- Evaluator: deterministic-evaluator-0.20.0. Source hash:
  `85040f3f1bab15be60da7f009d45df4d6128e8a16687bebd160390ed567ef162`.
- Dataset hash: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background: current `neutron_tagged` scenario, measured EC/selection inputs,
  tagged-neutron constraint and current atmospheric-neutrino template. Each
  graph saves and checks exact data/background/kernel hashes in its contract.
- Shared SHM; mass 500–5000 GeV; elastic, endothermic and exothermic branches
  with splitting within ±400 keV. Generic incoming mass fraction is conditional
  (default 1), not a computed abundance or lifetime. Named particle constructions
  must retain their population/normalization restrictions.
- Existing scorable local amplitudes and registered exchanges/cuts only.
  Generic coordinate counts 4/16/36 are not claims of complete nuclear-response
  coverage. Unsupported matching/response/population is unscored, not excluded.

## Finite search protocol declared before scores

- Three independent graphs, each 20 rounds, one candidate per round.
- DE: six explicit population members, one generation, no polish (at most 12
  objective calls per round; 240 per spin, 720 total). The initial candidate
  is always included. The same numerical budget and seed policy apply to spins.
- This is deliberately a bounded exploratory search, not converged high-dimensional
  parameter inference. Repeated refinements are recorded as such, not new structures.
- Explore elastic/endo/exo and multiple regular spin structures and F dressings;
  include a historical best anchor; use later feedback for simplification,
  correlated mixtures, registered exchange tests and local refinement. This is
  an adaptive allocation, not a prewritten mock list.
- Each next proposal records the exact memory hash and a rationale referring
  to observed results. Native cards and fitted amplitude scales are retained.
- Canonical local dimension budget <=8 for this campaign; pole candidates use
  existing registered physics. Do not invent arbitrary rational denominators.
- Up to three nuisance-profile attempts per physics point, 5000 evaluations
  per attempt; failure after this budget remains unscored.
- No extra live-provider calls, toys, significance calibration or data refits
  under alternative backgrounds are included in this request.

## Ranking and interpretation

Report both signed q = 2*(NLL_null - NLL_candidate) and the existing reward
q - 0.05*(blocks + 0.5*nonzero polynomial slots + 4*exchange blocks + DE coordinates).
This reward is a coordinate-dependent search preference, NOT AIC/BIC, evidence,
or a spin-identification statistic. Fixed prior coefficients and optimized
coefficients are distinguished. Historical best anchors are labeled; no old
result counts as a new round unless actually evaluated in this campaign.

The best is the best evaluated candidate under this finite protocol and frozen
approximate likelihood. It is not proof of a new particle, a UV completion,
or a globally optimal F. Equal budgets do not remove differences in dimensionality
or establish fair Bayesian model probabilities. Report boundaries, failed points,
DE convergence, fitted normalization, and dependence on population assumptions.

## Acceptance and delivery

1. Run the mandated full validation before scanning.
2. Save all 60 actual proposals, rounds, feedback histories and checkpoints.
3. Reconcile proposals, distinct structures/cards, DE calls, physical calls,
   profile attempts, and external API calls; do not conflate these counts.
4. Check contract equality across spins, full memory-chain linkage, finite scores,
   fitted partial-wave bounds and profile convergence of selected candidates.
5. Preserve exact amplitude formulas/cards for each spin's reward and q winner,
   and compare with the historical frozen-data anchors.
6. All outputs remain `approximate_recast`, `official_reproduction=false`,
   `global_pvalue=null`. Experimental/nuclear limitations remain unchanged.

# On-shell reduction, expanded matching and paired cluster comparison

**Budget amendment, 23 October 2026:** the user replaced the original uniform
500-point policy below with 100-point screening and an additional 500 points
for the top five raw-q candidates in each arm. See
`CONTACT_TWO_STAGE_BUDGET_20261023.md` for the authoritative continuation and
legacy-prefix accounting. The original policy remains below as history.

## Scope and invariants

Continue the bootstrap branch and the 240-representative Dirac contact catalog.
Preserve the nine old structures exactly. Work amplitude-first with point p/n;
no Lagrangian, new data, background changes or weakened unitarity/matching gates.
Frozen dataset: 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e.
Frozen background: bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d.

## Deliverables

1. Exact on-shell EOM and momentum-contraction reductions with explicit
   mass/s/t coefficients and inverse-channel conventions. Retain unproved
   residual relations; sampled rank is not a symbolic completeness proof.
2. Audit every remaining tensor against the existing homogeneous nuclear
   matcher, independently check new supported reductions, and register only
   a tested finite subset. Distinguish unsupported nuclear currents, numerical
   failure, physical failure and exact null structures. No surrogate O1 scores.
3. Same-budget old-nine versus expanded construction comparison with identical
   mass/splitting/coupling bounds, data, backgrounds, halo, population and hard
   gates. No historical best-fit seeds. Compare raw q and reward separately;
   neither small-budget convergence nor a global significance is assumed.
4. Cluster execution with eight CPUs, durable logs and resumable bounded work.
   Keep old results and old campaigns intact. Validate before scans.
5. Claude provider setup is conditional on a user-authorized credential source,
   exact verified model ID and explicit proposal-call budget. No key in chat,
   Git, arguments or logs. First test transport with mock responses. Unknown
   provider outcomes are not automatically replayed or charged a second time.

## Predeclared verification and comparison

- Independent Weyl full-spin checks of exact on-shell relations at generic,
  elastic and unequal-mass points and inverse channels; relative tolerance
  2e-10 plus normalized absolute floor 2e-13. Preserve near-zero errors.
- Existing NR extrapolation/off-grid/remainder gates remain unchanged. Check
  new registered tensors at multiple masses and both splitting signs. A
  finite-point audit is not an all-mass nuclear certification.
- Old/new adapter round trips must preserve amplitudes and old scores.
- Full repository validation and targeted new regression before cluster scans.
- Authorized pilot: 20 candidates per arm, each capped at 500 DE evaluations,
  same population/generations, shared branch schedule and random seeds, at
  least 25% uniform exploration. This cap is not a guarantee of 500 usable
  likelihood points. The user approved at most 40 real Claude proposal calls.
  An offline deterministic baseline is labeled separately from real reasoning.
- Registered physical failures receive no likelihood score; unresolved
  numerical failures are not physical exclusions. No global p-value without
  policy-specific calibration. Experimental tier remains approximate_recast.

## Current external dependencies

The user restored SSH/Duo and configured a private environment file. Read-only
official model lookup verified `claude-opus-5-5`; no generation was requested
by that lookup. Credentials are parsed, never executed as shell text, and are
not copied to the repository or numerical worker environments.

## Exact finite search policy

- This comparison isolates CONTACT expansion. Neither arm searches new poles
  or cuts; the prior framework and registered scalar-pole adapter remain.
- Nine old constructions are contained exactly in the 48 regular remainder
  coordinates after explicit EOM/Gordon/dual-Gordon reductions. This is still
  redundant, not a completed minimal SCT/Fierz quotient.
- Expanded admission uses the independent matching inventory: 45 elastic and
  39 endo/exo tensors pass the specified high-mass controls. This does not
  certify arbitrary masses/splittings or linear combinations; every trial
  repeats the unchanged matching, response and hard unitarity gates.
- Round branches cycle elastic/endo/exo identically in both arms. Rounds
  1,5,9,13,17 have independent Bernoulli(1/2) support switches over that arm's
  eligible list. No active-support cap or null redraw. Other rounds allow the
  agent to choose any allowed subset using only that arm's current-run memory.
- The agent chooses support, allowed degree and an initial parameter vector.
  For n explicit momenta, n+2*degree<=2. Proton/neutron coefficients are real
  and independent, each in [-4,4]. Lambda_ref=0.25 GeV and G_ref=1e-8 GeV^-2.
  Overall physical strength is profiled within the existing unitarity ceiling.
- Mass 1--100000 GeV in log10; delta -200000--1000 keV with separate elastic,
  asinh exothermic and mass-dependent endothermic-fraction branches. Halo,
  conditional incoming population, data and measured backgrounds stay fixed.
- DE population=25, generations=19, deferred updates, no polishing: at most
  500 points. Eight shared CPU workers, one persistent physical evaluator and
  null fit. Different coordinate dimensions imply different sampling difficulty;
  equal upper budgets are not equal convergence or an independent spin test.
- Both raw q and coordinate-dependent regularized reward are retained. Full
  bin likelihood/residual feedback and typed failures enter the next context.
- Each arm's current-run raw-q winner is replayed with a fresh ledger and
  independent null/signal nuisance starts. Agreement tolerance is 1e-5 in q;
  any unresolved dependence is reported without rewriting the ranking.
- One shared durable proposal journal counts all 40 calls, including malformed
  responses. Unknown provider outcomes are not retried. Auth/transport faults
  stop paid calls; ordinary invalid/unsupported/numerical candidates do not
  stop the campaign. Source/config/data guards prevent incompatible resume.

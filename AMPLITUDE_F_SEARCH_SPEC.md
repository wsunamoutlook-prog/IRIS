# Amplitude-first F-vector search: execution contract

Date: 2026-10-13. This file is the specification, not a claim of completion.
Implementation and evidence must be reported separately. Continue the existing
project; preserve prior source/results; no paid API calls and no Lagrangian search.

## Objective and representation

Search M_N=sum(a=1..16) F_a^N(s,t) A_a^N, N=p,n, for massive spin-1/2 DM.
All generic spin directions must be available. SS/VV/AA/PP are tests, never the
final interaction menu. A complete generic spin basis is not a complete local
contact generating set. Prove generic rank from the two single-line spin maps;
record exceptional kinematics and use regular equivalent coordinates there.
No K<=3 active-component restriction. Six correlated AA coordinates are one
coupling, not six independent interactions. Count active directions, independent
parameters, derivative order and expression complexity separately.

## Constructive, extensible coefficient functions

Use data-only typed expression trees for dimensionless invariant functions,
with explicit dimensional prefactors, sums/products/integer powers and finite
per-candidate complexity. No eval/exec or arbitrary Python from proposals.
Allow every chart direction, arbitrary finite polynomial dressing within the
declared run budget, and correlated regular contact constructions. These are
two coordinate interfaces to amplitudes, not a four-seed menu. Internal contact
coordinates and exact conversions may certify cancellation/locality; report when
an implementation searches those coordinates rather than independent chart F.

Contact, physical exchange poles and constrained loops belong to the framework.
Registered pole constructions specify intermediate states and factorized three-
point residues. Registered loop constructions specify coupling/loop order,
intermediate states, cuts, rational terms and subtraction convention. A bubble
sector does not establish support for arbitrary triangles/boxes. An agent can
propose a new primitive, but it remains pending independent implementation and
validation, without an invented data score. Run budgets are adjustable; no finite
grammar is advertised as all known amplitudes or all UV completions.

## Hard physical checks

- Poincare covariance: covariant spin structures; F depends on invariant s,t,
  external/internal masses. On-shell momentum conservation and species explicit.
- Dimension: [M]=0. In the normalized X_i N_j chart [A]=2 and [F]=-2;
  different coordinates carry their own dimensions. Test mass-unit rescaling.
- Hermitian channel relations and appropriate identical-particle/crossing
  relations; do not impose P, C or CP by default. Dirac elastic is distinct from
  Majorana diagonal and unequal-mass transitions. Never silently reuse an elastic
  spin matching map for a transition. Complex loop absorptive parts are allowed
  only with declared analytic/conjugation conventions.
- Separate coordinate denominators (must cancel in full spin-resolved M), real
  exchange poles (factorization), and loop cuts (perturbative unitarity). Contact
  membership additionally requires finite-order locality, not just finiteness.
- Check tree partial waves over a declared finite energy/angle domain, including
  quadrature and angular reconstruction convergence. Recheck fitted coupling.
  This is a necessary finite-channel perturbative test, not a full S-matrix or
  UV certificate. Loop cut checks do not replace tree-sector/domain checks.
- Preserve interference before squaring. Numerical failure is unresolved, never
  physical exclusion, absolute-value repair or arbitrary negative-rate clipping.

## Observable and data contract

Reuse the most recent 2026-10-12 measured-EC LZ approximate likelihood:
activity_selection reference, shared gain response for signal/background,
half-life and charge-yield auxiliaries, AC/MSSI controls and existing conditional
high-energy assumptions. No invented broad tails. Freeze input/response hashes.
Keep the inherited missing extreme-tail/high-energy NR calibration explicit.
No official reproduction and local_pvalue=global_pvalue=null.

New spin amplitudes require an explicit NR matching/response path, including
p/n and operator interference, isotope composition and velocity dependence.
No SS/O1 fallback. Full relativistic basis availability and nuclear matching
coverage are separate. Unsupported matching/response receives no data reward.
Nuclear models at high q remain approximations; missing isotopes or higher
currents cannot be filled with zeros. Fermi/CMS data cannot constrain a general
nucleon amplitude without an additional declared elementary-channel prediction.
Use identical eligible datasets when comparing rewards.

## Reward and feedback

Only physically eligible, converged evaluations receive
R = 2*(profile_logLik(candidate)-profile_logLik(null)) - lambda*C(candidate).
C is a predeclared expression/parameter complexity score, not simply nonzero F
count. Store likelihood improvement, each penalty, diagnostics and final reward
separately. Canonicalize trivial duplicates; fixed correlated structures must not
be penalized like independent coefficients or arbitrarily packed to evade cost.
Background nuisance parameters belong to a frozen likelihood, not agent grammar.
Failure, unsupported, numerical_unresolved and physical_rejection are distinct.
Novelty may guide proposals, never significance. Reward feeds memory and the next
proposal; no model-weight RL training is claimed. Mock, assistant-authored rounds
and real API requests are counted separately. External API calls remain zero.

## Acceptance and bounded runs

1. Algebraic generic-rank certificate and special-limit tests of A. All16
   directions can be proposed; coordinated AA representation reconstructs M.
2. Expression dimensions/domain/security, locality, species, pole and loop gates;
   non-SS mixtures and interference; partial-wave rejection and unresolved cases.
3. Independent matching checks against exact spin matrices and published NR
   conventions, with tolerances and truncation domain stated before comparison.
4. Latest-data hash and EC response checks, fixed-template regression, null nesting,
   reward arithmetic and no numerical-failure promotion. Source version change
   invalidates results; unchanged response arrays reused only with kernel hashes.
5. At least three bounded feedback rounds with assistant-authored proposals;
   save previous feedback, rationale, all accepted/rejected proposals and counts.
   Also test mock feedback. No large search, discovery toys or paid calls.
6. Run focused tests, full pytest and the required validate command before scans;
   independent rerun/perturbation checks after bug fixes. Preserve failure records.
7. Final report: implemented vs integrated vs verified; exact supported basis,
   function classes, matching/response limits; candidate/reward changes; artifacts,
   reproducible command, remaining blockers. Never turn passing examples into an
   unproved completeness statement or claim that a high score identifies DM.

References: AHH arXiv:1709.04891; Durieux et al. arXiv:2008.09652;
Anand/Fitzpatrick/Haxton arXiv:1308.6288; project pinned nuclear/reference inputs.

## Implemented interface and explicit alphabet (2026-10-13)

With ubar u=2m, define X=(ubar_chi' Gamma_i u_chi) and
N=(ubar_N' Delta_j u_N), with
Gamma=(1,i gamma5,gamma.(p2+p4)/(2mN),gamma.(p2+p4) gamma5/(2mN)),
Delta=(1,i gamma5,gamma.(p1+p3)/(2mChi),gamma.(p1+p3) gamma5/(2mChi))
in the elastic branch. A_(4i+j+1)=X_i N_j, i,j=0..3. Thus all sixteen
products are present, with no parity projection and no three-component cap.
The JSON `direction` is zero-based 0..15; mathematical labels are 1..16.
The generic-rank proof and exceptional loci are in
`benchmarks/f_basis_final_20261013/certificate.json`.

An expression is a typed JSON tree using constant, x, y, add, multiply and
nonnegative integer power. Here x=-t/reference_GeV^2 and
y=(s-(mChi+mN)^2)/reference_GeV^2. For direct directions,
F_a=coefficient_GeV_minus2 * P_a(x,y); p/n polynomials are independent.
For regular covariants the same polynomial multiplies a correlated F-vector
through the analytic chart conversion. An ordinary AA block needs six chart
directions, including direction 15. Evaluating it regularly preserves its
cancellations; evaluating direction 15 alone is different physics.

The run degree is 8, configurable up to the current parser cap 16. Each
expression has at most 128 nodes; cards have at most 64 blocks and 8 registered
exchanges. These are finite implementation/resource limits, not physical
completeness claims. Scalar/vector poles and the specified scalar self-energy
bubble are registered analytic constructions. Arbitrary denominators, logarithms,
fractional powers or complex coefficients are not admitted without a validated
primitive. The contact polynomial degree is not an operator mass dimension.
Higher-degree dressing extends beyond the earlier d_op<=8 validation sector.

At evaluator 0.8.1 (historical state), the supported elastic Dirac subset used leading full-spin NR matching,
the declared natural-Xe response and the measured-EC likelihood. General
s-dependent nuclear matching, the isolated higher-velocity direction 15,
Phi-double-prime responses, generic non-SS transitions and Majorana nuclear
scoring were explicitly unsupported. Passing the relativistic generator
never automatically grants a data score.

Use `amplitude-f-agent` for this interface. The historical `amplitude-agent`
command retains its older SS scope. Current built-in providers for the new
interface are mock and assistant_file; a Python provider can implement
`propose(context)`. The old live-provider adapter is not advertised as a live
full-F adapter. No model-weight training or paid API calls were performed.

Results and exact validation limits: `docs/F_VECTOR_SEARCH_REPORT_20261013.md`.

## Follow-up execution contract: transitions, invariant energy, currents, loops

Approved 2026-10-13, after the first F-vector campaign. This section specifies
new work, not completed capabilities. Previous source/results are preserved in
`logs/f_extensions_before_20261013` and their original benchmark directories.

1. First implement non-SS Dirac inelastic transitions. Retain all 16 relativistic
   directions and regular correlated covariants. Derive/validate unequal-mass NR
   matching using on-shell spin matrices, delta~v^2 power counting, inverse
   channels, the elastic limit and independent published benchmarks. Do not
   merely change v_min in an elastic rate. Include complex transition NR
   coefficients when required and their conjugate interference. Extend the
   finite-channel unitarity audit with unequal incoming/outgoing phase space.
2. Then implement a finite, explicitly graded s-dependent free-nucleon matching
   and higher-velocity algebra. Separate DM-nucleus center velocity from nucleon
   intrinsic momentum. No replacement of s_chiN by s_chiA and no free-nucleon
   speed prefactor silently applied to a composite nucleus. Score only sectors
   whose nuclear embedding is justified; persist the actual unresolved nuclear
   matrix elements when a response cannot be supplied.
3. Extend the registered one-loop sector where constructive and independently
   verifiable: intermediate on-shell states, cut, dispersion/subtraction,
   perturbative domain and tree limit. Do not call arbitrary logs a loop model
   or imply full one-loop completion from a single self-energy contribution.
   Fixed-order rate treatment and excluded higher-order terms must be explicit.
4. Keep latest measured-EC LZ activity_selection data, background, gain response
   and reward penalty fixed. All inference remains approximate_recast with both
   p-values null. Compare previous finalists and new transition/loop candidates
   using identical inputs, then bounded feedback proposals; no paid API/toys.
5. Before fits run required validation. Perform independent spin/trace/kinematic
   comparisons, quadrature/elastic-limit checks, repeated fits and rate checks.
   Version source/cache contracts. Preserve failed attempts; no numerical
   failure becomes a physical exclusion or scored zero. Report implemented,
   integrated and verified capabilities separately, including explicit blockers.

Initial validation targets (tight algebraic tests are distinct from NR error):
on-shell/trace identities relative 1e-8 with declared scale floors; leading NR
matching at scaled momenta relative 1e-4, combined physical-domain residual <=.10;
partial-wave doubled quadrature/reconstruction <=2e-7 where converged; independent
loop integral/cut relative 1e-7 plus absolute floor 1e-12; repeated-profile NLL
agreement 1e-3. Any justified change is recorded, never hidden by loosening a test.

## Follow-up result snapshot: evaluator 0.9.1 (2026-10-13)

- Non-SS Dirac endo/exothermic amplitudes now pass exact spin/inverse-channel
  checks and leading matching in the declared tested subset. Complex NR
  coefficient interference and unequal-mass partial waves are integrated.
  AA/AV/SP transition cards received actual fixed-background LZ scores.
- All sixteen relativistic directions remain in the grammar. At tested
  delta=+/-350 keV points the normalized chart has rank sixteen. Fifteen isolated
  directions have a leading nuclear calculation; isolated direction index 15
  (the sixteenth direction) remains unscored for lack of its U_vv nuclear
  matrix elements. This is not a claim of complete nuclear coverage of every
  correlated combination, species, mass, or kinematic limit.
- Polynomial s dependence and both higher-velocity spin tensors now have a
  finite free-nucleon jet and spin-resolved tests. Generic nuclear scoring is
  NOT complete: kinetic-density, higher-derivative and spin-weighted two-velocity
  nuclear multipoles and their validation are still required. Their proposal
  artifacts explicitly retain these blockers; reward remains null.
- A distinguishable unequal-mass scalar-pair self-energy is constructed with
  declared cuts, subtractions and fixed-order rate. A matched SP tree/loop
  experiment was run. Vertex/box/triangle and arbitrary one-loop completions
  are not supplied. No Lagrangian generation was added.
- A near-closed spectrum failed the original fixed-step integration test.
  Version 0.9.1 adds bounded refinement, leaves the failed 0.9.0 run intact and
  re-evaluates all cards. Independent Gauss integration and repeated profiles
  pass the original tolerances. All 649 engineering tests pass.
- Three actual assistant feedback rounds evaluated 12 cards (8 construction
  families, not 12 independent spin structures); 10 cards received reward.
  The corrected run replays those same cards and is not another independent
  adaptive discovery. No paid/provider API calls or toys were made.
- The measured-EC 2026-10-12 data/background/gain response and halo are held
  fixed. Inference stays approximate_recast, local_pvalue=global_pvalue=null.
  Fermi/CMS/etc. do not receive invented predictions for nucleon-only cards.

Authoritative current report: `docs/F_EXTENSIONS_REPORT_20261013.md`.
Final results: `benchmarks/f_extensions_refined_agent_20261013`.
Physics: `benchmarks/f_extensions_verified_physics_20261013`.
Fit/gradient checks: `benchmarks/f_extensions_verified_review_20261013`.
Independent integration/restarts: `benchmarks/f_extensions_verified_checks_v2_20261013`.

Next priority: derive and independently validate the lowest-order intrinsic
kinetic-density/U_vv nuclear matrix elements under a stated one-body truncation
before opening their LZ reward. This is a nuclear-theory/evaluator gap, distinct
from the remaining EC-tail/high-energy-NR experimental inputs.

## Bounded combination/DE follow-up (2026-10-13)

At the user's request the next executed work instead explored the already
scoreable subspace, with the measured-EC data and reward held fixed. See
`F_COMBINATION_DE_GOALS_20261013.md` and
`docs/F_COMBINATION_DE_REPORT_20261013.md` for the controlling scope/results.

Three assistant feedback rounds now search multi-direction/covariant F
combinations with DE mass, splitting, relative coefficients, polynomial shape
and a shared p/n ratio. Each DE point profiles the same nuisance likelihood;
only fully audited finalists receive final reward. This is a bounded
assistant-file workflow, not provider weight training or an all-F coverage
certificate. Single-structure DE controls and structural deletion checks are
reported separately. Search remains approximate_recast, with both p-values null.

The 0.9.1 campaign made 684 DE evaluations including controls. Evaluator 0.9.2
then fixed direct-F transition support metadata lost to unnecessary numerical
inverse projection. Four full replays changed no counts or rewards; historical
source/results remain intact. Current validation: 656 passing tests. The 16
remaining unresolved energy-quadrature boundary points are not exclusions.

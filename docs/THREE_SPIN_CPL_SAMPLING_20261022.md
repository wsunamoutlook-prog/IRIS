# Implemented finite CPL sampling rules

This supplements THREE_SPIN_CPL_SEARCH_GOALS_20261022.md. It describes the new
`three_spin_cpl` mode exactly; it does not claim the whole formal F-space is
implemented. The historical `f16_uniform_adaptive` mode remains readable.

## One formula for the implemented functions

For each active indexed direction and N=p,n, the implemented family is

\[
F_a^N(s,t)=\mathbf 1_C\,G\sum_{r,q}c_{a,rq}^N x^r y^q
+\sum_{j\in E_a}\frac{\rho_j^N}{M_j^2-t}
 \left[1+\mathbf 1_L\frac{\Pi_{R,j}(t)}{M_j^2-t}\right].
\]

Here the switches select analytic sectors; they are not free numerical
coefficients. The exchange set E_a is empty for unregistered directions or a
contact-only request. In this first finite library it contains at most one
exchange per selected direction, with at most four total exchanges by default.
For fermions rho=g_chi*g_N; for the native scalar/vector normalization
rho=G*ref^2*dark*g_N. Residues are constructed from endpoints and are not separately
optimized as arbitrary functions. Pi_R is the specific subtracted scalar-pair
integral below, with its own masses/coupling; it is not an arbitrary logarithm.
Inactive directions have F=0. A requested sector/mask for which this formula has
no registered realization is recorded as unsupported, never silently changed.

## What is drawn

Uniform slots select spin 0, 1/2, 1 with probabilities 1/3, and elastic/endo/exo
with probabilities 1/3. Conditional on spin, each of 4/16/36 directions is an
independent Bernoulli(1/2) switch. The same structural mask applies to p and n;
their continuous coefficients are independent. No K cap. The all-zero draw is
a retained null control with no DE or normalized-signal evaluation.

The requested sector subset is uniform among C,P,L,CP,CL,PL,CPL. C is a contact
contribution, P a registered tree exchange, L a registered fixed-order loop.
These are analytic sectors, not a three-term cap. t-only versus s,t-dependent
dressing is chosen with probability 1/2. General s-dependent amplitudes remain
constructible but currently lack the required intrinsic nuclear currents.

Positive m_a is initialized uniformly in log10 over 1..100000 GeV. Endothermic
delta uses the existing mass-dependent accessible fraction capped at 1000 keV;
exothermic delta uses the existing asinh coordinate down to -200000 keV. Exact
zero is a separate branch. All existing kinematic and population gates remain.

## Contact functions and their limits

For an active direction, independently for p/n, draw a degree ceiling uniformly
from zero through the direction's allowed limit. Draw a monomial count uniformly
from 1..min(6,number of allowed monomials), then a subset without replacement.
Each coefficient starts uniformly in [-4,4] and is a DE coordinate in that box.
The function is G sum_(r,q) c_(r,q) x^r y^q with G=1e-8 GeV^-2,
x=-t/ref^2 and ref=0.25 GeV. For fermions,
y=[s-((m_a+m_b)/2+m_N)^2]/ref^2. For scalars/vectors,
y=(p_1+p_3).(p_2+p_4)/ref^2=(s-u)/ref^2, with the Minkowski dot product.
These are different polynomial coordinates: equal coefficient boxes across spins
do not define identical priors on functions. G is the reference
normalization; the existing likelihood subsequently profiles a common amplitude
scale inside the hard unitarity bound. These are coordinate priors, not universal
physical coupling limits. Imaginary contact/transition coefficients are not
sampled in this policy; older native interfaces retain their declared support.

The bundled local config caps degree at 2. It is configurable through the native
finite AST limit. Scalar/vector local grade is additionally <=12; each direction
has degree ceiling floor((12-base_grade)/2). Fermion FCandidate's polynomial
degree is a separate budget, not a d<=12 certification. A degree ceiling need not
equal the final polynomial's degree after random monomial selection or fitting.

Regular AA-like rational correlated F vectors are not supplied by this direct
contact sampler. It covers polynomial chart coordinates, not every local contact.
A general exact module/projection constraint compiler is still missing. Increasing
the polynomial degree is not an exact repair for those omitted coordinates.

## Exact registered P/L support (indices below are zero-based)

| Spin | Chart | Exact scalar-exchange directions available here |
| --- | --- | --- |
| 0 | native four nucleon covariants | 0,1 |
| 1/2 | native X_i N_j | 0,1,4,5 |
| 1 | Hermitian dyads described below | 16,17 (Q times scalar/pseudoscalar nucleon currents) |

For C+P or C+P+L, choose a nonempty subset of the active supported directions,
uniform in count then subset. Contact fills every active direction, including
other directions. For P or P+L without C, every requested active direction must
have registered exact exchange support and fit the exchange budget. Otherwise
the entire attempt is explicitly unsupported. Never remove an active direction,
add a direction, or redraw the proposal to hide the gap.

Each selected direction has one sewn scalar exchange. Its two endpoint currents
are fixed by that indexed direction; their independent couplings are DE variables.
This is a restricted registered construction, not arbitrary mediator coverage.
The P/PL support restriction is a limitation, not a preference for those currents.
In particular, the native fermion interface already has a vector-mediator
constructor. It is preserved, but not admitted into this indexed-mask policy:
its correlated generic-coordinate support has not been supplied here as an exact
map. This is a missing policy integration, not an assertion that the project
cannot evaluate any vector exchange.

For fermions, an exchange contributes g_chi*g_N/(M^2-t) to the appropriate F;
these are native physical dimensionless couplings, independent of G. The initial
and DE box is +/-0.001 for each nonzero endpoint coupling. Scalar/vector native
exchange contributes G*ref^2*dark*g_N/(M^2-t); dark and g_N use +/-4. These two
native normalizations are different coordinate priors and must not be compared
as equal coupling priors between spins. p/n vertices are independent.
The independent optimizer coordinates need not be identifiable physical
parameters: a single exchange observes products of endpoint couplings, so an
inverse rescaling of its two endpoints can leave the amplitude unchanged.
The profiled common normalization creates additional degeneracies. The current
DE parameterization keeps those redundancies; fitted endpoints alone are not
measurements of mediator couplings.

M is log-uniform and DE-logarithmic over 0.01..1000 GeV. No massless exchange
or undeclared infrared prescription. The current count ceiling is four exchanges.
Bounds and counts are serialized options, not all-mediator coverage statements.

## Loop construction and subtraction

L currently means the registered scalar-pair self-energy at retained coupling
order g_chi*g_N*kappa^2, with two distinguishable internal scalars. Each exchange
gets two independent log-mass coordinates over 0.01..1000 GeV and kappa over
0..10 GeV. The construction assigns each exchange its own pair X_j,Y_j;
equal masses do not identify species across different exchanges. Shared-state
off-diagonal mediator self-energies are not included in this library. The fixed
subtraction is Pi_R(0)=Pi_R'(0)=0. Propagator contribution:

    1/(M^2-t) + Pi_R(t)/(M^2-t)^2.

Existing cuts, perturbative-ratio and fixed-order nuclear-rate checks apply.
The associated tree pole is counted once, never added as a second independent
exchange. This construction realizes PL/CPL. L/CL are retained as unsupported
requests because a standalone loop realization has not been registered. General
vertex/box/triangle loops, arbitrary subtraction functions and loop-complete
coupled-channel unitarity are not implemented here.

## Spin-one coordinate change and matching

The historical raw 9 dyads have reverse parities eta=(+,-,-). Diagonal dyads
are unchanged; upper slots combine (D_ij+eta_i eta_j D_ji)/sqrt(2), and lower
slots combine (D_ji-eta_i eta_j D_ij)/(i sqrt(2)). Each is multiplied by four
nucleon covariants. The exact constant 36x36 transformation is invertible; no
Gram denominator is evaluated. This changes coordinate priors, not generic spin
coverage. IDs in this policy refer to `vector-hermitian-dyads-1`, not raw-chart IDs.

Only complex scalar/vector and Dirac species are sampled. Real/Majorana sectors
are not inferred from generic spin labels. Indexed real-vector crossing remains
unsupported. The existing five-current numerical matcher is reused for every
indexed vector direction with unchanged residual/off-grid/remainder gates.
Passing a free-nucleon probe does not certify all masses, mixtures or nuclear
responses. Unsupported higher currents cannot be set to zero or assigned O1.

## Adaptation, DE, and failure accounting

The first 32 attempts are uniform by default (four in the bounded local test).
Afterwards the first attempt of every block of four is uniform; others use
current-run scored rewards with weights exp((R-Rmax)/2), mixed with the uniform
prior using alpha=n_scored/(n_scored+32). Spin, branch, analytic-sector subset,
invariant choice and direction activation adapt. Continuous values are freshly
initialized and then optimized by DE; they are not learned neural parameters.
Unsupported/numerical outcomes do not receive training rewards. Acceptance and
scoring can still bias the observed distribution toward implemented sectors;
this is not evidence against unscorable physics. Exploration quota counts attempts.

The provider receives the frozen draw and returns `use_policy_candidate=true`.
It cannot swap a preferred seed, change data, freeze coordinates, or alter gates.
Mock is deterministic transport, not a live agent reasoning experiment. Real API
transport is supported but was not called. This mode does not yet let an LLM
rewrite F grammar; its twenty-round family-reflection integration is still absent.

Valid-but-unavailable constructions are separate from invalid provider JSON.
They receive null q/reward and a reason in memory, consume their proposal slot,
and do not trigger the three-invalid-proposal campaign stop. DE numerical failures,
physical unitarity rejections and unsupported evaluator outcomes remain distinct.

The bundled local check budget is 12 mixed-spin attempts, 5 DE population points
and one generation (at most 120 DE evaluations); it is a smoke test, not a
converged discovery campaign. Dataset/background/halo/response and the default
finite coupled-channel unitarity grid are unchanged. All experimental outputs
remain approximate_recast with global_pvalue=null.

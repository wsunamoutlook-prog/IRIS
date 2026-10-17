# Massive vector DM: implemented amplitude space and exact scoring boundary

This document describes evaluator 0.16.1 and identifies the initial 0.16.0
pilot separately. It supplements, rather than replaces,
the scalar/Dirac scope documents. No Lagrangian is required. The experimental
and nuclear inputs are unchanged; improved spin coverage does not repair LZ
background-model or high-recoil nuclear uncertainties.

## External states and conventions

We implement X_a(p1) + N(p2) -> X_b(p3) + N(p4), N=p,n, with massive spin-one
X and spin-one-half N. The present species are a complex vector and distinct
transition partners. A real/self-conjugate vector requires extra crossing
constraints and is **not** accepted by this schema. P, C and CP are not imposed.
Both dark endpoints have the same spin within each hypothesis: the comparison
contains 0->0, 1/2->1/2 and 1->1 scattering. Spin-changing dark transitions,
such as 1->0, require different external-state amplitudes and are not included.
Only one populated incoming dark species is modeled per fit. Separate positive
and negative delta fits are not a solved two-population cosmology.

Metric is (+---), q=p1-p3=p4-p2, k=p1+p3, l=p2+p4, delta=mb-ma.
For indexed tensor equations below epsilon^{0123}=+1 and therefore
epsilon_{0123}=-1. The numerical permutation array stored in the code has
entry 0123=+1: when contracted with four contravariant arguments it represents
**minus** epsilon_lower. In particular the definition of R below includes
that minus sign. The raw `VectorContact` epsilon contractions use this same
orientation; it is fixed, not an extra free sign per evaluation.
Canonical polarization columns are

    eps_i^0(p) = p_i/m,
    eps_i^j(p) = delta_ji + p_j p_i/[m(E+m)].

Thus p.eps_i=0, eps_i*.eps_j=-delta_ij and
sum_i eps_i^mu eps_i^{nu*}=-g^{mu nu}+p^mu p^nu/m^2.
All three polarizations, including longitudinal, occur in the 6 by 6
spin-resolved amplitude. An unpolarized incoming DM ensemble and target are
assumed. Initial-state averages divide by 3*2, not by 2*2.
The massive-vector problem does not automatically satisfy a massless Ward
identity obtained by substituting eps -> p.

## Why 36 directions, and what that does not prove

For generic noncollinear kinematics, l, q and
epsilon^{mu abc} p1_a p2_b p3_c project to three independent covectors on each
physical vector-polarization space. Their nine outgoing/incoming dyads,
multiplied by the four nucleon matrices

    (ma+mb) ubar_N (1, i gamma5) u_N,
    ubar_N gamma.k (1, gamma5) u_N,

give 9*4=36 independent columns. This agrees with the generic external-state
count 3*2*3*2. It is a count over scalar kinematic functions, not a count of
independent constant contact operators. The code also verifies rank at
elastic and unequal-mass generic points. At collinear points or threshold,
the chart can lose rank; a projection failure is reported as a coordinate
problem. Regular covariants continue to evaluate without chart inversion.

`VectorContact` enumerates metric and epsilon contractions of eps_out*, eps_in,
one nucleon Clifford bilinear S/P/V/A/T and up to three k,l,q momenta. All
Lorentz slots are contracted exactly once. Products of two epsilon tensors
reduce to metric contractions in four dimensions. External Dirac equations
reduce higher gamma strings to the Clifford alphabet. These observations
motivate a redundant finite local construction, with d_op=5+n_derivatives<=8.
The implemented generic-rank test is **not** a proof that its quotient by all
on-shell identities is a minimal, globally complete SCT basis. Zero and
repeated contractions remain. A 128-term per-candidate limit is a resource
prior and must not be described as unrestricted local coverage.

For any raw regular tensor T, the code forms
H=(T+T_reverse^dagger)/2 and K=(T-T_reverse^dagger)/(2i).
Both satisfy the Hermitian inverse-channel relation. Diagonal elastic tree
coefficients are real; transition coefficients may be complex, and inverse
coefficients are their conjugates. This condition does not stand in for
crossing into unimplemented particle/antiparticle processes.

## F functions and mass dimensions

The same constrained expression AST as the earlier spin sectors accepts sums,
products and finite powers of x=-t/Lambda_ref^2 and y=k.l/Lambda_ref^2. For each
regular tensor with derivative count n, the declared d_op cap restricts the
polynomial degree: 5+n+2(r+q)<=8. Proton and neutron real/imaginary coefficients
are independent where Hermiticity permits. The AST is data, not executable text.

For dimensional bookkeeping, raw covariants are multiplied by
(ma+mb)/Lambda_ref^n. They then have dimension two, and their overall
coefficient C has dimension minus two; dimensionless polynomials dress them.
This normalization does not change the canonical operator dimension. It also
does not identify Lambda_ref with a physical mediator mass or a validity cutoff.
The full reduced 2->2 amplitude has dimension zero. Unit-rescaling checks are
separate from physical tests in the selected 500--5000 GeV search window.
The d_op<=8 cutoff defines the finite family being searched; it is not a
derived upper bound on omitted higher-order operators. Lambda_ref alone
supplies neither an EFT hierarchy nor a truncation-error estimate. Such a
claim would need a separately declared validity scale and assumptions about
the omitted coefficients.

Generic coefficients F_a are obtained from the **same constructed linear
amplitude** by a coordinate transformation on nonsingular patches. They need
not be separately polynomial in a degenerate chart. No new mediator is inferred
from a coordinate denominator. General pole and loop classes still belong to
the formal framework, but the scalar/Dirac registrations are not automatically
registered for vector external states. This release scores vector contacts only.

## Precisely what reaches LZ

The initial 0.16.0 verified subset is the sum over D=I,R,Q and B=S,P,V,A:

    M_N = C sum_DB h_DB^N(x) D(p_i,eps) B_N(p_i),
    I = -eps_out*.eps_in,
    R = -epsilon_{mu nu rho sigma} eps_out^{mu*} eps_in^nu k^rho q^sigma
        /[(ma+mb) Lambda_ref],
    Q = (eps_out*.q)(eps_in.q)/Lambda_ref^2.

B_N are the four nucleon matrices above. In the scored d<=8 space, I has
independent constant+linear-x coefficients and R,Q have constant coefficients.
They are not 12 independent NR responses: S and V have the same leading density
limit, for example. The full matrix retains their relativistic differences and
blocks cancellations for which the leading approximation loses accuracy.
General y dependence and arbitrary `VectorContact` instances are generatable
but **unscored** until their nuclear-current matching has been supplied.

With q along z, the leading dark-spin matrices are

    I -> 1_3,
    R -> (q/Lambda_ref) [[0,1,0],[-1,0,0],[0,0,0]],
    Q -> (q/Lambda_ref)^2 diag(0,0,1).

In rotational notation R=i S_X.q/Lambda_ref. Q contains both a scalar trace
and a traceless rank-two tensor; Q-x I/3 isolates the latter. In particular,
this is more than substituting j=1 into a spin-half response formula.

For each dark tensor independently, the leading target-current coefficients are

    c1 = C(h_S+h_V),  c7 = -2 C h_A,
    c10 = -C h_P + 2i delta*m_N C h_A/|q|^2.

The last term is required by the transition change from elastic to inelastic
transverse velocity. It is not a new mediator pole. It is multiplied by the
momentum in O10; the expansion and kinematic domain are checked using the
full unequal-mass amplitude. It cannot be extrapolated through an inaccessible
q=0 transition point. Closed support is unscored, not a physical exclusion.

Let c_D,i^tau carry the isospin conversion c^0=cp+cn, c^1=cp-cn. The spin average
is an analytic Gram contraction with

    G_DD' = Tr(D_D D_D'^dagger)/3
          = [[1,0,x/3],[0,2x/3,0],[x/3,0,x^2/3]].

The relevant responses are R_M=G c1 c1*, R_Sigma''=q^2/(4m_N^2) G c10 c10*,
and the coefficient of v_T^perp^2 in R_Sigma'=G c7 c7*/8. Real nuclear
contractions preserve p/n and I/Q interference. No absolute value or arbitrary
zero clipping is applied. Tests compare these responses with independent
explicit 6 by 6 spin sums, and verify the traceless tensor norm 2x^2/9.

The unchanged nuclear assumption is Helm density for natural Xe plus the old
odd-isotope spin bank. The detector folding and complete selected LZ sample,
with profiled backgrounds and nuisances, are shared with the two older spins.
This is not the official LZ likelihood and not a validated general high-q
many-body response. Additional spin-one currents such as quadrupole couplings
to transverse nucleon spin/velocity, and the complete 36-direction nuclear
mapping, are still missing. The literature's arbitrary-spin one-body basis
does not remove the need to implement and verify that mapping.

## Transverse spin currents added in 0.16.1

Define the covariant dark spin current, with epsilon^{0123}=+1 and lowered
indices on the three arguments,

    J_X^mu = i epsilon^{mu nu rho sigma} eps_out*_nu eps_in_rho k_sigma/(ma+mb).

Two further regular covariants are JA=(ma+mb) J_X.A_N and
JV=(ma+mb) J_X.V_N. Each has dimension two in our amplitude convention and
canonical d_op=6. Independent constant+linear-x coefficients are allowed at
d_op<=8, with the same p/n and inverse-channel rules. In the NR limit J_X^i
is the spin-one generator. Contracting the time and space components gives

    JA/(4 ma m_N) -> -2 O4,
    JV/(4 ma m_N) -> O8 - O9 - i delta*m_N/|q|^2 O11.

The O8 term combines the dark and target velocities; O9 comes from the
nucleon's magnetic spin current. These are leading identities, not exact
relativistic equalities: full-matrix remainder tests are still required.

The response is evaluated by irreducible spin rank. Set x=q^2/Lambda_ref^2.
I and the trace of Q combine into c_rank0=c_I+x*c_Q/3. The traceless part of Q
has squared trace 2x^2/9. The R contribution is converted into standard
spin-dependent coefficients

    c11 += (m_N/Lambda_ref) c_R,1,
    c6  -= (m_N/Lambda_ref) c_R,10,
    c14 += (m_N/Lambda_ref) c_R,7.

JA/JV join those coefficients **before** taking the spin trace. This retains
the O4/O6 and O8/O9 interference, including independent complex p/n amplitudes.
The standard rank-one response uses Tr(S_i S_j)/3=2 delta_ij/3. It is tested
against explicit six-state matrix sums, and against the independent Fortran
implementation for Xe129 and Xe131, including signed interference and complex
coefficients. The rank-two remainder is orthogonal to ranks zero and one.
The old I/R/Q response is recovered independently at numerical precision.

The current scored covariant list is therefore 14 directions (12 factorized
ones plus JA and JV), not a claim that all 36 generic directions are scored.
The generic chart and the redundant local contraction grammar are unchanged.

The DE coordinate counts, before quotienting common normalization/phase or
studying experimental identifiability, are:

| DM sector | Elastic | Transition | Current search basis |
|---|---:|---:|---|
| Complex scalar | 17 | 34 | Four scalar covariants with linear x dressing |
| Dirac | 39 | 78 | Fifteen currently scorable chart directions at the declared d8 grading |
| Dirac, enlarged follow-up | 47 | 94 | Previous directions plus regular AA/AV correlated contact combinations |
| Complex vector, initial three rounds | 33 | 66 | I/R/Q times S/P/V/A |
| Complex vector, enlarged follow-up | 41 | 82 | Previous directions plus JA/JV |

These include mass and, for transitions, delta; profiled signal strength and
background/detector nuisance parameters are separate. They are not AIC parameter
counts or numbers of statistically identifiable physical parameters. Masses
remain 500--5000 GeV, delta remains +/-400 keV. Absorption, electron recoils,
ultralight coherent vector fields and spin greater than one are outside scope.

Adding vector JA/JV without offering the corresponding regular Dirac AA/AV
contacts would confound spin with an asymmetric interaction menu. The follow-up
therefore includes both. The new Dirac blocks have coefficient-coordinate
scales .5 (AA) and 500 (AV), versus 1 (JA) and 1000 (JV), which yield the same
leading NR coefficients at equal coordinate values. The different spin traces
are still computed explicitly. This does not make the complete scalar, Dirac
and vector physical spaces identical, nor make the finite optimization exhaustive.

## Checks before accepting a candidate

* Schema, finite AST, d_op cap, units and inverse-channel Hermiticity.
* Full 6 by 6 amplitude versus the analytic NR map over q=.005--.45 GeV,
  transverse speeds .0005 and .002; relative remainder <=.1. This is an
  amplitude approximation test, not a measured nuclear uncertainty.
* Scaled low-velocity tests with delta scaling as velocity squared: <=1e-4.
* Helicity partial waves with beta=sqrt(beta_in beta_out),
  a^J=beta/(32pi) integral dcos(theta) d^J M; J refinement, 32/64-node
  quadrature, amplitude reconstruction and reverse-channel checks.
* Kinetic energies above the heavier channel threshold: 1,10,100 MeV.
  Singular norm <=1/2 for the fitted transition block is a necessary tree-level
  perturbativity test. Omitted channels, all energies and UV completion are
  not certified. Longitudinal polarizations are included.
* Positive quadrature with relative selected-spectrum tolerance 1e-5;
  independent log-sum-exp detector folding agreement <1e-8.
* Profile convergence, a separately evaluated Poisson NLL, unchanged input
  hashes, and final audits after rescaling to fitted event normalization.

## References and limits of their use

[Durieux et al., 2008.09652](https://arxiv.org/abs/2008.09652) distinguish generic
spin coordinates from local SCT generation; their counting is not our code's
local-module completeness certificate.
[Catena et al., 1907.02910](https://arxiv.org/abs/1907.02910) exhibit spin-one
symmetric-polarization operators absent in a spin-half treatment.
[Gondolo et al., 2008.05120](https://arxiv.org/abs/2008.05120) organize arbitrary
spin nuclear scattering by irreducible spin rank in the one-nucleon-current
approximation. Our smaller scored subset is stated explicitly above.

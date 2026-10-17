# Three-spin extension: evaluator 0.17.0

This supplements, rather than rewrites, the historical 0.16.1 implementation.
The external massive-particle spin spaces have generic ranks 4, 16, 36. These
are coordinates over scalar kinematic functions, not counts of local operators
or independently measurable nuclear structures. All three still have finite
mass, splitting, derivative and nuclear-current validity domains.

## Shared nuclear response

`irreducible_response.py` implements the five one-nucleon currents M, Sigma,
Phi, Omega, Delta, coupled to irreducible dark-spin tensors through rank 2.
The current labels and response formulas follow Eqs. (48), (51), (59), (71),
(102) of [Gondolo et al., arXiv:2008.05120](https://arxiv.org/abs/2008.05120).
For j=0, 1/2, 1 there are respectively 4, 14, 24 current labels in this
approximation. This count is NOT the full relativistic rank, a complete
arbitrary-velocity expansion, or the number of independent nuclear responses.
The arbitrary-spin normalization is B0=1, B1=j(j+1)/3,
B2=4 j(j+1)[j(j+1)-3/4]/45. Complex p/n interference is evaluated before the
spin sum. Free-target matrix traces and archived WimPyDD 1.6.2 are independent
implementations used to verify this code; nuclear wave-function assumptions
are shared and are not thereby independently validated.

The frozen experimental run uses Helm M plus archived odd-Xe spin/current
responses. Operators requiring Phi-double-prime with consistent M/Phi
interference are explicitly blocked in this bank. The separate GCN bank is
not silently substituted; it lacks Xe124/126. Higher intrinsic-velocity and
two-nucleon currents are not supplied by an extra power of halo velocity.
No failed nuclear response is made positive by abs or arbitrary clipping.

## New regular vector amplitudes

Let k=p1+p3 and q=p1-p3 (momentum into the target), with physical massive
vector polarizations and outgoing polarization conjugated. In addition to
I/R/Q, JA/JV, the new symmetric polarization current is

    JT^mu = i[(eps_out*.q) eps_in^mu + eps_out*^mu (eps_in.q)]/(4 Lambda_ref).

TA and TV are (ma+mb) JT^mu times respectively the target axial or vector
current. Their coefficient dimension is -2 in the existing normalization.
They may have constant plus x=-t/Lambda_ref^2 dressing through canonical d=8.
Lambda_ref is a coordinate normalization, not a mediator mass or cutoff.
No P, C or CP symmetry is imposed on general complex-species amplitudes.

In the Eq. (48) current normalization, writing h=mN/Lambda_ref and g for
an overall coefficient, the maps are:

- TA: c_Sigma,0,1 = h g/3; c_Sigma,2,1 = -h g.
- TV: c_Delta,2,1 = h g/2; c_Sigma,2,2 = h g/2.
- TV transition terms: c_M,0,0 = -i delta g/(6 Lambda_ref),
  c_M,2,2 = -i delta mN^2 g/(2 Lambda_ref q^2).

These correlated terms must stay together. The apparent inverse q^2 is tied
to inelastic transverse-velocity coordinates and cannot be treated as a new
mediator. Full spin-resolved matching, inverse-channel, unit-rescaling and
boosted spin-sum checks apply. Partial waves include longitudinal polarization.

## General finite contacts

`VectorContact` contains metric/epsilon contractions of two polarizations,
a complete target Clifford bilinear and up to three explicit momenta through
canonical d<=8. Its 3984 generated slots are redundant and include vanishing
or numerically unresolved expressions. `vector_matching.py` attempts a
homogeneous leading NR expansion through order 6, with six fitting points,
three extrapolation scales and four separate off-grid/transition checks.
Matching is against the five-current tensor basis, including q^2 dressings.
It is numerical leading matching, not an analytic quotient or proof of
all-kinematics completeness. Tiny unresolved expressions are not certified zeros.
A successful slot still needs the full physical-grid remainder (<0.1),
partial-wave, nuclear and detector gates before receiving a data score.

General s dressing remains a generated but unscored branch for these nuclear
routes: bound-nucleon s contains intrinsic momentum and cannot be replaced by
the free threshold or absorbed into halo moments without a matching derivation.
The scalar and fermion grammars are audited alongside the vector grammar;
scalar DA and fermion O3/O12/O15 need a different consistent nuclear bank.

## Self-conjugate vectors

Real elastic/transition sectors are explicit species metadata. Dark-leg
crossing interchanges the two polarization slots, k -> -k, q -> q. General
contacts receive the algebraic projectors (T +/- T_cross)/2 before Hermitian
channel projection. Named covariants have corresponding fixed crossing parity;
y=k.l/Lambda_ref^2 changes parity. Diagonal real vectors retain only even
amplitudes; in the implemented Hermitian convention real transitions use even
real or odd imaginary coefficients. These are species relations, not an
assumption of parity or CP conservation. No additional identical-particle
factor is applied to an already normalized physical scattering amplitude.
Compare the real/complex vector operator discussion and Table 2 of
[Liang et al., PRD 111, 095033](https://doi.org/10.1103/PhysRevD.111.095033).
This is a finite crossing implementation, not a general all-channel bootstrap.

## Physical poles and a constructive loop subclass

`VectorExchange` supplies scalar exchange with external vector three-point
factors I or Q and a scalar/pseudoscalar nucleon vertex. Its denominator is a
physical scalar propagator; the residue is a product of those declared
three-point factors. A scalar-pair self-energy insertion uses the existing
subtracted bubble with two declared intermediate masses and coupling kappa.
Discontinuity is checked against two-body phase space, and the spacelike
self-energy against a dispersive implementation. It is not a generic vector
mediator, triangle/box/vertex-loop or arbitrary complex F generator.

Fixed-order rates retain tree plus tree-loop interference and explicitly
subtract loop-squared. The propagator correction must be <=0.1 and rate
correction <=0.3. Cancellations that invalidate that expansion are unscored.
The necessary finite-energy partial-wave bound is computed on the TREE
amplitude; cut checks and loop perturbativity are separate. It is not a proof
of all-energy/all-channel S-matrix unitarity. Scalar and Dirac retain their
existing finite pole/loop grammars; this does not imply every grammar is in
one common continuous search parameterization.

## Search versus coverage

The new comparison is bounded to two DE rounds, 288 objective calls across
three spins and three kinematic branches, plus up to 70 finalist/control
checks and 3000 nuisance starts. It retains the previous candidates, adds
TA/TV and a generic V-k contraction for vectors and regular TT/VA for Dirac,
and uses a dense initial probe so absent coefficients are not permanently
locked to zero. Scalar SPVA remains the same scored finite space. All new
search coordinates have explicit priors, independent p/n and transition
phases, and finite t polynomials. Physical poles/loops and self-conjugate
cards also receive separate fixed-shape controls; those are not advertised
as fully optimized searches. No API calls, toys or global-optimization claim.

Reward is profiled q only after validity checks, used for scheduling. It is
not a cross-spin evidence, a discovery significance or a calibrated global
p-value. Frozen input hashes remain in every run contract. The LZ likelihood
is still approximate_recast, and both local and global p-values remain null.

### What the search reward actually means

Each DE trial first passes the available full-spin NR-remainder and nuclear /
forward-model gates. Its provisional q is labelled `screening_only`; partial
waves are not recomputed for every trial. Selected finalists then receive the
full finite-energy partial-wave audit and a corresponding cap on fitted
normalization, an independent detector fold and independent NLL evaluation.
Only passing finalists enter the next round's retained history and reported
ranking. A provisional high score is not a certified physical result. This is
a finite screen-and-audit policy, not an all-channel unitarity certificate.

### Cross-spin response degeneracy

In the five-current response formulas, irreducible dark-spin ranks do not
interfere after the unpolarized spin trace. Rank-0 factors are B0=1 for all
three spins, while B1(1/2)=1/4 and B1(1)=2/3. Therefore the response produced
by any spin-1/2 current coefficient set in this approximation is reproduced
at response level by leaving rank-0 coefficients fixed, multiplying every
rank-1 coefficient by sqrt(3/8), and setting vector rank-2 coefficients to zero.
Scalar rank-0 responses also coincide with the corresponding subset of the
other spins. This is an algebraic response identity, checked numerically in
`three_spin_response_degeneracy_20261017.py`, not a proof that every such
rescaled coefficient set has a covariant completion within the chosen local
DE truncation. No candidate or data score is transferred across spins by this
identity. It explains why differences between finite search maxima cannot be
interpreted as spin measurements.

### A covariant counterpart that was actually fitted

The historical Dirac endothermic winner is the single chart structure
X_A N_P (zero-based direction 13). The vector grammar now admits a concrete
regular counterpart. Define

    T_N = epsilon_{mu nu rho sigma} eps_b*^mu eps_a^nu k^rho l^sigma
          [ubar_N' i gamma5 u_N],
    H_-(T) = (T - T_reverse^dagger)/(2i),
    M_N = G_N (ma+mb)/Lambda_ref^2 H_-(T_N).

Its canonical contact dimension is 7 and [G_N]=-2 in this normalization.
With Lambda_ref=.25 GeV, ma=1296.518454 GeV, delta=362.151435 keV,
G_p=-C and G_n=0.9947337388 C, the independently profiled C is
1.2769038879e-6 GeV^-2 in the frozen conditional LZ model. This coefficient is
not an inferred UV mediator mass or universal microscopic coupling.

The new matcher gives a single leading Phi_(1,1) current with the prescribed
transition term. This is the allowed transverse-current response; it does
not bypass the blocked Phi-double-prime/M interference sector. Full physical
NR matrix error is .0235652 and the fitted finite-energy partial-wave bound
is .000277397, below the required .5. The normalized detector template differs
from the Dirac prediction by 2.3e-13. Its independently fitted q=8.6181811182,
with three-start nuisance verification, reproduces the earlier Dirac value.
The real-vector even crossing projection gives the same template here.

This additional assistant-reasoned card is recorded outside the two DE rounds.
It is an explicit example of the local vector grammar recovering a good
amplitude missed by the finite DE coordinates. It is not evidence that all
Dirac amplitudes can be lifted within d<=8 or that the complete relativistic
theories are identical. The nuclear/experimental approximations remain the
same; no discovery or spin significance follows from this equality.

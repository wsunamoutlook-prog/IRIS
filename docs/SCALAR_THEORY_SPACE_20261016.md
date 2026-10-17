# Scalar amplitude space, with finite completeness claims

This is an amplitude-first construction. A Lagrangian is neither input nor an
intermediate search requirement. “Complete” always names external states,
analytic class and truncation; it does not mean every UV theory or every
function of two variables has been enumerated.

## External states and conventions

phi_a(p1) N(p2) -> phi_b(p3) N(p4), N=p,n. N remains an on-shell spin-1/2
nucleon of the same mass. Four spacetime dimensions, metric +---, ubar u=2m_N,
q=p4-p2=p1-p3, k=p1+p3, l=p2+p4. Write z=k.l=s-u and d=k.q=ma^2-mb^2.
The two scalar functions used as polynomial coordinates are
x=-t/Lambda_ref^2 and y=z/Lambda_ref^2. **This y differs from the old
threshold-subtracted y.** Serialized classes are different; no silent migration.
Lambda_ref=.25 GeV is a coordinate scale, not an inferred cutoff or mediator.

Masses and splitting are parameters. The current LZ implementation domain is
ma=500..5000 GeV, delta=-400..400 keV; these are computational scope, not a
spin-zero mass bound. An exothermic prediction assumes population of the incoming
excited state. We do not calculate that abundance. P/C/CP are not imposed.

## Four generic directions and seven regular construction coordinates

Use A=(ms GammaS, ms GammaP, k.GammaV, k.GammaA), ms=ma+mb,
GammaP=ubar i gamma5 u. M_N=sum_a F_a^N A_a. The target spin matrix is 2x2:
four generic independent complex spin entries. Special kinematics can reduce
rank without reducing the physical theory space. Normalizations make [A]=2,
[F]=-2 and [M]=0; the dimensions of separately chosen coordinates are not universal.

For constructive local generation also retain D^mu=i epsilon^{mu k l q}
(epsilon^{0123}=+1) and the following regular blocks. These are **not seven
independent generic spins**:

| Block | Regular amplitude coordinate | Base nucleon operator dimension |
|---|---|---:|
| S | ms GammaS | 5 |
| P | ms GammaP | 5 |
| V | k.GammaV | 6 |
| A | k.GammaA | 6 |
| DV | D.GammaV/Lambda_ref^2 | 8 |
| DA | D.GammaA/Lambda_ref^2 | 8 |
| DT | k_mu D_nu GammaT^{mu nu}/Lambda_ref^3 | 9 |

The underlying finite Lorentz tensor enumeration and its on-shell reductions
are given by [Del Nobile, Sec. III A and Table I](https://arxiv.org/html/1806.01291v2).
This reference also treats self-conjugacy and scalar NR directions. Our phases,
normalizations, analytic reductions and numerical checks are stated separately
below rather than importing a table with different operator normalizations.

Clifford anticommutators, tensor duality and endpoint Dirac equations reduce
any local scalar/two-fermion four-point Lorentz tensor to these blocks with
scalar polynomial dressings. Only three independent external momenta exist;
two epsilon tensors reduce to metric products. All invariant scalar products
reduce to t,z and fixed masses. This is a statement about a local nucleon
amplitude, not an electroweak-invariant operator basis or nuclear many-body EFT.

For the specific D<=8 claim one can also enumerate directly. A general
nucleon spin matrix has scalar, pseudoscalar, vector, axial-vector and
antisymmetric tensor Clifford components. Scalar coefficients contain zero or
two momenta (1,t,z); vector coefficients contain one momentum (k,l,q), those
vectors times an allowed invariant, or the three-momentum pseudovector D.
The tensor sector contains the three wedges kl,kq,lq and their duals. Three
independent momenta cannot form a nonzero scalar epsilon contraction. The
endpoint equations remove l.GammaV, q.GammaV, l.GammaA and q.GammaA:

    l.GammaV=2mN GammaS, q.GammaV=0,
    l.GammaA=0, q.GammaA=-2i mN GammaP.

Writing T(v,w)=v_mu w_nu ubar sigma^{mu nu}u and T5 with an additional gamma5,
all two-momentum tensor insertions reduce to

    T(k,l)=i d GammaS,
    T(k,q)=i z GammaS-2i mN k.GammaV,
    T(l,q)=-i t GammaS,
    T5(k,l)=d GammaP-2i mN k.GammaA,
    T5(k,q)=z GammaP,
    T5(l,q)=(4mN^2-t) GammaP.

These six identities are checked by exact noncommutative Clifford reduction
in the certificate, in addition to DV/DA/DT. They close every allowed Clifford
sector at D<=8; the first twelve canonical polynomial columns are independent
at generic kinematics. This is the finite coverage argument, rather than an
inference from a few S/P/V/A examples. Higher-dimensional momentum tensors and
multi-nucleon operators are not being counted as D<=8 four-point contacts.

## Exact correlated F map, with no kinematic denominators

For columns (S,P,V,A,DV,DA,DT), the first four columns of R are the identity.
The remaining nonzero entries are

    R[P,DV] = 2 i mN d / (ms Lambda_ref^2)
    R[A,DV] = t / Lambda_ref^2
    R[S,DA] = 2 mN z / (ms Lambda_ref^2)
    R[V,DA] = -(4 mN^2-t) / Lambda_ref^2
    R[P,DT] = [z^2-d^2-k^2(4mN^2-t)] / (ms Lambda_ref^3)
    R[A,DT] = 2 i mN d / Lambda_ref^3.

Thus F=R h. The only denominators are fixed nonzero masses and reference scales;
none is a mediator, threshold singularity or adjustable chart denominator.
Unlike an arbitrary four-fermion chart, this scalar chart admits a polynomial
local construction. Choosing R h is a parameterization of F, not fitting an
already known target amplitude. Direct F proposals remain possible.

One derivation: put a=slash(p4), b=slash(p2), K=slash(k), and
B=K(a+b)(a-b)-z(a-b)+d(a+b). The Clifford identity gives
slash(D) gamma5=-B. Between external spinors, a at the left and b at the right
reduce to mN; if gamma5 is on the right, b reduces to -mN instead. Consequently

    ubar B u = (4mN^2-t) ubar K u - 2mN z ubar u,
    ubar B gamma5 u = -t ubar K gamma5 u + 2mN d ubar gamma5 u.

These yield DV/DA. The identity k.D=0 gives
k_mu D_nu sigma^{mu nu}=i slash(k) slash(D), yielding DT. The benchmark reduces
these noncommuting words symbolically; it does not infer identities by fitting
sampled spin sums. Physical evaluation uses the regular matrices, avoiding the
large S/V cancellation in DA. The DT Gram polynomial uses a stable wedge
identity instead of subtracting large invariant squares.

## Finite contact grammar and its coverage

For each block beta, allow every monomial h_beta = sum c_beta,ab x^a y^b
with d_beta+2(a+b)<=D. Each proton/neutron coefficient is independent.
There is no K<=3 rule. The schema supports D<=12 as a resource limit; this
round's exact quotient certificate is specifically D=8.

At D=8 there are 14 regular monomial slots per nucleon: three each for S/P/V/A,
and one each for DV/DA. The two exact relations above reduce them to **12
independent coefficients per nucleon**, represented by (1,x,y) times the four
A directions. This is complete within the stated local four-point derivative
truncation, with arbitrary fixed-mass-dependent coefficients. It is not a
claim that a finite polynomial reproduces an unexpanded light pole or loop cut.
With independent p/n coefficients the numbers double. Complex transitions
have complex forward coefficients; reverse-channel coefficients are conjugated.
A common transition phase and overall amplitude scale are not separate recoil
shape parameters. Nuclear observables can introduce further degeneracies.

Equivalently, at each fixed pair of massive external states, the complete
declared D=8 contact coefficient vector can be written

    F_a^N(s,t) = C [a_a^N + b_a^N x + c_a^N y], a=S,P,V,A,
    x=-t/Lambda_ref^2, y=(s-u)/Lambda_ref^2, [C]=-2.

The coefficients span all12 independent local coordinates per nucleon at this
cutoff, with correlated regular forms retained for stable evaluation. No
universal mass dependence of the coefficients is inferred by fixing the external
masses. Below are real coefficient counts before quotienting a common
normalization/transition phase and before experimental degeneracies:

| Species sector | Per nucleon | Independent p and n |
|---|---:|---:|
| complex scalar, diagonal elastic local amplitude | 12 | 24 |
| generic complex-state transition | 24 | 48 |
| real scalar, diagonal elastic local amplitude | 6 | 12 |
| two distinct real scalars, local transition | 12 | 24 |

These are contact coefficient counts, not counts of particles, mediator
models, fit degrees of freedom or identifiable physical parameters.

Real diagonal scalars require invariance under p1 -> -p3, p3 -> -p1: k and y
change sign, q and l do not. S/P are even; V/A/DV/DA odd; DT even. Real diagonal
coefficients are real and each monomial must have total crossing parity +1.
There are six independent coefficients per nucleon at D=8. This does not impose
spatial parity: pseudoscalar nucleon couplings remain allowed.

For two distinct real scalars the crossing operation also swaps species.
Hermitian conjugation then requires crossing-even monomials to have real
coefficients and crossing-odd ones imaginary coefficients. Both signs of delta
are supported; this is not the erroneous assertion that every real scalar
transition has delta=0. Tests compare full spin matrices after crossing and
channel inversion. An arbitrary number of states and a globally closed coupled
S matrix are not implemented by the two-state card.

## Exchange and loop classes

The registered nonlocal sectors are constructed by sewing declared vertices:

| Sector | Construction | Current limitation |
|---|---|---|
| scalar t pole | scalar three-point amplitude times S/P nucleon vertex, 1/(M^2-t) | specified vertices; no arbitrary mediator spin |
| massive vector t pole | k_mu(g^{mu nu}-q^mu q^nu/M^2) times V/A nucleon current | longitudinal term retained; Pauli/EDM three-point vertices not enumerated |
| fermion s or u pole | ubar Gamma_out (slash(r)+M) Gamma_in u/(M^2-r^2) | free amplitude; nuclear s/u embedding unscored; real-scalar crossing-paired sectors not yet supplied |
| scalar XY bubble insertion | 1/D+Sigma_R(t)/D^2; two declared real distinguishable states | only this self-energy coupling order, not all one-loop diagrams |

The common amplitude normalization can be absorbed into one declared endpoint
vertex; pole residues are products, not arbitrary independent functions. The
fermion numerator is checked against the sum over physical intermediate spins.
No invented Breit-Wigner width or arbitrary complex function is accepted.
Diagonal fermion poles require identical Hermitian endpoint vertices and a
nonnegative squared-coupling normalization. Defining a separate inverse card
does not excuse unequal endpoints for a channel that is its own inverse. This
validator was tightened in scalar-space1.0.1/evaluator0.14.1; the already running
contact-only scan retains its validated0.14.0 source snapshot. No contact
amplitude, NR map, response, likelihood or search objective changed in that fix.
For diagonal real scalars the current exchange validator only accepts the
crossing-even t-scalar sectors. Real off-diagonal t-vector exchange instead
requires the appropriate imaginary flavor coupling.

The XY bubble reuses the existing independent cut/dispersion validation:
Sigma_R(0)=Sigma_R'(0)=0, threshold=(mX+mY)^2, |Sigma_R/D|<=.1.
Nuclear rates keep tree squared plus tree-loop interference, not loop squared;
a combined rate correction beyond30% or an unresolved cancellation is unscored.
The subtraction scheme is fixed. Changing a self-energy subtraction polynomial
requires consistent mediator mass/coupling redefinitions; it is not permission
to add arbitrary complex F functions. Independent local four-point
counterterms belong to the contact sector. General renormalization/RG closure
has not been established for this collection of sectors.
Generic vertex, triangle, box, multi-particle cuts and all-order unitarity remain
in the formal framework but are not supplied by this implementation.

## Matching and the remaining scoring boundary

Our NR convention includes q/mN in O3 and O10. For M/(4 ma mN), the implemented
leading rules are

    S,V -> O1; P -> -O10;
    A -> -2 O7 + 2 i delta mN/q^2 O10;
    DV -> 2 q^2/Lambda_ref^2 O7;
    DA -> 4 mN^2/Lambda_ref^2 O3.

DV's apparent transition O10 cancels after converting v_el to v_inel. DA is a
regular local realization of the previously missing independent spin-orbit
amplitude. All of these are compared with exact spin matrices for elastic,
endothermic and exothermic kinematics, both at scaled NR points and physical q.
Higher-order remainders are not an error estimate for nuclear structure.

Full natural-Xe O3 scoring is still blocked. It needs consistent M, Phi'' and
M-Phi'' interference for **every** isotope. The old hybrid bank overwrites M
with Helm and retains only odd-Xe spin responses. Available GCN/JJ55 files omit
Xe124 and Xe126. Missing isotopes cannot be set to zero simply because their
abundance is small, especially near coupling cancellations. Generic y dressing
and DT additionally need intrinsic higher-velocity nuclear matrix elements.
The existing one-body O1/O7/O10 rate remains the only production scoring subset.

A separate research benchmark, scalar_closed_xe_20261016.py, supplies consistent
GCN M/Phi''/M-Phi'' plus spin responses for the seven available isotopes. It is
eligible only when the missing Xe124/126 are rigorously closed at the maximum
declared halo speed: sqrt(ma^2+mA^2+2 ma mA gamma_max) < ma+delta+mA.
An open missing isotope stops the prediction. This restricted pilot changes the
nuclear model for a paired diagnostic, not the frozen main-search response.
It does not fill the general natural-Xe gap or certify high-q nuclear accuracy.

Unitarity checks project J=1/2,... at three declared energies, increase J when
needed, double angular quadrature, reconstruct spin amplitudes and verify
inverse channels. The fitted normalization obeys a necessary partial-wave
block bound. This is not a proof of a fully unitary coupled-channel S matrix.

The retained contact finalists receive an additional uniform sufficient bound
from `benchmarks/scalar_tree_bound_20261016.py`, rather than relying only on
the three sampled energies. On the declared interval, let p_max bound both CM
momenta, E_N,max=sqrt(mN^2+p_max^2), and beta_max bound
sqrt(beta_in beta_out). In the CM frame D^0=0 and
|D_vec|<=4 sqrt(s)_max p_max^2. Polynomial coefficients are bounded by the
sum of absolute monomial coefficients on x<=X_max, |y|<=Y_max. Clifford matrix
norms and u^dagger u=2E_N then give

    ||M_N||_F <= 2 sqrt(2) E_N,max sum_beta |h_beta|_max ||G_beta||_max = B_M,
    ||a_J||_2 <= ||a_J||_F <= beta_max B_M/(16 pi), for every J.

The second inequality uses |d^J_mm'|<=1 and the exact partial-wave integral.
If this upper bound is at most1/2, the retained tree block meets the norm
criterion for every angle, J and energy in that interval. If the conservative
upper bound exceeds1/2, the result is **inconclusive**, not a violation. The
analytic inequalities are evaluated in double precision with conservative
padding; this is not a formal interval-arithmetic machine proof, not a pole/
long-range bound, and not an all-order/coupled-channel unitarity certificate.

There is also an exact angular simplification for D<=8 contacts. With target
helicity differences mu=+-1/2, each of S/P/V/A has the form K_a(s)
d^(1/2)_{mu_i,mu_f}(theta). In the CM frame this follows from
k.slash=2 sqrt(s) gamma^0-l.slash and the endpoint equations above. Each F
is affine in cos(theta), so write the full helicity entry as

    M_fi(theta)=d^(1/2)_{mu_i,mu_f}(theta) [B0_fi+B1_fi cos(theta)].

Clebsch-Gordan multiplication then gives, in the project's normalization,

    a^(1/2)_fi = sqrt(beta_i beta_f)/(32 pi) [B0_fi+sigma_fi B1_fi/3],
    a^(3/2)_fi = sqrt(beta_i beta_f)/(96 pi) B1_fi,
    a^J=0 for J>=5/2,

where sigma=+1 for equal helicities and -1 otherwise. The target's opposite
momentum and rotation(pi) phase are retained in B. The closed expressions are
checked against independent angular integration in
`scalar_contact_waves_v2_20261016` for all14 regular D=8 slots, three splittings
and three energies. This is angular completeness of this contact truncation,
not a statement about pole or loop partial waves.

`scalar_contact_interval_20261016.py` encloses the two remaining wave matrices
using40-digit interval arithmetic over a partition of the whole declared
1–100 MeV CM kinetic interval. Its Frobenius norm upper bounds the spectral
norm. Passing the1/2 bound thus supplies a continuous-energy sufficient
criterion for the retained tree block, while an oversized bound remains
inconclusive. This still leaves unspecified channels and loop-order unitarity
outside the claim. Floating-point evaluation of the full application is not
being presented as formally verified software.

## What the bounded LZ search actually covers

Enumerate all15 nonempty supports of S/P/V/A separately for elastic, endothermic
and exothermic kinematics:45 discrete cells. In each, F has independent p/n
linear t polynomials, and transitions may have complex relative phases. There
is no fixed isospin ratio or common slope across directions. Normalize the
coefficient vector; the profiled signal strength restores the overall scale.
Second-seed and refinement runs remain explicitly budgeted. Maximum936 planned
DE evaluations,51 full finalist audits; no paid API or new significance toys.

This covers those discrete support choices and exposes their continuous
parameters, but does not exhaust those parameters. It is **not** a search of
all local d<=8 amplitudes, all real-scalar subspaces, all mediator models or
all loops. Missing s/O3/DT nuclear physics is recorded as unavailable, with no
reward; it is never a physical exclusion. A heuristic complexity penalty is
reported beside raw likelihood improvement and is not statistical evidence.
Observations/background/detector remain fixed; new caches carry new source and
evaluator identities. Local and global p-values remain null.

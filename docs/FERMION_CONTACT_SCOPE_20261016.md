# Finite local fermion space and shared nuclear extension

## A spanning construction, not an independent-basis count

For four massive external spin-1/2 states in four dimensions, pair the external
spinors into the dark and nucleon lines. Completeness of the 16 Clifford matrices
gives S, P, V, A, T on each line; gamma5 T is the epsilon dual of T. Other spinor
pairings can be rearranged into this pairing by Clifford/Fierz completeness.
Translation invariance and momentum conservation leave three independent
external four-vectors k=p1+p3, l=p2+p4, q=p1-p3. At nucleon operator dimension
6,7,8 there are respectively zero, one, two explicit momentum factors. All
Lorentz scalar contractions are built from metrics and the four-index epsilon.
Two epsilons reduce to metrics; with at most six slots only one epsilon need be
enumerated. Permutations of momenta and all pairings are included. Traces,
antisymmetry zeros, Schouten and on-shell-related terms are retained, not lost.
The explicit s/t dressings of degree-zero terms are redundant with two-momentum
contractions but included. Fixed nonzero masses may enter coefficients.

This gives 714 enumerated *redundant slots*: 16 at d6, 72 at d7, 626 at d8.
It is a spanning prescription for this finite local amplitude class, under the
stated four-dimensional Clifford/invariant-tensor assumptions. It is NOT a
claim that 714 parameters are independent, nor a quotient/Hilbert-series count.
The canonical set remains to be reduced analytically. Candidate capacity is
714 blocks so the old 64-block resource cap does not silently remove the span.
Direct generic-chart directions remain another representation, with their
explicit momentum grade counted; a chart polynomial degree is not operator d.

No P/C/CP is imposed. Dirac off-diagonal transitions allow independent real and
imaginary p/n polynomial coefficients, with complex conjugation in the inverse
channel. The diagonal elastic local coefficients are real. Distinct degenerate
states need explicit species labels not provided by this schema. Diagonal
Majorana regular t-only contacts use the existing exact crossing projector
(1+eta_Gamma*(-1)^number_of_k)/2; nonzero projected terms now have a matching
route. Off-diagonal Majorana, general s-dependent Majorana crossing, arbitrary
anti-DM populations, and a complete coupled-channel S matrix remain outside it.

Mass dimension: each regular tensor divided by reference^n has dimension two;
F's common coefficient has dimension minus two. s,t polynomial coordinates
are dimensionless. Operator dimension still counts their explicit derivatives;
dividing by reference masses does not change that derivative count.

References: Durieux et al. https://arxiv.org/abs/2008.09652 (generic spin basis
versus local generating sets), Del Nobile https://arxiv.org/abs/1806.01291
(Lorentz to Galilean dictionary). No claim that their counts are copied as our
species-specific quotient proof.

## Shared nuclear prediction

complete_nuclear.py implements all O1,O3..O15 one-body response contractions,
including O3/O12/O15, Phi'', M-Phi and Delta-Sigma interference, for complex
coefficients. O2, Uvv, Uvcross and general intrinsic-velocity insertions are not
silently mapped to O1. Leading amplitudes are squared as a finite ansatz; this
is not a consistent all-terms-through-D8 expansion of the event rate.

The GCN/JJ55 densities provide Xe128,129,130,131,132,134,136. Xe124/126 are absent.
Missing isotopes must be closed under BOTH exact relativistic and retained NR
thresholds, using the unchanged maximum halo speed; otherwise this backend
rejects the point as unsupported, not excluded. Therefore this extension does
not yet supply full elastic/exothermic natural-Xe predictions. The old hybrid
Helm/odd-Xe calculation remains available and is labeled separately.

All eight responses use the same density model. The full contraction follows
AFH https://arxiv.org/html/1308.6288 Eqs49--50 (version-dependent numbering).
An independent Fortran reference audit exposed an O8/O9 isospin-order problem
in the pinned dmscatter: its term8 nuclear response is Sigma(tau1)Delta(tau2),
so both terms in the published Delta-Sigma coefficient must transpose. Its
c4(tau1)c5(tau2) term was transposed but -c8(tau1)c9(tau2) was not. An isolated
reference copy changes the latter to -c9(tau1)c8(tau2). Original sources, failed
comparisons and the one-line patch are preserved. Production uses the published
formula, not a fitted correction. The correction affects independent unequal-p/n
O8/O9 tests; the original same-p/n-ratio checks could not reveal it.

## Persistent boundaries

The finite contact construction, full-spin generation, numerical leading NR
matching, one-body nuclear embedding, actual DE search, and independent physical
validation are distinct claims. Every raw slot is inventoried, including failed
zero/quotient diagnostics. A regular zero is not certified by a noisy near-zero
sample. General s dependence requires higher intrinsic nuclear currents; a
free-nucleon formula or a halo velocity moment does not supply these matrix
elements. Two-body currents need additional physical input, not just on-shell
chi N scattering. Full loop/pole closure and dark-state cosmological abundances
are not completed by this round.

## Exact unequal-mass Ward reductions in 0.15.1

With q=p1-p3=p4-p2, k=p1+p3, l=p2+p4, P=ubar(i gamma5)u,
and delta=m_b-m_a, the external Dirac equations give

| Contracted current | Exact replacement, before the grammar's explicit i q factor |
|---|---|
| q.V_chi | -delta S_chi |
| k.V_chi | (m_a+m_b) S_chi |
| q.A_chi | i(m_a+m_b) P_chi |
| k.A_chi | -i delta P_chi |
| q.V_N | 0 |
| l.V_N | 2 m_N S_N |
| q.A_N | -2 i m_N P_N |
| l.A_N | 0 |

For example, q.V_chi follows directly from ubar_b(slash(p1)-slash(p3))u_a
=(m_a-m_b)ubar_b u_a. Moving gamma5 through slash(p1) changes the sign
for the axial relation. The program additionally carries the existing i for
each explicit q, and divides by the reference mass for each removed momentum.
Thus no dimension or Hermitian-inverse phase is lost by reduction.

Only a metric contraction of a V/A index with its own-line k/l/q is reduced.
Remaining indices are relabeled exactly, and the rule is applied recursively.
It does not guess an epsilon or tensor Gordon identity. A zero certified by
these identities is removed analytically; floating cancellation is not used to
declare other covariants zero. Pure certified-zero candidates are the null
amplitude and cannot be normalized as a signal. Nonzero reduced tensors reuse
the existing full-spin-checked leading NR matching. This adds unequal-mass
terms which the elastic leading-jet procedure alone would incorrectly miss.

The 24 explicit tests compare the reductions to unreduced spinors in all three
kinematic branches. They are numerical checks of independently derived exact
identities, not a replacement for the derivation. Unreduced floating residues
at an exact zero are recorded as cancellation error, not as physical signals.

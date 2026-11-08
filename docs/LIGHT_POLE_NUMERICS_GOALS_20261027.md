# Light scalar-pole numerical closure

## Scope and invariants

Repair the currently registered massive scalar t-channel pole numerical checks
for spin 0, Dirac spin 1/2 and massive spin 1, including elastic and transition
channels and contact/pole interference. No new loop or mediator grammar, no
data/background/response changes, no live API or cluster search. Preserve all
old results. The physical gate remains |eigenvalue| <= 1/2, the same forward
and inverse minimal channels, all 21 default energies through 0.5 GeV, and the
same quadrature (2e-8), Hermiticity (2e-8) and reconstruction (2e-7) tolerances.

## Diagnosis and proposed method

Old fixed-J expansions truncate a long physical angular tail. Extending the
factorial Wigner formula alone is numerically unstable. Use a stable Jacobi
representation, exact rational pole denominators, and a bounded adaptive
partial-wave order. Cauchy moments of Jacobi polynomials can be evaluated by
backward continued fractions; compare independent depths and ordinary
quadrature/high-precision controls. Registered helicity amplitudes have known
half-angle factors times finite polynomial numerators; verify the reduction
against the native full-spin amplitude independently and fail closed on an
unresolved reduction/cancellation. This numerical reduction is not a new
theory-space completeness proof.

Add an analytic Chebyshev bound for the omitted propagator tail: for zeta>1,
1/(zeta-z)=[1+2 sum_{n>=1} r^n T_n(z)]/sqrt(zeta^2-1),
r=exp[-acosh(zeta)]. The remainder after L is bounded uniformly by
2*r^(L+1)/[sqrt(zeta^2-1)*(1-r)]. Multiplication by the finite numerator and
helicity endpoint factors gives an all-J omitted-wave envelope. Retain the old
finite-angle checks and additionally inspect forward/endpoint-sensitive angles.
Do not identify a divergent factorial or an inadequate numerical budget with a
physical unitarity violation. No clipping, invented widths or unitarization.

## Verification requirements

1. Preserve and reproduce the 1/0.1 GeV failures from the previous delivery.
2. Test Jacobi/Wigner conventions against low-J factorial and independent
   rotation matrices, and Cauchy moments against independent quadrature or
   arbitrary precision. Predeclared relative tolerance 2e-9 for nonzero low-J
   projections; near-zero absolute checks must be scaled to the full amplitude.
3. Verify all three spins at mediator masses 0.01, 0.1, 1 and 10 GeV, plus
   elastic/endo/exo and one/two-pole mixed controls. Test the hard 1/2 boundary,
   reverse-channel violations, numerical failure and omitted-tail bounds.
4. Recompute the old frozen-input LZ controls. Contact/heavy-pole q differences
   must stay below 2e-5. Previously unscored light controls may acquire scores
   only after all unchanged gates pass. No new optimized-best claim.
5. Run targeted tests, repeated independent controls, the full repository suite
   and a bounded mock feedback/resume test. Keep unsupported cases explicit.
   Bump evaluator/source numerical identity; reject stale certificates/caches.
6. Record exact parameters, commands, errors, timings, data hashes and remaining
   limitations. LZ remains approximate_recast, global_pvalue=null.

References: NIST DLMF §§18.2, 18.9 (Jacobi recurrence/continued fractions), and
arXiv:2208.03691 (stable Jacobi representation of Wigner d). The tail bound above
is derived from the Chebyshev generating function; it does not change physics.

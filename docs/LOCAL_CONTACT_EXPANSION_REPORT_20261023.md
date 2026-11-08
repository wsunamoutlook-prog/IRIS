# Local contact expansion and preservation of the nine-structure subspace

Date: 2026-10-23. Branch: `bootstrap/amplitude-consistency`.

The prototype preserves all nine registered Dirac structures, including their
independent proton/neutron constant and linear-t coefficients. It also exposes
additional local Lorentz contractions. This is an amplitude-construction result:
the nuclear adapter and experimental scoring have not been expanded.

## Result and scope

| Question | Result | Evidence |
|---|---|---|
| Are SS, SP, PS, PP, VV, VA, AV, AA, TT retained? | Yes, exact tensor inclusion | `legacy_embedding.json`, 18 entries |
| Are arbitrary old constant/linear-t coefficients retained? | Yes, explicit coefficient mapping below | `legacy_embedding()`; direct matrix and matching checks |
| Can additional spin structures be constructed? | Yes | Epsilon TT, one-momentum and two-momentum contractions; `expanded_example.json` |
| Is this a minimal, proven complete on-shell d<=8 basis? | No | Only tensor antisymmetry and relabeling have been quotiented |
| Do all coefficient assignments satisfy unitarity? | No | Each candidate still needs the existing hard gates |
| Can all new structures already receive an LZ score? | No | Unregistered nuclear contractions return `unsupported_physics` |

The scope is two distinguishable massive Dirac dark states and a point p/n
nucleon. Elastic, upward and downward transitions are included in construction.
P, C and CP are not imposed. Real/Majorana restrictions and a complete set of
crossed processes are not supplied by this catalog. This turn concerns spin 1/2;
it does not change the spin-0 or spin-1 construction or its coverage.

## Finite generation rule

The existing raw generator enumerates products of S, P=i gamma5, V, A and T
currents on the two fermion lines, contracted with the metric, epsilon, and
k=p1+p3, ell=p2+p4, q=p1-p3. There are at most two explicit momenta. Scalar s/t
dressing is allowed when the total derivative grade is at most two:

\[
 d_\alpha=6+n_\alpha+2(r_\alpha+u_\alpha)\leq8.
\]

This is nucleon-level local operator grading, not an SM-gauge-invariant EFT
classification. In the regular coordinates used by the implementation,

\[
 \mathcal M_{ba}^N=
 \sum_{\alpha}
 \frac{H_{\alpha,ba}^N}{\Lambda_{\rm ref}^{2+n_\alpha}}
 \left(\frac{s}{\Lambda_{\rm ref}^2}\right)^{r_\alpha}
 \left(\frac{t}{\Lambda_{\rm ref}^2}\right)^{u_\alpha}
 \mathcal C_\alpha(p_i).
\]

Here C has dimension 2+n, and H is dimensionless, so M has dimension zero.
Each q insertion carries the existing factor i for the inverse-channel
convention. Each H is a Hermitian 2-by-2 species matrix with two real diagonal
entries and one complex transition entry; p and n matrices are independent.
The existing finite pole/cut constructions can be preserved in a candidate,
but their scope has not been enlarged in this task.

The new `local_contact_space.py` canonicalizes the existing raw list using only
antisymmetry, dummy-index relabeling and permutation of commuting momentum
factors. It does not delete a tensor because it is small at a sampled point.

| Exact operator grade | Raw entries | Retained tensor representatives |
|---|---:|---:|
| 6 | 16 | 10 |
| 7 | 72 | 48 |
| 8 | 626 | 182 |
| Total | 714 | 240 |

Among the raw entries, 186 are exact antisymmetry zeros. The other 528 entries
map to 240 representatives with recorded signs. These are **not 240 independent
spin directions or 240 independent theories**. EOM, on-shell, Fierz and
mass-dependent relations have not been fully reduced. The implementation proves
preservation of this finite raw ansatz, not a complete SCT classification.

`LocalContactCandidate` selects catalog IDs and their species coefficients and
compiles them to the existing `CorrelatedF` object. Thus the generic form remains
M=sum(F_a A_a): where the chart is nonsingular, F=R H is a correlated vector.
At singular charts the regular spin-resolved amplitude remains the evaluation
object; no artificial mediator is inferred from a coordinate denominator.
An executable example card is saved as `expanded_example.json`.

## Exact inclusion of the old search

For every alpha in {SS,SP,PS,PP,VV,VA,AV,AA,TT}, the old form is

\[
 G_\alpha^N(t)=G\left(c_{\alpha0}^N+
 c_{\alpha1}^N\frac{-t}{\Lambda_{\rm ref}^2}\right).
\]

The new catalog contains both C_alpha and its t dressing, with positive tensor
mapping sign for all eighteen entries. Their normalized coefficients are

\[
 H_{\alpha0}^N=G\Lambda_{\rm ref}^2c_{\alpha0}^N,
 \qquad H_{\alpha t}^N=-G\Lambda_{\rm ref}^2c_{\alpha1}^N.
\]

Substitution recovers the old expression identically. This statement holds for
arbitrary old coefficients, for p/n separately, and for each allowed species
entry; it is not a fit to a few example parameter sets. Existing finite pole
objects are also preserved without changing their parameters. Terms above the
declared cutoff are rejected rather than silently truncated.

The `embed()` routine uses exact rational sums of the stored binary64 values
while combining equivalent entries. It removes only exact zeros; a nonzero
one-ulp residue survives. A nonzero sum outside binary64 range is a numerical
error. Final stored nonzero coefficients are rounded back to binary64.

## What is newly present

Already at zero explicit derivatives, an epsilon contraction of the two tensor
currents supplies a structure absent from the old nine. In the declared metric
(+---), epsilon_0123=+1 convention, the independent Weyl reference checks

\[
 (\bar u_b i\sigma^{\mu\nu}\gamma_5u_a)
 (\bar u'_N\sigma_{\mu\nu}u_N)
 =\frac12\epsilon_{\mu\nu\rho\sigma}
 T_\chi^{\mu\nu}T_N^{\rho\sigma}.
\]

The corresponding Clifford-matrix identity is tested before inserting external
spinors. Other examples include (V_chi dot ell) S_N, S_chi (A_N dot k),
epsilon(V_chi,A_N,k,ell), (V_chi dot ell)(V_N dot k), and s times PP.
These are examples from the generated set, not the replacement search menu.

At each of three nondegenerate benchmark points, the numerical full-spin rank
is 9 for the old set, 10 for the grade-6 catalog, and 16 for the cumulative
grade<=7 and grade<=8 catalogs. These are pointwise rank diagnostics only.
They neither count independent polynomial coefficients nor prove local
completeness over all kinematics. No rank result is used to remove catalog terms.

## Independent validation

Authoritative output: `benchmarks/local_contact_expansion_20261023_v2/`.
The v1 output is preserved; v2 adds direct old/new comparisons, production-frame
Lorentz transport and additional limiting cases, and isolates the new-structure
adapter rejection from the separate target-mass validation.

The independent reference uses Weyl gamma matrices and explicit Lorentz sums.
It is separate from the production Dirac-matrix contraction implementation.
There are **4039 comparisons and six negative controls**, all passing.

| Check | Comparisons | Outcome |
|---|---:|---|
| All 714 raw entries versus their canonical representative/zero, at three points | 2142 | Maximum relative norm error 3.64e-14 |
| Old nine separately and mixed: direct old/new spin matrices | 300 | Zero difference in the tested matrices |
| Old constructions versus independent Weyl matrices | 300 | Maximum absolute norm error 1.94e-19 |
| Old forward/backward/low-momentum/threshold controls | 30 | Zero direct old/new difference |
| Old nuclear coefficients, including transitions and p/n | 30 | Maximum relative norm error 3.69e-16 |
| Lorentz transport, two implementations | 480 | Maximum relative norm error 9.37e-14 |
| Rescale all dimensionful quantities | 240 | Maximum relative norm error 4.14e-14 |
| Generic F reconstruction | 240 | Maximum relative norm error 1.94e-15 |
| Inverse-channel Hermiticity | 240 | Zero difference in tested matrices |
| Tensor-pseudotensor independent reference | 3 | Maximum relative norm error 9.31e-16 |
| Additional regular-structure limiting cases | 30 | Maximum absolute norm error 9.88e-18 |
| Independent two-body phase space versus required partial-wave absorption | 4 | Maximum relative norm error 2.72e-15 |

The predeclared normalized-amplitude criterion is
norm(error)<=2e-13+2e-10*norm(reference), not a relative-only criterion near zero.
For example, the independent old/new-limit groups contain relative errors up
to 5.23e-10 and 1.41e-8 respectively at tiny reference norms, while their absolute
errors remain far below the declared floor. Full individual errors are retained
in `comparisons.json`. Generic-F tolerance is 2e-8; cut tolerance is 2e-7 with
absolute floor 1e-15. NR coefficient tolerance is 2e-8 with absolute floor 1e-23.

A six-structure mixture passes the existing coupled-channel tree checks for p
and n at sqrt(s)=4.1,4.4,5.2 GeV, with Jmax=6 and doubled angular quadrature.
Its largest tree partial-wave eigenvalue is 0.00128321, below 1/2. These are
point-particle construction benchmarks with masses 3,3.2 and 1 GeV, **not a
physical high-energy nucleon validation or the LZ fit domain**. The two-body
absorptive obligation agrees with an independent solid-angle integral.
This is not an entire loop amplitude, all-energy unitarity, or a complete
crossing-symmetric S-matrix certificate.

Negative controls distinguish excessive coupling and a violated declared cut
from NaN input or insufficient partial-wave resolution. New unregistered
nuclear contractions remain unsupported; changing the cutoff may not delete
old terms silently. All six expected classifications were observed.

Targeted regression: **227 passed in 9.85 s** across the new catalog, bootstrap
construction, existing adapter, amplitude space/extensions and hard-gate suites.
Logs and JUnit XML are in `benchmarks/local_contact_regression_20261023/`.
This is not a claim that the entire project test suite was rerun.

## Proven, tested, and still unfinished

- Algebraically established: old 18-coordinate inclusion and its coefficient
  mapping; exact tensor permutation/antisymmetry relations; derivative grade and
  dimensional normalization. No kinematic sampling is needed for these facts.
- Numerically checked: the full-spin matrices, generic F reconstruction,
  independent representations, special limits and the finite tree/cut examples
  listed above. These checks are necessary evidence, not all-domain proofs.
- Still unfinished: minimal on-shell/SCT quotient and completeness certificate,
  a search prior on independent coordinates, general crossing and loop
  completion, and independent nuclear matching of the additional structures.

The distinction between generic spin structures and local SCT generators is
essential here. See Durieux et al., *Constructing massive on-shell contact
terms*, [arXiv:2008.09652](https://arxiv.org/abs/2008.09652), especially Table 1
and Secs. 4.2.2-4.2.3. Its four-fermion counting is not a proof that the present
240 representatives are a minimal basis. Tensor-pseudotensor interactions also
appear among the fermionic operators of Goodman et al.,
[arXiv:1008.1783](https://arxiv.org/abs/1008.1783), Table I; using the same Lorentz
structure here does not replace quark-to-nucleon matching.

The next useful step is to reduce the remaining on-shell relations and select
new independent regular structures for separately validated nuclear matching.
Only then should they enter a same-data, same-budget comparison. The nine old
structures remain an exact embedded control throughout that work. There are no
new best-fit parameters or candidate rankings in this report: zero likelihood
fits, zero searched models and zero API calls were performed.

## Provenance and reproduction

- Evaluator: `deterministic-evaluator-0.24.2`.
- Grammar: `dirac-local-contact-catalog-d8-1`.
- Source hash: `df74103dd8c00abf6098b4637275a692a6fcb178a591e5d3b4b411ebccf68e61`.
- Inference tier: `synthetic_test`; dataset_hash=null; global_pvalue=null.
- Frozen experimental dataset, not used for fitting:
  `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Frozen background:
  `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.

From the project root:

```bash
.venv/bin/python benchmarks/local_contact_expansion_20261023.py --output benchmarks/local_contact_expansion_next
.venv/bin/python -m pytest tests/test_local_contact_space.py tests/test_bootstrap_f.py tests/test_bootstrap_adapter.py tests/test_amplitude_space.py tests/test_amplitude_extensions.py tests/test_unitarity_hard_gate.py -q
```

The benchmark creates a fresh output directory and will not overwrite an
existing one. The evaluator/source namespace changed, so old caches and
validation/resume identities must not be reused. Historical files remain
preserved. Before any future scan, run the repository's normal validation gate:

```bash
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

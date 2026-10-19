# Hard unitarity gate and bounded three-spin campaign

The unified LangGraph evaluator now treats the declared perturbative-unitarity
test as a hard feasibility condition. An invalid point cannot compensate with a
better LZ likelihood. Numerical failures and unsupported calculations remain
unscored, separately from resolved physical failures. The data, detector,
background, nuclear-response, halo and incoming-population prescriptions were
not changed.

The bounded search completed three assistant-guided feedback rounds for each of
spin 0, 1/2 and 1. Within these attempts, the best structure and shape parameters
remain the previous linear P/SP/I-P family. The new constraint reduces its fitted
normalization slightly. This is not a global optimum, a measured spin preference,
or an all-energy unitarity certificate.

## Frozen inputs and source provenance

- Inference: `approximate_recast`; `official_reproduction=false`;
  `global_pvalue=null`, `local_pvalue=null`.
- Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
- Background scenario: `neutron_tagged`, with the existing measured-EC efficiency
  and response bank, tagged-neutron constraint and atmospheric template. No new
  freedom to widen the ER tail was introduced.
- Historical comparator: `benchmarks/mass_profile_20261018/delivery/summary.json`,
  evaluator 0.20.1. Its results and the prior energy audit remain untouched.
- The complete three-round campaign and independent-start checks used evaluator
  0.21.0, source `3410cb861cbec53d13e4f09b19ffa570504a9c419feffb249e61b92d650e50a4`.
- A boundary correction subsequently produced evaluator 0.21.1. The original
  campaign is retained under its original source contract. The new source hash,
  full-validation evidence and fresh finalist evaluations are recorded in
  `benchmarks/unitarity_hard_campaign_20261018/postfix_verification/summary.json`.
  No old score cache is relabeled as a result of the corrected source.

## Precisely what the gate checks

Define the excess energy in the free-nucleon two-body center-of-mass system by

\[
E=\sqrt{s}-\max(m_a,m_b)-m_N.
\]

The primary domain is **10 keV to 500 MeV in this variable**, not xenon recoil
energy and not the DM mass. The eleven base nodes, in GeV, are
`[0.00001, 0.0001, 0.001, 0.003, 0.01, 0.03, 0.06, 0.1, 0.2, 0.3, 0.5]`.
The ten geometric midpoints give 21 energy nodes, separately for protons and
neutrons. These different charge sectors are not combined into a fictitious
charge-changing scattering channel. A separate 1 GeV continuation test was
declared before the new campaign; it is not used to retroactively change its
acceptance region.

With physical helicity differences \(\lambda_i,\lambda_f\), the implementation uses

\[
a^J_{fi}(s)=\frac{\sqrt{\beta_f\beta_i}}{32\pi}
\int_{-1}^{1}dz\,d^J_{\lambda_i\lambda_f}(\arccos z)
\mathcal M_{fi}(s,z),\qquad \beta_i=2p_i^*/\sqrt{s},\quad S_J=I+2ia_J.
\]

For an elastic card this is the full supplied spin matrix of one dark state.
For a transition card the two-state sector is explicitly defined to have zero
diagonal elastic amplitudes at tree order:

\[
a_J=\begin{pmatrix}0&B_J^\dagger\\B_J&0\end{pmatrix}.
\]

The inverse block is actually evaluated and tested against the adjoint; it is not
silently filled by taking a conjugate. With this explicit zero-diagonal hypothesis,
the eigenvalue norm equals the singular norm of the transition block. Assembling
the matrix alone does not create an additional stronger physical bound. Its full
dimensions are 4, 8 and 12 for the three spin cases before the angular-momentum
selection zeros. Equal masses do not remove the distinct-state channel label.

The hard tree-level criterion is

\[
\max_{N,E,J,k}|\lambda_k(a_J^N(E))|\leq\tfrac12.
\]

The checks double the angular quadrature and refine J/order within a finite
budget. Maximum J is 16 for fermion DM and 12.5 for scalar/vector DM. Quadrature
and Hermiticity tolerances are 2e-8; off-grid angular reconstruction tolerance is
2e-7. The latter uses four angles and, in 0.21.1, both forward and inverse
amplitudes. A relative 1e-10 bound-comparison tolerance only covers roundoff.
Convergence residuals, energy, nucleon, J and channel dimensions are saved.

These are finite-node necessary perturbative checks. They do not prove a
continuous-energy supremum, all omitted high-J coefficients, or exact
\(S^\dagger S=I\) at every perturbative order. In particular, exact unitarity
relates an absorptive loop term to lower-order products; a real tree amplitude
is not required to satisfy that all-order equality on its own. Registered loop
cut checks remain active, but a general loop construction was not added.

No additional diagonal interaction, unmodeled species, hadronic production,
crossed high-energy channel or radiation amplitude was inferred. Loop-induced
elastic absorptive pieces need not vanish. Point-nucleon amplitudes evaluated
at these momenta are not thereby independently validated high-energy hadronic
models. These limitations prevent a full S-matrix or UV-completion claim.

## Rejection, constrained fitting and memory

| Outcome | Handling |
|---|---|
| Resolved partial-wave or inverse-channel violation | `physical_rejection`; stop the parameter point, no likelihood reward or ranking eligibility |
| Integral, cancellation, angular reconstruction or nuisance nonconvergence | `numerical_unresolved`; no reward and no physical-exclusion claim |
| Required calculation unavailable | `unsupported_physics`; no reward, never treated as passing |
| Resolved feasible final parameters | `scored`; eligible for the existing likelihood/complexity reward |

A free overall amplitude is optimized only within its feasible normalization
interval. For reference selected count \(N_{\rm ref}\) and reference partial-wave
norm \(a_{\rm ref}\), its unitarity ceiling is

\[
N_s\leq N_{\rm ref}\left(\frac{1/2}{a_{\rm ref}}\right)^2.
\]

The existing separate signal-count ceiling of 100 remains. The final fitted
normalization is checked again. This is constrained optimization of a free
parameter. A fixed-particle prediction cannot be rescued by silently changing
its normalization: all three old fixed best-fit controls were rejected before
likelihood evaluation.

The optimizer uses a large internal sentinel for infeasible points; this is
never stored as a physical score. Structured failure witnesses, distinct failure
classes, outcome counts, fitted bounds and active normalization ceilings enter
the next LangGraph context. Physical witnesses have priority if the compact
memory limit is reached; all failures remain in full round artifacts. A failed
parameter point does not ban an entire F family. Memory is contextual feedback,
not training of model weights, and every new proposal is checked again.

## What was searched

The assistant wrote proposals after reading each preceding round's results,
using the `assistant_file` provider. No paid/live API request was made. Each
continuous candidate used five population members and one DE generation, with
the historical point included where applicable. The nuisance profiler and its
constraints were unchanged.

Write \(x=-t/(0.25\,{\rm GeV})^2\). P/SP/I-P are the native normalized scalar,
fermion and vector structures respectively, sharing the leading O10 nuclear
response in this experiment. These are tested candidates, not a complete menu
for the full grammar.

1. Round 1: reject the old fixed normalization, then reoptimize the linear shape
   with \(\delta\in[330,365]\) keV and neutron slope in [1.2,1.65].
2. Round 2: after observing the normalization ceiling and failed support/profile
   points, narrow \(\delta\) to [338,352] keV. Compare constant F and the original
   linear amplitude plus an axial structure (A, VA or I-A). The constant neutron
   coefficient ranges over [-3,0]; the added axial neutron coefficient over
   [-20,20]. These are separate candidates, not simultaneous coordinate changes.
3. Round 3: test slower spacelike growth using a registered scalar pole plus a
   local term, with \(M=2\) GeV and
   \[
   F_p/G=1-0.99\frac{M^2}{M^2-t},\qquad
   F_n/G=c_n+1.55(0.99)\frac{M^2}{M^2-t},
   \]
   \(c_n\in[-1.57,-1.54]\), \(\delta\in[338,352]\) keV. Separately refine the
   original linear candidate over mass [700,900] GeV, splitting [342,352] keV
   and neutron slope [1.38,1.48]. The pole candidate uses real coefficients and
   the registered factorized vertices; no claim of a complete UV model follows.

There are **9 feedback rounds, 18 proposal records and 15 DE optimization
stages**, covering four structural families per spin. These counts are not 18
independent physical theories. There are 150 continuous DE parameter evaluations
plus 3 fixed controls, 148 distinct physics evaluations after cache reuse, 181
nuisance-profile attempts and 10,508 nuisance-objective evaluations in the search
campaign. Finalist verification is additional and separately journaled. Provider
counters are 9 assistant-file calls, 0 live API calls, 0 mock calls and 0 toys.

All fifteen DE stages exhausted their small generation budget without satisfying
the DE convergence condition. This study checks feedback and bounded exploration;
it does not establish a globally optimized parameter fit or calibrate trials.

## Search results

Here \(q=2[\mathrm{NLL}_0-\mathrm{NLL}_{\rm fit}]\) is the signed likelihood
improvement. It is not a p-value, significance or Bayes factor. The separate
reward subtracts the existing coordinate-dependent complexity heuristic; it is
not AIC/BIC. The q and reward winners coincide here (ties in q favor the earlier
candidate with fewer declared DE coordinates).

| Candidate family | spin 0 best q | spin 1/2 best q | spin 1 best q |
|---|---:|---:|---:|
| Old fixed best-fit parameters | rejected | rejected | rejected |
| Linear F with hard normalization bound | 8.873707345 | 8.873707285 | 8.873707265 |
| Constant F | 8.306363288 | 8.314056988 | 8.287746988 |
| Linear F plus axial structure | 8.846560741 | 8.835753106 | 8.645529978 |
| Pole plus local, slower spacelike growth | 8.341645130 | 8.276270101 | 8.349062295 |
| Local mass refinement of linear F | 8.873707345 | 8.873707285 | 8.873707265 |

The historical q was 8.873913380 for all three spins. The winning mass and
splitting remain **750 GeV and 346.958510971 keV**. Their F shapes remain

\[
F_p/G=1-0.7x,\qquad
F_n/G=-1.547304411867+1.424744058084x+i\,0.0126028044563.
\]

In the native normalization, the old fitted \(G=0.075629530143\) GeV^-2 becomes
approximately 0.075087279, 0.075087200 and 0.075087173 GeV^-2. The selected signal
count decreases from 0.971099437 to 0.957224109, 0.957222089 and 0.957221416.
The mass/splitting/shape staying at the initial anchor is not evidence that DE
has thoroughly explored the entire permitted parameter space.

| Check at fitted normalization | spin 0 | spin 1/2 | spin 1 |
|---|---:|---:|---:|
| Old parameters, 500 MeV norm | 0.503610807 | 0.503611339 | 0.503611516 |
| Constrained winner, maximum primary norm | 0.500000000 | 0.500000000 | 0.500000000 |
| Constrained winner, separate 1 GeV norm | 2.960051745 | 2.960056176 | 2.960057653 |

**The winning polynomial continuation fails the 1 GeV test.** It must not be
described as an all-energy consistent amplitude. Increasing the domain requires
a new predeclared run and may change the winning shape/coupling. The alternative
pole/local candidates pass the primary gate much more comfortably (norms about
0.00525, 0.00423, 0.00665) but fit less well in this small search. Their presence
does not prove that every higher-energy constraint is satisfied.

The per-proposal evaluation outcomes are:

| Spin | Scored | Physical rejection | Numerical unresolved | Unsupported/no accepted signal |
|---|---:|---:|---:|---:|
| 0 | 44 | 1 | 0 | 6 |
| 1/2 | 45 | 1 | 3 | 2 |
| 1 | 46 | 1 | 1 | 3 |

Repeated DE points are included in that table. The 148 unique physics records
contain 130 scored points, 3 physical rejections, 4 numerical failures and 11
unsupported/no-accepted-signal outcomes. The numerical cases here are failed
nuisance convergence, not evidence against the amplitude. The unsupported zero
accepted-signal cases are conservatively unscored, not labeled physical exclusion.
No large spin preference can be inferred from the near-identical winning q.

## Verification and corrected boundary case

The focused tests check an independent analytic J=0 helicity normalization,
coupled-matrix eigenvalues against singular values, actual old winners under the
new endpoint, elastic/exothermic sectors, fixed/free normalization, separation
of failure classes, hard-stop behavior, feedback delivery and resume safety.

The initial full validated campaign source passed **1,076 tests**. A CLI bug was
found before scanning: YAML parsing read JSON scientific-notation tolerances as
strings. JSON configurations now use the JSON parser, with a regression test.
The failed preflight logs are preserved and did not produce physics evaluations.

The completed three-spin graphs were resumed idempotently under the identical
0.21.0 contract, without increasing counters or changing memory. Fresh finalist
calculations replayed the scores. An independent nuisance initial point agreed
in NLL to **1.33e-9 or better** for all three spins; exact per-spin values and
optimizer diagnostics are in `comparison.json` and `verification/`.

A separate boundary probe found a real implementation error: explicit complex
scalar/vector transitions with delta=0 had incorrectly been treated as one-state
elastic channels, causing a false Hermiticity rejection. The reproducer is saved
in `degenerate_transition_before.json`. Version 0.21.1 uses the species label as
well as the splitting, verifies reverse angular reconstruction, and protects
physical failure witnesses from being crowded out of compact memory. The new
focused suite passed **48 tests**. All campaign cards have nonzero splitting;
their original results are preserved. Full current-source validation and fresh
finalist replay are recorded in `postfix_verification/`, including an explicit
check that old-source graph resume is refused. Final validation and replay
details appear in the completion record below.

## Responsibilities and executable entry points

Keep **agent for structure, DE for continuous parameters, and the nuisance
profiler for experimental background parameters**. The agent can propose active
directions, correlated F forms, pole content, physical branch, and bounded
continuous coordinates; deterministic grammar/physics determines admissibility.
The agent should use failure witnesses to change those choices. Numerical
couplings, masses and splittings are better optimized reproducibly by DE than
guessed as prose by the agent. DE is not itself a global-optimum proof, and
parameters pinned to the hard boundary should be reported explicitly.

Read the existing campaign without rerunning or modifying it:

```sh
.venv/bin/python benchmarks/unitarity_campaign_20261018.py --show
```

Validate current source before a new run:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

The detailed fresh-run and assistant-file resume commands are in
`docs/UNITARITY_HARD_GATE_USAGE_20261018.md`. Old campaigns cannot be resumed under
a changed source or energy/channel policy. The next broader physical claim would
require supplied amplitudes for the additional channels and a declared validity
domain, not a softer penalty or a larger number of uncalibrated proposals.

Relevant primary references for the interpretation of these necessary tests:
[tree-level coupled-channel bounds](https://arxiv.org/abs/1411.5026) and
[EFT validity and partial-wave unitarity](https://arxiv.org/abs/2111.09895).

## Completion record

Evaluator **0.21.1** passed the final prescribed full suite: **1,080 passed,
0 failed, 0 skipped**, in 134.56 seconds. The source fingerprint is
`439ec238d10548af02a6015c1e3dbccb83f72e43335237e4b35293da10f71891`.
The final focused run was **48 passed in 5.66 seconds**. The full validation
summary and logs are preserved under `validation/evaluator_0_21_1_*` as well
as the usual current `logs/` location.

Fresh 0.21.1 evaluations of all three winners reproduced both q and the maximum
primary partial-wave norm with **zero recorded difference** from 0.21.0. All
three passed the declared primary gate and again failed the separate 1 GeV
continuation check with the bounds in the table above. All three attempts to
resume the historical graph under changed source were correctly refused;
no counters or saved search rankings were overwritten. The original same-source
resume check had already passed before the version change.

The actual second-round contexts for each spin were also inspected: all retain
the old fixed-candidate rejection, its 500 MeV neutron witness and measured norm,
and all third-round contexts retain the identical data/background hashes.
Thus feedback delivery is evidenced both by regression tests and the real
assistant-file campaign artifacts. `git diff --check` passes. No new live API
calls, toys, data inputs, background components or high-energy experimental
constraints were introduced.

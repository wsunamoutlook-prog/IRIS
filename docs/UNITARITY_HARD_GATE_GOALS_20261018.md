# Finite-domain unitarity hard gate and three-spin feedback campaign

## Objective and frozen inputs

Continue amplitude-first search, without a Lagrangian requirement. Unitarity
acceptance is a hard feasibility condition, never a soft cost that a good LZ fit
can outweigh. Preserve historical source/results. No paid or live API calls.
Keep the existing FrozenExperiment(neutron_tagged), detector, halo, nuclear
responses, population treatment and background constraints unchanged:

- Dataset: 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e
- Background: bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d
- Outputs remain approximate_recast; official_reproduction=false;
  global_pvalue=null. A failed calculation is never an experimental exclusion.

## Predeclared energy and channel contract

The primary gate probes E = sqrt(s) - max(m_in,m_out) - m_N from 10 keV
to 500 MeV. Base energies in GeV are 0.00001, 0.0001, 0.001, 0.003, 0.01,
0.03, 0.06, 0.1, 0.2, 0.3, 0.5. Add the geometric midpoint of each interval.
Use identical energies, thresholds and tolerances for all three spins. Check
the complete physical angular interval by converged helicity partial-wave
projection, with doubled quadrature and off-grid reconstruction. This finite
grid is not a rigorous supremum over the continuous energy interval. Report
this limitation, the exact nodes, J cutoff and residuals with every result.

The 1 GeV point is a separately labeled continuation stress test for finalists,
not an extra acceptance condition selected after seeing their scores. Neither
this extension nor the main gate independently validates point-nucleon physics
at high momentum transfer. Energy here is not xenon recoil energy or DM mass.

For each N=p,n separately (different charge sectors):

- Elastic card: one dark species, full physical helicity matrix chi N -> chi N.
- Transition card: two dark species and both chi_1 N -> chi_2 N and its inverse.
  The run explicitly defines both diagonal elastic amplitudes to vanish at tree
  level. Assemble the flux-normalized Hermitian channel matrix [0,B_dagger;B,0]
  from the independently evaluated forward and inverse amplitudes. Its norm
  equals the transition-block singular norm; assembling it must not be described
  as new information that automatically strengthens the bound.
- The zero diagonal choice defines a minimal tree sector, not a conclusion
  deduced from the observed transition. Loop-order elastic absorptive pieces
  need not vanish. No all-channel/all-order S-matrix certificate is issued.
- Additional elastic interactions, particle species, hadronic production,
  crossed high-energy processes and radiation are not silently set to a known
  physical answer. They require additional declared amplitudes and (when they
  contribute to LZ) their signal predictions. Unsupported requested channel
  policies are rejected rather than accepted as complete.

Use S_J=I+2 i a_J and sqrt(beta_in beta_out)/(32 pi) projection. The primary
tree feasibility threshold is max_J |eigenvalue(a_J)| <= 1/2, after fitted
normalization. Quadrature and inverse/Hermiticity relative errors <=2e-8;
off-grid angular reconstruction <=2e-7. A tiny documented comparison tolerance
is numerical only, never a percent-level allowance. Existing registered loop
cut checks remain required; tree bounds alone do not validate loop unitarity.

## Outcomes, normalization and memory

- physical_rejection: a resolved check exceeds the declared bound or a resolved
  required physical identity fails. Stop this parameter point before further
  likelihood work. Exclude it from best-candidate ranking and reward.
- numerical_unresolved: integration, angular reconstruction, cancellation or
  nuisance optimization fails to converge. No physical-exclusion claim/reward.
- unsupported_physics: required amplitudes/checks cannot be computed. No reward.
- scored: only feasible, numerically resolved final parameters receive fit-based
  reward. Missing tests are not equivalent to passing tests.

For free overall amplitude, optimize/profile normalization only inside the
unitarity-feasible interval. This is constrained parameter optimization, not
rescaling a failed fixed-particle prediction into a different accepted particle.
Fixed-particle normalization is never repaired silently. Recheck the final
normalization and persist any active ceiling. Failed DE points do not terminate
the complete search or permanently ban the F structure.

Persist structured witnesses: failure class, stage, channel, energy, J,
measured norm, limit, normalization, numerical residuals, domain and corrective
hint. Feed distinct failures and normalization-ceiling information into the
next LangGraph context. Invalid penalties cannot become ranking scores. Memory
is feedback, not training or a guarantee the agent will never repeat a mistake.

## Validation and bounded campaign

Before scans run focused physics/orchestration regressions, then the prescribed
full validator. Test coupled-block eigenvalues against an analytic construction,
zero-diagonal scope, elastic/inelastic and all spins, fitted/fixed normalization,
physical versus numerical versus unsupported failure paths, failure memory,
resume idempotence and changed-policy/source cache invalidation. Preserve a
pre-change source snapshot and the 0.20.1 best cards.

Use the assistant-file LangGraph path: three feedback rounds for each spin,
up to two candidates per round. DE uses five population members and one generation
per continuous candidate, at most 180 DE calls across the campaign. Agent selects
structures/F/branches and bounded coordinates; DE selects continuous parameters;
the existing nuisance profiler handles backgrounds. No new background freedom.
Include identical historical winner controls for every spin, a rejected fixed
parameter control, alternative F/structure candidates and feedback-guided repairs.
Record actual calls, structures, failed points and nonconverged DE stages; these
are exploratory rounds, not a global optimum or a spin-significance measurement.

Compare unchanged old parameters under the new gate, constrained reoptimization,
new finite-campaign bests, and separate 1 GeV stress. Re-evaluate finalist
normalization/physics and an independent nuisance start. Save all artifacts and
an honest report including remaining channel and energy-coverage limitations.

### Boundary regression found during the bounded campaign

Equal masses do not identify distinct species. Explicit scalar/vector transition
cards at delta=0 must retain their inverse block and may carry complex transition
coefficients. Preserve the false-rejection reproducer from 0.21.0, repair this
classification in 0.21.1, check reconstruction of both directions, and replay
finalists in a fresh directory after full validation. The completed search used
only nonzero splittings, so its source snapshot and original records remain
historical evidence. Changed-source resume must still be refused.

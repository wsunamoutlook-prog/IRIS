# Full-16 F-vector sampling policy

## User requirement

For spin-1/2, propose the sixteen indexed generic spin directions directly.
Do not substitute a hand-selected SS/PS/PP/AA interaction menu. Initially each
direction is independently active with probability 1/2. Learn a proposal bias
from this run's feedback gradually, retaining at least one uniform proposal
in every subsequent group of four. Do not change data, backgrounds, physics,
unitarity, or previous runs. No cluster submission or paid API call here.

## Explicit probability measure and scope

- The activation mask is shared between proton and neutron: an active direction
  has independently generated proton/neutron functions. Inactive directions
  are exactly zero throughout DE. There is no K<=3 cap; the uniform prior has
  mean support eight and gives every one of the 2^16 masks nonzero probability.
- First 32 proposal attempts: uniform. Subsequently the first of each group
  of four remains uniform; other slots gradually learn from feasible scored
  candidates in this run only. Failed attempts are retained, never redrawn to
  manufacture a favorable or computable distribution.
- Initial runnable function measure: real polynomial coefficient functions,
  F_a^N = G sum_{r=0}^{d_a^N} c_{ar}^N x^r, x=-t/reference_GeV^2.
  Each degree is uniform on 0..8 and each coefficient is uniform on [-4,4].
  These are explicit, configurable finite search limits, not a uniform measure
  on all functions or a claim to cover all local contact amplitudes. Reference
  scale is 0.25 GeV; G=1e-8 GeV^-2 before the existing normalization profile.
  Registered physical poles, cuts and correlated rational chart coefficients
  remain in the formal theory framework and existing grammar. This new
  independent-polynomial sampler does not silently approximate them or certify
  a complete contact generating set. General s dressing is not enabled by this
  runnable t-polynomial policy because the current nuclear evaluator has gaps.
- Dirac elastic/endo/exo branches sampled equally; mass log-uniform 1..100000
  GeV. Splittings use the existing endo-fraction and exo-asinh domain. The
  existing population assumption, halo and all physical gates remain in force.
- Every active polynomial coefficient remains a DE coordinate; no implicit
  freezing to fit the old 32-coordinate transport limit. Global amplitude
  normalization remains profiled, so some coordinate redundancy is explicit.
- The all-zero mask is retained as an explicit null proposal with no discovery
  reward and no unnecessary DE/physics evaluations; it is not a failed model.

## Feedback and agent contract

Use only finite rewards from feasible scored candidates to estimate a
regularized proposal distribution over masks and polynomial degree/shape.
Unsupported/numerically unresolved attempts never receive negative physics
rewards. The history and all failures remain visible for diagnosis. Learned
preferences are search heuristics, not causal evidence about an individual A.

The coordinator, not a language model claiming to sample uniformly, generates
the random draw. A compact provider response accepts that draw; the compiler
materializes all sixteen indexed directions and DE optimizes the permitted
coefficients. Mock and live transports share this contract. This is empirical
reward adaptation, not LLM weight training. Registering arbitrary new function
families is a separate policy; do not quietly mix a fixed correlated pole block
into a promise that every full F is independently zero with probability 1/2.

## Verification and deliverables

1. Saved finite-policy config and source; preserve pre-change sources.
2. Test direction permutation symmetry, mask/degree/coefficient distributions,
   no support cap, full DE-coordinate coverage, exact F materialization.
3. Test gradual reward learning, 25% schedule, all-zero draws, failure status
   separation, provider tamper rejection and checkpoint/resume reproducibility.
4. Run mock graph rounds only with synthetic fixtures; label these accordingly.
5. Run targeted tests and repository validation. Report actual implementation
   and evaluation coverage separately. Dense proposals requiring unsupported
   nuclear currents are not filtered out or assigned exclusion scores.

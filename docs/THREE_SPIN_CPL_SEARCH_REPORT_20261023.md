# Three-spin contact / pole / loop integration — local evidence

## Scope and implementation

The new `three_spin_cpl` search mode constructs finite contact, factorized scalar
exchange, and registered one-loop self-energy combinations for spin 0, 1/2 and 1.
It is no longer a polynomial-only search. It is **not** a complete generator of
all contact amplitudes, all mediators, or all loop amplitudes.

Goals were saved before editing in
`THREE_SPIN_CPL_SEARCH_GOALS_20261022.md`; precise implemented probabilities,
parameter bounds, normalizations and omissions are in
`THREE_SPIN_CPL_SAMPLING_20261022.md`.

The coordinator draws 4/16/36 independent switches with initial probability 1/2,
without a three-direction cap. Spin, elastic/endo/exo branch and the seven
nonempty C/P/L subsets are initially uniform. All-zero masks are retained null
controls. After warmup, at least one in each four attempts uses the initial
uniform measure; other attempts can adapt from this run's scored rewards.
Continuous independent coefficients, masses, splittings and loop parameters
are DE coordinates. Unsupported attempts are retained, not redrawn or silently
replaced by an SS candidate.

| Sector | Implemented construction | Remaining limitation |
| --- | --- | --- |
| C | Finite real polynomials on every indexed direction, with declared degree/local-grade bounds | Direct polynomial coordinates do not cover regular contacts requiring correlated rational chart coefficients |
| P | Scalar t-channel exchange with factorized endpoint couplings | Exact support in the sampled chart is restricted: scalar 0/1, fermion 0/1/4/5, vector 16/17 (zero-based indices) |
| P+L | Associated tree exchange plus distinguishable scalar-pair self-energy; independent internal masses and coupling; fixed subtraction | Only this registered bubble construction; no general vertex, triangle or box loops |
| C+P / C+P+L | Sum of these constructions without double-counting the tree exchange | Every requested active direction must be provided; missing constructions stay unsupported |
| L / C+L without P | Request recorded with a specific unsupported reason | Standalone loop realization is not registered; adding a pole silently would change the request |

For the registered propagator, the retained expression is

```text
1/(M^2-t) + Pi_R(t)/(M^2-t)^2,
Pi_R(0) = Pi_R'(0) = 0.
```

This is a fixed-order correction, not Dyson resummation. Its discontinuity,
perturbative-domain and fixed-order rate checks remain in force.

## Symmetry, coordinates and hard gates

Spin 1 now has a direct indexed interface to 36 Hermitian combinations of the
previous generic dyads. The transformation is constant and invertible; it avoids
inverting a Gram matrix during evaluation. It changes the sampling coordinates
and therefore the coordinate prior, not the generic spin-space dimension.
Rank, inverse-channel relations and mass-dimension rescaling were tested.
The search samples complex scalar/vector and Dirac channels. Real-species and
Majorana restrictions are not silently inferred from the spin label; those
sectors are not newly covered by this policy. Independent complex transition
phases are also not sampled.

The existing unitarity policy was preserved: p/n charge sectors separately,
elastic or forward/inverse transition blocks, at declared excess CM energies
10 keV through 500 MeV plus geometric midpoints. The Hermitian tree partial-wave
eigenvalue bound is 1/2. Normalization is profiled only inside that feasible bound.
Numerically unresolved quadrature/reconstruction, unsupported physics and a
resolved physical violation are separate outcomes. This is a necessary finite-node
tree check in a minimal channel set, **not** all-channel/all-energy or full
one-loop unitarity certification.

## Frozen experimental contract and provenance

All recorded input-contract fields agree with the previous F16 run, including
data, background, halo, response, reward and unitarity settings. See
`logs/three_spin_cpl_20261022/input_contract_comparison.json` (equal, no changes).

```text
evaluator_version: deterministic-evaluator-0.23.1
source_hash: 2401d6d0166113650c24c71c121e29f3287f344db064573f9cfbeb43ff08106c
dataset_hash: 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e
background_hash: bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d
inference_tier: approximate_recast
global_pvalue: null
real_API_calls: 0
```

The evaluator version was incremented and source-hash cache/resume contracts
invalidate reuse across the change. Pre-edit source snapshots and this turn's
source change manifest are under `logs/three_spin_cpl_20261022/`. Historical
outputs are preserved. No cluster run, GitHub push, experimental retuning or
LaTeX modification was performed in this task.

## Verification already completed

- Final full repository validation (0.23.1): **1356 passed, 0 failed**, 826.64
  seconds, with the final source hash shown above. `preflight_loop_repair.json`
  also passes all declared offline readiness checks. This is not live API
  readiness evidence.
- Initial full repository validation (0.23.0): **1354 passed, 0 failed**, 988.48 seconds.
  The ordinary sandbox initially blocked one multiprocessing test; the same
  local test passed with multiprocessing permitted, and full validation then
  passed. No physics tolerance was relaxed.
- New tests cover half-probability masks, all three spins, finite C/P/CP/PL/CPL
  construction, compulsory support correlations, DE coordinates, loop/tree
  non-duplication, replay, unsupported-attempt continuation, quota enforcement,
  zero-amplitude controls and provider replacement guards.
- A 16-round fixture-evaluator graph test resumed identically to an uninterrupted
  run. This is orchestration evidence, not real experimental inference.
- Three generic elastic/endo/exo vector probes had rank 36. Maximum inverse-channel
  relative error was **7.279e-16**, against predeclared tolerance **2e-12**.
- Registered self-energy: independent Feynman-parameter versus subtracted
  dispersive quadratures differed by at most **1.005e-14** relative, against
  tolerance **2e-7**. Maximum cut-relation absolute discrepancy was **2.711e-20**.
  These compare representations of the same registered physics, not an independent
  experimental or nuclear-many-body calculation.
- At the declared 1000 GeV vector matching probe, **16/36 directions matched**
  the existing five-current response; **20/36 remained unsupported** by its
  residual tests. These numbers do not certify arbitrary masses or mixtures.

Evidence: `benchmarks/three_spin_cpl_verified_20261023/algebra.json`,
`logs/three_spin_cpl_20261022/validation_summary.json`, and `preflight.json`.

## Additional numerical defect found and repaired

An additional four-transfer crosscheck of every scored loop control/DE point
found that the previous absolute quadrature tolerance could accept an unresolved
small self-energy for hierarchical internal masses. The recorded worst case had
internal masses 297.26467964431373 and 2.361160514336638 GeV. At
t=-0.00025 GeV^2 its self-energy had a 6.0123e-4 relative discrepancy against the
independent dispersive integral. The correction itself was only about 7.45e-19
GeV^2: its relative effect on that complete propagator was about 2.47e-23.
Small physical impact does not excuse failing the stated numerical check.

The repaired kernel requires relative convergence for the positive spacelike
integrand, uses log1p outside its convergent small-argument series, handles zero
exactly, and treats QUADPACK nonconvergence as an ArithmeticError. Such failures
flow into numerical_unresolved, not a physical exclusion. Timelike real parts
retain an absolute floor because they can cross zero. This raises the evaluator
version to 0.23.1 and invalidates the preceding source hash for new scans.

All **152** repeated spacelike comparisons then passed the predeclared 2e-7
relative tolerance, with maximum discrepancy **1.324e-14** and no integration
warnings. Two regression tests cover this hierarchy and explicit nonconvergence;
the CPL-specific suite passed **34 tests**. Evidence is retained separately:
`logs/three_spin_cpl_20261022/loop_repair_crosschecks.json` and
`loop_repair_targeted.log`. The initial failed comparison remains in
`benchmarks/three_spin_cpl_verified_20261023/scored_loop_crosschecks.json`.

## Outstanding coverage and interpretation

1. The generic 4/16/36 spin representation is broader than the nuclear evaluator.
   General s-dependent dressing and missing high-velocity/polarization nuclear
   currents cannot be supplied by a new proposal rule alone. A rejected matching
   residual is not evidence against that spin or physical amplitude.
2. Factorization/loop closure correlates directions. Independent mask sampling
   and restricted exchange constructions therefore have low acceptance. For
   example, the nonempty pure-P mask must lie entirely in the registered 4 of 16
   fermion directions: its initial probability is 15/65536. For the registered
   2 of 36 vector directions it is 3/2^36. These are implementation-coverage
   probabilities, not physical probabilities. Enlarging the constructor library
   and matching coverage is the next practical requirement.
3. AA-like local amplitudes requiring correlated rational coefficients are still
   absent from the direct polynomial sampler. A finite, verified module/coordinate
   compiler is needed; adding more independent polynomial powers is not an exact
   solution.
4. A live provider can transport the compact proposal, but this mode fixes the
   sampled draw. Adaptation is an empirical proposal distribution plus DE, not
   LLM training or autonomous invention of F. The existing twenty-round grammar
   reflection mechanism has not been integrated into this new mode.
5. The local budget is deliberately small. Fixed controls are integration probes;
   they must never be presented as discoveries from uniform search or as evidence
   ranking DM spins. Background assumptions and statistical calibration remain
   those of the existing approximate recast.

## Initial local integration run (before numerical hardening)

The immutable 0.23.0 run is
`benchmarks/three_spin_cpl_verified_20261023/summary.json`. Fixed controls at
m=1000 GeV, delta=+350 keV are separate from the fresh sampled search:

| Spin | C q | P q | P+L q | C+P+L q | Ten-point CPL DE scored/numerical/unsupported |
| --- | ---: | ---: | ---: | ---: | --- |
| 0 | 6.320622 | 6.696872 | 6.696872 | 6.321310 | 2 / 8 / 0 |
| 1/2 | 6.320622 | 6.253405 | 6.253405 | 7.539041 | 2 / 5 / 3 |
| 1 | 6.601259 | 6.943065 | 6.943065 | 6.601887 | 5 / 5 / 0 |

All twelve fixed controls scored and all twelve deliberately oversized
normalizations were rejected by the hard gate. Each small DE run retained its
starting control as best; none certified convergence. This table is **not** a
spin ranking, a scan optimum or a significance table. The nearly identical P and
P+L values reflect a small loop correction at these particular control parameters.

The independent twelve-round search used no control candidate as a seed:

- 4 scalar, 5 fermion, 3 vector attempts; 7 constructions admitted, 5 explicitly
  unsupported before DE; 70 DE evaluations and 70 physical evaluations.
- 6 uniform attempts (4 warmup plus 2 quota) and 6 reward-adaptive attempts.
  Thus exactly 2/8 post-warmup attempts used the mandatory uniform quota.
- 1 scored candidate, from round 2: scalar elastic C+P+L, active chart directions
  1 and 3 (zero-based). q=3.961684, reward=3.386684, m=95610.88 GeV and delta=0.
  This is a bounded-test output, not evidence that a near-100-TeV mass is preferred.
- At the DE-point level: 7 scored, 61 unsupported, 2 numerical failures. The
  separate 5 construction failures must not be counted as physical evaluations.
  A total of 12 mock-provider calls, zero real API calls and zero toys were used.
- Unsupported physical evaluations included general s dressing, higher intrinsic
  nuclear currents, vector response residuals, and recoil support outside the
  frozen response window. No missing current was mapped to O1 or assigned zero.

The scalar score became feedback for subsequent draws; unavailable physics did
not receive a learning penalty. Six adaptive attempts show that the empirical
feedback path executed, not that the sample is large enough to learn a reliable
physics preference. All attempts and reasons remain in the search memory.

## Final rerun after numerical hardening (0.23.1)

The completed final run is
`benchmarks/three_spin_cpl_verified_20261023_v2/summary.json`.
Only affected fixed loop controls were repeated: PL and CPL for each of the
three spins. All **6/6** scored, all **6/6** oversized-normalization hard-gate
checks rejected, and the maximum absolute change in q was **0.0**. The complete
experimental input contracts are identical. Unaffected C and P controls retain
their preceding validation evidence rather than being refitted redundantly.

The twelve-round mixed search was also rerun from an empty new output directory
with the same seed and configuration. It reproduced every proposal draw, every
round's outcome counts, the allocation counters and the best amplitude card.
Its best q and reward were unchanged: **3.961684120046584** and
**3.386684120046584**. This is a reproducibility check of the same twelve
proposals, not twelve additional independent theories.

Final search accounting:

| Quantity | Count |
| --- | ---: |
| Proposal attempts | 12 |
| Scalar / fermion / vector attempts | 4 / 5 / 3 |
| Admitted constructions / unavailable constructions | 7 / 5 |
| DE points / physical evaluations | 70 / 70 |
| Scored / unsupported / numerical physical evaluations | 7 / 61 / 2 |
| Candidates with at least one scored point | 1 |
| Warmup-uniform / quota-uniform / adaptive attempts | 4 / 2 / 6 |
| Background/signal profile calls | 9 |
| Actual profile optimizer evaluations | 596 |
| Mock / real API calls | 12 / 0 |
| Toys | 0 |

The five unavailable constructions are three standalone-loop requests and two
pure-pole masks whose support exceeds the registered exchange library. The 61
unsupported physical evaluations break down as 34 general-s dressing cases,
9 higher-velocity fermion-current cases, 6 vector response residual failures,
10 cases outside the frozen recoil-response support, 1 extended-NR-validity case
and 1 loop perturbative-domain case. Neither these nor the two numerical
failures enter the physics ranking.

Completed-checkpoint resume was checked against the final run: status remained
completed, memory and counters were identical, and no work was duplicated.
This complements the mid-run fixture checkpoint test; it is not a real-API
interruption experiment. Evidence is in `fixed_controls_comparison.json` and
`search_comparison_and_resume.json` under the final run directory.

The final mixed search took 417.62 seconds locally; the preceding version took
209.86 seconds. These single runs are not a controlled performance benchmark.
The stricter small-loop quadrature is now part of the numerical contract and
must not be loosened merely to recover the shorter time.

## Reproduction commands

From the existing project directory:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/three_spin_cpl_20261022.py --output benchmarks/three_spin_cpl_next --mode all
```

The final targeted rerun used `--mode loop-recheck` and output directory
`benchmarks/three_spin_cpl_verified_20261023_v2`: six affected fixed controls plus
the same full twelve-round search. Its command log is
`logs/three_spin_cpl_20261022/local_chain_loop_repair.log`.

Use a fresh output directory; the benchmark refuses to overwrite an existing
directory or scan a source hash without successful validation. It runs twelve
fixed C/P/PL/CPL controls, three ten-point DE controls, and twelve fresh mixed-spin
proposal attempts. The last two sets are bounded integration tests, not convergence
claims. Separate counters and full failure reasons are retained.

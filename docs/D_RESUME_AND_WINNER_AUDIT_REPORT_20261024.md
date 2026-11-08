# D random baseline: continuation and diagnosis of q = 9.093816

## Scope and preserved contract

The user asked to keep D running and investigate why it reached q ≈ 9. A/B/C
remain stopped. No provider was called, no historical candidate was injected
into D, and no production physics, data, background, reward or sampling rule
was changed. The checks below are separate fixed-point diagnostics, not extra
search points in D and not new independent nuclear/experimental validation.

- Source: `2927355ba0a61956f887991edf46d2d39aaedf0f24e19716a22d578dceb0aee1`.
- Evaluator: `deterministic-evaluator-0.26.0`.
- Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
- Tier: `approximate_recast`; `global_pvalue=null`.
- Response: the current consistent GCN contact backend, with explicit missing
  Xe-124/126 response gates. Unknown responses are not replaced by zero.

## D continued, with the interruption recorded

Old job 7905009 was confirmed cancelled and exited. Its 3,179 files were
hashed, copied from `run_D` to `run_D_resume_v1`, and all file hashes checked
before and after reconciliation. The original run is unchanged.

New job **7909703**, `aimplitude-D-resume`, uses **8 CPUs**. Remaining wall time
is **4,120 minutes (68 h 40 min)**, deducting the old job/batch elapsed 11,998 s
from the original 72 h allocation. The original ceiling remains 100 proposals
and 10,000 parameter reservations, with zero API calls and no memory.

Round 16 had 49 parameter reservations and 8 underlying physics reservations
without returned results when the old job was cancelled. These are explicitly
sealed as `infrastructure_interrupted`, with null q/reward and
`physical_exclusion=false`. They remain charged; they are not silently replayed,
called physical exclusions, or counted as successful physics calculations.
The 8 underlying physics reservations overlap the interrupted parameter work;
they are not 8 additional parameter points. The round's 51 returned outcomes
and all completed rounds 1–15 are preserved. Thus the final experiment may have
fewer than 10,000 returned evaluations even if it consumes its full reservation
ceiling. Report interrupted slots separately in any efficiency comparison.

The job passed startup checks and resumed into **round 17**, with 16 round
records accounted for. Round 16 contains 51 unsupported outcomes plus 49
infrastructure interruptions. Only D was in the Slurm queue at that check.
Receipts and full original-file hash manifest are in
`benchmarks/D_resume_audit_20261024/cluster_receipts/`.

## Origin of the high score

D round 14, parameter index 76, is the current q-best point. Its origin is
**`budget_fill`**, a uniform parameter point used to finish the predeclared
100-point allocation after DE ended early with unscorable points. It was not
an agent proposal informed by earlier results and was not a DE-converged
optimum. Round 14 has one scored point and 99 unsupported points.

The amplitude is an expanded spin-1/2 Dirac contact construction with 25
nonzero covariant blocks and 60 real polynomial slots. The blocks are
construction coordinates, not 25 independent generic spin directions. Its
coefficient functions are constants or linear polynomials in
`x = -t / Lambda_ref^2`, with `Lambda_ref = 0.25 GeV`; no new pole or loop was
found. Proton and neutron coefficients are independent.

- Incoming mass: **417.5965490031 GeV**.
- Splitting: **+325.3012970792 keV**, endothermic.
- Raw q: **9.0938162664022**.
- Reward: **6.1938162664022**, after the unchanged complexity penalty 2.9.
- Profiled accepted signal: **0.97112706 events**.
- Amplitude normalization multiplier: **41.21437** relative to its input card.
- Largest tested fitted partial wave: **0.01238855**, below the hard bound 0.5.
- Maximum free-nucleon matching relative error: **0.03547869**, within the
  declared 0.1 check; this is not a nuclear error estimate.
- Only Xe-136 is kinematically open. The missing full Xe-124/126 densities do
  not contribute here because those isotopes are closed, not because their
  responses were ignored.

The exact card, all F coefficients, candidate provenance and full likelihood
feedback are saved in `benchmarks/D_resume_audit_20261024/frozen_winners.json`.

## Mechanism: a very narrow endothermic window plus response shape

With the frozen SHM parameters, `v_max = 544 + 232 = 776 km/s`. In the retained
nonrelativistic kinematics,

\[
v_{\min}(E_R)=\frac{m_A E_R/\mu_A+\delta}{\sqrt{2m_AE_R}},\quad
\delta_{\max,A}=\tfrac12\mu_Av_{\max}^2,\quad
E_{R,*}=\delta\mu_A/m_A.
\]

For Xe-136, this point has `delta_max = 325.3911284 keV`, only **0.0898313 keV**
above its chosen splitting. Its minimum required speed is **775.892877 km/s**;
only an extremely narrow halo tail is used. The allowed recoil interval is
**[241.47836, 258.07433] keV**. Xe-134 already has
`delta_max = 321.6996586 keV`, so it and every lighter isotope are closed.
Production closure also checks exact relativistic thresholds; the formulas
here explain the retained NR signal model.

This does not make the point unphysical or a numerical failure. It does make
the *specific parameter point* highly conditional on the assumed halo cutoff:
a decrease of about 0.11 km/s in the maximum speed closes this NR window. A
refit of mass and splitting could restore another window, so this observation
does not itself exclude the family or determine its halo-profiled best q.

After nuclear responses and selection efficiency, D's accepted true-recoil
distribution has mean **250.8866 keV** and standard deviation **3.0357 keV**.
The C winner's accepted distribution has mean **258.4489 keV**, standard
deviation **8.5083 keV**. These are selected-signal distributions, not a claim
to have measured an event's true recoil energy to these precisions.

The 2D event bin `(S1c = 500–550 phd, log10(S2c/phd) = 3.95–3.975)` has one
observed event. The profiled background-only prediction is 0.00045025 events;
D increases the joint prediction to 0.04353203 events. This bin contributes
9.05675 to the log-likelihood-ratio improvement. Summing **all** included
science/control bins gives 9.08493, and the auxiliary contribution is 0.00889,
recovering q = 9.09382. Bin gains include nuisance re-profiling; they are not
independent significances or pure-signal contributions. Empty-bin costs remain
in the likelihood. D has not made this single observed bin's mean equal to one.

At 250 keV in Xe-136, the response decomposition is approximately:

| Signed contribution | Fraction of total rate at that energy |
|---|---:|
| M | 77.1338% |
| Phi-double-prime | 27.5506% |
| M–Phi-double-prime interference | -4.6844% |

The signed fractions sum to unity. At 246–254 keV the balance changes
substantially, so the response combination can reshape the narrow spectrum.
The C contact at D's masses has only M. This diagnoses the presence of
interference; it does **not** prove the interference alone explains the q gain
or that all 25 relativistic blocks are necessary.

## Seven fixed-point checks

All points use the same experiment contract and fresh local evaluation,
including the unchanged unitarity/matching gates and re-profiled nuisance
parameters. There is **no DE optimization** of the substituted theory
parameters in this diagnosis.

| Fixed-point experiment | q | Reward |
|---|---:|---:|
| D original, fresh calculation | 9.09381627 | 6.19381627 |
| D with all linear F terms removed | 9.09382831 | 6.44382831 |
| C's one-term contact at D's mass and splitting | 8.98067579 | 8.75567579 |
| C original, fresh calculation | 8.79987685 | 8.57487685 |
| D's 25 terms at C's mass and splitting | 7.29342467 | 4.39342467 |
| Isoscalar SS at D's mass and splitting | 8.77945938 | 8.52945938 |
| Isoscalar VV at D's mass and splitting | 8.77945938 | 8.52945938 |

C's one term is the regular contact `S_chi (k dot V_N) / Lambda_ref`, with
proton coefficient 1 and neutron coefficient 0. Its original mass is 4,000 GeV
and splitting 390.4600606 keV. The isoscalar SS/VV controls have equal proton
and neutron coefficients, so they are not the same one-term control.

Consequences:

1. Mass–splitting placement explains a substantial portion of the improvement:
   keeping C's amplitude but using D's masses improves q by 0.180799.
2. D's coefficient/response combination adds another 0.113140 over that
   particular control. This is not a unique decomposition or an optimized
   upper bound for all simple amplitudes.
3. Removing D's linear momentum dressing changes q by only +0.00001204.
   Complex F(t) dependence is not required by this winning point.
4. Moving D's structure away from its favorable kinematics loses 1.800392 in q.
   The 25-block structure is not intrinsically a universally better fit.
5. The D winner has lower reward than C under the current rule. Raw q-best and
   reward-best must not be conflated; this penalty is coordinate dependent and
   is not AIC, BIC, a Bayes factor or a calibrated discovery statistic.

The difference between the original D and C best q values is only **0.293939**.
There is no discontinuous statistical milestone at q = 9. This is not nine
sigma, and no local/global significance is assigned to the adaptive search.

## Validation evidence and an explicit tolerance failure

- The existing full validation covers the identical source: 1,608 tests
  passed. It was not rebranded as a new independent physics benchmark.
- Five interruption-recovery tests plus five existing D driver tests pass
  together: **10 passed**. The five recovery tests also passed remotely.
- All seven fixed cards return scored results with converged profiles and
  their normal physics gates. No cache from the old fit was used.
- Predeclared q replay tolerance: `1e-5`. D and C replay errors are
  `7.96e-11` and `1.93e-10`: **passed**.
- Predeclared accepted-count relative replay tolerance: `1e-7`. D and C drift
  by `1.38e-6` and `2.54e-7`: **failed this stricter criterion**. The criterion
  has not been relaxed after seeing results; `replay_passed=false` is retained
  in the original summary. Both profile runs satisfy the unchanged KKT
  tolerance. The observed differences are small profile/normalization drift
  with an effectively identical likelihood, not evidence of a 0.29 q shift.
- The original D recoil quadrature converges with relative L1 error
  `4.03e-13` versus its `1e-5` tolerance.
- Independent adaptive scalar integration of the same SHM inverse-speed
  integral at 21 energies in the D window differs by at most `1.98e-11`,
  below the predeclared `1e-9` tolerance. This checks cancellation arithmetic
  near the cutoff; it does not validate the astrophysical halo model.
- The signed response decomposition reconstructs the production total rate
  within `1e-12`; it is a same-engine diagnostic, not an independent many-body
  response calculation.

Initial diagnostic launch/serialization errors were corrected in benchmark
helpers only; no search/evaluator code was changed to obtain these results.

## What this says about the search

D uses dense random supports and uniform parameter allocation; B/C currently
remain in per-branch `single_coverage` with one structural term per proposal.
With 45/39/39 available coordinates and branches sharing the 100-round budget,
that stage does not naturally finish within the campaign. Therefore the raw
best-q comparison is **not** a clean test of random versus agent reasoning on
identical structural priors. D also found its winner in random budget fill,
after an early DE stage had no score. A scarcity of scorable points means the
optimizer receives little useful structure/parameter feedback.

Most D points are unsupported under the existing nuclear/matching domain;
they are not ruled-out physical models. This scoreable-domain selection must
be kept visible, particularly because closure of Xe-124/126 removes a missing
response blocker for some endothermic points. D's 9.09 is a valid score within
the declared model, not evidence of complete coverage of all proposals.

The useful relation to learn is between mass, splitting, accessible isotopes,
accepted spectrum and proton/neutron/current mixture. Increasing polynomial
complexity alone is not supported by these ablations. A subsequent informed
study could test this relation and simplify the 25-term card, but it would be
an explicitly informed study, not a cold-start discovery. D is left unchanged.

## Reproducible artifacts and commands

All new evidence is under `benchmarks/D_resume_audit_20261024/`:
`frozen_winners.json`, `fixed_checks/{protocol,summary,spectra}.json`, full work
records, `threshold_and_halo_check.json`, `response_decomposition.json`,
`recovery_tests_fixed.xml`, the figure and cluster receipts.

```bash
PYTHONPATH=src:. .venv/bin/python -m pytest -q benchmarks/test_d_interruption_recovery_20261024.py benchmarks/test_abc_d_random_20261024.py
PYTHONPATH=src:. .venv/bin/python benchmarks/d_winner_audit_20261024.py --input benchmarks/D_resume_audit_20261024/frozen_winners.json --output benchmarks/D_resume_audit_20261024/fixed_checks_next
```

The second command writes a fresh bounded seven-point audit, not a campaign.
Auxiliary scripts `d_threshold_check_20261024.py` and
`d_response_decomposition_20261024.py` refuse to overwrite existing evidence.

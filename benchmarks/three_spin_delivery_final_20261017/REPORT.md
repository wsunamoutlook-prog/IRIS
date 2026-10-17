# Three-spin implementation and finite LZ comparison — 2026-10-17

The massive spin-one branch is implemented and tested in a declared subspace. The generic 36-direction amplitude representation is broader than the 14-covariant space now connected to the nuclear and detector prediction. This is not an exhaustive search of all vector DM theories.

## Results with the current evaluator

All rows use the same LZ events, conditional background model, detector kernels and nuclear input bank. The fourth round adds vector JA/JV and their regular Dirac AA/AV counterparts. The table reports the best audited points found with a small finite DE budget; mass and splitting are not measurements.

| Spin | Branch | q | Mass (GeV) | delta (keV) | Selected signal count | Change in q from rounds 1–3 |
|---|---|---:|---:|---:|---:|---:|
| 0 | elastic | 6.746858 | 1823.506 | 0.000 | 2.49573 | +0.000000 |
| 0.5 | elastic | 6.746858 | 1823.506 | 0.000 | 2.49573 | +0.000000 |
| 1 | elastic | 6.746858 | 1823.506 | 0.000 | 2.49573 | +0.000000 |
| 0 | endothermic | 8.415254 | 870.312 | 350.000 | 0.97105 | +0.000000 |
| 0.5 | endothermic | 8.618181 | 1296.518 | 362.151 | 0.97107 | +0.000000 |
| 1 | endothermic | 8.415254 | 870.312 | 350.000 | 0.97105 | +0.000000 |
| 0 | exothermic | 6.692579 | 2027.537 | -160.796 | 2.94862 | +0.000000 |
| 0.5 | exothermic | 6.402561 | 4274.222 | -346.660 | 0.97144 | +0.033808 |
| 1 | exothermic | 6.692579 | 2027.537 | -160.796 | 2.94862 | -0.000000 |

Raw q is not a model probability, a calibrated significance, or evidence that the incoming particle has a particular spin. The searches contain different numbers of coordinates and are not globally optimized. Shared leading NR spectra can give exactly identical LZ predictions across spins. The earlier consistent-GCN restricted-endothermic results use a different nuclear backend and are not mixed into this frozen-hybrid comparison.

![Three-spin comparison](comparison.png)

## Finalist coefficient functions

The following coefficients multiply the regular construction covariant or the named generic chart direction. For each row, F_N=C[(a_N+b_N*x)+i(c_N+d_N*x)], with x=-t/Lambda_ref^2 and Lambda_ref=0.25 GeV. All rows belonging to one finalist are summed. C is the fitted overall normalization; these coordinate values are not independent measured couplings. A14 denotes the one-based Dirac chart index, not an operator mass dimension. Machine-readable full precision is retained in `finalist_functions.csv` and the AST cards in `amplitudes.json`.

| Spin / branch | Covariant | C (GeV^-2) | Proton (a,b,c,d) | Neutron (a,b,c,d) |
|---|---|---:|---|---|
| 0 / elastic | P | 1.36133e-06 | (-4.12297, 0.197592, 0, 0) | (-4.14546, 8.11032, 0, 0) |
| 0.5 / elastic | A2 | 1.36133e-06 | (-4.12297, 0.197592, 0, 0) | (-4.14546, 8.11032, 0, 0) |
| 1 / elastic | I times P | 1.36133e-06 | (-4.12297, 0.197592, 0, 0) | (-4.14546, 8.11032, 0, 0) |
| 0 / endothermic | A | 2.80646 | (1, -0.570536, 0, 0) | (0.250532, -0.142937, 0, 0) |
| 0.5 / endothermic | A14 | 8.12268e-06 | (-10000, 0, 0, 0) | (9947.34, 0, 0, 0) |
| 1 / endothermic | I times A | 2.80646 | (1, -0.570536, 0, 0) | (0.250532, -0.142937, 0, 0) |
| 0 / exothermic | A | 1.29702e-06 | (-489.407, -264.116, -22.5109, -43.8042) | (275.742, -472.356, -281.549, 556.664) |
| 0.5 / exothermic | A2 | 1.95843e-08 | (5.55657, 4.78979, 0, -5.38347) | (0, 0, -1.04478, 0) |
| 0.5 / exothermic | A5 | 1.95843e-08 | (10, 0, 0, 0) | (10, 0, 0, 0) |
| 0.5 / exothermic | AA (regular) | 1.95843e-08 | (0.133017, -0.0685551, 0, 0.00114361) | (0, 0, 0.169422, 0.0820143) |
| 0.5 / exothermic | AV (regular) | 1.95843e-08 | (115.742, 0, 49.2472, 54.2371) | (-37.2186, -82.0846, 0, 81.9817) |
| 1 / exothermic | I times A | 1.29701e-06 | (-489.407, -264.116, -22.5109, -43.8042) | (275.742, -472.356, -281.549, 556.664) |

## What changed

* Three physical vector polarizations; complete generic 36-column spin chart; stable regular evaluation at degenerate chart points.
* Finite metric/epsilon/Clifford contact grammar through canonical d<=8: 3,984 redundant contractions, not 3,984 independent operators. Numerical rank 36 and generic-point projection checks do not prove a minimal local SCT quotient.
* Scored vector space: I/R/Q times the four scalar-target covariants, plus JA/JV. Independent p/n coefficients, complex transition phases, elastic/endothermic/exothermic kinematics, rank-two spin traces and interference are retained.
* Polynomial AST: I, JA and JV admit constant+linear-x dressing at this cutoff; R/Q admit constants. The general generator accepts finite x,y polynomials subject to derivative grading, but unsupported intrinsic-velocity matching receives no score.
* Necessary finite-energy partial-wave checks include longitudinal modes, quadrature refinement, reconstruction and inverse channels. They are not a full S-matrix or UV-completion certificate.
* No Lagrangian, experimental observations or background templates were changed. Old outputs and the 0.16.0 source snapshot remain available. The last round uses 0.16.1.

The exact source/test changes against the pre-task snapshot are recorded in `source_changes.json`. The existing scalar/Dirac physics implementations are preserved; the shared folding accepts an explicit rate function, the standard nuclear contraction accepts spin one, and the evaluator version invalidates previous score identities.

## Validation and numerical evidence

* Latest full regression: 939 passed, 0 failed, 0 skipped.
* 42 Lorentz/unit checks: maximum spin-summed boost error 2.21e-13; dimension-rescaling error 4.65e-16.
* Full-spin NR comparisons: largest physical-domain amplitude remainder 0.0275339 (tolerance 0.1), scaled remainder 2.04194e-05 (tolerance 1e-4).
* Matched Dirac/vector current priors: 6 polynomial/complex-coefficient checks over all three branches; maximum relative coefficient error 1.08e-12. Different spin traces are intentionally not equated.
* Independent Fortran reference: 104 comparisons, 32 process calls in the final reference run; maximum relative error 5.35e-09.
  This uses the separately archived dmscatter build with the previously documented O8/O9 isospin-order correction. The correction, binary/source provenance and original failing comparison remain documented in the reference protocol and prior audit. It validates the specified one-body model and contraction, not an experimental calibration or a many-body uncertainty bound.
* Finalist signal folding is independently checked with log-sum-exp. Profiled Poisson likelihoods are independently re-evaluated and checked for convergence.
* Finalist nuisance profiles checked from three fresh starts: maximum q spread 1.70122e-07; required tolerance 0.001.
* The first recheck stopped on an actual KKT failure: lambda_PN had residual 5.3277e-5 against the unchanged 5e-5 gate, despite an essentially stable NLL. Original failed profiles are preserved. A bounded, curvature-based restart polishes interior parameters and then reruns the unchanged core convergence/NLL checks. All nine finalists were rechecked uniformly; neither the likelihood nor the acceptance tolerance was changed. See the recovery directory and `profile_polish.jsonl`.
* Both DE points that originally failed nuisance convergence were separately replayed from their saved coordinates. They now have converged fits and neither beats the retained finalist. They are two numerical replays, not two new theory proposals; original unscored entries remain in the DE ledger. See `benchmarks/three_spin_retries_v1_20261017/retries.json`.
* Final reference files: `benchmarks/vector_physics_final_20261017`, `benchmarks/vector_current_reference_v2_20261017`; the earlier repeated reference is preserved separately and is not counted as new independent coverage.

## Accounting

* DE_objective_calls: 576
* nuisance_profile_starts: 741
* full_audits: 66
* real_API_calls: 0
* toys: 0
* logged_DE_trials: 576
* valid_screening_evaluations: 555
* numerical_replays_of_previous_optimizer_failures: 2
* unscored_DE_evaluations: 21
* profile_optimizer_evaluations_logged: 53047
* nonconverged_profile_attempts: 80
* completed_cells: 36
* independent_physical_structure_count: None
* physical_function_call_count: None

The 21 unscored DE entries describe the original attempts: two optimizer failures were subsequently resolved by the separately counted numerical replays. Closed/NR-unresolved evaluations remain unscored, not physical exclusions. Nested physical-function calls are not fully instrumented, so no fabricated physical-call count is supplied. There were no paid API calls or pseudoexperiments. This was an assistant-designed finite search policy with DE and previous-round memory, not an LLM/RL performance benchmark.

Policy provenance: in the preserved first run, `contract.json` contains inherited scalar-helper defaults; the executed three-spin policy is `three_spin_contract.json`, the archived runner and each cell's `policy.json`. In particular, this comparison uses raw q, not the helper's scalar complexity penalty. The follow-up explicitly renames those unused defaults to `scalar_helper_defaults_not_run_policy.json` and writes the actual policy to `contract.json`. All recorded counts above come from completed-run ledgers.

## Remaining gaps

* The complete nuclear matching of all 36 generic directions, all higher-velocity and rank-two currents, and a minimal local-module completeness proof are not finished.
* Real/self-conjugate vector crossing sectors, coupled dark-state populations, and general vector pole/loop constructions are not registered for scoring.
* High-recoil nuclear uncertainties and the missing official LZ background/response information are unchanged. The likelihood remains `approximate_recast`.
* CMS/Fermi/IceCube predictions cannot be inferred from a nucleon amplitude alone; no absent cross-channel prediction is treated as a passed constraint.
* `local_pvalue=null`, `global_pvalue=null`. No statistical spin identification or new-particle discovery follows from this ranking.

## Files and executable entry points

* Scope and equations: `docs/SPIN_ONE_SPACE_20261017.md`; initial/follow-up goals: `docs/SPIN_ONE_GOALS_20261017.md`.
* Main implementation: `src/dm_discovery/spin_one.py`, `vector_search.py`, and the standard spin-response extension in `complete_nuclear.py`.
* `all_rounds.csv` records every cell; `current_comparison.csv` compares the current finalists; `amplitudes.json` contains exact candidate ASTs and fitted overall normalizations.
* `finalist_functions.csv` lists every active finalist F coefficient, including independent p/n real and imaginary parts, with no omitted nonzero terms.
* Reproduce the current bounded follow-up into a new output directory:
```bash
.venv/bin/python benchmarks/three_spin_followup_20261017.py --parent benchmarks/three_spin_v1_20261017 --output benchmarks/three_spin_next
```

The next physics priority is validated matching and nuclear responses for the remaining vector tensor/velocity structures, followed by a prespecified broader search/calibration budget. Repeating a short DE run alone cannot establish completeness or spin sensitivity.

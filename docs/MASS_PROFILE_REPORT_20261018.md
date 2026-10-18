# Fixed-mass scan of the three winning amplitude families

Status: **completed_with_passed_controls**.

Frozen LZ approximate_recast; global_pvalue=null. This is a finite optimization in P/SP/I*P with linear t dressing, not a profile over all theories.

The best evaluated grid mass in the scalar family is 750 GeV. Across the sampled 500–5000 GeV masses, its best-found q changes by only 0.131325. The result supports a broad conditional mass/splitting degeneracy, rather than a sharply measured TeV mass. The other spins and native checks are detailed below. This does not establish a continuous optimum or exclude masses outside the finite search domain.

Completed 36/36 mass/spin cells, three branches each. Counts: {'de': 6800, 'physics': 6590, 'profile': 6380}. Scored DE points: 6503.
Optimizer/objective and execution counters: {'optimizer_evaluations': 78634, 'unresolved': 0, 'real_api_calls': 0, 'mock_calls': 0, 'toys': 0}. Independent numerical controls are counted separately.
DE termination convergence: 7/144 stages. A converged background fit does not imply converged DE.

| Spin | Mass (GeV) | Elastic q | Endothermic q | Exothermic q | Best delta (keV) |
|---|---:|---:|---:|---:|---:|
| s0 | 50.0000 | 0.000000 | 3.459709 | 0.257016 | 112.524546 |
| s0 | 100.0000 | 2.543850 | 0.000000 | 6.821860 | -394.200056 |
| s0 | 200.0000 | 5.436621 | 3.817332 | 7.464686 | -399.896992 |
| s0 | 300.0000 | 6.355080 | 6.275407 | 7.530844 | -382.975460 |
| s0 | 400.0000 | 6.411548 | 8.104572 | 7.103185 | 312.236174 |
| s0 | 500.0000 | 6.570391 | 8.742589 | 6.979361 | 327.769660 |
| s0 | 750.0000 | 6.647830 | 8.873913 | 6.945140 | 346.958511 |
| s0 | 1000.0000 | 6.647687 | 8.868861 | 7.462254 | 356.850903 |
| s0 | 1244.7493 | 6.722884 | 8.853107 | 6.882109 | 362.800000 |
| s0 | 2000.0000 | 6.758451 | 8.816925 | 6.801256 | 371.978903 |
| s0 | 3000.0000 | 6.683162 | 8.793523 | 7.551979 | 377.021570 |
| s0 | 5000.0000 | 6.711603 | 8.774028 | 6.856791 | 381.055703 |
| s05 | 50.0000 | 0.000000 | 3.459709 | 0.257016 | 112.524546 |
| s05 | 100.0000 | 2.543850 | 0.000000 | 6.821860 | -394.200056 |
| s05 | 200.0000 | 5.436621 | 3.817332 | 7.464686 | -399.896992 |
| s05 | 300.0000 | 6.355080 | 6.275407 | 7.530844 | -382.975460 |
| s05 | 400.0000 | 6.411548 | 8.104572 | 7.103185 | 312.236174 |
| s05 | 500.0000 | 6.570391 | 8.742589 | 6.979361 | 327.769660 |
| s05 | 750.0000 | 6.647830 | 8.873913 | 6.945140 | 346.958511 |
| s05 | 1000.0000 | 6.647687 | 8.868861 | 7.462254 | 356.850903 |
| s05 | 1244.7493 | 6.722884 | 8.853107 | 6.882109 | 362.800000 |
| s05 | 2000.0000 | 6.758451 | 8.816925 | 6.801256 | 371.978903 |
| s05 | 3000.0000 | 6.683162 | 8.793523 | 7.551979 | 377.021570 |
| s05 | 5000.0000 | 6.711603 | 8.774028 | 6.856791 | 381.055703 |
| s1 | 50.0000 | 0.000000 | 3.459709 | 0.000000 | 112.524546 |
| s1 | 100.0000 | 2.543850 | 0.000000 | 6.821860 | -394.200056 |
| s1 | 200.0000 | 5.436621 | 3.817332 | 7.464686 | -399.896992 |
| s1 | 300.0000 | 6.355080 | 6.275407 | 7.530844 | -382.975460 |
| s1 | 400.0000 | 6.411548 | 8.104572 | 7.103185 | 312.236174 |
| s1 | 500.0000 | 6.570391 | 8.742589 | 6.979361 | 327.769660 |
| s1 | 750.0000 | 6.647830 | 8.873913 | 6.945140 | 346.958511 |
| s1 | 1000.0000 | 6.647687 | 8.868861 | 7.462254 | 356.850903 |
| s1 | 1244.7493 | 6.722884 | 8.853107 | 6.882109 | 362.800000 |
| s1 | 2000.0000 | 6.758451 | 8.816925 | 6.801256 | 371.978903 |
| s1 | 3000.0000 | 6.683162 | 8.793523 | 7.551979 | 377.021570 |
| s1 | 5000.0000 | 6.711603 | 8.774028 | 6.856791 | 381.055703 |

## Common-coordinate native checks

For each mass, take the best coordinates found by any of the three independent DE runs and evaluate those same coordinates in each native spin family. Each score comes from its own spin-family evaluation; it is never transferred from another spin. The ledger reuses an identical card if that native evaluation was already completed, so these comparisons need not create additional physics calls. Work counts distinguish comparisons from new evaluations. The original independent DE results above remain unchanged.

| Mass (GeV) | q, spin 0 | q, spin 1/2 | q, spin 1 | Branch | delta (keV) |
|---|---:|---:|---:|---|---:|
| 50.0000 | 3.45970930 | 3.45970930 | 3.45970930 | endothermic | 112.524546 |
| 100.0000 | 6.82186027 | 6.82186027 | 6.82186027 | exothermic | -394.200056 |
| 200.0000 | 7.46468611 | 7.46468611 | 7.46468611 | exothermic | -399.896992 |
| 300.0000 | 7.53084431 | 7.53084431 | 7.53084431 | exothermic | -382.975460 |
| 400.0000 | 8.10457150 | 8.10457150 | 8.10457150 | endothermic | 312.236174 |
| 500.0000 | 8.74258856 | 8.74258856 | 8.74258856 | endothermic | 327.769660 |
| 750.0000 | 8.87391338 | 8.87391338 | 8.87391338 | endothermic | 346.958511 |
| 1000.0000 | 8.86886066 | 8.86886066 | 8.86886066 | endothermic | 356.850903 |
| 1244.7493 | 8.85310742 | 8.85310742 | 8.85310742 | endothermic | 362.800000 |
| 2000.0000 | 8.81692531 | 8.81692531 | 8.81692531 | endothermic | 371.978903 |
| 3000.0000 | 8.79352292 | 8.79352292 | 8.79352292 | endothermic | 377.021570 |
| 5000.0000 | 8.77402802 | 8.77402802 | 8.77402802 | endothermic | 381.055703 |

This shared-candidate envelope is a lower bound on the best possible fit in the declared domain, not a proof of the exact profile likelihood. It controls a finite-DE source of apparent spin dependence.

### Descriptive mass contrast

Among these evaluated shared candidates, the largest native q is 8.87391338 at 750 GeV. For the sampled masses at or above 500 GeV, q ranges from 8.74258856 to 8.87391338 (spread 0.13132482). This is not a confidence interval or a claim that the continuous mass optimum has been located.

| Mass (GeV) | Native q | Loss relative to the best evaluated q | delta (keV) |
|---|---:|---:|---:|
| 50.0000 | 3.45970930 | 5.41420407 | 112.524546 |
| 100.0000 | 6.82186027 | 2.05205311 | -394.200056 |
| 200.0000 | 7.46468611 | 1.40922727 | -399.896992 |
| 300.0000 | 7.53084431 | 1.34306906 | -382.975460 |
| 400.0000 | 8.10457150 | 0.76934187 | 312.236174 |
| 500.0000 | 8.74258856 | 0.13132482 | 327.769660 |
| 750.0000 | 8.87391338 | 0.00000000 | 346.958511 |
| 1000.0000 | 8.86886066 | 0.00505272 | 356.850903 |
| 1244.7493 | 8.85310742 | 0.02080596 | 362.800000 |
| 2000.0000 | 8.81692531 | 0.05698807 | 371.978903 |
| 3000.0000 | 8.79352292 | 0.08039046 | 377.021570 |
| 5000.0000 | 8.77402802 | 0.09988536 | 381.055703 |

## Best evaluated amplitudes

Scalar: M_N = F_N (m_a+m_b) ubar_N i gamma5 u_N. Fermion: M_N = F_N (ubar_b u_a)(ubar_N i gamma5 u_N). Vector: M_N = F_N (-epsilon_out* dot epsilon_in)(m_a+m_b) ubar_N i gamma5 u_N. These are the historical winning covariants, not the entire 4/16/36-dimensional spin alphabets.

| Spin | Mass | delta | G [GeV^-2] | b_p | a_n | b_n | c_n | fitted signal count |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| s0 | 750 | 346.959 | 0.07562953 | -0.7 | -1.5473044 | 1.4247441 | 0.012602804 | 0.97109944 |
| s05 | 750 | 346.959 | 0.07562953 | -0.7 | -1.5473044 | 1.4247441 | 0.012602804 | 0.97109944 |
| s1 | 750 | 346.959 | 0.07562953 | -0.7 | -1.5473044 | 1.4247441 | 0.012602804 | 0.97109944 |

## Which observations improve the likelihood?

The objective includes the entire frozen science and control samples plus their auxiliary constraints. q_decomposition.json reconstructs q from the saved expected counts and auxiliary NLLs, with agreement better than 1e-7. Binwise contributions are descriptive; they are not separate significance tests. The fixed high-S1 science bin 888 has S1c in [500,550] and log10(S2c) in [3.95,3.975].

| Scalar mass (GeV) | Total q | q contribution of high-S1 bin | Expected events in that bin | Largest positive bin: S1c range |
|---|---:|---:|---:|---|
| 50.0000 | 3.459709 | -0.033858 | 0.00044268654 | [60.0, 80.0] |
| 100.0000 | 6.821860 | 6.844980 | 0.013986175 | [500.0, 550.0] |
| 200.0000 | 7.464686 | 7.482155 | 0.019336747 | [500.0, 550.0] |
| 300.0000 | 7.530844 | 7.549316 | 0.020010589 | [500.0, 550.0] |
| 400.0000 | 8.104572 | 8.108818 | 0.02664625 | [500.0, 550.0] |
| 500.0000 | 8.742589 | 8.758031 | 0.037257998 | [500.0, 550.0] |
| 750.0000 | 8.873913 | 8.858859 | 0.039263136 | [500.0, 550.0] |
| 1000.0000 | 8.868861 | 8.857772 | 0.039240914 | [500.0, 550.0] |
| 1244.7493 | 8.853107 | 8.846370 | 0.039008788 | [500.0, 550.0] |
| 2000.0000 | 8.816925 | 8.816825 | 0.038413915 | [500.0, 550.0] |
| 3000.0000 | 8.793523 | 8.797033 | 0.038020681 | [500.0, 550.0] |
| 5000.0000 | 8.774028 | 8.780391 | 0.037693277 | [500.0, 550.0] |

A low-mass fit can improve lower-S1 observations while leaving the high-S1 event unexplained. Do not automatically attribute every positive total q to the original anomaly. The bin decomposition includes background re-profiling and is not a decomposition into separately fitted particle hypotheses.

## Optimization diagnostics

Coarse DE: 8 members × up to 4 evaluations per member. Refinement of the best coarse branch: 12 members × up to 8. The best point includes coarse and refined evaluations. Background and signal normalization are profiled for each physical point; failed/numerically unresolved points have no q.

F/G: proton 1+b_p x; neutron a_n+b_n x+i c_n, x=-t/(0.25 GeV)^2. Elastic c_n=0. Bounds and exclusions are in the predeclared goals file. Generic population fraction is conditional, especially for exothermic heavy incoming states.

Native independent-control summary: `{'q_tolerance': 0.0001, 'all_passed': True, 'maximum_absolute_q_difference': 4.202775016892701e-09, 'native_q_comparisons': 39, 'common_coordinate_comparisons': 36, 'maximum_common_coordinate_spin_spread': 7.82847564551048e-10, 'endpoint_comparisons': 51, 'endpoint_unscored': 0, 'endpoints_better_than_scan_best': 0, 'separate_work_counters': {'assistant_calls': 0, 'completed': 188, 'converged_profiles': 82, 'mock_calls': 0, 'optimizer_evaluations': 5760, 'real_api_calls': 0, 'reported_tokens': {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}, 'reserved': {'de': 0, 'physics': 81, 'profile': 107, 'provider': 0}, 'reserved_api_calls': 0, 'reserved_output_tokens': 0, 'reserved_profile_evaluations': 535000, 'successful_api_responses': 0, 'toys': 0, 'unresolved': 0}}`. The predeclared tolerance is |delta q| <= 1e-4. See controls/summary.json for original/native q values, all fits, and separate work counts.

Completed-cell replay check: `{'additional_physics_evaluations': 0, 'cell': 's0/500', 'counters_unchanged': True, 'journal_after': 'e96852f961ed528df63f4c33f0c0a1fed475909edbabe0767329528b0f78596f', 'journal_before': 'e96852f961ed528df63f4c33f0c0a1fed475909edbabe0767329528b0f78596f', 'passed': True, 'summary_after': 'e8118b75fd17ee01030c527980c9a4d0debe0a64f1e02211637a75246ba6060a', 'summary_before': 'e8118b75fd17ee01030c527980c9a4d0debe0a64f1e02211637a75246ba6060a'}`.

Completed-grid replay check: `{'additional_physics_evaluations': 0, 'cells': 36, 'command': ['/Users/sunwenrong/Desktop/AI WIMP/dm_discovery/.venv/bin/python', '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/mass_profile_20261018.py', '--workers', '2'], 'counters_unchanged': True, 'driver_sha256': '5c149f0a8dba67d2938b82097151de31ae1b0714c37b735fc3db93108a5e8b1a', 'journal_and_summary_hashes_unchanged': True, 'note': 'Completed-grid reuse only; does not assert recovery of arbitrary interrupted calls.', 'passed': True}`.

Interrupted local work, counted separately from the completed scan: `{'cells': 4, 'reserved': {'de': 436, 'physics': 423, 'profile': 407}, 'unresolved': 8, 'method': 'Original interrupted files preserved; four bounded fresh runs with identical inputs/seeds. No unknown work result is fabricated.', 'fresh_replays_completed': True}`. The original four incomplete ledgers are retained byte-for-byte with a checksum manifest. Their outstanding reservations remain unknown; fresh deterministic reruns use new ledgers rather than replacing unknown results. The completed-cell replay test above is not a claim of arbitrary mid-call recovery.

Before the scan: full repository validation 1053 passed (logs/mass_profile_validation_20261018.log). Targeted recheck: 20 passed (logs/mass_profile_targeted_recheck_20261018.log). These are software/physics regression tests, not independent experimental validation.

All branch-winner nuisance values are in delivery/profiled_parameters.csv; all F coordinates and fitted normalizations are in delivery/mass_profiles.csv. Bound hits (within 1e-5 of coordinate range) are recorded in delivery/summary.json. A nuisance profile converging does not prove that DE located the global optimum.
The same summary also lists the actual distances of every optimized coordinate to both bounds. A point can be scientifically sensitive to the finite domain without meeting the strict numerical bound-hit threshold. In particular, the exothermic range ends at -400 keV; this run cannot exclude stronger splittings or lower masses outside its stated domain.
The 200 GeV winner has delta approximately -399.897 keV, close to that boundary; the 100 GeV winner is approximately -394.200 keV. Their lower q does not exclude models with a broader splitting range. The 50 GeV winner mainly fits lower-S1 observations and does not improve the original high-S1 bin.

## Why a mass/splitting degeneracy is possible

At fixed nuclear recoil E, v_min = |m_T E / mu_chiT + delta| / sqrt(2 m_T E), and m_T/mu_chiT = 1 + m_T/m_chi. On the same sign branch, delta(m) = delta(m0) + m_T E (1/m0 - 1/m) preserves v_min at that E. This identity is a starting guess, not equality of entire recoil spectra. The F coefficients and profiled normalization can partly compensate remaining spectral/rate changes. At large mass the reduced mass saturates, further weakening mass information.

Two additional native scalar evaluations transport the 500 GeV winner to 400 and 300 GeV at the illustrative E=248 keV with m_T=122 GeV, holding the F shape fixed and re-profiling background and normalization: `{'counters': {'assistant_calls': 0, 'completed': 5, 'converged_profiles': 3, 'mock_calls': 0, 'optimizer_evaluations': 164, 'real_api_calls': 0, 'reported_tokens': {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}, 'reserved': {'de': 0, 'physics': 2, 'profile': 3, 'provider': 0}, 'reserved_api_calls': 0, 'reserved_output_tokens': 0, 'reserved_profile_evaluations': 15000, 'successful_api_responses': 0, 'toys': 0, 'unresolved': 0}, 'rows': [{'source_mass_GeV': 500.0, 'target_mass_GeV': 400.0, 'delta_keV': 312.6416602162811, 'q': 7.655438461163612, 'status': 'scored'}, {'source_mass_GeV': 500.0, 'target_mass_GeV': 300.0, 'delta_keV': 287.4283268829477, 'q': 0.8067991823897955, 'status': 'scored'}]}`. These are independently counted controls, not extra DE results or a claim of full-spectrum equivalence. They do not replace the immutable mass scans. The algebraic identity check is recorded in verification/kinematic_identity.json.

These curves are conditional on the frozen halo, incoming population, leading nuclear responses, detector response, and background constraints. They neither measure a Higgsino relic mass nor certify a UV particle identity. A thermal-relic prior was not imposed. Low-mass exothermic solutions require an available heavy incoming population, which is assumed here rather than cosmologically predicted.

The matching checks compare the exact free-nucleon amplitude to its implemented NR truncation. They are not accuracy bounds on xenon nuclear many-body response or high-energy detector response. The unitarity checks impose the existing finite-energy partial-wave ceiling, not a full S-matrix or UV-completion certificate.
Aggregate checks over all branch winners: `{'largest_free_nucleon_matching_error': 0.0032105644110185104, 'largest_fitted_partial_wave': 0.0207004078358438, 'profile_limit_active_count': 0}`.

## Failures

```json
{
  "No accepted leading signal; not a physical exclusion": 164,
  "Outside fixed-mass scan coordinates": 51,
  "No accepted leading signal; closed support or exact cancellation": 82
}
```

## Provenance

Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`
Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`
Evaluator: `deterministic-evaluator-0.20.1`; core source hash: `23a16625f3b5bd6f2353c75e3a970bfd750cfe2daedb532f878113a4263a6d29`.
Event, kernel, nuclear and auxiliary hashes exactly match the previous 60-round campaign. Domain-only evaluator update 0.20.1; fresh journals; no historical score edits.

Reproducible command: `.venv/bin/python benchmarks/mass_profile_20261018.py --workers 2` (completed cells are integrity-checked and reused).
Independent control command: `.venv/bin/python benchmarks/mass_profile_report_20261018.py --controls`.
Report command: `.venv/bin/python benchmarks/mass_profile_report_20261018.py`.

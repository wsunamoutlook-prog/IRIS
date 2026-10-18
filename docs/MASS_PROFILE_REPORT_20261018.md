# Fixed-mass scan of the three winning amplitude families

Status: **scan_in_progress**.

Frozen LZ approximate_recast; global_pvalue=null. This is a finite optimization in P/SP/I*P with linear t dressing, not a profile over all theories.

Completed 23/36 mass/spin cells, three branches each. Counts: {'de': 4304, 'physics': 4170, 'profile': 4053}. Scored DE points: 4133.
Optimizer/objective and execution counters: {'optimizer_evaluations': 51218, 'unresolved': 0, 'real_api_calls': 0, 'mock_calls': 0, 'toys': 0}. Independent numerical controls are counted separately.
DE termination convergence: 7/92 stages. A converged background fit does not imply converged DE.

| Spin | Mass (GeV) | Elastic q | Endothermic q | Exothermic q | Best delta (keV) |
|---|---:|---:|---:|---:|---:|
| s0 | 50.0000 | 0.000000 | 3.459709 | 0.257016 | 112.524546 |
| s0 | 100.0000 | 2.543850 | 0.000000 | 6.821860 | -394.200056 |
| s0 | 200.0000 | 5.436621 | 3.817332 | 7.464686 | -399.896992 |
| s0 | 300.0000 | 6.355080 | 6.275407 | 7.530844 | -382.975460 |
| s0 | 400.0000 | 6.411548 | 8.104572 | 7.103185 | 312.236174 |
| s0 | 500.0000 | 6.570391 | 8.742589 | 6.979361 | 327.769660 |
| s0 | 1244.7493 | 6.722884 | 8.853107 | 6.882109 | 362.800000 |
| s0 | 5000.0000 | 6.711603 | 8.774028 | 6.856791 | 381.055703 |
| s05 | 50.0000 | 0.000000 | 3.459709 | 0.257016 | 112.524546 |
| s05 | 100.0000 | 2.543850 | 0.000000 | 6.821860 | -394.200056 |
| s05 | 200.0000 | 5.436621 | 3.817332 | 7.464686 | -399.896992 |
| s05 | 300.0000 | 6.355080 | 6.275407 | 7.530844 | -382.975460 |
| s05 | 400.0000 | 6.411548 | 8.104572 | 7.103185 | 312.236174 |
| s05 | 500.0000 | 6.570391 | 8.742589 | 6.979361 | 327.769660 |
| s05 | 1244.7493 | 6.722884 | 8.853107 | 6.882109 | 362.800000 |
| s05 | 5000.0000 | 6.711603 | 8.774028 | 6.856791 | 381.055703 |
| s1 | 50.0000 | 0.000000 | 3.459709 | 0.000000 | 112.524546 |
| s1 | 100.0000 | 2.543850 | 0.000000 | 6.821860 | -394.200056 |
| s1 | 300.0000 | 6.355080 | 6.275407 | 7.530844 | -382.975460 |
| s1 | 400.0000 | 6.411548 | 8.104572 | 7.103185 | 312.236174 |
| s1 | 500.0000 | 6.570391 | 8.742589 | 6.979361 | 327.769660 |
| s1 | 1244.7493 | 6.722884 | 8.853107 | 6.882109 | 362.800000 |
| s1 | 5000.0000 | 6.711603 | 8.774028 | 6.856791 | 381.055703 |

## Best evaluated amplitudes

Scalar: M_N = F_N (m_a+m_b) ubar_N i gamma5 u_N. Fermion: M_N = F_N (ubar_b u_a)(ubar_N i gamma5 u_N). Vector: M_N = F_N (-epsilon_out* dot epsilon_in)(m_a+m_b) ubar_N i gamma5 u_N. These are the historical winning covariants, not the entire 4/16/36-dimensional spin alphabets.

| Spin | Mass | delta | G [GeV^-2] | b_p | a_n | b_n | c_n | fitted signal count |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| s0 | 1244.75 | 362.8 | 0.075604829 | -0.7 | -1.5473044 | 1.4247441 | -0.0020323289 | 0.97109481 |
| s05 | 1244.75 | 362.8 | 0.075604829 | -0.7 | -1.5473044 | 1.4247441 | -0.0020323289 | 0.97109481 |
| s1 | 1244.75 | 362.8 | 0.075604829 | -0.7 | -1.5473044 | 1.4247441 | -0.0020323289 | 0.97109481 |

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
| 1244.7493 | 8.853107 | 8.846370 | 0.039008788 | [500.0, 550.0] |
| 5000.0000 | 8.774028 | 8.780391 | 0.037693277 | [500.0, 550.0] |

A low-mass fit can improve lower-S1 observations while leaving the high-S1 event unexplained. Do not automatically attribute every positive total q to the original anomaly. The bin decomposition includes background re-profiling and is not a decomposition into separately fitted particle hypotheses.

## Optimization diagnostics

Coarse DE: 8 members × up to 4 evaluations per member. Refinement of the best coarse branch: 12 members × up to 8. The best point includes coarse and refined evaluations. Background and signal normalization are profiled for each physical point; failed/numerically unresolved points have no q.

F/G: proton 1+b_p x; neutron a_n+b_n x+i c_n, x=-t/(0.25 GeV)^2. Elastic c_n=0. Bounds and exclusions are in the predeclared goals file. Generic population fraction is conditional, especially for exothermic heavy incoming states.

Native independent-control summary: `None`. The predeclared tolerance is |delta q| <= 1e-4. See controls/summary.json for original/native q values, all fits, and separate work counts.

Completed-cell replay check: `{'additional_physics_evaluations': 0, 'cell': 's0/500', 'counters_unchanged': True, 'journal_after': 'e96852f961ed528df63f4c33f0c0a1fed475909edbabe0767329528b0f78596f', 'journal_before': 'e96852f961ed528df63f4c33f0c0a1fed475909edbabe0767329528b0f78596f', 'passed': True, 'summary_after': 'e8118b75fd17ee01030c527980c9a4d0debe0a64f1e02211637a75246ba6060a', 'summary_before': 'e8118b75fd17ee01030c527980c9a4d0debe0a64f1e02211637a75246ba6060a'}`.

Interrupted local work, counted separately from the completed scan: `{'cells': 4, 'reserved': {'de': 436, 'physics': 423, 'profile': 407}, 'unresolved': 8, 'method': 'Original interrupted files preserved; four bounded fresh runs with identical inputs/seeds. No unknown work result is fabricated.', 'fresh_replays_completed': True}`. The original four incomplete ledgers are retained byte-for-byte with a checksum manifest. Their outstanding reservations remain unknown; fresh deterministic reruns use new ledgers rather than replacing unknown results. The completed-cell replay test above is not a claim of arbitrary mid-call recovery.

Before the scan: full repository validation 1053 passed (logs/mass_profile_validation_20261018.log). Targeted recheck: 20 passed (logs/mass_profile_targeted_recheck_20261018.log). These are software/physics regression tests, not independent experimental validation.

All branch-winner nuisance values are in delivery/profiled_parameters.csv; all F coordinates and fitted normalizations are in delivery/mass_profiles.csv. Bound hits (within 1e-5 of coordinate range) are recorded in delivery/summary.json. A nuisance profile converging does not prove that DE located the global optimum.
The same summary also lists the actual distances of every optimized coordinate to both bounds. A point can be scientifically sensitive to the finite domain without meeting the strict numerical bound-hit threshold. In particular, the exothermic range ends at -400 keV; this run cannot exclude stronger splittings or lower masses outside its stated domain.

## Why a mass/splitting degeneracy is possible

At fixed nuclear recoil E, v_min = |m_T E / mu_chiT + delta| / sqrt(2 m_T E), and m_T/mu_chiT = 1 + m_T/m_chi. On the same sign branch, delta(m) = delta(m0) + m_T E (1/m0 - 1/m) preserves v_min at that E. This identity is a starting guess, not equality of entire recoil spectra. The F coefficients and profiled normalization can partly compensate remaining spectral/rate changes. At large mass the reduced mass saturates, further weakening mass information.

Two additional native scalar evaluations transport the 500 GeV winner to 400 and 300 GeV at the illustrative E=248 keV with m_T=122 GeV, holding the F shape fixed and re-profiling background and normalization: `{'counters': {'assistant_calls': 0, 'completed': 5, 'converged_profiles': 3, 'mock_calls': 0, 'optimizer_evaluations': 164, 'real_api_calls': 0, 'reported_tokens': {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}, 'reserved': {'de': 0, 'physics': 2, 'profile': 3, 'provider': 0}, 'reserved_api_calls': 0, 'reserved_output_tokens': 0, 'reserved_profile_evaluations': 15000, 'successful_api_responses': 0, 'toys': 0, 'unresolved': 0}, 'rows': [{'source_mass_GeV': 500.0, 'target_mass_GeV': 400.0, 'delta_keV': 312.6416602162811, 'q': 7.655438461163612, 'status': 'scored'}, {'source_mass_GeV': 500.0, 'target_mass_GeV': 300.0, 'delta_keV': 287.4283268829477, 'q': 0.8067991823897955, 'status': 'scored'}]}`. These are independently counted controls, not extra DE results or a claim of full-spectrum equivalence. They do not replace the immutable mass scans. The algebraic identity check is recorded in verification/kinematic_identity.json.

These curves are conditional on the frozen halo, incoming population, leading nuclear responses, detector response, and background constraints. They neither measure a Higgsino relic mass nor certify a UV particle identity. A thermal-relic prior was not imposed. Low-mass exothermic solutions require an available heavy incoming population, which is assumed here rather than cosmologically predicted.

The matching checks compare the exact free-nucleon amplitude to its implemented NR truncation. They are not accuracy bounds on xenon nuclear many-body response or high-energy detector response. The unitarity checks impose the existing finite-energy partial-wave ceiling, not a full S-matrix or UV-completion certificate.

## Failures

```json
{
  "No accepted leading signal; not a physical exclusion": 92,
  "Outside fixed-mass scan coordinates": 31,
  "No accepted leading signal; closed support or exact cancellation": 48
}
```

## Provenance

Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`
Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`
Event, kernel, nuclear and auxiliary hashes exactly match the previous 60-round campaign. Domain-only evaluator update 0.20.1; fresh journals; no historical score edits.

Reproducible command: `.venv/bin/python benchmarks/mass_profile_20261018.py --workers 2` (completed cells are integrity-checked and reused).
Independent control command: `.venv/bin/python benchmarks/mass_profile_report_20261018.py --controls`.
Report command: `.venv/bin/python benchmarks/mass_profile_report_20261018.py`.

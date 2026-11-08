# Local A/B/C pilot, with the user-directed C budget increase

This is a completed assistant-guided local pilot, with real physical scoring, no paid API calls and no cluster submission. It is not an equal-budget algorithm comparison or an official LZ likelihood reproduction.

| Arm | Macro allocations | Parameter attempts | Scored | Unsupported | Numerical unresolved | Other unscored | Best q | Best reward |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 10 | 1000 | 760 | 240 | 0 | 0 | 10.341244218 | 9.741244218 |
| B | 10 | 1000 | 807 | 185 | 8 | 0 | 8.382626807 | 8.082626807 |
| C | 10 | 4600 | 2879 | 1689 | 32 | 0 | 8.918720183 | 8.668720183 |

Failure codes below retain the evaluator's original classifications; a null score is not a physical exclusion.

| Arm | Failure code | Attempts |
|---|---|---:|
| A | `missing_nuclear_response` | 85 |
| A | `no_kinematic_support_in_response_window` | 132 |
| A | `outside_leading_NR_expansion_screen` | 20 |
| A | `unsupported_physics` | 3 |
| B | `missing_nuclear_response` | 71 |
| B | `no_kinematic_support_in_response_window` | 90 |
| B | `outside_leading_NR_expansion_screen` | 11 |
| B | `pole_partial_wave_not_converged` | 2 |
| B | `profile_kkt_not_converged` | 6 |
| B | `unsupported_physics` | 13 |
| C | `missing_nuclear_response` | 627 |
| C | `no_kinematic_support_in_response_window` | 527 |
| C | `numerical_unresolved` | 15 |
| C | `outside_leading_NR_expansion_screen` | 61 |
| C | `pole_partial_wave_not_converged` | 14 |
| C | `profile_kkt_not_converged` | 3 |
| C | `unclassified_domain_error` | 1 |
| C | `unsupported_physics` | 473 |

## Protocol and interpretation

- A/B: 10 allocations x 100 points, using DE. C: six original allocations x 100 points, then four allocations x 1000 points, without DE.
- Each new C allocation uses ten sequential feedback batches: 75 assistant points and 25 independent broad points per batch. Support, polynomial degree and pole slots stay fixed inside each 1000-point allocation.
- The current chat assistant authored responses after reading that arm's own feedback. No earlier winning cards were imported. The same assistant can see all arms; this is not a blinded independent-agent experiment.
- A startup support policy differs from B/C. The first nine allocations cover contact spin/branch slots; the tenth is a scalar pole slot. These ten allocations do not establish full spin or mediator coverage.
- q is the profiled likelihood-ratio improvement. Reward is retained as a structural-cost diagnostic; optimizing and ranking use q. Neither sqrt(q) nor a global significance is reported for this adaptive search.
- Unsupported responses, an invalid NR approximation and numerical failures retain null q/reward. They consume attempts and are not physical exclusions. The original C cancellation at slot 7 is the documented budget transition, not a failed physical model.

## Best fitted amplitudes and parameters

### A

Point `r0004_p0028`, scalar, endo; q=10.3412442185, reward=9.74124421849.

Likelihood decomposition: q_bins=8.71911542946, q_aux=1.62212878903. The total is a joint-fit improvement, not the significance of one event.

```json
{
  "parameters": {
    "label": "de_28",
    "mass_GeV": 2373.6424048109225,
    "selected": [
      {
        "degree": 1,
        "neutron0": 0.026841769542476968,
        "neutron1": 3.9621947730639215,
        "proton0": -1.247361382200233,
        "proton1": -0.8721448884744145,
        "tensor_id": "s0_DV"
      },
      {
        "degree": 1,
        "neutron0": 0.38869279202365803,
        "neutron1": 3.9098185225350486,
        "proton0": -2.8417621420146446,
        "proton1": -3.2838601146525086,
        "tensor_id": "s0_P"
      },
      {
        "degree": 1,
        "neutron0": -1.0448786847301221,
        "neutron1": 0.2415800718072143,
        "proton0": 0.24540924586458424,
        "proton1": 1.7838009416138885,
        "tensor_id": "s0_S"
      }
    ],
    "splitting_coordinate": 0.3650599071141487
  },
  "delta_keV": 146.95514844392548,
  "fitted_amplitude_scale": 7.552895825705802,
  "fitted_selected_signal_count": 7.031070280403133,
  "unitarity_summary": {
    "channels": {
      "dark_states": 2,
      "diagonal_tree_amplitudes": "explicitly_zero_by_run_hypothesis",
      "full_s_matrix_certificate": false,
      "included": [
        "chi_1 N -> chi_2 N",
        "chi_2 N -> chi_1 N"
      ],
      "loop_diagonal_zero_assumed": false,
      "omitted": "additional elastic interactions, other species, hadronic production, crossed high-energy channels, radiation",
      "scope": "minimal_nucleon_tree",
      "separate_charge_sectors": [
        "proton",
        "neutron"
      ]
    },
    "continuous_energy_certificate": false,
    "full_s_matrix_certificate": false,
    "limit": 0.5,
    "margin": 0.4999726404140429,
    "measured_norm": 2.7359585957109223e-05,
    "policy_hash": "7a85333f6168e0fd58123e691fcddbff6db069b685e98bc8f85adf0e4fe26cb5",
    "status": "passed_tested_hard_gate",
    "witness": {
      "J": 0.5,
      "Jmax": 4.5,
      "bound": 3.6223968380435765e-06,
      "channel_dimension": 4,
      "forward_reconstruction": 3.362186621316633e-14,
      "hermiticity": 4.683128630681634e-16,
      "kinetic_GeV": 0.5,
      "nucleon": "neutron",
      "quadrature": 1.9902692609090135e-15,
      "quadrature_order": 64,
      "reconstruction": 3.362186621316633e-14,
      "reverse_reconstruction": 2.5423066126812657e-14,
      "sqrt_s_GeV": 2375.081470520411
    }
  }
}
```

The exact native amplitude card and background fit are in `benchmarks/ABC_local10_20261027/A/best_q_full_result.json`. The coefficients above specify the proposal normalization; the fitted amplitude scale must also be applied. They are not a unique UV coupling inference.

Fresh-process repeatability check: |delta q|=0, |delta count|=0. This repeats the same evaluator and is not an independent physical validation.

### B

Point `r0006_p0016`, vector, endo; q=8.38262680709, reward=8.08262680709.

Likelihood decomposition: q_bins=8.34461223319, q_aux=0.038014573899. The total is a joint-fit improvement, not the significance of one event.

```json
{
  "parameters": {
    "label": "a16",
    "mass_GeV": 49999.99999999999,
    "selected": [
      {
        "degree": 1,
        "neutron0": 1.0,
        "neutron1": -0.9274,
        "proton0": 0.15449999999999964,
        "proton1": 0.12049999999999983,
        "tensor_id": "s1_JV_S"
      }
    ],
    "splitting_coordinate": 0.85
  },
  "delta_keV": 359.5034969423322,
  "fitted_amplitude_scale": 982712.2492878562,
  "fitted_selected_signal_count": 0.9686022241855383,
  "unitarity_summary": {
    "channels": {
      "dark_states": 2,
      "diagonal_tree_amplitudes": "explicitly_zero_by_run_hypothesis",
      "full_s_matrix_certificate": false,
      "included": [
        "chi_1 N -> chi_2 N",
        "chi_2 N -> chi_1 N"
      ],
      "loop_diagonal_zero_assumed": false,
      "omitted": "additional elastic interactions, other species, hadronic production, crossed high-energy channels, radiation",
      "scope": "minimal_nucleon_tree",
      "separate_charge_sectors": [
        "proton",
        "neutron"
      ]
    },
    "continuous_energy_certificate": false,
    "full_s_matrix_certificate": false,
    "limit": 0.5,
    "margin": 0.4277192882734054,
    "measured_norm": 0.0722807117265946,
    "policy_hash": "7a85333f6168e0fd58123e691fcddbff6db069b685e98bc8f85adf0e4fe26cb5",
    "status": "passed_tested_hard_gate",
    "witness": {
      "J": 0.5,
      "Jmax": 4.5,
      "bound": 7.355226494731737e-08,
      "channel_dimension": 12,
      "forward_reconstruction": 1.0171816029927578e-14,
      "hermiticity": 1.4275862650975284e-16,
      "kinetic_GeV": 0.5,
      "nucleon": "neutron",
      "quadrature": 3.324389723272977e-15,
      "quadrature_order": 64,
      "reconstruction": 1.0171816029927578e-14,
      "reverse_reconstruction": 8.210917352161496e-15,
      "sqrt_s_GeV": 50001.43927825783
    }
  }
}
```

The exact native amplitude card and background fit are in `benchmarks/ABC_local10_20261027/B/best_q_full_result.json`. The coefficients above specify the proposal normalization; the fitted amplitude scale must also be applied. They are not a unique UV coupling inference.

Fresh-process repeatability check: |delta q|=0, |delta count|=0. This repeats the same evaluator and is not an independent physical validation.

### C

Point `r0036_p0007`, vector, exo; q=8.9187201835, reward=8.6687201835.

Likelihood decomposition: q_bins=8.84646830986, q_aux=0.0722518736347. The total is a joint-fit improvement, not the significance of one event.

```json
{
  "parameters": {
    "label": "a7",
    "mass_GeV": 11.8,
    "selected": [
      {
        "degree": 1,
        "neutron0": 0.0,
        "neutron1": 0.0,
        "proton0": 1.0,
        "proton1": -1.0,
        "tensor_id": "s1_JA_S"
      }
    ],
    "splitting_coordinate": 0.6671869213624698
  },
  "delta_keV": -2732.6949152542384,
  "fitted_amplitude_scale": 3210.1382529200746,
  "fitted_selected_signal_count": 0.9693910122646806,
  "unitarity_summary": {
    "channels": {
      "dark_states": 2,
      "diagonal_tree_amplitudes": "explicitly_zero_by_run_hypothesis",
      "full_s_matrix_certificate": false,
      "included": [
        "chi_1 N -> chi_2 N",
        "chi_2 N -> chi_1 N"
      ],
      "loop_diagonal_zero_assumed": false,
      "omitted": "additional elastic interactions, other species, hadronic production, crossed high-energy channels, radiation",
      "scope": "minimal_nucleon_tree",
      "separate_charge_sectors": [
        "proton",
        "neutron"
      ]
    },
    "continuous_energy_certificate": false,
    "full_s_matrix_certificate": false,
    "limit": 0.5,
    "margin": 0.49962369363298453,
    "measured_norm": 0.0003763063670154553,
    "policy_hash": "7a85333f6168e0fd58123e691fcddbff6db069b685e98bc8f85adf0e4fe26cb5",
    "status": "passed_tested_hard_gate",
    "witness": {
      "J": 0.5,
      "Jmax": 4.5,
      "bound": 1.1722434903641658e-07,
      "channel_dimension": 12,
      "forward_reconstruction": 5.411533341527394e-15,
      "hermiticity": 1.3447726142460388e-16,
      "kinetic_GeV": 0.5,
      "nucleon": "proton",
      "quadrature": 3.3020018359631614e-15,
      "quadrature_order": 64,
      "reconstruction": 5.568096955858386e-15,
      "reverse_reconstruction": 5.568096955858386e-15,
      "sqrt_s_GeV": 13.23891875434
    }
  }
}
```

The exact native amplitude card and background fit are in `benchmarks/ABC_local10_20261027/C1000/C/best_q_full_result.json`. The coefficients above specify the proposal normalization; the fitted amplitude scale must also be applied. They are not a unique UV coupling inference.

Fresh-process repeatability check: |delta q|=0, |delta count|=0. This repeats the same evaluator and is not an independent physical validation.

## C: benefit of the larger allocations

| Macro allocation | Family / branch | First 100 best q | Full 1000 best q | Scored / 1000 |
|---|---|---:|---:|---:|
| 7 | scalar / exo | not scored | not scored | 0 |
| 8 | fermion / exo | 8.267004905 | 8.783878816 | 676 |
| 9 | vector / exo | 8.325612915 | 8.918720183 | 680 |
| 10 | scalar / elastic | 5.838275636 | 6.170719916 | 954 |

These prefixes are diagnostic, not a new equal-budget ablation: later macro proposals have seen the extra earlier C feedback.

## Evaluated coverage

| Arm | Family / branch / class | Attempts | Scored |
|---|---|---:|---:|
| A | fermion / elastic / C | 100 | 93 |
| A | fermion / endo / C | 100 | 9 |
| A | fermion / exo / C | 100 | 65 |
| A | scalar / elastic / C | 100 | 95 |
| A | scalar / elastic / P | 100 | 95 |
| A | scalar / endo / C | 100 | 96 |
| A | scalar / exo / C | 100 | 69 |
| A | vector / elastic / C | 100 | 92 |
| A | vector / endo / C | 100 | 99 |
| A | vector / exo / C | 100 | 47 |
| B | fermion / elastic / C | 100 | 98 |
| B | fermion / endo / C | 100 | 94 |
| B | fermion / exo / C | 100 | 71 |
| B | scalar / elastic / C | 100 | 93 |
| B | scalar / elastic / P | 100 | 92 |
| B | scalar / endo / C | 100 | 90 |
| B | scalar / exo / C | 100 | 0 |
| B | vector / elastic / C | 100 | 98 |
| B | vector / endo / C | 100 | 99 |
| B | vector / exo / C | 100 | 72 |
| C | fermion / elastic / C | 100 | 98 |
| C | fermion / endo / C | 100 | 95 |
| C | fermion / exo / C | 1000 | 676 |
| C | scalar / elastic / C | 100 | 89 |
| C | scalar / elastic / P | 1000 | 954 |
| C | scalar / endo / C | 100 | 92 |
| C | scalar / exo / C | 1000 | 0 |
| C | vector / elastic / C | 100 | 98 |
| C | vector / endo / C | 100 | 97 |
| C | vector / exo / C | 1000 | 680 |

## Work accounting

- A completed ledger operations: `{'provider': 10, 'profile': 843, 'physics': 1000, 'de': 1000}`. Scored native construction signatures: 10. Offline proposal batches used: 10.
- B completed ledger operations: `{'provider': 10, 'profile': 903, 'physics': 998, 'de': 1000}`. Scored native construction signatures: 9. Offline proposal batches used: 10.
- C completed ledger operations: `{'provider': 47, 'profile': 3042, 'physics': 4522, 'point': 4600}`. Scored native construction signatures: 9. Offline proposal batches used: 46.

Neither construction-signature counts nor physics/profile counts prove a count of independent physical theories; on-shell or coefficient relations can relate representations. C provider operations include the deliberately cancelled original slot 7 in addition to its 46 submitted feedback batches. All external API/LLM transport calls in this pilot are zero.

## Verification

- The unchanged physics source has 1750 passing validation checks, 0 failed and 0 skipped. This source-matched validation was completed before the scans; it was not rerun merely to increase the test count.
- Separate synthetic coordinator checks passed for the 1000-point allocation, 75/25 batching, preservation of the original 600 points, fixed-structure enforcement, and checkpoint resume. These mock tests do not provide physics scores.
- Final collection verifies complete work ledgers, exact budgets, null scores for unscored points, unchanged experiment hashes, passed finite unitarity gates for scored points, and likelihood-ratio reconstruction.
- All three arm winners passed fresh-process repeatability checks with the same frozen evaluator.

## Provenance and remaining limitations

- Source hash: `7c958c7491d38088fa1cd20d5de50fe819edc9df7e3682fa6e116c65059cef8f`.
- Evaluator: `deterministic-evaluator-0.28.1`.
- Dataset hash: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background hash: `1ab06e42cc51aba39750b2500edb83ed2365d050b1d6474de9effed08e3be860`.
- Response kernel hash: `c7a68b9a495db4b639a7c97b7fff984920af01406e1f6c6c9961b08a592c2b09`.
- Inference tier: `approximate_recast`; `global_pvalue=null`.
- Data/background/response and the hard unitarity thresholds were frozen. The NEST-moment response remains an approximate recast; official ER/EC extreme tails and full detector systematic correlations are not certified.
- Passing the hard gate covers the declared tree channels and tested energy grid, not the complete S matrix at every energy.
- Macro C7 has no scored points. Missing nuclear currents for some isotopes and kinematic/approximation limits cannot be repaired merely by sampling 1000 parameter points. See `C1000/macro7_capability_report.json`.
- The raw unsupported count includes one unclassified root-bracketing exception, C point r0012_p0026. This classification is unresolved; it is not evidence of missing response or physical exclusion. The record and null score are preserved.
- Two independently inspected B light-pole points expose a forward symmetry-zero reconstruction problem. They remain numerical failures under this frozen evaluator. See `light_pole_endpoint_exact_work_diagnostic.json`; no absolute-value fix or weakened unitarity threshold was applied.
- The C pole allocation also records partial-wave nonconvergence, including pure nucleon-pseudoscalar endpoints with a 10 MeV mediator in batch 37. The failure-code table counts these separately. Their scores remain null; a successful scan of other pole points does not certify all light mediators.
- C batch 42 records 15 negative/nonfinite nuclear-response failures in the pure-scalar cancellation scan. They are numerical unresolved points with null scores, not excluded models; no clipping or PSD repair was used. See `C1000/macro10_scalar_response_failures_batch42.json`. The precise root cause is not resolved by this frozen-search comparison.
- Search attempts, offline proposal batches, cached physics work and winner rechecks are different counts. Three fresh winner rechecks are outside the 6600 allocated search attempts. Four partial-wave diagnostic calculations do not evaluate a new likelihood.


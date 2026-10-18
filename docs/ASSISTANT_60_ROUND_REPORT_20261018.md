# Assistant-directed search: 20 rounds per spin (2026-10-18)

Completed 60 assistant-authored proposal/feedback rounds, with separate persistent LangGraph states for spin 0, 1/2 and 1. The assistant used cross-spin feedback and shared controls; these are not statistically independent searches. No deterministic mock proposals or external model API calls were used. Physics source, data and backgrounds were frozen.

**Interpretation:** these are conditional nucleon-amplitude candidates in the current approximate LZ recast, not identified particles or complete UV theories. The search was finite (six DE population members, one generation per round, no polish). Masses/splittings below are best evaluated points, not confidence intervals. All results have `global_pvalue=null`; q is not converted to sigma.

| Spin | Rounds | DE calls | Unique physics evaluations | Scored DE points | Native structural signatures |
|---|---:|---:|---:|---:|---:|
| 0 | 20 | 240 | 237 | 224 | 14 |
| 1/2 | 20 | 240 | 237 | 229 | 15 |
| 1 | 20 | 240 | 237 | 227 | 16 |

Structural signatures distinguish native species/branch, spin blocks, polynomial monomial support and registered exchange topology. They are not counts of linearly independent physical theories. Repeated refinements and cross-spin translations remain visible in the full ledger.

## Best evaluated amplitudes

| Spin | Ranking | Round | Structure | m (GeV) | delta (keV) | q | Recorded reward | Selected signal count |
|---|---|---:|---|---:|---:|---:|---:|---:|
| 0 | best_q | 20 | P | 1244.749255 | 362.798252 | 8.853154865 | 8.528154865 | 0.97109474 |
| 0 | best_reward | 20 | P | 1244.749255 | 362.798252 | 8.853154865 | 8.528154865 | 0.97109474 |
| 1/2 | best_q | 20 | SP | 1244.749255 | 362.810270 | 8.852693265 | 8.527693265 | 0.97109475 |
| 1/2 | best_reward | 20 | SP | 1244.749255 | 362.810270 | 8.852693265 | 8.527693265 | 0.97109475 |
| 1 | best_q | 20 | I*P | 1244.749255 | 362.777458 | 8.853574076 | 8.528574076 | 0.97109478 |
| 1 | best_reward | 20 | I*P | 1244.749255 | 362.777458 | 8.853574076 | 8.528574076 | 0.97109478 |

q = 2(NLL_null - NLL_candidate). Recorded reward is q minus 0.05 times (number of blocks + 0.5 polynomial slots in the **proposal card** + 4 exchange blocks + number of DE coordinates). It is an explicitly coordinate- and proposal-dependent heuristic, not AIC/BIC/evidence. In particular, moving a previously fitted zero coefficient into a new proposal can change the slot cost without changing the physical amplitude. The original rewards were preserved; no post-hoc ranking values were edited. Compare raw q separately.

## Explicit winner definitions and F

Let x=-t/(0.25 GeV)^2 and G be the fitted coefficient reported below. For these winners:

$$\mathcal M_N^{(0)}=F_N(t)(m_a+m_b)\bar u_N(p_4)i\gamma_5u_N(p_2),$$
$$\mathcal M_N^{(1/2)}=F_N(t)[\bar u_b(p_3)u_a(p_1)][\bar u_N(p_4)i\gamma_5u_N(p_2)],$$
$$\mathcal M_N^{(1)}=F_N(t)[-\epsilon_b^*(p_3)\cdot\epsilon_a(p_1)](m_a+m_b)\bar u_N(p_4)i\gamma_5u_N(p_2).$$

The amplitudes use the source conventions ubar u=2m, metric +---, and N=p,n. Each displayed covariant has dimension two, so F has dimension minus two. They are different relativistic amplitudes, with a common leading nuclear response when dark spin is a spectator. Equality of this response does not prove exact equivalence at all velocities or for other observables.

### Spin 0 — best_q, round 20

- Species: `complex_transition`; incoming mass fraction: 1.0 (conditional assumption, no relic-density prediction).
- Fitted G = 0.0755489834127 GeV^-2. This equals the reference coefficient times the saved fitted amplitude scale.
- F_p/G = (1 -0.7 x) + i(0).
- F_n/G = (-1.547304412 +1.424744058 x) + i(-0.002032328917).
- Tested fitted partial-wave maximum: 0.012479282; profile upper limit active: False.

### Spin 0 — best_reward, round 20

- Species: `complex_transition`; incoming mass fraction: 1.0 (conditional assumption, no relic-density prediction).
- Fitted G = 0.0755489834127 GeV^-2. This equals the reference coefficient times the saved fitted amplitude scale.
- F_p/G = (1 -0.7 x) + i(0).
- F_n/G = (-1.547304412 +1.424744058 x) + i(-0.002032328917).
- Tested fitted partial-wave maximum: 0.012479282; profile upper limit active: False.

### Spin 1/2 — best_q, round 20

- Species: `Dirac`; incoming mass fraction: 1.0 (conditional assumption, no relic-density prediction).
- Fitted G = 0.0765105866708 GeV^-2. This equals the reference coefficient times the saved fitted amplitude scale.
- F_p/G = (1 -0.7 x) + i(0).
- F_n/G = (-1.544308088 +1.422598829 x) + i(-0.002032328917).
- Tested fitted partial-wave maximum: 0.012619898; profile upper limit active: False.

### Spin 1/2 — best_reward, round 20

- Species: `Dirac`; incoming mass fraction: 1.0 (conditional assumption, no relic-density prediction).
- Fitted G = 0.0765105866708 GeV^-2. This equals the reference coefficient times the saved fitted amplitude scale.
- F_p/G = (1 -0.7 x) + i(0).
- F_n/G = (-1.544308088 +1.422598829 x) + i(-0.002032328917).
- Tested fitted partial-wave maximum: 0.012619898; profile upper limit active: False.

### Spin 1 — best_q, round 20

- Species: `complex_transition`; incoming mass fraction: 1.0 (conditional assumption, no relic-density prediction).
- Fitted G = 0.0754561414348 GeV^-2. This equals the reference coefficient times the saved fitted amplitude scale.
- F_p/G = (1 -0.7 x) + i(0).
- F_n/G = (-1.544308088 +1.422598829 x) + i(-0.002032328917).
- Tested fitted partial-wave maximum: 0.01244597; profile upper limit active: False.

### Spin 1 — best_reward, round 20

- Species: `complex_transition`; incoming mass fraction: 1.0 (conditional assumption, no relic-density prediction).
- Fitted G = 0.0754561414348 GeV^-2. This equals the reference coefficient times the saved fitted amplitude scale.
- F_p/G = (1 -0.7 x) + i(0).
- F_n/G = (-1.544308088 +1.422598829 x) + i(-0.002032328917).
- Tested fitted partial-wave maximum: 0.01244597; profile upper limit active: False.

## Common-point controls and historical comparison

- Round 16 shared starting point: q = 0: 8.761011751727, 1/2: 8.761011751500, 1: 8.761011752137; spread 6.37e-10.
- Round 20 shared starting point: q = 0: 8.852693264916, 1/2: 8.852693264916, 1: 8.852693265326; spread 4.1e-10.
- Spin 0 historical frozen-data anchor q=8.415254136, reproduced in round 1; current best q=8.853154865.
- Spin 1/2 historical frozen-data anchor q=8.618191232, reproduced in round 1; current best q=8.852693265.
- Spin 1 historical frozen-data anchor q=8.618181118, reproduced in round 1; current best q=8.853574076.
- Registered fixed-coupling Higgsino benchmark: round 18 q=6.547737001, m=1294.083898 GeV, delta=356.504494 keV, selected count=0.910389. This includes the registered pure-doublet radiative population approximation and fixes the signal normalization. It is not the full electroweak/SUSY/relic-density model. Its lower fit improvement is not a calibrated comparison with the more flexible F candidates.

## Coverage, failures and limitations

- Evaluated local contact mixtures, linear momentum dressings, p/n interference, complex transition phases, elastic/endo/exothermic channels, permitted real/Majorana examples, registered scalar poles and scalar-pair self-energy loops. General s-dependent nuclear currents and the full 4/16/36 generic coordinate spaces are not all scorable; this campaign did not repair or expand the evaluator.
- The shared response uses the current leading/hybrid NR nuclear embedding and approximate detector likelihood. A common-point degeneracy is a result within that implementation, not a universal claim that spin can never be measured.
- Generic normalization is fitted with the declared incoming fraction; only the named fixed benchmark predicts its normalization in the registered approximation. Exothermic fits assume an available heavy population and do not establish its cosmological survival.
- The finite-energy partial-wave test is necessary and performed at the implementation's declared energies; it is not a full S-matrix/UV certificate. Contact/species/dimension constraints are checked by the native schemas.
- Data remain the latest frozen LZ approximate recast with measured EC/selection inputs, tagged neutron constraints and the atmospheric template. Missing official response/background information is not repaired by this search. Fermi/CMS/high-energy constraints were not silently assigned to nucleon-only amplitudes.
- No toys or policy-specific look-elsewhere calibration; no global significance or discovery claim; no confidence regions or global-optimizer certificate.

Failed DE points (including repeated attempts at a previously failing card):

- 13: No accepted leading signal; not a physical exclusion
- 12: Scalar partial-wave quadrature/reconstruction/inverse channel unresolved
- 7: Unresolved partial waves
- 4: No accepted leading signal; closed support or exact cancellation
- 1: Profile did not converge after three budgeted starts
- 1: Vector partial-wave convergence/inverse failed: 1.756658731445075e-14, 1.5747209570505618e-16, 0.0002855939650529206
- 1: Vector partial-wave convergence/inverse failed: 1.7831998225000045e-14, 2.1941752333034708e-16, 3.3798505211217593e-07
- 1: Vector partial-wave convergence/inverse failed: 1.7396850219519545e-14, 2.050623995848882e-16, 6.517752311866024e-05

Failures were not converted to physical exclusion or a fake likelihood. In particular, scalar light-pole round 8 produced no scorable candidate. The scalar exception does not identify which of quadrature/reconstruction/inverse-channel checks failed; vector failures include explicit reconstruction residuals. These evaluator limits should be investigated separately without modifying this frozen run.

## Complete 60-round record

| Spin | Round | Structures | q | Reward | m (GeV) | delta (keV) | Scored/DE |
|---|---:|---|---:|---:|---:|---:|---:|
| 0 | 1 | A | 8.415254 | 8.165254 | 870.3122 | 350.00000 | 12/12 |
| 0 | 2 | S | 7.697958 | 7.447958 | 1016.0920 | 365.72207 | 10/12 |
| 0 | 3 | P | 6.615575 | 6.365575 | 855.4843 | 0.00000 | 12/12 |
| 0 | 4 | P | 7.314874 | 7.064874 | 2501.2059 | -383.85340 | 12/12 |
| 0 | 5 | DV | 8.229993 | 7.979993 | 1045.1785 | 348.31221 | 12/12 |
| 0 | 6 | A+P | 8.280898 | 7.930898 | 1300.0000 | 360.00000 | 12/12 |
| 0 | 7 | V | 7.116978 | 6.866978 | 1499.8165 | 354.83729 | 12/12 |
| 0 | 8 | scalar_t | unscored | null | — | — | 0/12 |
| 0 | 9 | scalar_pair_loop_t | 7.711007 | 7.361007 | 1300.0000 | 370.90699 | 12/12 |
| 0 | 10 | P+S | 3.569521 | 3.169521 | 645.1238 | 0.00000 | 12/12 |
| 0 | 11 | A | 8.415254 | 8.115254 | 870.3122 | 350.00000 | 10/12 |
| 0 | 12 | A | 8.415254 | 8.115254 | 870.3122 | 350.00000 | 12/12 |
| 0 | 13 | A+DV | 8.415254 | 8.065254 | 870.3122 | 350.00000 | 12/12 |
| 0 | 14 | P | 8.573615 | 8.273615 | 1300.0000 | 360.60583 | 12/12 |
| 0 | 15 | P | 8.761012 | 8.461012 | 1300.0000 | 362.31151 | 12/12 |
| 0 | 16 | P | 8.761012 | 8.461012 | 1300.0000 | 362.31151 | 12/12 |
| 0 | 17 | P | 8.804280 | 8.504280 | 1300.0000 | 362.57461 | 12/12 |
| 0 | 18 | P | 2.483950 | 2.183950 | 4174.6592 | -350.72332 | 12/12 |
| 0 | 19 | P | 8.852693 | 8.527693 | 1244.7493 | 362.81027 | 12/12 |
| 0 | 20 | P | 8.853155 | 8.528155 | 1244.7493 | 362.79825 | 12/12 |
| 1/2 | 1 | A14+TT+VA | 8.618191 | 7.918191 | 1296.5185 | 362.15143 | 11/12 |
| 1/2 | 2 | SS | 7.667071 | 7.417071 | 1619.5234 | 373.76724 | 12/12 |
| 1/2 | 3 | SP | 6.703967 | 6.453967 | 1385.5258 | 0.00000 | 12/12 |
| 1/2 | 4 | SP | 7.337874 | 7.087874 | 2772.0615 | -377.15447 | 12/12 |
| 1/2 | 5 | PP | 8.254833 | 8.004833 | 1300.0000 | 360.00000 | 10/12 |
| 1/2 | 6 | AA+AV | 8.255058 | 7.905058 | 1300.0000 | 358.71917 | 12/12 |
| 1/2 | 7 | A14 | 8.618181 | 8.368181 | 1296.5185 | 362.15143 | 11/12 |
| 1/2 | 8 | scalar | 8.251954 | 7.901954 | 1300.0000 | 357.25552 | 5/12 |
| 1/2 | 9 | scalar_pair_self_energy | 7.666727 | 7.316727 | 1300.0000 | 369.89773 | 12/12 |
| 1/2 | 10 | vector | 5.509820 | 5.209820 | 1194.4416 | 351.96852 | 12/12 |
| 1/2 | 11 | A14 | 8.618181 | 8.368181 | 1296.5185 | 362.15143 | 12/12 |
| 1/2 | 12 | A14 | 8.623874 | 8.373874 | 1296.5185 | 362.42127 | 12/12 |
| 1/2 | 13 | A14+TT | 8.624661 | 8.299661 | 1296.5185 | 362.19193 | 12/12 |
| 1/2 | 14 | PS | 7.386739 | 7.086739 | 1300.0000 | 365.77728 | 12/12 |
| 1/2 | 15 | PS | 1.883393 | 1.583393 | 1532.2138 | 0.00000 | 12/12 |
| 1/2 | 16 | SP | 8.804280 | 8.504280 | 1300.0000 | 362.57461 | 12/12 |
| 1/2 | 17 | SP | 8.804280 | 8.504280 | 1300.0000 | 362.57461 | 12/12 |
| 1/2 | 18 | vector | 6.547737 | 6.247737 | 1294.0839 | 356.50449 | 12/12 |
| 1/2 | 19 | SP | 8.806023 | 8.481023 | 1300.0000 | 362.59733 | 12/12 |
| 1/2 | 20 | SP | 8.852693 | 8.527693 | 1244.7493 | 362.81027 | 12/12 |
| 1 | 1 | epsilon(P,k,l) | 8.618181 | 8.418181 | 1296.5185 | 362.15143 | 11/12 |
| 1 | 2 | I*S | 7.712442 | 7.462442 | 1939.9690 | 377.14502 | 12/12 |
| 1 | 3 | I*P | 6.688828 | 6.438828 | 4540.8806 | 0.00000 | 12/12 |
| 1 | 4 | I*P | 7.143662 | 6.893662 | 3562.3578 | -315.91534 | 12/12 |
| 1 | 5 | R*P | 8.254833 | 8.004833 | 1300.0000 | 360.00000 | 8/12 |
| 1 | 6 | JA*S+R*P | 8.239504 | 7.889504 | 1300.0000 | 360.00000 | 8/12 |
| 1 | 7 | Q*P | 8.241557 | 7.991557 | 1071.1655 | 353.74935 | 11/12 |
| 1 | 8 | scalar_t | 8.245580 | 7.895580 | 1300.0000 | 362.00000 | 9/12 |
| 1 | 9 | scalar_pair_loop_t | 7.442264 | 7.092264 | 1300.0000 | 373.32842 | 12/12 |
| 1 | 10 | I*P+I*S | 3.902295 | 3.502295 | 1166.5163 | 0.00000 | 12/12 |
| 1 | 11 | epsilon(P,k,l) | 8.618181 | 8.368181 | 1296.5185 | 362.15143 | 12/12 |
| 1 | 12 | epsilon(P,k,l) | 8.624513 | 8.374513 | 1296.5185 | 362.28607 | 12/12 |
| 1 | 13 | epsilon(P,k,l)+Q*A | 8.624554 | 8.299554 | 1296.5185 | 362.24458 | 12/12 |
| 1 | 14 | R*S | 8.522586 | 8.272586 | 1301.1139 | 363.92308 | 12/12 |
| 1 | 15 | epsilon(P,k,l) | 8.618292 | 8.368292 | 1291.5292 | 361.90762 | 12/12 |
| 1 | 16 | I*P | 8.789469 | 8.489469 | 1300.0000 | 362.55739 | 12/12 |
| 1 | 17 | I*P | 8.806023 | 8.506023 | 1300.0000 | 362.59733 | 12/12 |
| 1 | 18 | I*P | 3.075410 | 2.750410 | 947.8165 | -382.71521 | 12/12 |
| 1 | 19 | I*P | 8.849285 | 8.524285 | 1215.0841 | 361.70608 | 12/12 |
| 1 | 20 | I*P | 8.853574 | 8.528574 | 1244.7493 | 362.77746 | 12/12 |

The JSON record preserves complete native amplitude cards, coefficient expressions, DE bounds, rationales and failure records. The last row of a spin is not automatically its winner.

## Verification and reproducibility

- Pre-scan validation: 1033 tests passed; physics source unchanged throughout the campaign.
- Audit checks all 60 proposals against their exact previous-memory hash, config and native schema; checks best parameter reconstruction, common input/source contracts, profile convergence and fitted partial-wave bounds for all scored physics records.
- 60 assistant-file provider calls; 0 mock calls; 0 external API calls; 0 toys. Journal work completed without unknown interrupted reservations. Individual physics/profile failures remain visible above.
- Completed-graph resume was checked separately for all three spins: identical counters and memory, with no additional provider, DE or physics work; see `delivery/resume_check.json`.
- Source hash: `85040f3f1bab15be60da7f009d45df4d6128e8a16687bebd160390ed567ef162`.
- Dataset hash: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background hash: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.

- [Audit and exact counters](/Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/assistant60_20261018/delivery/audit.json)
- [All 60 rounds and rationales](/Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/assistant60_20261018/delivery/all_rounds.json)
- [Best amplitudes and full physics audit](/Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/assistant60_20261018/delivery/best_candidates.json)
- [Declared protocol](/Users/sunwenrong/Desktop/AI WIMP/dm_discovery/docs/ASSISTANT_60_ROUND_GOALS_20261018.md)

A completed graph can be reopened without spending more calls, for example:

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery unified-agent --config configs/assistant60_s0_20261018.json --output benchmarks/assistant60_20261018/s0 --resume
```

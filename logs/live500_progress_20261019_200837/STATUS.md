# Live search inspection — 2026-10-19 20:08 UTC

Read-only cluster inspection; no campaign or physics changes.

- Slurm job 7601761: RUNNING on node1838, elapsed 04:10:08 at 20:08:37 UTC.
- Completed rounds: 26/500; scored proposals: 21.
- Round 27 response received and validated; evaluation in progress. It proposes another spin-1/2 neutron quartic refinement.
- The saved summary's `paused` status is a round-boundary checkpoint, not a stopped Slurm allocation.
- Completed-round accounting: 26 real API responses, 0 provider failures, 0 mock calls; 872 DE evaluations, 859 physics reservations, 842 profile starts. All work in that checkpoint is accounted for.
- Whole-proposal outcomes: 21 scored, 3 native validation rejections, 1 entirely numerically unresolved, 1 unsupported matching.
- Point outcomes: 838 scored, 17 numerically unresolved, 17 unsupported.

## Best retained candidate

- Round 26: `r26_neutron_quartic_bounded_tail`.
- Spin 1/2 Dirac, neutron-only SS contact, endothermic transition.
- Mass 5000.0 GeV; held fixed in round 26, not reoptimized there. The 5 TeV value was inherited from earlier upper-bound fits; no mass measurement is established.
- Splitting 123.464929411641 keV.
- q=6.682117899177; reward=6.357117899177; selected science signal count=4.864040990416.
- M_n = C_fit P(x) (ubar_chi2 u_chi1)(ubar_n u_n), M_p=0; x=-t/(0.25 GeV)^2.
- P(x) = 1 + 0.011111749286504498 x + 4.085079750437873 x^2 - 5.204633393643182 x^3 - 7.877731685557828 x^4.
- C_fit = 2.15387693325046e-08 GeV^-2; conditional incoming mass fraction 1; common amplitude normalization profiled.
- Round 26 DE coordinates: delta in [119,134] keV, quadratic coefficient in [2,6], quartic coefficient in [-11,-4]. Other card values fixed during this round. DE_converged=false under the finite four-generation budget; a valid retained point is not a global optimum certificate.
- Tested hard unitarity gate passed: fitted norm 0.270185797747 < 0.5. No continuous-energy/all-channel certificate. Profile count ceiling 16.657591267378 is inactive.

## Interpretation and search coverage

All 23 proposals reaching evaluation selected the fermion family; all 21 scored candidates are spin 1/2. The three validation failures did not yield fitted hypotheses. There is no executed cross-spin ranking. Rounds 13–27 concentrate on variants of the same neutron SS quartic structure. Feedback is being used, but the current exploration is narrow; no search-policy change was made during this inspection.

The best q rose from 5.604460 at round 11 to 6.216544 at round 13 and 6.682118 at round 26. q is a conditional likelihood improvement, not a discovery significance. Background and data remain frozen.

## Provenance

- evaluator: deterministic-evaluator-0.21.1
- source_hash: 2384c3f19833df26231d4acb18b2fed4d03fd977f439bba700d778d5194bb5df
- dataset_hash: 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e
- background_hash: bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d
- inference_tier: approximate_recast
- global_pvalue: null
- Existing evidence copied intact: summary.json, graph_trace.jsonl, slurm-7601761.out.

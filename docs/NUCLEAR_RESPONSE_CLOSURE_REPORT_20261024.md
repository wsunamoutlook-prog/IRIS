# O3/O12/O15 nuclear-response integration — 2026-10-24

## Outcome

The validated part is connected to the active unified/contact evaluator, including
the reconstruction path used by parallel DE workers. This is **partial closure**,
not complete natural-xenon coverage. The nuclear-response formulas already
existed; the missing work was their consistent integration and capability feedback.

| Item | Before this task | Result of this task | Remaining restriction |
|---|---|---|---|
| O3 | Complete response available separately; active hybrid search rejected it | Connected Phi-double-prime, transverse/velocity contributions and M–Phi interference; independent checks and a full amplitude-to-likelihood control pass | Open Xe124/126 with nonzero required Phi currents remain unscored |
| O12 | Same integration gap | Connected correlated response and interference; independent checks and a full forward control pass | Same isotope restriction; existing matching gates still apply |
| O15 | Complete standard response available separately | Response and O12/O15/O11 interference checked independently and available when validated matching supplies the currents | No new independently validated relativistic O15 forward control in the existing finite contact catalogue was established in this task |
| Spin 0, 1/2, 1 | Separate existing matched-current paths | One consistent response dispatch for their already-supported currents; fixed controls for all three spins | This adds neither arbitrary relativistic matching nor new high-order nuclear currents |
| Agent feedback | Generic unsupported errors could obscure missing responses | Typed missing-response witnesses, separate capability queue, null physical score, persistence through mock feedback/resume | Prompt instructions are not a guarantee about an LLM's reasoning |
| Running cluster jobs | Archived previous evaluator | Unchanged | They do not acquire this update automatically |

## Frozen inputs and versioning

- Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
- Evaluator: `deterministic-evaluator-0.25.0` → `deterministic-evaluator-0.26.0`.
- Benchmark source/test fingerprint: `5289c7d7e8f22c3d38d3d25cd1b1706ad5f021f0c627831792f22c53bb0f300f`.
- Final source/test fingerprint: `90e9219e1d8701a8b4cb26d6d6bb6c8a6ddd917b9114c6eff646d743d5fd2d47`.
- Nuclear-bank manifest: `6155f944e43792c236c60ac2474382b652d774369b686b1486deddde82f1b0a7`.
- Nuclear-bank NPZ: `93e084c1fe4a40346eda0469c8da20b029c4e4ec06c92ac9fbce71d7d9e8f65b`.

The fixed-control comparison checks equality of dataset, event, background,
detector-kernel and auxiliary/template hashes. No observations, background
constraints, halo parameters, matching rules or unitarity criteria were adjusted.
The nuclear model is intentionally changed and recorded separately.

`UnifiedConfig.nuclear_response` defaults to `consistent_gcn_contacts`.
`legacy_hybrid` remains an explicit baseline. Nuclear contract hashes enter the
evaluation identity; source/config/data contracts reject incompatible resumes.
Historical results and the pre-edit source/config/test snapshot are preserved in
`benchmarks/nuclear_closure_20261024/baseline/`.
The final fingerprint differs from the benchmark fingerprint only because the
worker-reconstruction regression test was appended afterward. Production code
is identical; reconstructing the earlier source/test fingerprint verifies this
in `final_source_audit.json`. Fingerprints include tests as well as production
code. `task_source_changes.json` records this task's source/test changes relative
to the pre-edit snapshot and verifies that no configuration file changed.

## What was integrated

`src/dm_discovery/search_nuclear.py` uses the existing refined GCN bank for all
eight response channels of Xe128/129/130/131/132/134/136:

`M, Sigma'', Sigma', Phi'', PhiT, Delta, M–Phi'', Delta–Sigma'`.

The five-current contraction in `irreducible_response.py` and the separately
implemented standard NR formula in `complete_nuclear.py` are compared, including
independent proton/neutron coefficients and complex phases. In the standard
convention, the correlated combination `c12 - (q/mN)^2 c15` enters Phi'' and
spin-response terms; M–Phi'' includes the corresponding O11 interference and
O1/O3 interference. These are not evaluated as isolated positive operator rates.

M and its interference use the **same nuclear density** on each covered isotope.
Attaching shell-model M–Phi'' to the former Helm M would mix inconsistent
responses; this was not done. Consequently even old O1-dominated controls change.
No absolute-value, arbitrary clipping or PSD repair conceals a negative result.

The existing spin-1 rank-0/1/2 current compiler is reused, while the scalar and
fermion compilers are translated to the same current representation. Detector
folding stays unchanged. Positive Gauss quadrature includes nuclear-table,
kinematic and detector knots, with relative accepted L1 tolerance `1e-5`.

This run-level policy is explicitly **contacts-only**. A pole/loop candidate
cannot switch itself to another nuclear model by adding an arbitrarily small
exchange. It returns a capability gap; previously supported exchange models
remain reproducible under a separately declared `legacy_hybrid` run. This is an
intentional scope boundary, not general pole/loop integration.

## Missing isotope inputs and safe domain

The inspected [public dmscatter Xe directory](https://github.com/ogorton/dmscatter/tree/master/targets/Xe)
contains GCN/JJ55 density files for seven isotopes, but not Xe124 or Xe126.
The retrieved file inventory is saved as `public_inventory.json`. This is a
statement about the inspected release, not a claim that no calculation could
ever supply the missing densities.

For the two rare J=0 isotopes, spin/Delta/transverse-Phi selection rules are
used only where exact. **Phi'' and M–Phi'' do not vanish merely because J=0.**
The historical Helm M approximation is retained when no missing Phi-driving
current is present. Otherwise the full parameter point is unscored, unless
both exact two-body and retained NR thresholds close that isotope. Its abundance
is never silently discarded, and no interpolation between neighboring isotopes
is treated as measured/validated input.

The gate inspects unsquared currents: underflow of a squared tiny coefficient
cannot masquerade as zero. It conservatively blocks a correlated Phi cancellation
unless an exact cancellation certificate is available; numerical samples alone
are not a proof.

For the tested SHM and incoming mass 1000 GeV, delta=350 keV closes Xe124 but
not Xe126; delta=365 keV closes both while heavier xenon isotopes can contribute.
This enables the demonstrated endothermic controls. It does not solve the
missing-response problem for generic elastic or exothermic Phi-coupled models.
Validated recoil-table range is 1–700 keV; there is no extrapolation certificate.

What is needed for full closure is a traceable Xe124/126 one-body density (or an
equivalent consistently normalized response bank), including M, Phi'' and their
p/n interference with independent checks. High-q nuclear-model uncertainties,
two-body currents and more general intrinsic-velocity matching remain separate
questions. The task does not substitute numerical precision for these inputs.

## Independent physical reference

Sources are the standard response formulation in
[Anand, Fitzpatrick and Haxton](https://arxiv.org/abs/1308.6288), the independent
[five-current formulation](https://arxiv.org/abs/2008.05120), and the original
[dmscatter implementation](https://www.sciencedirect.com/science/article/pii/S0010465522003162).

The benchmark executes the unmodified independent Fortran `reference17` backend
against the published GCN density. It aligns momentum signs, isospin conventions,
nucleon mass and the reference lowered-Maxwellian halo explicitly. This halo
alignment is for the reference test only; the inference halo was not changed.
Real and imaginary coefficient components are evaluated consistently with the
real symmetric unpolarized nuclear-response bilinear.

- Seven isotopes; four off-grid energies: 10.125, 150.125, 248.125, 500.125 keV.
- Eight coefficient cases: O3, O12, O15, both signs of O1/O3, both signs of
  O11/O12/O15, and a complex interference mixture.
- **224 normalized differential-rate comparisons**; maximum relative difference
  **1.4624551714633378e-12**.
- **224 response-matrix interpolation checks**, with all eight channels retained.
- **77 reference executable calls**, including stored inputs, output and hashes.
- Predeclared rate tolerance: relative `2e-4` plus absolute `1e-14`.
  Matrix tolerance: relative `.003` plus absolute `2e-7`. No tolerance was
  relaxed; the worst matrix check consumes about 3.45% of its error allowance.
- Formula regression tests additionally use relative `1e-10`, absolute `1e-18`,
  with explicit phase and cancellation checks.

Evidence is in `benchmarks/nuclear_closure_20261024/independent_reference_final/`.
Normalized-rate agreement tests current/interference implementation; matrix
checks test the stored interpolation. Both share the GCN many-body density.
They are **not** independent many-body or experimental validation, nor a new
absolute normalization certificate. These reference results are `synthetic_test`.

## Fixed-data forward controls

These are fixed amplitude shapes and kinematic parameters, with the existing
signal normalization/background profiling. They are not a DE search or newly
discovered best fits. All experimental results are `approximate_recast`, with
`global_pvalue=null`.

| Fixed control | Legacy hybrid q | Consistent contact q | Interpretation |
|---|---:|---:|---|
| Fermion contact containing O12, m=1000 GeV, delta=365 keV | Unscored: missing response | 8.626693 | Previously blocked forward chain now evaluated |
| Fermion contact containing O3, same m/delta | Unscored: missing response | 8.384117 | Previously blocked forward chain now evaluated |
| Same O3 structure, elastic | Unscored | Unscored: open Xe124 | Missing input, not a physical exclusion |
| Same O12 structure, delta=-100 keV | Unscored | Unscored: open Xe124 | Missing input, not a physical exclusion |
| Fermion SS control | 7.755065 | 7.303621 | Density response changed consistently |
| Scalar S control | 7.711260 | 6.992295 | Same nuclear-model change |
| Vector identity × S control | 7.711260 | 6.992295 | Same nuclear-model change |

The two new fermion cards are saved in `forward_cards.json`: an A–T contraction
with k and two metric pairs (O12 control), and an epsilon V–A contraction with
l,q (O3 control). Full coefficients, matching diagnostics, quadrature, unitarity,
population and profile evidence are preserved in the fixed-forward ledgers.
These are **not** an assertion that the relativistic amplitudes contain only
one NR operator. The O15 response tests do not establish a complete relativistic
O15 matching/likelihood example.

All 14 old/new evaluations are saved in
`benchmarks/nuclear_closure_20261024/fixed_forward_final/`. Their score difference
must not be attributed to better AI proposals. Old cluster rankings are not
combined with these scores.

## Failure feedback and tests

`MissingNuclearResponse` carries a machine-readable witness, e.g. the isotope,
response, current labels, energy interval and bank hash. Its classification is
`unsupported_physics / missing_nuclear_response / capability_gap`, with
`physical_exclusion=false`, `preference_update=none`, and `q=reward=null`.
Resolved unitarity failures retain `physical_rejection`; numerical response or
profile failures retain `numerical_unresolved`.

The unified LangGraph context and Claude contact context get a separate
capability queue and explicit feedback rule. The bounded failure summary reserves
space for a missing-response witness. Adaptive policies continue to learn scored
finite rewards only; missing inputs are not assigned a bad physical score.

A real three-round LangGraph mock exercises missing response → physical gate
failure → scored point, including a checkpoint/restart. It confirms the missing
input survives into later context. This is a synthetic feedback test, with three
mock calls and **zero real API calls**. The shared-array worker reconstruction is
also checked for exactly equal contact weights and identical missing-input gates.

- Repository validation command: **1560 passed, 0 failed, 0 skipped** in
  832.07 seconds. Logs are preserved under `full_validation/`.
- Initial affected-module regression: **248 passed** in 39.44 seconds.
- Final nuclear/feedback/worker regression: **44 passed** in 6.23 seconds.
- Final frozen-source affected-module regression: **252 passed** in 41.30
  seconds (`final_focused.xml` and `final_focused_console.txt`).
- The full-suite run collected 40 new nuclear tests before the last guard/test
  additions. Its terminal source hash is computed by the validation CLI at the
  end of the run, not an immutable snapshot of every module at import time.
  The added unsquared-current guard and four additional tests were therefore
  checked separately on the frozen final source, including the final affected-
  module rerun. Test counts overlap and must not be added as independent tests.
- The 14 fixed-control statuses and q values were reproduced exactly on repeat.
  Source/test/doc whitespace checks and Python parsing of the changed files pass.

## Reproduction commands

Run from the project root with a new output directory:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/nuclear_closure_reference_20261024.py --output benchmarks/nuclear_closure_reference_repeat
.venv/bin/python benchmarks/nuclear_closure_forward_20261024.py --output benchmarks/nuclear_closure_forward_repeat
```

No paid provider call, large DE search, cluster modification, deployment, or
GitHub push was performed for this task.

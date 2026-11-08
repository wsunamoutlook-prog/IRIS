# Explicit SM process implementation

Status: local implementation, full regression and fixed physical controls
passed on 2026-11-03. This is not complete SM coverage or an executed search
campaign. No cluster job, paid API call or automatic monitoring was started.

The opt-in A/C entry points now accept `kind: sm_process`, with a typed process
card and `amplitude: null` (the latter field contains DM proposals only).
Both arms can propose an incident neutron energy mixture or the fixed
atmospheric neutrino vector-charge process. The neutron energy and incoming
mixture weights are explicit agent choices. A process proposal consumes one
parameter attempt, including a repeated cached card; it is not a 400-point DE
or 750-point LLM process search. Existing DM allocations and exploration rules
are preserved. No live cluster deployment, paid calls or monitoring were added.

## Implemented and missing physics

| Process | Microscopic calculation | LZ evaluation |
|---|---|---|
| Neutron + natural Xe -> neutron + Xe | Invariant spin-averaged squared amplitude from nine ENDF/B-VIII.0 elastic cross sections and CM angular distributions; exact two-body endpoint | Conditional NR response, 0.5--20 MeV arrival energies, 1--700 keV recoil window; joint science/veto/control likelihood |
| Neutrino + Xe -> neutrino + Xe | Explicit left-chiral weak-current amplitude; independently verified analytic contraction; Helm vector charge | Fixed archived atmospheric flux and inherited constrained count; same NR response and joint likelihood |
| Gamma + free electron -> gamma + electron | Tree QED Compton squared amplitude and differential cross section | Unscored: source, atomic/material transport and selected ER/veto response are missing |
| Neutrino + free electron -> neutrino + electron | Flavor/antiparticle-resolved low-energy weak squared amplitude | Unscored: source/atomic and selected ER/veto inputs are missing |

The neutron data determine an unpolarized squared amplitude, not its complex
phase or all helicity amplitudes. No artificial neutron mediator, phase,
partial-wave unitarity certificate, halo velocity distribution or extra Helm
factor is introduced. A radiogenic or cosmogenic source interpretation still
requires production, transport, multiplicity and energy-dependent tagging.
The retained weak nuclear channel omits axial, inelastic and secondary-neutron
production. Free-electron kernels do not include atomic or radiative corrections.

An executable process replaces its existing neutron or atmospheric component;
DM strength is fixed to zero for this branch. All other backgrounds, observation
counts, covariance, thresholds and frozen response arrays are preserved.
This branch is SM-only plus the remaining backgrounds, not a new DM+SM joint
source scan. No cross-species amplitude interference is appropriate.

Process results report the five sample Poisson contributions, auxiliary NLL,
component expectations, fit parameters and hashes separately. `q` and `reward`
are null: the old statistic measures a DM increment against its own H0 and
cannot be repurposed as a calibrated ranking of these different hypotheses.
All real fits retain `approximate_recast`, `global_pvalue=null`; missing inputs
and numerical failures never imply physical exclusion.

## Validation evidence

- The complete current-source validation passed **1967/1967 tests**, with zero
  failures, zero skips, complete collection coverage and unchanged source hash.
  It ran 1591 parallel tests and 376 serial/internal-pool tests in 1589.58 seconds.
- The 48 added focused tests also passed separately, including direct spinor/analytic weak-current
  agreement, independent neutron total-cross-section integrals, the Thomson
  limit, flavor-resolved weak integrals, real archived flux and selected recoil
  integrals, fixed observations/auxiliaries, analytic likelihood derivatives,
  actual A/C wire schemas, process routing, cached-point accounting and resume.
  These 48 are included in the 1967 total, not additional unique tests.
- Current-source matching and pole controls passed: 221 finite matching controls
  passed and 100 retained their explicit unsupported status; the pole checks
  included 108 Born points and 648 nuclear-response comparisons. No physical
  threshold was changed.
- Three fixed DM forward controls, one for each spin, passed comparison with the
  evaluator 0.29.0 reference. The frozen experiment contract hash is identical;
  numerical likelihood, event-count and partial-wave comparisons retained the
  preexisting tolerance.
- Three real-input SM profiles converged with DM strength fixed to zero and the
  original KKT tolerance of `5e-5`. Independent reconstruction from all five
  sample Poisson terms plus the auxiliary term agreed to at most `2.28e-13`.
  The observed counts remain science 1710, prompt 66, delayed 55, AC_UDT 3 and
  MSSI_disjoint 25. Each component's expected count is saved per sample.
- Gamma-electron and neutrino-electron process cards correctly returned
  `not_evaluable` with their missing-input explanations. One repeated neutron
  card consumed a parameter attempt but reused its physical/profile result.
  The SM control ledger contains six point attempts, five physics entries
  (including two blocked channels), three actual profiles and zero provider calls.
- Initial full validation encountered the sandbox's prohibition on Python
  multiprocessing IPC socket binding: 1945 passed and 22 failed. The same failing
  A/C comparison test passed outside the sandbox (one test, 12.42 seconds), then
  the entire suite passed there without source or tolerance changes. Both full
  receipts and failure evidence are retained; no tests were skipped.

The fixed process profiles below are implementation controls, not optimized
SM hypotheses or a calibrated ranking. All have `q=null`, `reward=null` and
`global_pvalue=null`.

| Fixed process card | Total NLL | Auxiliary NLL | Final KKT residual |
|---|---:|---:|---:|
| Neutron arrival energy 10 MeV | 591.0484929466 | 2.7317541319 | 1.21783e-5 |
| Neutron energies 8/14 MeV, incoming weights 0.3/0.7 | 591.0412080488 | 2.7030464225 | 3.01177e-5 |
| Fixed atmospheric neutrino vector-charge process | 590.6686059446 | 2.6929566026 | 4.01391e-5 |

Artifacts are under `benchmarks/SM_processes_20261103/`. `acceptance.json`
binds the receipts and implementation files by SHA-256; `sm_profiles/case_*.json`
contains fit parameters, sample/component diagnostics and kernel audits.
Earlier evaluator 0.29.0 receipts are comparison references, not evidence that
this version passed. Current identifiers:

- Evaluator: `deterministic-evaluator-0.30.0`.
- Source: `9345031b6ca4f1421173c5f38c0c9ad865a03951266cb0aca4ce9c1d5a68eb27`.
- Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Frozen DM experiment contract: `7f11b13224cc5bf3ecaf10aefcf061907175d12c866d30bd46cc19b5afaab792`.

This acceptance does not establish live-provider acceptance, an equal-budget
SM parameter search, a global optimum, full source/transport modeling or an
official LZ reproduction. Those limitations remain explicit in every relevant
process result.

Primary physics references: [CEvNS nuclear responses](https://arxiv.org/abs/2007.08529),
[ENDF/B-VIII.0](https://www.nndc.bnl.gov/endf-b8.0/download.html),
[elastic neutrino-electron theory](https://arxiv.org/abs/1907.03379), and
[Geant4 Compton reference](https://geant4.web.cern.ch/documentation/dev/prm_html/PhysicsReferenceManual/electromagnetic/gamma_incident/compton/compton.html).

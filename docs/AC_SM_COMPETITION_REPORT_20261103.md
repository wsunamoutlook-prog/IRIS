# A/C SM and detector-background competition

Status: **passed**. Implementation, complete validation, matching/pole checks,
original fixed-forward checks, real-input SM profiles and two-worker scoring
all passed. No paid API, cluster job or automatic monitor was started.

## Behavior

Both `cluster.a_agent_structure.run` and `cluster.c_agent_structure.run` now
accept `sm_competition=True`. The default remains false so historical campaigns
are not silently reinterpreted. Enabling this is a new, source-bound protocol
and cannot resume an older campaign under a changed contract.

An agent selects one of three proposal types:

1. `background_only`: profile the declared shared background; no dummy DM card.
2. `dm_plus_background`: choose a DM amplitude and fit it against the *same*
   background hypothesis used by H0.
3. `research_only`: retain a mechanism and its missing inputs without assigning
   q, reward or physical exclusion.

The shared registry names neutrons, neutrinos, ordinary ER, EC/DEC, MSSI and
accidental coincidences. These components already coexist in the experiment
likelihood. A focus label is explanatory metadata, not another copy of a source
and not permission to remove other backgrounds.

| Executable scenario | Interpretation |
| --- | --- |
| `reference` | Existing tagged-neutron, constrained-atmospheric, measured-EC conditional recast |
| `ec_selection_split` | Separate low/high EC survival: uncalibrated selection stress |
| `atmospheric_free_bands` | Four free atmospheric spectral bands: permissive flux stress |
| `joint_SM` | Both preceding freedoms together: permissive stress |
| `mssi_transfer_half` | Fixed science/veto transfer factor 0.5, independent control unchanged |
| `mssi_transfer_double` | Fixed science/veto transfer factor 2, independent control unchanged |

These stress variants are **not measured uncertainty distributions**. No
arbitrary tail, flux, spectrum or prior can be created from model prose.
Source-specific neutron transport, high-shell light/charge correlations, new
AC shapes and calibrated MSSI transfer covariance remain declared input gaps.

## Statistics and accounting

- `q = 2*(NLL_H0_same_background - NLL_H1_same_background)`; existing DM
  complexity reward is preserved. q and reward are stored on the same candidate.
- Background-only q=reward=0 denotes zero added DM. It is not a goodness-of-fit
  score or a claim that all backgrounds explain the observations equally well.
- Science/control Poisson contributions and auxiliary contributions are
  reconstructed independently. Cross-scenario NLL differences are descriptive;
  constraints and normalization can differ. No raw-NLL/evidence/probability rank
  is supplied across scenarios.
- Summary and context champions are conditional on background. Cross-background
  parameter comparisons are marked inconclusive, not credited to a DM change.
- A retains 400 attempts of DE inside the agent-selected structure. C retains
  750 explicit unique agent points plus 250 exploration points, without refill.
  Both retain three spins, the 54-category startup and at least 25% structural
  exploration. Background rounds cannot consume the DM exploration clock.
- Background/research rounds consume their proposal slot and zero DM points.
  H0 fits consume bounded profile work, recorded in the same durable journal.
  Failures do not refund calls, create replacement points or erase history.
- Physics-cache identities include the scenario-bound background/constraint
  contract; evaluator version is `deterministic-evaluator-0.29.0`.
- Observations, detector arrays, amplitude registries, matching/unitarity gates
  and profile tolerances are unchanged. The five disjoint samples retain
  1710/66/55/3/25 observations. Inference remains `approximate_recast` and
  `global_pvalue=null`.

## Validation evidence

Evidence is in `benchmarks/AC_SM_20261103/`. All failed attempts are retained.

- `full_validation_receipt.json`: **1919 passed, 0 failed, 0 skipped**; complete
  collected/executed coverage, unchanged source. The parallel phase ran 1591
  tests; the serial phase for internally parallel tests ran 328.
  Final source: `6f34553ced02d9d996f433f49a3de2d12e68bb4e09b58fabcaf885d5e12b54e7`.
- `focused_final.xml`: 126 passed, including A/C actual outbound envelopes with
  fake provider responses, exact long-history diagnostic decoding, no-refill C,
  charged failure/resume, the six real-input likelihoods and gradient checks.
- `cache_guard_fixed.xml`: 2 passed. A legacy lightweight test object has no
  optional scenario field; old calls retain their original route, while an
  explicit scenario still requires its matching evaluator.
- First full run hit the sandbox's local Unix-socket restriction. It was
  independently reproduced; full validation was restarted with normal local
  IPC permissions. No test was skipped to bypass it.
- The next full run exposed the legacy-object issue above. It was stopped for
  repair; `cache_guard_failure.xml` retains the failure. The final full suite is
  a fresh run, not a sum of partial runs.
- `final_inventory/`: every declared entry and inverse relation checked in
  three branches, 221 finite matching passes and 100 explicitly unsupported
  controls. This is finite coverage, not a completeness certificate.
- `final_poles/`: 108 independent Born matrix checks and 648 nuclear-response
  comparisons pass, including all three spins and light/heavy mediator controls.
- `fixed_forward/`: three real-input scalar-density controls, one per spin,
  passed with independent q-bin/auxiliary reconstruction. These are fixed
  numerical checks, not a parameter search.
- `sm_profiles/`: all six H0 fits converged; ten fixed DM points passed. The
  three reference points reproduce the original entry; five inelastic fermion
  controls exercise the alternative scenarios; two new inelastic vector points
  were evaluated by two real worker processes. All ten use the scenario-matched
  H0 hash, and each q reconstructs from bin and auxiliary contributions.
  Sixteen new profile reservations completed. Workers reused the coordinator's
  H0 cache without independently refitting it. Full journal/result hashes were
  reloaded and all reservations were closed.
- `acceptance.json` verifies matching source hashes across all final receipts
  and records their file hashes and observed numerical differences.

The 126 focused tests overlap the full suite; counts must not be added as if
they were disjoint. Offline transport tests do not establish live-provider
acceptance or scientific search quality. Extra background freedoms remain
conditional stress tests, and no global significance has been calibrated.

## Entry points

The existing A/C callers select the new protocol explicitly:

```python
from cluster import a_agent_structure as A, c_agent_structure as C

# Both use the same SM registry. Calls shown are configuration examples only.
a_config = A.config(rounds=100, workers=8, sm_competition=True)
c_config = C.config(rounds=100, workers=8, sm_competition=True)
# Pass sm_competition=True to the corresponding run(...), with a new output
# directory and current-source matching/pole certificates for physical runs.
```

Existing cluster jobs and historical A/C results have not been changed. This
implementation and its bounded tests do not authorize another paid campaign.

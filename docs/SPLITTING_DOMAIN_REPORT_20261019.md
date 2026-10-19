# Splitting coordinates: implementation and bounded checks

The accepted finite candidate envelope is now -200 MeV <= delta <= +1 MeV
for native spin 0, 1/2 and 1 cards. Delta is outgoing minus incoming rest
mass. Incoming mass remains 1..100000 GeV with log10 optimization. No data,
background, halo, likelihood, amplitude grammar or rate formula was changed.
The cluster run remains paused and no paid API request was made.

## Implemented policy

* Exact-zero controls are separate and omit the splitting coordinate.
* Endothermic DE optimizes a fraction in [0,1] within the declared keV interval,
  intersected with the exact Xe halo threshold at each trial mass. This works
  regardless of coordinate ordering. With the frozen halo the upper threshold
  is 3.324 keV at 1 GeV and 423.48 keV at 100000 GeV; +1 MeV is a candidate
  envelope, not reachable endothermic phase space under that halo.
* Exothermic DE optimizes asinh(delta / 1 keV). This is linear near zero and
  logarithmic far away, with no positive minimum splitting. Zero can be a bound
  but is not silently evaluated as a nonzero transition. No likelihood Jacobian,
  Bayesian prior, equal branch quota or completeness claim is introduced.
* The new unified proposal boundary requires these transforms. Explicit
  historical linear cards remain readable. Physical JSON bounds remain in keV.
* Exact lab recoil support is checked before matching/fitting. Unsupported
  true-recoil support or failure of the declared conservative NR screens
  produces no q/reward and a reason in agent memory, not physical exclusion.

The NR screens are |delta|/min(m_a,m_b)<=1e-3 and a conservative final-speed
bound <=0.1c. These thresholds are implementation choices, not truncation-error
certificates. Existing matching, nuclear, population and unitarity gates remain
mandatory. Low-mass, large exothermic splittings require further relativistic
matching/response work. The registered Higgsino lifetime remains restricted to
500..5000 GeV and 0<|delta|<=400 keV. Outside-window detector migration is still
not provided. Widening a schema must not silently extrapolate these components.

## Verification and evidence

Results under `logs/splitting_domain_20261019/`:

| Check | Result | Evidence |
|---|---|---|
| Coordinates, bounds, exact kinematics, existing mass/agent regression | 138 passed | `focused_tests_2.log` |
| Hard-gate/failure/normalization/feedback regression | 9 passed | `gate_regression.log` |
| Six-round offline mixed-spin transition graph | Complete; pause/resume memory and counters equal uninterrupted execution | `tests/test_splitting_domain.py::test_mixed_spin_transition_mock_feedback_and_resume`; mathematical fixture, not data fits |
| Exact endothermic thresholds vs independent 55-digit invariant arithmetic | Maximum relative difference 1.343e-16, declared tolerance 2e-15 | `exact_threshold_reference.json` |
| Independent recoil endpoint quadratic, speed-support union and zero-speed release | Passed for declared finite cases | `tests/test_splitting_domain.py` |
| Full amplitude matching, finite-energy unitarity and frozen forward response outside the old splitting box | 6/6 passed | `fixed_controls/case_01.json` through `case_06.json` |
| Frozen experimental inputs | All six pinned hashes unchanged | `fixed_controls/contract.json`, `frozen_inputs` |
| Existing open note compilation | Success with desktop built-in compiler | `note_compile.json` |

The six physical controls use an S nucleon current (SS for spin 1/2; identity
polarization tensor for spin 1) at (m_a,delta)=(50 GeV,-850 keV) and
(100000 GeV,+420 keV), separately for each spin. They establish only those
finite amplitude/forward controls. They do not validate every F, every split,
the full enlarged box, or experimental inference. There were zero likelihood
fits, zero paid API calls and no new best candidate or calibrated significance.
The first focused-test invocation had one fixture-key assertion error; the
corrected test checks the existing `failures` memory field. Its log is retained.

Evaluator: `deterministic-evaluator-0.21.3`; proposal grammar:
`unified-amplitude-proposal-7`. Source hash:
`08fa1d11c0526df8ff2ab34c334bbf1914a623ba97d38c2605f91c6c241e4a8f`.
Frozen dataset hash:
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Fixed controls are `synthetic_test`; the experimental bank remains
`approximate_recast`, `global_pvalue=null`.

## Scope and next execution

The existing open `docs/AImplitude_Technical_Note_20261016/main.tex` now records
the policy, exact threshold and recoil equations, and the limits of scoring.
Relevant source: `splitting_domain.py`, `unified_schema.py`,
`unified_provider.py`, `unified_evaluator.py`, and the three native card schemas.
Before-edit versions are preserved under the evidence folder's `before/`.
Source/evaluator/grammar/per-physics keys prevent silent reuse of old results.

No blanket full-suite validation was run for this bounded change. Before any
newly authorized experimental campaign, current-source validation remains
mandatory; the existing runner enforces it. Old checkpoint results are not
silently migrated to this domain. No cluster deployment or GitHub push occurred.

Focused repeat command from the project root:

```sh
.venv/bin/python -m pytest -q tests/test_splitting_domain.py tests/test_mass_domain_log.py tests/test_unified_agent.py
```

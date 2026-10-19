# Mass-domain/log-search update, 2026-10-19

## Implemented local policy

All current native incoming-DM cards (ScalarSpace, FCandidate/FermionSpace,
VectorSpace) accept 1--100000 GeV. New unified proposals must optimize mass
using x_m = log10(m_a / GeV), with the full coordinate interval [0,5] or an
explicit smaller interval. Fixed-mass controls remain allowed.

The evaluator contract is 0.21.2; unified proposal grammar is version 6.
`mass_domain.py` supplies one shared domain. The provider receives both native
schemas and a machine-readable mass policy. Default generic mock proposals
use the full log interval; registered Higgsino lifetime controls keep their
independent old validity interval. Explicit historical linear-coordinate cards
remain readable, but the new proposal parser rejects them for current search.

No F primitives, splitting bounds, halo, likelihood, reward or unitarity
tolerances changed. A log-coordinate round trip now preserves the exact
serialized seed and endpoints, preventing accidental identity changes from
exp(log(x)) roundoff. Nonfinite/out-of-domain log trials are rejected before
exponentiation. No likelihood Jacobian or Bayesian prior is added.

## Preservation and interpretation

The real API/Slurm campaign remains paused at the previously saved 28 rounds.
No remote files, stop markers, Slurm jobs or credentials were accessed or
changed in this update. Zero real API calls; no new experimental fit or ranking.
This local contract cannot resume the old campaign as if nothing changed.

The 100 TeV boundary is a search ceiling, not a universal unitarity mass theorem
or a relic-abundance certificate. The registered Higgsino lifetime remains
500--5000 GeV. Existing response/matching/population gates remain operative.
The response bank still spans 1--700 keV recoil energy. Allowing a 1 GeV card
does not supply a lower-energy response or guarantee a selected signal.

Historical scan grids and saved results are unchanged. The old mass-profile
test's expectation that a native 49 GeV card must fail was updated for the new
domain; the archived driver's configured 50--5000 GeV grid is untouched.
The prior current source, note and validation artifacts were copied to
`logs/mass_domain_20261019/before/` before edits.

## Verification evidence

- `tests/test_mass_domain_log.py`: all four native families, endpoints and
  interior masses, log round-trip identities, invalid masses/coordinates,
  actual DE population coordinates, proposal policy and lifetime scope.
- The same file independently checks scalar-density covariant spin sums for
  spin 0, 1/2 and 1, at 1 and 100000 GeV and delta=-350,0,+350 keV. The
  predeclared relative tolerance is 1e-9. These are algebraic controls, not
  independent validation of nuclear many-body or detector response models.
- `benchmarks/mass_domain_checks_20261019.py` separately evaluates 36 fixed
  S/P-current cards at both endpoints and all three splitting branches using
  the actual matching, finite coupled-channel gate and frozen forward bank.
  It does not optimize, profile a likelihood or call a provider. Success for
  these examples is not a completeness claim for all amplitude functions.
- `frozen_inputs_comparison.json`: dataset, background, event, kernel, nuclear
  and auxiliary/template hashes all equal the saved paused-run contract.
- Existing note edited in place; built-in document compiler returned success.

### Completed checks

- Full required validation: **1183 passed, 0 failed, 0 skipped**, 627.03 s.
  `logs/mass_domain_20261019/full_validation.log` and the copied
  `validation_summary.json` identify the final source. This is engineering and
  finite physics regression, not official LZ likelihood reproduction.
- Offline preflight: **ready_for_declared_offline_checks**; all five checks
  passed, zero API calls, no warnings. `logs/mass_domain_20261019/preflight.json`.
- Targeted regression, including unified workflow, mass-profile compatibility,
  500-round offline graph/resume and eight-CPU adapter tests: **121 passed** in
  509.08 s. Log: `logs/mass_domain_20261019/targeted.log`.
- Fixed endpoint checks: **36/36 passed matching and the existing coupled
  finite-energy unitarity gate** at the stated reference normalization.
  **24/36** also produced finite accepted forward signals. The other **12**
  were exactly the 1 GeV elastic/endothermic S/P controls: no accepted leading
  signal in the unchanged response bank, explicitly unscorable, not excluded.
  All 18 high-mass checks and all 6 low-mass exothermic checks passed both
  stages. Results: `logs/mass_domain_20261019/endpoint_checks/summary.json`.
- Frozen experimental-input comparison: all six compared contract hashes
  unchanged. `logs/mass_domain_20261019/frozen_inputs_comparison.json`.
- Built-in compilation of the existing note: success. Source checksum and
  result are saved in `logs/mass_domain_20261019/note_compile.json`.

These fixed reference amplitudes were not fit to data; passing their gates is
not a certificate for the amplitudes selected by a future optimization.

Final source fingerprint:
`bcff1e76a37e61a21abb9f6e26d9b6e584f36ec3a4b7655954de41100b552427`.
The targeted and full test totals overlap and must not be added together.

## Reproducible commands

```sh
.venv/bin/python -m pytest tests/test_mass_domain_log.py tests/test_unified_agent.py tests/test_mass_profile.py tests/test_live500_campaign.py cluster/test_parallel_runtime.py -q
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/mass_domain_checks_20261019.py --output logs/mass_domain_checks_next
.venv/bin/python -m dm_discovery unified-preflight --config configs/unified_agent_mock_20261018.json
```

The fixed-check output directory must be new. These commands do not authorize
resuming the real campaign. Data-driven results remain approximate_recast;
global_pvalue stays null.

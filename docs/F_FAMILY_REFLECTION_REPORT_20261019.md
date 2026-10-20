# Optional F-family reflection: implementation and local verification

Date: 2026-10-19 (local task date). Final artifacts may carry October 20 UTC.

The goals were recorded before implementation in
[F_FAMILY_REFLECTION_GOALS_20261019.md](F_FAMILY_REFLECTION_GOALS_20261019.md).
The implementation preserves amplitude-first native amplitudes, the mixed-spin
search, the frozen LZ inputs/background, existing physical gates, DE optimization,
and at least one exploration allocation per four proposal rounds.

## What changed

After 20 completed proposal rounds, the next ordinary provider response may also
propose one F family or decline. The opportunities are rounds 21, 41, ..., 481
in a 500-call campaign. This uses the same response and adds no API calls. Rejected
ordinary proposals are completed proposal rounds too; DE points are not rounds.
At most 24 family validations have their own durable work-ledger reservations.

The LangGraph flow is now context -> propose -> reflect -> validate -> evaluate
-> remember -> advance when reflection is enabled. Reflection receives recent
fit/failure feedback, boundary diagnostics, the available 2D residual and bin
likelihood feedback, prior extension decisions, and the registry. Invalid optional
reflection does not discard an otherwise valid ordinary candidate.

A proposed family carries an explicit data-only native amplitude template,
bounded dimensionless parameters, polynomial relations between coefficient leaves
or registered three-point couplings, an analytic class, and cited feedback rounds.
No provider-generated formula is executed as code. The construction JSON, not its
free-text formula annotation, is authoritative.

For example, the executable family

\[
F_p(x)=1+a x,\qquad F_n(x)=r+r a x=rF_p(x)
\]

binds three native coefficient leaves to `a`, `r`, and `a*r`. DE preserves those
relations at every trial. The native amplitude supplies its dimensional factors
and the invariant definition of x. The same construction can correlate several
spin directions. The existing ordinary native proposal route remains available;
these examples are not a fixed interaction menu.

Accepted registration becomes available only in later rounds. Its first evaluated
use belongs in an exploration slot. Content hashes, immutable definitions and
registered parameter bounds are rechecked; later selected parents retain fitted
family parameters. Checkpoint replay reconstructs the registry from committed
memory without repeating completed validation or provider work.

## Actual scope of the new capability

Automatically executable proposals are new reusable **correlated families built
from existing native analytic primitives**. They do not expand the underlying
engine to arbitrary new functions. This adds a way for the agent to propose and
retain relations between parameters rather than independently retuning every
coefficient. The resulting amplitudes were already expressible by the native
engine; family registration is not evidence of a physically independent theory.

Unimplemented denominators, logarithms, loop integrals, or other primitives can
be proposed and retained with `pending_support` and explicit requirements. They
receive no invented physical score. The replay introduced zero new analytic
primitives. No arbitrary function is silently replaced by a polynomial fit.

The bounded executable language currently allows 1--8 dimensionless family
parameters, 2--32 native coefficient/coupling bindings, and parameter polynomials
of degree <=4 with <=64 nodes per binding. The native invariant-polynomial
truncation is separately retained from the run configuration. These are declared
engineering bounds, not a completeness claim about physical F functions.

## Gates, rewards, and exploration

Before registration, validation checks the schema, native species and truncation,
the declared analytic construction, units by construction, exact parameter
correlations, duplicate signature, coefficient evaluation, full spin matrices,
and the seed's existing population/matching/unitarity requirements. It distinguishes
physical rejection, numerical uncertainty and unsupported construction.

Every later candidate retains the ordinary kinematic, population, matching,
nuclear/response, profiled-normalization and hard unitarity gates. A registration
does not certify its entire parameter box or all scattering energies/channels.
The finite coupled-channel unitarity policy is unchanged.

Registration alone does not satisfy exploration. First actual evaluated use can
be classified as `new_registered_family`, separately from new native support or
an unvisited mass/splitting cell. Renaming, numerical coefficient jitter, seed or
bound changes do not establish a new-family signature. This conservative signature
is not a complete quotient by all on-shell amplitude identities.

The physical reward receives no novelty bonus. Expanded native coefficient targets
contribute to the existing complexity charge, preventing a macro from making a
large expression artificially cheap. Independent fitted parameter counts are
recorded separately. The complexity score is a search prior, not AIC/BIC or model
evidence. `global_pvalue` remains null.

## Local replay evidence

Authoritative final replay:
`logs/f_family_reflection_20261019/replay_verified/certificate.json`.

| Quantity | Result per execution |
|---|---:|
| Scripted proposal rounds | 65 |
| Assigned and admitted exploration | 17 / 65 = 26.15% |
| Exploitation proposals | 48 |
| DE evaluations | 1040 |
| Mathematical evaluation ledger entries after caching | 984 |
| Optional extension proposals | 2 |
| Registered correlated native families | 1 |
| Pending unsupported primitives | 1 |
| Explicit declines | 1 |
| Evaluated/scored instances using the registered family | 7 |
| Family validation reservations | 1 |
| Real API calls / experimental fits | 0 / 0 |

The fixture proposed a valid family at round 21, first used it at round 25,
proposed an unsupported logarithmic construction at round 41, and declined at
round 61. All native candidate families, covering spins 0, 1/2 and 1, appeared.
Serial and eight-worker runs have identical committed memory and counters.
Pause/resume and repeated resume add no duplicate work. All certificate checks
passed. Exploration used 272 DE evaluations and exploitation used 768.

These are scripted provider responses and a mathematical objective with real
native registration gates. They test orchestration, not live-agent reasoning,
improved LZ fits, or discovery significance. Separate serial/parallel executions
are not additional independent theories or experimental fits.

## Native compiler and seed checks

Authoritative certificates:
`logs/f_family_reflection_20261019/native_certificates_verified/`.

The exact Fraction compiler was compared against an independent recursive
80-digit coefficient interpreter. Each family used three parameter probes and
nine CM kinematic points for each of proton/neutron: 54 full spin-matrix
comparisons, 162 across the three families. The preset compiler tolerance is
2e-11. Both routes share native spin/physics routines; this is not independent
nuclear or detector validation.

| Native example | Maximum compiler coefficient/matrix discrepancy | Seed free-nucleon NR error | Seed unitarity norm |
|---|---:|---:|---:|
| Spin 0, scalar direction | 0 / 0 | 0.0275336563 | 1.04421144e-10 |
| Spin 1/2, local AA | 0 / 0 | 0.0226878104 | 7.68505713e-11 |
| Spin 1, identity x scalar direction | 0 / 0 | 0.0275336664 | 1.04421163e-10 |

The unchanged seed matching tolerance is 0.1; the tested unitarity norm limit is
0.5. These finite-point checks passed. Zero compiler discrepancy is not zero
physical approximation error. Population assumptions remain explicitly
conditional. Registered pole and loop compositions are also exercised by tests;
this does not establish a general new pole/loop constructor.

## Tests, repaired issues, and configuration

The final focused integration run passed 69 tests in 86.16 seconds, recorded in
`logs/f_family_reflection_20261019/integration_final.log`. It covers all spins,
correlation-preserving DE, full 16-direction/32-binding support with two shared
parameters, immutable registry use, independent bounds checks, malformed optional
reflection, unsupported primitives, physical/numerical outcomes, expanded
complexity charging, exploration, eight-worker replay and checkpoint recovery.

During verification, the registry context was bounded without discarding full bin
feedback; an erroneous 32-coordinate cap on bound-leaf support tracing was fixed;
and fixed native parameters can no longer escape registered bounds by omitting a
DE coordinate. Tests cover these cases. Earlier interrupted regression logs and
earlier replay versions are retained as historical evidence; they are not the
final source certificate.

The new ready-to-preflight configuration is
`configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json`:
500 proposal slots, 500 DE points per candidate (25 initial points and 19
generations), eight shared workers, >=25% exploration, and 24 optional family
validations. Old configurations default reflection to off. A changed source or
configuration requires a new campaign; no paused campaign was migrated.

Source fingerprint:
`5bae3ee492a9f679896c2d19146bb10933d79d424f7101ab3f6eb40a9042a5c4`.
Physics evaluator: `deterministic-evaluator-0.21.3`.

Reproduce the bounded replay in a fresh output directory:

```bash
.venv/bin/python benchmarks/f_family_reflection_20261019.py \
  --output logs/f_family_reflection_20261019/replay_next
```

No real API requests, cluster submission, GitHub push or LaTeX changes were made
in this task. The cluster campaign remains paused. Data/background and inference
classification remain unchanged: LZ is `approximate_recast`, not an official
reproduction, and `global_pvalue=null`.

## Final regression and offline readiness

The final full validation passed **1293 tests, zero failed, zero skipped**, in
862.00 seconds. Its source fingerprint matches the final replay and native seed
certificates. Evidence is saved in `full_validation_final.log`,
`final_validation_summary.json`, `final_validation_report.md`, `final_pytest.xml`
and `final_pytest.log` under `logs/f_family_reflection_20261019/`.

The final offline preflight passed all six checks: current-source validation,
dependencies, eight-worker resource availability, frozen inputs and forward
assets, initial context size, and complete bin-feedback budget. Its initial
context is 38,411 bytes within the 300,000-byte limit. The offline configuration
retains all run settings but declares a mock provider with no API model/budget;
the live configuration is unchanged. Live credentials/model access and scientific
reasoning quality were not tested.

Seven dataset/background/event/response/nuclear/template provenance hashes were
checked against the preceding frozen contract and are unchanged. They and the
artifact checksums are recorded in `logs/f_family_reflection_20261019/summary.json`.
The existing limitations reported by full validation remain: natural-Xe archive
completion, high-energy LZ official reproduction, general UV grammar and live
provider search-quality validation.

Commands used for the full regression and offline readiness check:

```bash
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m dm_discovery unified-preflight \
  --config logs/f_family_reflection_20261019/offline_config.json
```

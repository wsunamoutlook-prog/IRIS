# C exact-transition root repair — 2026-10-30 UTC

**05:14 UTC update:** preparation **8113865 completed exit 0** after 2:54:24.
Its current-source 1800-test full validation, related/fresh checks, complete
ledger verification, checkpoint migration, actual-history round-46 offline
proposal check and startup preflight passed. The fresh preparation record binds
`run_C_transition2`, source `48daf87ae76f1a952ace6591a0447315ee563136ffd30dc35f8a556872c8989a`,
and `benchmarks/continuation_checks/8113865`. The checkpoint is
`checkpoints.sqlite`; absence of `checkpoint.json` is not a missing checkpoint.

Sole continuation **8113866** started at **05:12:54 UTC** on node1835 with
8 CPUs and a 72-hour limit. At the 05:14 snapshot it was still performing
startup checks: 3695 deployment files verified, but **no 46th real API
reservation yet**. There remain 45 consumed calls, 21 complete physical
batches and 21000 completed points, with 55 proposal slots left. Historical
best q/reward is still **8.888139186072067 / 8.388139186072067** at round 45,
an inherited evaluator-0.28.1 result, not evidence of improved q from the repair.
The monitor issued no new job, API call, fit, or pause signal. Evidence:
`benchmarks/novel_theory_20261029/monitor_20261030T051405Z.json`.

**04:10 UTC update:** round 45 closed all 1000 attempts (531 scored,
391 unsupported, 78 numerical-unresolved). The original C search has consumed
45 real calls and completed 21 physical batches / 21000 points; all reserved
work is closed. Its new highest q is **8.888139186072067**, paired reward
**8.388139186072067**, verified in immutable round 45 and point
`fddfdab93b04bb640803e882d091fe8c8b890627f3b1bdbb01c4b235aea3af6e`.
This is an old-evaluator 0.28.1 result, not an effect of the pending root repair.
The highest-reward candidate remains round 18: reward 8.43002799315891,
paired q 8.78002799315891. Inference remains `approximate_recast`,
`global_pvalue=null`.

Parent 8108833 has reached its requested batch boundary with expected exit
75:0; Slurm's FAILED label here denotes the planned pause, not a physics crash.
Preparation 8113865 is still running after its successful 1800-test validation
and fresh checks. Full ledger verification and checkpoint migration are not yet
claimed complete; new output was still absent at 04:10:59 UTC. Sole continuation
8113866 remains pending. Ignore the inherited flatrows3 preparation JSON until
a fresh record binds the new source, `run_C_transition2`, and check directory
8113865. No new job, signal or paid request was issued by this monitor.
Evidence: `benchmarks/novel_theory_20261029/monitor_20261030T040942Z.json`.

**03:10 UTC update:** current-source full validation passed all **1800** tests,
with complete coverage, unchanged source, zero failures and zero skips. Related
38/21/16/17/40-test suites also passed (overlapping counts). Fresh matching,
pole and fixed-forward checks in `benchmarks/continuation_checks/8113865`
passed. Preparation requested the parent batch-boundary pause at **02:56:37 UTC**;
it is waiting normally, not yet migrated. At 03:09:55, old C was still running
round 45 at **536/1000** points. No additional pause signal or job was submitted.
The new continuation remains pending; full ledger verification, migration and
outbound/startup checks are still required. Evidence:
`benchmarks/novel_theory_20261029/monitor_20261030T031029Z.json`.

**02:19:50 UTC verified deployment status:** isolated preparation **8113865**
is running in `project_transition2` and its validation summary is bound to the
new source hash. Sole continuation **8113866** is pending its success. Original
C **8108833** is still running; no pause signal has been sent. The corrected
Slurm target guard passed against the actual job, original receipt and contract.
Full validation, migration and live use of evaluator 0.28.2 are not yet complete.

## What was found

Two parameter points in real round 44 reached `transition_qv` but failed with
SciPy's `f(a) and f(b) must have different signs`. The interval was centered on
a leading-NR estimate; it was not a mathematical bound on the exact root. The
old evaluator recorded these as `unsupported_physics / unclassified_domain_error`,
with no q or reward. Search continued; no exclusion was reported. Nevertheless,
one of the two points was incorrectly lost before completing matching.

The two immutable cards and original tracebacks are preserved in
`benchmarks/novel_theory_20261029/round44_bracket_failure_cards.json` and
`round44_bracket_diagnostic.json`. The independent reproduction made zero API
calls and zero likelihood fits. It did not change the running cluster source.

| Card key prefix | Incoming mass (GeV) | Splitting (keV) | After solving the exact root |
|---|---:|---:|---|
| `634d4129` | 10.56133885 | -9116.870735 | Matching remainder 0.908181; still unsupported by the unchanged 0.10 ceiling |
| `9698175b` | 10.03454710 | -8011.788093 | Matching remainder 0.08339024724; matching passes, full forward fit not rerun |

Neither row is a new fitted candidate or a new best q.

## Minimal repair and physical checks

`f_transitions.py` now retains the original bracket when it works, otherwise
doubles its span at most 32 times. It keeps Brent's original `xtol=1e-15`.
Nonfinite bracketing, exhausted expansion and solver failure raise
`ArithmeticError`; the existing evaluator records these as
`numerical_unresolved`, with q/reward null. No matching or unitarity threshold
has changed. The exact energy equation, external states and amplitude grammar
are unchanged.

Four repaired kinematic points were compared with a separate 70-digit direct
four-energy equation and 240 bisection steps on an unrelated broad interval.
Predeclared tolerance: relative `3e-14`, absolute `1e-14 GeV`. Observed maximum
relative root error: **3.5277405745340235e-16**. Tests also check momentum and
energy conservation, external mass shells, reversed channels, the declared
mass/splitting envelope and exact agreement with the original successful
solver. These are kinematic benchmarks, not independent detector validation.

Local tests passed:

- 27 focused tests; final record `transition_bracket_focused_final.xml`.
- 128 matching, transition, evaluator, profile and unitarity tests;
  `transition_bracket_related.xml` (includes the focused tests).
- 61 migration/transport/feedback tests; `transition_bracket_migration.xml`.
- 13 final migration/Slurm-target tests;
  `transition_bracket_migration_final_v2.xml` (overlaps the preceding suite).

These counts must not be added to claim a unique total. Full validation of the
new deployment and fresh matching/pole/fixed-forward checks remain required.

## Cache and historical accounting

Evaluator version is `deterministic-evaluator-0.28.2`. Physics work identities
now include the evaluator version, preventing reuse of old cached numerical
failures (or scores) for newly evaluated points. Old journals, provider calls,
point attempts and immutable results remain unchanged and charged. Historical
points have not been retrospectively rescored or reclassified.

The dedicated migration tag `transition_bracket_20261030` permits only three
reviewed source-file changes, checked by exact before/after SHA-256 hashes:
`f_transitions.py`, `unified_evaluator.py`, and the version declaration.
All other source files must match the parent. The old transport-only migration
guard remains in force for other tags. The inventory, experimental contract,
configuration, budgets and saved history must also match at migration.

New scientific source hash:
`48daf87ae76f1a952ace6591a0447315ee563136ffd30dc35f8a556872c8989a`.
Parent hash:
`714ad665ebb34b772b5d880a785fa7a4904cb81835532f3dc30c30a987e9fb2f`.

## Deployment and current search

Old C job **8108833**, `run_C_flatrows3`, continues while the isolated repair is
validated. Only after all tests and fresh physics checks pass will preparation
request USR1, wait for the current batch to finish with the expected boundary
exit 75, verify every saved work hash, and migrate the closed checkpoint. Only
one dependent C continuation may then run. No mid-batch cancellation, no A
restart, no extra proposal budget, and no new paid validation calls.

The first isolated preparation, 8113713 / dependent 8113714, was deliberately
cancelled before any dependent execution: a read-only deployment check showed
that this Slurm installation displays the script in `Command` but omits its
arguments. The original strict target guard would therefore have rejected the
valid parent later. The corrected guard binds the script path, original
submission receipt, exact parent job/output and source hash. Its positive and
negative cases passed offline tests. This was an operational guard correction,
not a failed physics test; the actual C search was untouched.

The replacement uses `project_transition2` / `run_C_transition2`; consult the
immutable `transition2_submission.json` and latest monitor for its job IDs and
verification state. Do not restart the superseded transition1 jobs or mistake
their inherited old validation summary for a new pass.

At **02:12:08 UTC**, old C had consumed **45 real proposal calls**, closed
**20 physical batches / 20000 parameter attempts**, and completed **37/1000**
points in round 45. Round 44 closed with 584 scored and 416 unsupported points,
without a proposal-format error. Round 45 also received a valid real response.

The highest closed q is still round 36: **q=8.868772853908467**, paired
**reward=8.368772853908467**. The highest-reward candidate is round 18:
**reward=8.43002799315891**, paired **q=8.78002799315891**. These are distinct
candidates. All results remain `approximate_recast`, `global_pvalue=null`.

Sampling disclosure remains essential: round 44 supplied only 16 distinct
agent points, with 734 explicitly labelled coordinator refills and 250 baseline
exploration points. Round 45 supplied 18 distinct agent points. No refill is
reported as an agent decision. This repair does not alter that sampling policy.

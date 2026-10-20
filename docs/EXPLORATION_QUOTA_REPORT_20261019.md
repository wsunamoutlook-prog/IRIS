# Mandatory exploration and score-guided refinement

The previous live proposal grammar encouraged independent starts and exploration,
but did not enforce a fraction. The new optional policy enforces at least 25% of
proposal slots and admitted candidates as exploration. The user selected dynamic
sharing of all eight DE workers, not dedicated 2/6 CPU branches.

## Implementation

- `src/dm_discovery/exploration_policy.py`: canonical support, declared parameter
  cells, exploration debt, seeded rank-weighted parent selection, audit counters.
- `unified_agent.py`: policy in provider context; full-history validation before
  evaluation; visited cells and policy decisions persisted in round/memory files;
  allocation summary; no change to physical reward or feasibility gates.
- `unified_provider.py`: grammar 9 instructions and bounded offline mock policy.
  The live provider retains the native amplitude/F grammar. The mock's finite
  combinations are test fixtures, not the physical search menu.
- `unified_schema.py`: explicit opt-in; exactly one candidate per proposal when
  quota is enabled. Historical configs default to policy off.
- `unified_preflight.py`: includes policy context in the initial size check.
- `configs/unified_live500_de500_explore25_parallel8_sol61_20261019.json`: 500
  proposal slots, up to 500 DE evaluations each, 8 workers, deferred updates.
- The prepared `cluster/de_parallel8.sbatch` now selects that new configuration.
  No submission, deployment, API call or old-campaign resume occurred.

No detector, background, halo, matching, unitarity, lifetime or likelihood formula
changed. Physics evaluator version remains 0.21.3. Changed source/config/grammar
contracts require a new campaign. Historical artifacts are preserved.

## Verified evidence

`logs/exploration_quota_20261019/`

- `policy_tests_2.log`: 10 passed, 1 deselected (the subprocess case was tested in
  the integration invocation). Includes 500 mock proposal-policy slots producing
  125 admitted exploration proposals. That test calls no physics evaluator.
- `integration_tests.log`: 53 passed, 1 deselected, 39.99 seconds. The deselected
  test is the older, long 500-round graph test; it is included in full validation.
- `replay_final/certificate.json`: passed on the final source; the earlier
  `replay/` evidence is preserved. 20 actual LangGraph mock rounds, 5 exploration
  and 15 exploitation; 8 initial DE population members per round, zero additional
  generations. 40 exploration and 120 exploitation DE evaluations in each replay.
  This does not represent 20 full DE500 fits.
- Serial deferred execution and eight-worker pause/resume produced exactly equal
  memory and accounting. Re-resume consumed no extra work. Scalar, local fermion,
  registered fermion and vector transport families all appeared.
- Synthetic mathematical evaluator only: zero LZ fits, zero real API calls,
  `global_pvalue=null`. A mathematical fixture accepting a model does not validate
  its physical feasibility or experimental sensitivity.
- New configuration parses; initial grammar/policy context is 32,839 bytes, below
  its 300,000-byte cap (before later real bin feedback). Every actual serialized
  provider context is checked again. Shell syntax and `git diff --check` pass.

A full regression before the final arithmetic bookkeeping guard passed all 1271
tests in 805.21 seconds (`full_validation.log`, source 15bae13e...). The guard
prevents parameter-cell tracking from rethrowing an arithmetic failure that the
optimizer already recorded as unresolved. Its targeted final regression passed
54 tests (`integration_final.log`); no reward or physical exclusion is assigned
to such failures. Final current-source full validation: **1272 passed, 0 failed, 0 skipped**,
1099.67 seconds (`full_validation_final.log`). The final source hash agrees with
the saved replay certificate and offline preflight. All declared local preflight
checks pass with provider kind overridden to mock; credential validity and live
model access were not checked. `summary.json` records the frozen experiment hashes
and explicitly records zero live API calls and no new experimental fits. The final replay source is
`89d799338713d97072405914f2321c22cc3a20624a7e193652ddcf09377ca5fd`.

## Limits

“New” is relative to this campaign's saved declared-coordinate history. Canonical
polynomial support is not a quotient by every on-shell identity, nor a count of
independent physical theories. Parameter novelty currently resolves m and delta,
not the full F-coefficient volume. Scored parents are weighted by rank among the
best eight distinct declared structures, not by treating q as a probability.
The quota is in proposals, not CPU time, successful fits or discovery significance.
A failed/unscorable exploration remains a failure, with no invented reward.

See `EXPLORATION_QUOTA_USAGE_20261019.md` for exact cell boundaries, accounting,
parent selection and a reproducible offline command. Exploration reduces premature
convergence risk; no global optimum is certified. The new search policy has no
look-elsewhere calibration. The actual LZ engine remains approximate_recast.

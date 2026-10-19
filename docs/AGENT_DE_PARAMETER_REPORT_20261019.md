# Agent + DE parameter selection: bounded verification

The existing system already lets the agent choose amplitude structure, approved
free-parameter subsets, finite boxes and initial values, followed by DE. This
change adds the optimization evidence needed for the agent to revisit that
choice. It does not introduce a new physics model or restart a campaign.

New `optimization_feedback` in round results, full memory and the next context
contains physical and transformed coordinates; seed/best values; declared and
mass-dependent effective intervals; 1%-boundary diagnostics; solver/budget
termination; and best valid reward/q by generation. Proposal-box boundaries
are distinguished from run-domain, zero-branch and halo-kinematic boundaries.
No-scored-point results are explicit even when an all-invalid numerical
population meets the solver's convergence criterion. No confidence intervals,
global optimum or physical exclusion follow from these diagnostics.

Grammar 8 explains the available next-round actions: explore, recenter/widen an
allowed proposal box, refine, free another approved coefficient, or restart.
The existing round/work budgets remain authoritative; the provider cannot
change data, halo, nuisance definitions, physics gates or budgets. Context
compaction may explicitly omit detailed coordinates/progress while preserving
the full artifact and retained summary. Historical source contracts cannot
silently resume under the changed source/grammar.

Verification: 179 focused tests passed (8.93 s), covering this feedback plus
existing unified graph, API-adapter guards, bounded memory, bin feedback,
mass/splitting coordinates and resume. See
`logs/agent_de_parameters_20261019/focused_tests_1.log`.

Each of scalar, fermion-local and vector was exercised for four mock rounds:
an initially limited box, feedback-driven box expansion and an additional free
F coefficient, refinement, then restart. Real SciPy DE was used on an explicitly
synthetic two-peak objective. Paused/resumed execution exactly matched the
uninterrupted comparison in memory and counters. All three reached a higher
known synthetic objective region after expansion; this is not a new LZ fit or
an assessment of real-LLM scientific reasoning. Twelve resumed-demo mock calls
are retained, with a further twelve calls in their uninterrupted test controls.
Other regression fixtures are not included in that demonstration call count.

Artifacts are under `logs/agent_de_parameters_20261019/`; the enclosing
`summary.json` records the real project source hash and identifies the copied
pytest artifacts' fixture-root snapshots. Dataset identity is explicitly
`no-experimental-data`, inference tier `synthetic_test`, global p-value null.
Real API calls: zero. No experimental likelihood fits, cluster jobs, deployments
or pushes were initiated. The existing cluster campaign remains paused.

Physics evaluator remains `deterministic-evaluator-0.21.3`; proposal grammar
is `unified-amplitude-proposal-8`. Source hash:
`2e2a0f81c7e12b59ff757987f518b22fe4525806c3aef2c0bf8215425047e130`.
Source changes: new `optimization_feedback.py`; integration in
`unified_agent.py`; grammar guidance in `unified_provider.py`; bounded-context
handling in `unified_context.py`. Before-edit files are retained in `before/`.
No full validation run was needed for these synthetic fixtures; current-source
validation is still enforced before a newly authorized real-evaluator scan.

Focused repeat from the project root:

```sh
.venv/bin/python -m pytest -q tests/test_agent_de_parameters.py tests/test_unified_agent.py tests/test_agent_readiness.py tests/test_bin_feedback.py tests/test_splitting_domain.py tests/test_mass_domain_log.py
```

# C agent-selected structure correction — 2026-11-02

The earlier novelty-first C selected among a program-generated frontier of up
to 12 structures, or one forced structure on exploration turns. It could not
freely compose arbitrary legal supports; revisits also required global finite
signature exhaustion. The user authorized replacing those restrictions with
the corrected A's category coverage policy.

## New opt-in behavior

`cluster/c_agent_structure.py` uses `agent_structure_c_v1` and immutable protocol
`C-agent-structure-1`. It shares the category allocator in `agent_structure.py`
with A: three spins × three scattering branches × six classes = 54 categories.
These distinguish contact single/multiple, pure one/two poles, and mixed
single/multiple contact terms (one or two poles allowed for either mixed class).

On startup, the program assigns an under-covered category; the agent selects
its exact legal support, degrees and pole count. A complete 1000-point attempted
batch satisfies a category, while scored, unsupported and numerical outcomes
are tracked separately. Failed or partial batches do not satisfy coverage.
After coverage, the agent chooses family, branch and category directly, and
can explicitly revisit evaluated structures. At least one proposal in four
remains structural exploration. Exploration prefers an unseen signature within
its category; local exhaustion permits explicit revisits without claiming
physical or global theory exhaustion. Failed calls do not reset the clock.

C still requires 750 distinct explicitly supplied agent points and 250 seeded
broad points per accepted batch. There is no DE, intra-batch feedback, missing
point fill, hidden retry or additional evaluation budget. Up to 1500 supplied
raw rows can be validated and reduced to 750 unique points before scoring by
the existing deterministic rule; a0 and comparison endpoints are protected.
Duplicate rows are aliases and do not count as additional unique points.
Relationships and local combination feedback remain available.

The original generated-frontier C and fixed A400 paths remain separate. This
change does not alter their historical outputs or reinterpret a checkpoint.
The new runner binds protocol, coverage detail, source, driver hashes and
budgets; incompatible resume is rejected. A future warm migration would need
its own exact source-bound ledger checks; none was introduced here.

## Transport and evidence

The outgoing C schema now includes family and branch. Its stable flat rows and
explicit named base can represent any allowed support, including all 52 vector
contacts and two registered poles. Universal numeric coordinate tables replace
frontier-dependent indices. The example scalar compiler context no longer
places a schema constraint on a subsequently chosen fermion pole dark_p.
Selected-family zeros, scattering branch, registry, degrees and bounds are
checked on every supplied row, including extra rows not retained for scoring.
The graph independently validates the retained batch and records the actual
agent-selected structure with the immutable original request-context hash.

Complete bin maps, mandatory recent error feedback and existing B/C bounded
point/structure/relationship memory selection are preserved. Repeated containers
in the all-round structural scoreboard use the existing exact shared-value
codec; a separately declared hash scope covers the scoreboard view only, so
adding the usual bounded feedback cannot invalidate that scope. Full precision,
ordering, records and their hashes are retained. The 300000-byte limit is
unchanged; an oversized essential context fails before reserving a provider call.

## Offline verification

- Initial core tests: 22 passed.
- Focused integration: 65 passed, including those 22, the new C provider/transport
  tests, and the corrected A plus shared-history tests. This covers all three
  spins, three branches, pure contact/pole/mixed cases, maximum legal support,
  54-category progression, late direct choices/revisits, native rejection,
  750+250 accounting, charged invalid replies and resume, protected comparison
  endpoints, and actual outbound envelopes using fake providers.
- The long-history stress test preserves all 99 structural records and actual
  archived diagnostic maps exactly, with latest distinct error evidence and
  the new outgoing schema inside the unchanged context limit. Archived maps are
  read-only fixtures; no scientific fit is run or modified.
- Historical A/C transport, fixed-A400, strict-750, named-coordinate, schema,
  lossless-diagnostic and mandatory-feedback regressions: **130 passed**,
  zero failures/skips (189.77 seconds).
- The final 99-round stress payload is 245818 outgoing context bytes; with the
  2853-byte schema and 4096-byte receipt reserve it is 252767 bytes, below
  300000. Diagnostic maps restore exactly from 117206 to 168572 bytes.
  Evidence: `benchmarks/C_agent_structure_20261102/final_context_stress.json`.
- A final C-only clarification removes the inherited wording that could treat
  the example compiler `policy.allowed` as the sole registry. The final outgoing
  instruction points to the selected family/branch in `agent_structure.registry`.
  Its 47-case C core/transport integration passed; these cases overlap the
  65-case suite above. Core source did not change during the complete validation.
- Complete current-source validation passed **1871 tests, zero failures and
  zero skips**, with exact collection/completion coverage and unchanged source.
  The 1591 parallel and 280 internal-pool cases took 788.57 seconds total.
  Immutable receipt: `logs/validation_runs/20261102T081150Z_16298cfb/summary.json`.
- Final core source hash: `2aa81b3f711a8397e795566a54857c2f5f05eecd395658f918a852d907c45107`.
  `benchmarks/C_agent_structure_20261102/verification.json` binds the successful
  suites, final raw-file hashes, zero live work, and precise deployment boundary.

The test counts above overlap. All new score examples and graph evaluations are
synthetic tests. Offline transport acceptance does not prove that a live model
will always produce valid output, choose good structures, or improve q.

## Frozen science and launch boundary

No physics, data, backgrounds, detector/nuclear response, registry, mass or
coupling bounds, matching or unitarity gates changed. Evaluator remains
`deterministic-evaluator-0.28.2`. Experimental inference remains
`approximate_recast`, `global_pvalue=null`.
Dataset hash:
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.

No real provider calls, new physical search points, cluster submissions, job
signals or automation changes were made. The historical 100-call/100000-point
C budget is not extended or reset. Any future physical launch still requires
fresh source-bound matching/pole/fixed-forward preparation, successful complete
validation, an isolated contract/output, and an authorized remaining/new budget.

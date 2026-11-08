# Local A/B/C ten-proposal pilot

Run the current three-spin contact/scalar-pole framework locally, ten proposals
per arm. No cluster, paid API, data/background changes, or physics edits.
Use evaluator 0.28.1 and its current-source validation and certificates. All
physical points use the actual frozen LZ approximate-recast evaluator and hard
unitarity gates, not a mathematical mock score. Search objective is q; reward
is retained as a diagnostic. global_pvalue remains null.

## Budget and comparison

The user selected 100 parameter points per proposal, 1000 per arm, 3000
total. A/B use population 25 and three DE generations; B receives 18 proposed
initial points and 7 broad points. A receives one proposed seed and the existing
DE initialization. C receives 75 proposed points plus 25 broad points, without
DE. All arms still profile overall signal normalization and background nuisance
parameters. Two local workers per arm, at most six point workers concurrently.
Every typed failure consumes a point; missing responses and numerical failures
are not physical exclusions. Keep the existing complete-allocation/resume rules.

The existing policy is not compressed to make a short test look mature. Its
first ten slots allocate scalar/fermion/vector as 4/3/3; the first nine cover
contact elastic/endo/exo and slot ten first enters scalar pole-only coverage.
This is not complete all-spin C/P/CP coverage or a mature adaptive comparison.
The 25% broad parameter quota is retained; startup structural exploration is
stronger than the later 25% minimum. No old best cards or previous scores seed
the new arms. Do not share numerical outcomes across arms when drafting replies.

## Proposal source

The assistant in this chat reads the saved current-arm context and writes each
JSON response before its evaluation. A file provider transports those responses
through the unchanged LangGraph. It does not generate fallback proposals or
invoke an external provider. Report this as an assistant-guided local pilot,
not a real API campaign or an autonomous learned policy. Internal ledger
`mock_calls` counts offline provider invocations; distinguish that legacy counter
name from the actual physical scoring and assistant-written proposals.

## Deliverables

Preserve every request, response, point, failure, round, checkpoint and config.
Compare best q/reward, actual scored/failed counts, distinct supports, physical
calls and timing; save the best full amplitude cards and fitted parameters.
Check equal allocated budgets and frozen input hashes. Recheck winning points
using fresh workers where the bounded pilot's results justify verification;
count these separately from the search budget. Report numerical/capability gaps
and small-sample limitations. No change to the paper/note or remote repository.

## User-directed C budget revision during round 6

The user explicitly selected: C uses 1000 parameter points per structure starting
at its next round; completed rounds are not topped up. At the decision C round 6
was in flight. Preserve C rounds 1--6 at 100 points each. C macro rounds 7--10
receive 1000 points each (10 feedback batches of 100, 75 assistant proposals and
25 broad points per batch). A and B remain 10 x 100 points. Revised totals:
A=1000, B=1000, C=4600; all arms=6600 search-point attempts. No paid API or cluster.

Finish the in-flight C batch, then stop its old coordinator at the next provider
boundary using its existing STOP mechanism. Any resulting cancelled offline
provider reservation is an intentional budget-transition receipt, not a physics
failure or an external API call. Preserve its ledger/checkpoint verbatim. Resume
C in a separate local continuation directory with the six completed round and
point artifacts imported with their hashes, unchanged physics/data/background/
unitarity, and a distinct execution-protocol hash. Do not modify production
physics or mutate the running A/B contracts.

Within a C macro round keep the spin, branch, selected constructions, polynomial
degrees and pole slots fixed. Read feedback after each 100-point batch and propose
new parameters; retain at least 250 broad points per 1000-point macro round. No
hidden DE. Compare 100-point prefixes with their 1000-point refinements and label
the final A/B/C comparison as unequal-budget. Count macro structures, feedback
batches, physical attempts, scored points and cancelled transport slots separately.

### Continuation implementation and checks

`benchmarks/abc_c1000_20261027.py` is a local orchestration adapter, with a
separate checkpoint and work ledger at `benchmarks/ABC_local10_20261027/C1000/C`.
It imports the original six round/point records with their hashes. Imported
fit-feedback references are resolved against the original directory and hash
checked; the new physics cache is not seeded with old work artifacts. Global
feedback-batch IDs 7--46 map to macro allocations 7--10. At each macro boundary
the existing startup policy chooses the next spin/branch/support; within the
macro the structure signature is locked. The current chat assistant supplies
each numerical proposal through the file interface. There is no API client,
automatic fallback author, or DE in this continuation.

Mock checks verified import preservation, 100-point accounting, the 75/25 split,
repeated checkpoint resume, a full 1000-point allocation, transition to the next
structure, and rejection of changed polynomial degree inside an allocation.
These are execution tests, not physical search results. Their receipts are
`C1000/mock_verification.json` and `C1000/mock_full_allocation_verification.json`.
The physical source fingerprint and its full validation certificate remain
unchanged. `C1000/budget_revision.json` records the user's budget choice.

The revised final collector is `benchmarks/abc_revised_collect_20261027.py`;
the original equal-budget collector is retained but no longer applies to C.
The read-only monitor is `.venv/bin/python benchmarks/abc_local10_status_20261027.py`.
A deliberately paused continuation can resume with
`.venv/bin/python -m benchmarks.abc_c1000_20261027 --resume`.
Do not invoke resume while its coordinator is already running. Pending
assistant-file requests still require an explicitly authored response.

### Execution checkpoints and findings (not a completed-run report)

- B completed its 10 allocations / 1000 attempts: 807 scored, 185 unsupported,
  and 8 numerical-unresolved points. Best q is 8.382626807090446. The fresh-process
  winner recheck reproduced q and signal count exactly. See
  `benchmarks/ABC_local10_20261027/partial_B_comparison.json` and
  `winner_rechecks/B/summary.json` under that run directory. A and C are still
  in progress at this checkpoint; these numbers are not an A/B/C final ranking.
- C macro allocation 7 (scalar exothermic DA) completed 1000 attempts: 627 missing
  nuclear response, 331 no support in the declared response window, 38 outside
  the leading-NR screen, 3 other unsupported cases, and 1 unclassified domain
  error. No point received q. The 750/250 assistant/broad split was verified.
  `C1000/macro7_capability_report.json` preserves the counts. The fixed startup
  allocation spending all points on an unscorable structure is a policy issue;
  it does not demonstrate poor physical fit or agent parameter learning.
- The local continuation initially used whitespace-expanded JSON to check the
  context-byte budget, unlike the production compact-JSON check. At batch 17
  this counted 303167 bytes instead of 278279 (limit 300000). The coordinator
  check was corrected without deleting any fields, changing the limit, or
  modifying physics. The old coordinator source, original immutable contract,
  patch/execution hashes and checkpoint are retained. The real-context size
  check and a mock checkpoint resume passed. All 1600 C points were preserved;
  no batch-17 work had been reserved before repair. See `C1000/context17_encoding_verification.json`
  and `C1000/C/coordinator_patch.json`.
- Two B scalar-pole points at mediator mass 0.01 GeV still encounter an elastic
  forward pseudoscalar reconstruction problem. Exact saved-coordinate diagnosis
  finds an on-shell forward symmetry zero represented by floating residuals;
  pointwise relative errors are 3.80 and 1.29 although errors relative to the full
  angular amplitude scale are at most 3.05e-13 and 2.19e-14. They remain numerical
  failures in this frozen run. No source or tolerance was changed to score them.
  See `light_pole_endpoint_exact_work_diagnostic.json`. These read-only partial-wave
  diagnostics are outside the search allocation and do not evaluate a new likelihood.
- The single C7 `unclassified_domain_error` is point `r0012_p0026`, with
  `f(a) and f(b) must have different signs` (a root-bracketing error), not the
  deliberately zero-amplitude control. The frozen evaluator groups it under
  `unsupported_physics`; retain that raw record but flag the classification as
  unresolved. It is not evidence of missing nuclear response or physical
  exclusion. No value of q is assigned and no exception is hidden.

### Completion, 2026-10-28

The local pilot has finished. The earlier checkpoint notes above are retained
as historical execution notes. Final evidence is in
`docs/ABC_LOCAL10_REPORT_20261027.md` and
`benchmarks/ABC_local10_20261027/revised_comparison.json`.

- A: 1000 attempts, 760 scored; best q = 10.341244218486509.
- B: 1000 attempts, 807 scored; best q = 8.382626807090446.
- C: original 600 attempts unchanged, then four structures with 1000 attempts
  each; total 4600, of which 2879 scored. Best q = 8.918720183499317.
- C uses no DE and no paid API. Each new 1000-point structure contains exactly
  750 assistant-directed and 250 independent broad points, with ten feedback
  batches. All three arm winners reproduced their saved q and signal count
  exactly in fresh-process checks. These three verification evaluations are
  separate from the 6600 search attempts.
- The final collector verified complete ledgers, unchanged experiment hashes,
  fixed C structure signatures, exact point budgets, null scores on failures,
  and the existing hard unitarity checks for every scored point.
- C's spin-1/2 exothermic allocation improved from q=8.26700490516464 in the
  first 100 points to 8.783878815682101 in 1000; spin-1 exothermic improved from
  8.325612915 to 8.918720183499317. These are within-allocation diagnostics,
  not an independent equal-budget A/B/C ablation.
- Numerical gaps remain: C has 14 pole partial-wave failures, 15
  negative/nonfinite nuclear-response failures at scalar coupling ratio
  neutron/proton = -0.75, and 3 profile-convergence failures. The raw unsupported
  category also retains the unclassified root-bracketing exception noted above.
  They were not assigned physical-exclusion scores or repaired by clipping.
- The physics source, detector inputs, backgrounds and unitarity thresholds
  stayed frozen. No cluster job, GitHub push or note/LaTeX edit was performed.
  Inference remains `approximate_recast`, with `global_pvalue=null`.

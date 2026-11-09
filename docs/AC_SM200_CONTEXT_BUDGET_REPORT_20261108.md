# A/C SM200 context repair

Status: 367 tests passed locally and 367 on the isolated cluster. Migration
8654292 is running; A8654293/C8654294 depend on it. Live C47/C48 verification
is pending. No standing monitoring automation was created.

The last verified old campaign closed A93/C46. C47 stopped before reserving a
provider call because fixed context plus full diagnostic maps required 280770
bytes, above the 276000-byte internal mandatory allowance. The shared stop then
ended A after its current round. The original contracts, journals, results,
checkpoints and stop marker are preserved.

The repair keeps the total 300000-byte transport bound and changes operational
context presentation and advisory history selection. Repeated keys, certificates
and history values use readable, exactly reversible JSON tables and references.
The coordinator now adds mandatory feedback before encoding. A/C no longer stack
the old history encoding on top of the new representation.

Advisory scoreboard selection is explicitly bounded to 8000 encoded bytes and
64 rows, prioritizing the latest results, best q/reward and category/background
champions. Its receipt states all retained rounds, the number omitted, and the
full original scoreboard hash. Every original round remains on disk. Complete
native category coverage and seen structure IDs, operator registry, eligibility,
parameter bounds, latest diagnostic bins, and the existing full-history parameter
retrieval remain intact. Selection is not a physical exclusion.

The continuation preflight now reads all actual parameter records and latest
complete diagnostic maps. The old preflight had supplied empty points and no
diagnostics, missing the failure path. The new preflight verifies exact outbound
bin reconstruction and typed A / explicit-750 C proposal roundtrips with an
offline transport, without scoring or paid calls. Migration checks closed SQLite
state, immutable result hashes, original contracts and charged budgets before
copying. It repeats the actual-context check after copying and requires identical
results. Known local byte-capacity faults pause only their affected arm; unknown
provider or integrity failures still stop the campaign.

Local verification: 367 operational tests passed. The late-history stress case
uses 199 synthetic rounds, including 145 distinct dense 48-operator structures,
and the actual 2869-bin C46 diagnostic. At round 200, C mandatory content is
259009 bytes; the bounded context is 275743 bytes including selected historical
feedback. Synthetic capacity records are not experimental inference. The
original C47 failure is also reproduced and repaired in regression tests.

Scientific evaluator and inputs are unchanged:

- source: `d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`
- evaluator: `deterministic-evaluator-0.30.1`
- dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`
- inference: `approximate_recast`; `global_pvalue=null`

The prior 1976-test scientific validation is reused only after exact science,
input, evidence and environment checks. Operational tests are rerun freshly on
the cluster. The first staging validation was superseded before any live call;
it also detected a test-script path error, corrected in the final staging script.

Evidence directory:
`benchmarks/AC_SM200_context_budget_20261108/`.
The final isolated project is `project_context_budget2`, with campaign
`context_budget_campaign2`. The original `proposal_skip_campaign2` stays intact.

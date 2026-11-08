# C strict-schema repair — 2026-10-29

## Observed failure

At 21:50 UTC, Slurm preparation 8102555 was COMPLETED (exit 0), but its
continuation 8102556 was FAILED (exit 2), after 14m35s. The new immutable round
43 and completed provider ledger result report a known HTTP 400 rejection:
the provider's compiled output grammar was too large. No physical batch ran
in this round. The previous named-coordinate and mandatory-feedback repairs
passed offline validation, but that did not exercise the service's compiler.

The exact request/context/round are retained in
`benchmarks/novel_theory_20261029/schema_failure43_evidence.tar.gz`, with hashes
and schema statistics in `schema_failure43_audit.json`. Compared with the
accepted round-42 wire, round 43 added the named base to the existing nested
30-block grammar. This identifies the failing combination; it does not prove
that named coordinates alone are unacceptable.

## Minimal transport change

Novelty C now returns one flat `rows` array while retaining the named base,
complete coordinate guide and all mandatory error/bin feedback. Every explicit
row still goes through the existing finite-value, dimension, degree, bounds,
support, relationship, novelty and physical checks. Historical grouped replies
remain readable. Distinct-row selection, duplicate aliases, labelled broad
refill and the 1000-point/at-least-25%-exploration allocation are unchanged.

The wire schema has 70 expanded dictionary nodes versus 169, and 11 array
schemas versus 69. These are transparent structural diagnostics, not an
Anthropic-published compilation limit. The compact schema is 2722 versus 4238
bytes for the saved round-43 context. Per-round `round` and `memory_hash` values
remain mandatory and are checked exactly in the decoder; removing their
changing `const` values from the wire grammar permits schema reuse.

The service documents internal combined-complexity limits and recommends
simplifying nested schemas; a local mock cannot certify acceptance by its
private grammar compiler. See [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).
Only the next authorized real request can verify that outcome.

## Recovery and budget

Only the investigated, known, closed schema rejection is eligible for this
explicit migration. The checkpoint, immutable round, completed provider result
and ledger must agree, with no physical work in the rejected round. Unknown
outcomes and unrelated HTTP failures remain blocked. Round 43 is preserved and
charged; migration advances to round 44, without retrying or refunding it.

There are 43 consumed calls, 19 complete physical batches and 19000 parameter
points. The original 100-call/100000-point caps remain; at most 57 further
calls remain. Best-q round 36 has q=8.868772853908467 and paired
reward=8.368772853908467. Best-reward round 18 has reward=8.43002799315891
and paired q=8.78002799315891. These are unchanged results, not new fits.

## Validation evidence

- Initial focused run: 47 passed, four failed. Three failures exposed an
  incorrect newly written schema-size test metric, and one a mock provider
  identity mismatch in its resume fixture. Those fixtures were corrected;
  no physical tolerance was changed. The corrected focused suite passed all
  51 tests (`schema_transport_focused_v2.xml`).
- Related run: 37 passed, one failed because an existing mock inspected the
  `rows_layout.local_validation` metadata. Flat-layout metadata was retained,
  without restoring the nested response schema or modifying that existing
  test. The failed graph test and all 14 new transport/recovery tests then
  passed together: 15 tests (`schema_transport_final.xml`). Counts overlap.
- Python compilation and shell syntax checks passed.

The isolated deployment must rerun all 1773 main tests plus the related,
named-coordinate, mandatory-feedback and schema regressions, fresh matching,
pole and fixed-forward checks, full result-hash verification, and actual-history
offline request checks. Local passes are not reported as a completed cluster
preparation. Submission receipt/status records supply the latest job IDs.

Only cluster transport/deployment files changed. Scientific source fingerprint
remains `714ad665ebb34b772b5d880a785fa7a4904cb81835532f3dc30c30a987e9fb2f`;
evaluator `deterministic-evaluator-0.28.1`, data/background/response and unitarity
remain unchanged. Inference is `approximate_recast`; `global_pvalue=null`.
A is not restarted. No paid probe was used for this repair's local testing.

## Actual-history preflight caught a second transport bound

The first isolated attempt, project_flatrows1, submitted no Slurm jobs and
made no API/physics calls: the round-44 real-history preflight required 286699
mandatory context bytes against the existing 276000-byte allowance. Its failure
receipt is preserved. Full bin diagnostics were not removed and the context
limit was not raised.

The follow-up packs repeated named index maps into shared index tables. Every
frontier structure, tensor, degree, fixed-zero list, width and bound is retained;
a deterministic inverse reconstructs the original guide exactly. This is only
a representation change, not a smaller theory menu or an inferred coordinate.
Tests cover every slot and pole offset across all three spins. The real-history
preflight also asserts exact guide reconstruction before submission.

Final combined local regression: **92 passed in 131.69 s**, zero failures,
`schema_transport_all_final.xml`. This includes all new schema/recovery/guide
tests, the named-coordinate and mandatory-feedback suites, and the 38-test
existing novelty/flexible-row/A-C regression. It supersedes intermediate local
runs; overlapping counts must not be added. Cluster complete validation is
still required.

The initial shared-map representation was still insufficient for round 44
(285776 mandatory bytes); project_flatrows2 also submitted no jobs or API
calls. The final representation references the ordered support already present
in policy.novelty.frontier and supplies complete shared numeric contact/pole
index tables. Reconstruction uses both parts of the SAME context and is exact.
It reduces the actual round-44 guide from 24493 to 7784 bytes, projecting
269990 mandatory bytes within the unchanged 276000 allowance. Evidence:
context44_base_evidence.json and context44_packed_audit.json. These two failed
offline staging receipts remain preserved; neither consumed a provider slot.

After this final change the complete related local suite was rerun:
**92 passed in 165.27 s**, zero failures, schema_transport_all_final_v3.xml.
Earlier local passes do not substitute for this final run or the upcoming full
cluster preparation. project_flatrows3 is the intended isolated deployment.

## Verified submission

After the user restored the expired SSH connection, the target directory,
receipt and queue were checked to exclude duplicates. Submission is recorded
in flatrows3_submission.json. At **23:35:53 UTC**, preparation **8108832** was
RUNNING on node1905 (8 CPUs); dependent continuation **8108833** was PENDING.
It targets run_C_flatrows3, starting round 44 only after all current checks.
The full validation is not yet claimed complete.

Actual-history offline preflight passed: 43 history records, 750 mock points,
no provider/physics calls, outbound 280328 bytes, schema 2712 bytes, coordinate
guide 7784 bytes, and full diagnostic/error retention. The preflight's legacy
context_bytes=302631 metric uses default JSON spaces; it is not the compact
encoding used by the 300000-byte guard or the actual outbound request.

The aimplitude heartbeat was updated to these jobs, source/input boundaries,
43-call/19000-point budget state, known failure and migration rules. It remains
active. No additional paid search campaign or changed physical input was made.

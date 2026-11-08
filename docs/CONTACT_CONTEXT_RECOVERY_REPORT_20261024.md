# Context-budget recovery of the Claude contact comparison

The failed campaign remains unchanged at
`/oscar/scratch/wsun47/aimplitude_contact_compare_20261023_v0250/claude40_screen100_top5`.
Job 7873176 exited at a safe boundary with 13 computed candidates (old9: 7;
expanded: 6), 14 reserved proposal slots, and 13 received API responses. The
expanded_07 context was 300161 bytes; the provider rejects above 300000 bytes
before its transport is called. Reproduction using the exact saved context,
dummy credential and injected transport confirms zero transport calls. The
failed slot is retained conservatively, not retried or refunded.

The wrapper appended metadata after the older builder's byte check. Historical
cards and diagnostic summaries also accumulated duplicate content. The new
benchmark coordinator checks the final payload and uses explicit tensor-index
and shared-object dictionaries. All rounds, scores, outcome counts, typed
failure summaries and the latest complete bin diagnostic arrays are retained.
Repeated historical card/summary material omitted from the prompt remains in
immutable artifacts with hashes. This is a prompt encoding change; the
continuation is recorded separately and must not be described as the exact
same uninterrupted proposal policy realization.

The actual repaired context is 221700 bytes. A synthetic 20-round history built
from the observed records is 268038 bytes. This is a bounded regression case,
not a guarantee for arbitrary payloads: an essential payload exceeding 295000
bytes still fails explicitly before a proposal reservation. Bin arrays are
never silently truncated.

## Validation

Command:

```sh
.venv/bin/python -m pytest -q benchmarks/test_contact_context_recovery_20261024.py benchmarks/test_contact_two_stage_20261023.py tests/test_contact_claude.py tests/test_contact_search.py
```

Result: **17 passed in 11.63 s**, including real saved-context reproduction,
all-bin preservation, shared-object reversibility, mock 40-slot screening and
10 refinements, checkpoint import, no duplicate API/DE work on resume, and
acknowledgement restricted to the verified failed record.

Production source hash remains
`a42e86226dbf690e1aa10d883f7868520f0830b743e08632b1222f1421578a37`.
The prior full validation still covers this exact physics source. Evaluator,
data, background, unitarity and matching are unchanged. Historical driver and
round files are preserved. Driver/test hashes and the local test evidence are
in `benchmarks/contact_deployment_20261023/context_recovery_submission.json`.

## Deployment and scientific status

Submitted job **7874788**, 8 CPUs, 32 GiB, 72 hours, at
2026-10-24 01:03:47 UTC. At the first scheduler check it was **PENDING (Priority)**;
submission alone does not establish resumed physical work. The batch script
runs the targeted regressions on the cluster before continuation.

Subsequent check: **RUNNING**, node1749, elapsed 1:13. Environment check passed
and all **17 targeted tests passed on the cluster in 20.64 s**. At that snapshot
the continuation had not yet written a progress file, so no newly completed
candidate is claimed beyond the 13 verified checkpoint candidates.

New output:
`/oscar/scratch/wsun47/aimplitude_contact_compare_20261023_v0250/claude40_screen100_top5_context2`.
All 14 existing reservations carry forward; at most 26 further calls are
allowed within the original 40-slot cap. The known failed slot is skipped.
The next uncompleted slots are old9_08 and expanded_08. Screening remains
100 DE points/candidate; each arm's five highest raw-q candidates receive 500
additional points without new proposal calls. The 25% forced-exploration
schedule is unchanged. No refinement had started at the checkpoint.

| Arm | Computed candidates | Current maximum raw q | Candidate |
|---|---:|---:|---|
| Old nine contact constructions | 7 | 8.490919380786181 | old9_06 |
| Expanded contact constructions | 6 | 8.459050200274760 | expanded_06 |

Both incumbents are SS exothermic candidates. These preliminary results do
not establish an expanded-space advantage or distinguish a unique DM mass.
The inference tier remains **approximate_recast**, with **global_pvalue=null**.
The q values are likelihood improvements, not calibrated global significance.

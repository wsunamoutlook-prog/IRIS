# Latest source publication

This source implements `AC-SM200-context-budget-5`, deployed as
`project_context_budget2`. It includes bounded advisory history, exact readable
context encoding, and verified checkpoint continuation. All native coverage,
seen structure IDs, physical bounds, complete latest bins and archived results
are preserved. See the [repair report](../docs/AC_SM200_CONTEXT_BUDGET_REPORT_20261108.md).

367 operational tests passed locally and 367 on the cluster. The prior 1976-test
science validation is explicitly reused after exact source/input/environment
checks; it is not labeled as a fresh scientific run. `validation.json` records
the current evidence. The previous publication's validation records remain with
their historical status.

Migration completed and A/C resumed. Actual A94/C47 inputs match reconstruction
from their original checkpoints. Scientific values and selected history match
the preflight; independently verified encoding-size metadata accounts for
dictionary key order. C47 was charged and skipped for an invalid proposal; C48
returned a valid proposal and is evaluating new points. The live C47/C48
verification passed. `current_campaign.json` identifies the current jobs and
last observed state. Periodic monitoring stays disabled.

`manifest.json` hashes the selected materialized files, excluding itself and
publication validation records. The immutable final cluster deployment manifest
is `benchmarks/AC_SM200_context_budget_20261108/deployment_manifest.context_budget2.json`.
Documentation may be newer than that deployment. Frozen scientific inputs and
required test fixtures are retained. Large old outputs remain locally and in Git
history. No history is rewritten. Run `git lfs pull` after cloning.

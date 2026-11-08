# Latest source publication

This publication contains the source used by `project_proposal_skip2`, current tests/configs, all frozen runtime inputs and transitive test fixtures, research documentation, and compact campaign evidence. Large historical run outputs remain on disk; previously committed artifacts also remain in Git history. No history is rewritten.

The cluster stopped at C47 context construction; A closed A93 before exiting. The context-budget failure remains unresolved. Publishing does not submit or restart jobs. See the current [status](../docs/AC_SM200_CLUSTER_STATUS_20261103.md).

`manifest.json` records the selected files and their content SHA-256 values after Git LFS materialization. It excludes itself and the final publication validation records to avoid circular hashes. `deployment_manifest.proposal_skip2.json` under the campaign evidence is the immutable original cluster manifest; README/status documentation may be newer.

The 1976-test science validation and the 327-test cluster operational validation are retained with their original provenance, not relabeled as new runs. Fresh clean-export validation is recorded in `validation.json`. Scientific evaluator, source and input bytes are unchanged by this publication.

Git LFS stores the ENDF archive and EFT2024 response arrays. Run `git lfs pull` after cloning. Historical benchmark scripts may also need their corresponding run artifacts from Git history or local archives. Secrets, live model credentials, environments, caches and checkpoint databases are excluded.

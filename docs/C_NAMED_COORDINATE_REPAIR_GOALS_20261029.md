# C proposal coordinate transport repair

The 2026-10-29 19:11 UTC ledger contains 42 paid proposal calls, 18 closed
1000-point batches and 41 closed round records. Nine of the 17 new closed
proposals failed transport validation: four supplied nonzero derivative slots
for degree-zero terms, two supplied 95 base coordinates instead of 97, and
three contained out-of-range explicit rows. Raw immutable requests, responses,
rounds and ledgers remain in `run_C_novelty4` on the cluster.

This repair changes only proposal serialization and its instructions. Use a
named base point (mass, splitting coordinate, four named coefficients per
contact, seven named parameters per pole) for the novelty-first C provider.
Flatten it losslessly into the existing evaluator coordinates. Supply complete
index/zero/bound guides for every displayed frontier entry, including poles;
the previous guide covered forced contact support only. Preserve exact point
values, row aliases, relationship references, uniform refill provenance and
all current rejection rules. No clipping, filling missing physical values,
silently changing derivative order, or accepting invalid parameters.

Preserve amplitude-first physics, the finite theory menu, the dataset,
background/response hashes, unitarity thresholds, at least 25% exploration,
1000 attempted points per structure, and original 100-call/100000-point caps.
Failed calls remain charged. A and historical results stay untouched.

Request a graceful boundary pause for the active C driver so its current
batch finishes and its ledger closes. Stage a separate deployment; do not
patch running source. Test lossless round trips for all spins and C/P/CP,
large mixed-degree support, pole offsets, exact rejection of malformed rows,
mock feedback and resume. Run full required validation, matching inventory,
pole controls and fixed forward controls before any resumed live search.
Clone the final closed checkpoint without resetting budget or memory, require
the old C process to have exited, and submit only one continuation.

Offline tests establish transport correctness, not that the language model
will obey every bound. Measure subsequent real rejection rates separately.
Keep `approximate_recast`, evaluator `deterministic-evaluator-0.28.1` and
`global_pvalue=null`; this is not a new physical result or a cold start.

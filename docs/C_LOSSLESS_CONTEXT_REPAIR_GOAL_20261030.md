# C lossless diagnostic-context repair — 2026-10-30

## Observed failure and scope

C job 8113866 completed proposal 46 and all its 1000 point attempts, then failed while building proposal 47: mandatory context required 276763 bytes against the unchanged 276000-byte allowance. No proposal 47 API reservation occurred. All 46 consumed calls and 22000 attempts remain charged; historical 22 batches and their scores remain immutable.

Evidence: round47_context_overflow_evidence.json and monitor_20261030T055906Z_failure.json under benchmarks/novel_theory_20261029. This is a context representation failure, not a physical rejection or numerical fitting failure.

## Required repair

1. The diagnostics are already columnar. Represent repeated `included`/`observed` array values with a default plus indexed exceptions, and identical `nll`/`expected` entries with an exact array reference plus exceptions, retaining every field, empty bin, exact numeric value and provenance. Preserve a strict deterministic inverse and hash check. Do not truncate bins, change scores, increase context limits, or alter physical inputs.
2. Make this encoding opt-in for the existing novelty C driver. Preserve historical A/B behavior and all parameter, structure, exploration, budget and mandatory-repair-feedback rules.
3. Test exact round trips and malformed-input rejection; reproduce the real next-round context before/after offline with zero API/physics calls. Test complete outbound transport and mock proposal decoding, memory preservation, and migration/resume.
4. Stage an isolated source, rerun full required validation and matching/pole/fixed-forward checks. Verify every closed ledger result before migrating and resume at round 47 only after all checks pass. Never restart parent/A or duplicate C.
5. Preserve evaluator0.28.2 physics and identify this as a context encoding revision; source hash and driver identity must change. Migration must allow only the reviewed context source change, with exact hashes; all other scientific files/inputs remain unchanged.

## Invariants

100 total proposal calls and 100000 parameter attempts; at most54 calls remain at this boundary. 1000 points per structure, novelty first, at least25% exploration, same claude-sonnet-5-5 and authorized credential file,8CPU/72h continuation. No paid probe, loop/theory expansion, LaTeX changes, data/background/response/unitarity changes, or implementation of the separate A/C audit policy recommendations. approximate_recast; global_pvalue=null.


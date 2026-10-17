# DM pipeline status: evidence
As of 2026-09-15. Diagram translation only; no search was run or physics engine modified.
DONE refers only to the stated capability. Unfinished items stay NOT DONE even when other capabilities in the same box are implemented.
Solid arrows show the executed limited synthetic chain. Items marked * have separate entry points or benchmarks and are not yet unified in the main search.
Missing experimental PDFs, efficiency and calibration, nuclear-accuracy validation, and the adaptive AI loop remain NOT DONE.

## 1. Candidate model proposals
- DONE: Finite grammar; random proposals
- DONE: Controlled JSON / operator templates
- NOT DONE: LLM proposals; general theory generation
- Evidence: `src/dm_discovery/grammar.py`, `src/dm_discovery/schemas.py`

## 2. LangGraph workflow
- DONE: Synthetic-search stage orchestration
- DONE: Budgets, caching and resume
- NOT DONE: SM / high-E integration into main search
- Evidence: `src/dm_discovery/search.py`, `docs/DETERMINISTIC_PIPELINE.md`

## 3. Current-run memory
- DONE: Successes, failures and scores logged
- DONE: Model, data, source and stage hashes
- Note: Logging is done; strategy learning: box 4
- Evidence: `src/dm_discovery/search.py`, `src/dm_discovery/storage.py`

## 4. Strategy update & loop
- NOT DONE: Update proposals using evaluation results
- NOT DONE: Use memory to guide the next proposal
- Note: Actual LLM calls: 0
- Evidence: `src/dm_discovery/search.py`, `src/dm_discovery/schemas.py`

## 5. Grammar & symmetries
- DONE: Schema / fixed-template checks
- DONE: d5 Higgs-portal representation checks*
- NOT DONE: General fields / invariant enumeration
- NOT DONE: General d ≤ 7 generation / checks
- Note: A fixed-template compiler is implemented
- Evidence: `src/dm_discovery/schemas.py`, `src/dm_discovery/sm_portal.py`, `tests/test_round5_connections.py`

## 6. Amplitudes & matching
- DONE: Six Dirac nucleon templates
- DONE: Fixed portal: tree level + LO*
- NOT DONE: General symbolic amplitudes / models
- NOT DONE: Broader matching, NLO / RG
- Note: Analytic templates numerically cross-checked
- Evidence: `src/dm_discovery/matching.py`, `src/dm_discovery/sm_portal.py`, `tests/test_pipeline.py`

## 7. Nuclear response / recoil
- DONE: Low-E rates; fixed high-E O1/O4*
- DONE: Nuclear / halo numerical checks
- NOT DONE: LZ nuclear inputs; high-q accuracy
- NOT DONE: High-E O1: all natural-Xe isotopes
- Note: High-E O1/O4 are NR EFT benchmarks
- Evidence: `src/dm_discovery/physics.py`, `src/dm_discovery/nuclear_backend.py`, `benchmarks/lz_round10_fixed_forward_verified_20260914/summary.json`

## 8. Detector response
- DONE: Synthetic response and counts
- DONE: Mean NEST S1/S2*
- NOT DONE: Full LZ PDFs, efficiency, calibration
- NOT DONE: Validation against measured NR PDFs
- Note: Mean curves are not full response PDFs
- Evidence: `src/dm_discovery/detector.py`, `benchmarks/lz_round9_nest_means_verified_20260914/summary.json`

## 9. Fitting & data scoring
- DONE: Synthetic fits, optimization and scores
- DONE: Shared-nuisance components*
- NOT DONE: Real LZ three-sample joint fit
- NOT DONE: External bounds / global significance
- Note: global_pvalue = null
- Evidence: `src/dm_discovery/likelihoods.py`, `src/dm_discovery/joint_likelihood.py`, `src/dm_discovery/constraints.py`, `benchmarks/lz_round11_readiness_20260914/summary.json`


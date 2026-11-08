# Continue A/C after unscored unitarity points

User direction on 2026-11-05: a bad unitarity point should be skipped rather
than pausing the search. This supersedes the numerical-point portion of the
original shared fail-stop policy. Actual resolved unitarity violations already
remain physical_rejection and continue. This change also allows a known,
explicitly classified unitarity numerical failure to remain numerical_unresolved
with null q/reward while the search proceeds to other points/proposals.

Only the existing unitarity-gate codes amplitude_numerics,
partial_wave_not_converged and unresolved_threshold qualify. The full immutable
point artifact, hash, count, failure stage/class and null scores must agree.
Unknown exceptions, other numerical stages, failed likelihood reconstruction,
provider/format/infrastructure faults and inconsistent artifacts still stop.
No broad exception catch, fabricated score, physical exclusion, retry or refund.

Physics source, evaluator 0.30.1, frozen data/background/response, matching and
unitarity tolerances stay unchanged. Preserve agent-selected structure coverage,
at least 25% exploration, A400 DE and C750 explicit + 250 exploration, and each
arm's original 200 charged proposal cap. Preserve all old records including A10.
Use the authorized Claude Sonnet 5.5 and existing credential only.

Deploy an isolated project and outputs after both current jobs close their
batches. Verify full ledgers, checkpoints and exact parent evidence, then migrate
only the operational policy contract without modifying history or reset/replay.
Run focused operational regressions plus current-source full validate and fresh
matching/pole/fixed-forward/SM controls, and actual-history startup preflights,
before the unique dependent A/C continuation jobs. Each search stays 8 CPU/72 h.
Keep recurring monitoring off; verify actual startup in this repair turn.

Initial evidence: fence1_fault_detail_20261105T063643Z.json identifies A10 point
r0010_p0202 as an unscored amplitude_numerics failure at stage unitarity. The
scientific source remains d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3;
dataset 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e;
inference tier approximate_recast; global_pvalue=null.

# A/C setup audit — 2026-10-30

## Scope and evidence

Read-only audit completed at 2026-10-30T04:37:45.811219+00:00. No provider requests, physics evaluations, submissions, signals, production-code edits, data changes, or threshold changes were made by this audit.

Snapshots: completed A `run_A_transport2`; closed C parent `run_C_flatrows3` through proposal 45. C's pending transition-bracket repair deployment is not treated as a completed new search here. Detailed point-file hashes and extracted metrics are in `benchmarks/novel_theory_20261029/ac_setup_audit_20261030.json`. The snapshot combines multiple historical C transport/policy revisions; it is not a stationary-algorithm benchmark.

Both snapshots use deterministic-evaluator-0.28.1, approximate_recast, global_pvalue=null. Their dataset, background, detector kernel, and auxiliary/template hashes agree. Scientific source identities differ; the hashes are recorded in the JSON. These checks establish shared frozen experimental inputs, not equivalence of every search implementation.

## Actual setup

| Component | A: completed control | C: latest closed continuation |
|---|---|---|
| Structure choice | Precommitted score-independent schedule; agent cannot alter scheduled support, degree, pole class, spin, or branch | Since the novelty continuation, agent selects among up to 12 unseen constructions; forced exploration presents one uniformly sampled unseen construction |
| Parameter proposal | One agent seed and 24 broad random initial points | Up to 750 explicit agent points, plus at least 250 broad points; missing explicit rows are honestly labelled coordinator broad refill |
| Numerical search | Population 25, up to 3 DE generations, no polish | 1000 parameters fixed before evaluation; ten dispatch chunks do not provide intra-batch feedback |
| Feedback | Within-run recent/best-round information; no B/C detailed parameter-memory adapter | Full latest science/control bin diagnostics; bounded parameter, structure, error, and combination memories |
| Budget per accepted structure | 100 attempted parameter evaluations | 1000 attempted parameter evaluations |
| CPU allocation | 8 | 8 |
| Objective | q; reward retained diagnostically | q; reward retained diagnostically |

Both still profile signal normalization and background nuisance parameters in the likelihood. “C without DE” does not mean the likelihood itself contains no numerical optimization. The scored theory grammar remains the supported contact constructions plus registered scalar t-channel poles, not arbitrary mediators or a complete loop/bootstrap theory space.

Sources: `cluster/ac_shared_schedule.py`, `cluster/ac_sonnet_runner_20261028.py`, `src/dm_discovery/unified_agent.py`, `joint_search.py`, `joint_context.py`, and `novel_theory.py`.

## Results and provenance

| Snapshot | Real proposal calls | Closed physical batches | Point attempts | Scored points | Best q | Reward of that same candidate |
|---|---:|---:|---:|---:|---:|---:|
| A | 100 | 93 | 9300 | 5372 | 9.562245552961713 | 9.262245552961712 |
| C through 45 | 45 | 21 | 21000 | 12949 | 8.888139186072067 | 8.388139186072067 |

These are attempts, not 93/21 independently established physical models. A has 71 batches containing at least one scored point; C has 19. Unsupported/numerically unresolved points have no physical exclusion score.

A's winner is `r0058_p0096`, a DE-generated point in the scalar endothermic one-contact degree-one s0_V construction. In that same batch:

- Agent seed q = 2.9021596144721116, reward = 2.6021596144721117.
- Best of the initial 25 points q = 6.282935450791001.
- Best after DE q = 9.562245552961713, reward = 9.262245552961712.
- Three generations exhausted the configured budget; no global optimum is certified.
- Of 71 A batches with scored results, 57 winners came from DE, 10 from the agent seed, and 4 from the broad initial population. This is descriptive provenance, not an ablation proving the agent seed was unnecessary.

C's best-q point is `r0045_p0002`, explicitly proposed by the agent: q = 8.888139186072067 and reward = 8.388139186072067. Its declared contact menu has 15 slots/56 optimizer coordinates, but only one contact has nonzero coefficients; it also has one scalar pole. Declared support size must not be advertised as 15 active physical interactions.

C's highest-reward point remains a different candidate: round 18, reward = 8.43002799315891, paired q = 8.78002799315891. Do not mix this reward with the best-q candidate.

## Confirmed weaknesses and recommended changes

### 1. C's recent explicit-point fraction is small

Round 44: 16 unique agent points + 734 coordinator refill + 250 baseline exploration.
Round 45: 18 unique agent points + 732 coordinator refill + 250 baseline exploration.

Thus the last two batches are 98.4%/98.2% broad points, with no intra-batch learning. This is not true of all prior C batches: aggregate origins through 45 are 9073 agent and 11927 broad points. The best overall C point is still agent-proposed. Small explicit fraction is an allocation/feedback problem, not evidence that the agent contributes nothing.

Recommended future C design: let the agent propose a bounded declarative sampling distribution with centers, widths, coordinate blocks, and allowed correlations, or use sequential smaller batches with feedback. Preserve provenance: samples from an agent-specified distribution are not explicit model-selected points. Do not execute model-authored Python. Additional API calls and changed allocation require a separately declared budget and comparison; no live policy was changed.

### 2. Uniform encoded structures are not uniform term counts

The forced 25% novelty exploration samples uniformly over unseen encoded constructions in the scheduled spin/branch. Most constructions have many active slots. For the round-45 vector menu (24 allowed local construction entries), the full-universe contact-count expectation is 14.667; the probability of at most one contact is about 3.69e-9. Removing a few previously seen structures changes these figures negligibly. The non-forced frontier already includes cardinality-stratified candidates; the issue specifically concerns the forced exploration measure.

Recommended: retain the 25% score-independent exploration floor, but explicitly stratify by contact count, spin/branch, and pole class, then sample support within each stratum. State the measure; do not call both schemes “uniform” without qualification. This alters the search policy, not the physics, and should be evaluated as a new version.

### 3. Novelty identity and useful refinement are different

Current novelty forbids revisiting a declared support until the entire finite construction universe is exhausted. That is not realistic within 100 proposals. The key excludes masses and coefficients, but includes zero-able support slots, so a newly declared menu can evaluate to a previously familiar sparse amplitude.

Record declared and effective nonzero support separately. Preserve exact zero as a valid submodel; do not force artificial nonzero coefficients. Any stronger amplitude-equivalence quotient must be derived and verified, not inferred from labels. A limited revisiting/refinement allowance would require revising the user's current strict novelty policy; a lower-disruption option is sequential adaptive parameter batches within the first visit.

### 4. C memory is richer but not adequately allocated

Round-45 compact context is 277872 bytes. Latest full bin diagnostics occupy 170065 bytes. Mandatory material before optional memories is 237087 bytes; the context carries 23 parameter examples, one structure-memory entry, and three combination comparisons. The explicit relationship list has zero recorded relationships; automatic combination comparisons still exist. Do not describe these as learned universal physical relations or model-weight training.

Recommended: reserve space for compact structure coverage and measured parameter/structure comparisons before optional examples. Remove redundant textual encoding via lossless shared schemas or exact references while preserving full science/control bin maps, empty bins, provenance, and mandatory repair feedback. Merely increasing memory length is not a demonstrated fix.

### 5. A's DE is useful but shallow, and has an all-invalid convergence case

Population is fixed at 25. A's accepted structures span 4 to 101 optimizer dimensions (median 13); 16 batches exceed 25 dimensions. A common 100-point allocation means at most three DE generations regardless of dimension.

All 22 A batches without a scored point returned DE_converged=true after one generation because every objective was the same invalid-point sentinel. Each then used 50 broad fill points; all 1100 such refill points remained unscored. No sentinel was saved as a physical q/reward, so this is not a fake high score, but solver convergence is not physical convergence.

Recommended: distinguish “no feasible scored point” from optimizer convergence; diagnose unsupported/numerical causes without physical exclusion. Use only proven capability/kinematic checks for prescreening, not looser cuts. For future A/B, multiple informed seeds plus protected broad coverage, dimension-aware population/generation choices, and staged screening/refinement are worth testing. Keep low-q and multi-term exploration opportunities; a weak one-term fit cannot exclude interference combinations. More budget or restarts cannot certify a global optimum.

### 6. Current leaderboard is not a clean method comparison

A and C differ in per-structure budget, successful structure coverage, feedback richness, structural policy, and historical repair overhead. Revisions during C also make the history nonstationary.

For an optimizer-only comparison, use the same frozen validated evaluator/inputs, common structures, identical parameter bounds and total point budgets, multiple paired seeds, and separate arm memories. A shared broad initialization can isolate the contribution of learned seeds/adaptation, but do not leak A's already fitted champion into a purported cold-start C test. Report q and paired reward versus point attempts, scored points, CPU-hours/wall time, API calls, and failed/unsupported rates. Keep the completed A archive immutable.

An adaptive structure selector plus learned DE initialization is the existing B-style design; do not silently rename it unchanged A or pure C.

## Speed

Measured median physical-batch pool wall time: A 226.10 seconds per 100 attempts; C 2512.36 seconds per 1000 attempts. This is about 2.26 versus 2.51 seconds per attempt, not a tenfold per-point speed gap. Different structures, failure rates, and nodes prevent treating this as a controlled performance benchmark. Median provider durations are 14.28 seconds for A and 88.45 seconds across historical C calls; recent repaired C calls 44/45 took 24.73/29.92 seconds.

Additional restart overhead includes repeated validation and integrity checks of a roughly 14.7 GB archive. A future speed improvement can reduce repeated parsing and reuse verification under a lock/immutable-manifest contract, with corruption tests. Do not skip validation or trust an old passed flag. No such implementation change was made here.

## Recommendation

Keep the completed A as a frozen control. First fix all-invalid convergence reporting and expose trustworthy parameter provenance/diagnostics. Evaluate a B-style informed-DE path as the practical production candidate, while testing a genuinely adaptive C parameter sampler under equal budgets. Neither framework change nor richer memory guarantees an improvement in q. All current fit scores remain approximate-recast comparisons, not calibrated global significance.

## Follow-up audit: A400 and C through round 93 — 2026-11-01

This section supersedes the earlier numerical snapshot and distinguishes already-fixed issues from remaining opportunities. It is a read-only audit: no new provider requests, physical evaluations, job submissions, signals, production edits, or automatic monitoring were initiated. The live strict-750 C search continued independently. No experimental input, physical threshold, search budget, or sampling policy was changed.

Evidence is saved in `benchmarks/AC_optimization_audit_20261101/`. `extract_readonly.py` verified the canonical point-file hash against every immutable round's `points_ref`, and checked point counts/outcomes, for all 98 A and 66 C completed physical batches. `results.json` retains per-round metrics and paired candidate scores; `derived_summary.json` contains A's within-trajectory budget gains. `context_and_runtime.json` and `strict94_point_geometry.json` were sampled at 08:10 UTC on November 1. This is a snapshot, not a continuing monitor.

### Identity and completed work

- Frozen dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- A400: `project_A_de400_20261030/run_A_de400_20261030`, source `bf5c41093c3148ac13173310e03ae7295befb98208e2fe58334b040ff5f5452c`, evaluator `deterministic-evaluator-0.28.2`. Job 8122007 completed successfully.
- C through 93: `project_context1/run_C_context1`, current source `0d26ac0760ecc2e25725ed6b5aed26ca00885099315ad312dc487e936572a22c`, evaluator 0.28.2; the inherited history also contains 0.28.1 results, kept unchanged. Job 8118704's exit 75 is the expected completed-batch pause, not a physical crash.
- Strict-750 continuation: `project_explicit750_20261031/run_C_explicit750_20261031`, source `8951f4c25d9cf29008b4a2afc8f03331196db88337923761fd78b2c576a3c905`, evaluator 0.28.2. Preparation 8203037 completed and the unique search 8203038 is running. Round 94 had a real accepted response and an initial population, but was not closed at the snapshot.
- All fit results retain `approximate_recast`, `global_pvalue=null`. Shared frozen inputs do not make the differing A/C structure histories and budgets a controlled optimizer comparison.

| Completed snapshot | Real proposals | Closed physical batches | Point attempts | Scored | Unsupported | Numerical unresolved |
|---|---:|---:|---:|---:|---:|---:|
| A400 | 100 | 98 | 39,200 | 24,320 | 14,450 | 430 |
| C through 93 | 93 | 66 | 66,000 | 35,587 | 29,646 | 767 |

A has 75 batches with at least one scored point; 23 batches used 9,200 attempts without a score. C has 64 scored batches. A's two rejected proposals were stale round/memory identities, not physical failures. C's 27 rejected proposals span older transport versions and must not be presented as the failure rate of the new strict-750 version. Round 94 consumes the 94th real proposal, but is excluded from completed-batch statistics here.

### 1. Missing nuclear input is the largest identifiable lost-scoring channel

There are **9,529 A points and 17,405 C points** classified `missing_nuclear_response` (24.3% and 26.4% of their attempts). The main specific deficiency is the unavailable Xe-124/126 Phi-double-prime and M-Phi response when the isotope is kinematically open and the matched currents require those channels. This is missing scientific input, not evidence excluding the theory. It cannot be cured by more random points or a looser numerical tolerance.

Code inspection of `unified_evaluator.py` and `search_nuclear.py` shows that expensive matching/unitarity audits currently precede the forward-template path that discovers this capability gap. A useful first engineering change would be an exact, tested per-candidate capability check before avoidable expensive work, reusing the existing isotope-closure and matched-current conditions. Report its outcome as unsupported with null q/reward; retain charged attempts and history. An early result may establish only the missing capability and must not pretend that later physical gates were evaluated.

Do not remove an entire declared construction merely because some of its points lack responses: exact coefficient zeros and kinematically closed rare isotopes can change applicability. Do not set missing responses to zero, omit isotopes, or substitute an unvalidated model. A separately declared future search may distinguish currently scoreable candidates from a missing-input research queue; supplying new validated nuclear densities would require a new scientific input version. This audit does neither.

### 2. A's 400-point DE is useful; initialization and dimensionality now deserve attention

The earlier all-invalid false-convergence/fill problem is fixed in A400: each of the 98 physical batches used exactly 400 attempts; none used the old broad budget-fill mechanism. Among 75 batches with a score, the best point came from DE in 71, the agent seed in three, and broad initialization in one. DE remains useful, although this provenance alone is not an ablation of the agent seed.

| Within the actual A trajectories | Paired scored batches | Batches gaining more than 0.1 in q by point 400 | Median q gain |
|---|---:|---:|---:|
| Point 100 to 400 | 74 | 56 | 0.272094 |
| Point 200 to 400 | 75 | 41 | 0.113717 |
| Point 300 to 400 | 75 | 18 | 0.023089 |

The best score across each batch's first 100 points is q=8.972471021556885, paired reward=8.622471021556885. The full campaign's best-q candidate is the 181st attempt of round 77: q=9.130731461976893, reward=8.580731461976892. Round 49 first became scoreable after point 100. Rounds 49, 50, 76, and 77 had no scored point in the initial 25. Thus neither an immediate return to 100 points nor an all-invalid-initial-population stopping rule follows from this audit. The eventual champion would have been missed by the latter rule.

These are post-hoc prefixes of the same realized trajectories, not predictions for a complete 100-point campaign: truncation would change later agent feedback and proposals. The historical A100 champion also comes from a different evaluator/history and is not a controlled estimate of the effect of increasing the budget.

The actual initial population is 25 total points, even for 101-dimensional constructions; 17 batches have more than 25 coordinates. A low-disruption future comparison is one fixed agent seed plus 24 stratified broad points, versus the current one seed plus 24 independent random points, retaining 400 attempts and every gate. Latin hypercube sampling stratifies each coordinate's marginal; it does not guarantee joint coverage or better q. A separate population test could compare 25 initial points plus 15 generations against 40 initial points plus nine generations: both are 400 attempts without polishing. The larger population trades depth for coverage and should be tested by dimension, not assumed better. SciPy documents that an explicit `init` population overrides the population multiplier, and that built-in Sobol initialization can round its size upward; do not silently change the budget. References: [DE](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.differential_evolution.html), [LHS](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.qmc.LatinHypercube.html).

### 3. C's explicit-point problem has changed: assess diversity and evidence use next

Across the 47 accepted batches in rounds 44–93, only 1,509 of 47,000 points were explicitly agent-selected (3.21%); the median was 31 per batch. Remaining points were honestly labelled broad/coordinator refill. This describes the superseded sampler, not strict-750 C.

The real round-94 receipt now records **750 received, unique, retained agent points; zero duplicate rows; zero uniform refill; and 250 baseline exploration points**. There was no format error. This is a real provider response, not the earlier offline mock. It establishes successful transport/provenance, not improved fit quality. The 750 explicit rows use ten distinct dark-matter masses, five splitting coordinates, five mediator masses, and only one or two values per coupling coordinate. This need not be wrong, but unique full vectors alone do not establish varied interference or coupling-ratio hypotheses. Check the actual scored yield and diversity before claiming the new sampler is better.

Do not infer that the LLM never helps: over the full C archive, 41 of 64 scored batches have an agent-origin winner, and agent-origin points score successfully 76.2% of the time versus 49.7% for broad points. These unequal, selected samples are not a causal or equal-budget comparison. C's overall highest-q point is broad-origin; its highest-reward point is agent-origin.

Future policy tests could require explicit rationales for several signed/relative-coupling hypotheses and bounded parameter neighborhoods while preserving genuine explicit points and the 250 broad points. No interpolation, DE, or coordinator-generated samples should be relabelled as direct LLM choices. Sequential within-structure feedback would change the API allocation and must be separately budgeted, rather than slipped into the current run.

The round-94 context includes full fit diagnostics (118,434 compact bytes), 24 parameter-memory examples, only four structure-memory entries, and three combination comparisons. The archive has 66,000 point records and 93 proposal/structure-memory rows; the LLM does not see them all. Lossless removal of repeated descriptions can help size, while reserving more structure-level comparisons changes memory-selection policy and requires a separate comparison. Preserve mandatory errors, full bin diagnostics, and provenance.

### 4. The exploration measure favors large constructions

Within rounds 44–93, the 13 accepted forced-exploration batches have median 16 declared contacts, 52 coordinates, 22.4% scored points, and 90.8 minutes physical pool wall time. The 34 non-forced batches have median 2.5 declared contacts, 13.5 coordinates, 61.3% scored points, and 32.0 minutes. These are confounded by structure/spin/branch and do not prove that complex theories are unhelpful.

They do support testing an explicit contact-count/spin/branch/pole stratification inside the existing 25% exploration allowance: uniform sampling of encoded constructions is not uniform sampling of complexity. Keep multi-term/interference exploration, including weak constituent single terms. Preserve current novelty rules unless the user changes them. Do not optimize for simplicity by silently replacing the q objective with reward.

### 5. Residual pole numerics and repeated integrity work are distinct speed problems

A has 422 `pole_partial_wave_not_converged` points out of 430 numerically unresolved; C has 718 out of 767. In inspected examples, increasing the partial-wave limit to J=4096.5 leaves a reconstruction-error plateau around 2.2–2.4e-7 even after the tail estimate becomes negligible. This suggests that further J expansion does not address the dominant error at those points. It does not establish one cause for every failure or permit passing the existing 2e-7 threshold. Diagnose summation/reconstruction errors with independent precision checks, or add a validated stalled-progress exit that remains `numerical_unresolved`; retain the unitarity threshold and all physical tolerances.

Actual Slurm total-CPU/allocation efficiency is about 81.4% for A400 and 92.7% for the old C `project_context1` job. The latter covers that deployment only, not all C history. Median physical pool wall time per attempt is approximately 2.95 seconds for A and 2.25 for C; structures and hardware differ. More cores alone are not the clearest next optimization.

Migration/startup is different: finalizer 8203037 took 3:02:28 wall time, and the next C startup spent roughly 50 minutes checking the archive. At round 93, the work ledger refers to 171,506 provider/point/physics/profile result files. `WorkLedger.__init__` rereads the full journal and parses/hashes completed results; clone, migration preflight, startup preflight, and actual startup instantiate it repeatedly. Peak finalizer memory was about 32 GiB. Reusing a verified ledger within a locked process and implementing a manifest-bound verified handoff are promising engineering changes, with corruption/change-detection tests. They must preserve the integrity guarantee, not skip checks or trust a stale success flag. These timings do not establish an exact achievable speedup.

### 6. Keep total q, event-bin q, auxiliary q, and paired reward visible

| Candidate | Total q | Event-bin contribution (all samples) | Auxiliary contribution | Paired reward | Origin |
|---|---:|---:|---:|---:|---|
| A400 best q, round 77 | 9.130731 | 9.083931 | 0.046801 | 8.580731 | DE |
| C best q through 93, round 52 | 9.697452 | 8.198563 | 1.498888 | 8.597452 | Broad |

C's total-q advantage here comes from the auxiliary contribution; its event-bin contribution is smaller. This is not a reason to discard legitimate auxiliary constraints or change the objective, but it prevents equating the larger total q with a better explanation of the high-energy event. The largest science-bin gain for both candidates is the single observed event in S1c=500–550, log10(S2c)=3.95–3.975; other bins can offset that gain.

Highest reward is a separate ranking: A round 5 has reward=8.703053925033965 paired with q=9.053053925033964; C round 61 has reward=8.635582651937966 paired with q=8.885582651937966. Do not pair these rewards with the different best-q candidates. All four quoted candidates use evaluator 0.28.2; the aggregate C archive still contains older versions. None has a calibrated global p-value.

### Implementation priority and evaluation plan

1. First address shared engineering waste: exact early capability checks, repeated integrity work, and diagnosed numerical error plateaus, each with equivalence/corruption/numerical regression checks. Keep missing-input and numerical outcomes explicit.
2. Keep A at 400 points as a baseline; compare initialization and population-depth choices on the same structures, matched seeds, and exact budgets before buying another large scan. Do not implement blanket early stopping from these retrospective curves.
3. Let the already-authorized strict-750 C run supply real evidence. Then compare explicit-point scored yield, hypothesis diversity, and q/reward improvement. Its remaining original proposal budget is small, so conclusions about robust superiority will be limited.
4. Treat stratified structural exploration, changed memory selection, adaptive allocation, and within-batch feedback as separately versioned policy experiments. An adaptive structure selector with learned DE is B-like, not unchanged A or pure C.
5. For comparisons, freeze evaluator/input identities and use common structures, bounds, total attempts, several paired seeds, separate memories, and predeclared failure treatment. Report performance versus attempts, scored points, CPU/wall time, and API usage. Evaluate q and its event/auxiliary decomposition with paired reward. Do not leak existing champions into a purported cold-start control.

No proposed optimization has been installed or benchmarked by this read-only audit. The existing automatic monitor remains off.


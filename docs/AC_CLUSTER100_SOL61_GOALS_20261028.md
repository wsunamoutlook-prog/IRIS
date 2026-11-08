# A/C matched cluster comparison with GPT-6.1 Sol

## User revision

On 2026-10-28 the user moved the planned local six-structure A/C physical comparison to the Brown cluster: **100 proposals per arm using `gpt-6.1-sol`**. The local 1,200-point physical search had not started. Retain its scheduling fix and tests; do not claim local physical results that were never calculated.

Keep the previously selected **100 parameter-point budget per proposal**: A and C each have at most 10,000 attempts and 100 generation calls (200 calls total). Invalid proposals consume a proposal slot; numerical/unsupported attempts consume their ordinary point slots with q=null. Report actual usage rather than pretending every allocated slot was evaluated. No automatic extra paid retries. Use 8 CPUs per arm (16 total), 32 GB per arm, and a 72-hour allocation, with restartable checkpoints. Other cluster jobs are untouched.

## What this comparison isolates

Use one precommitted, hashed 100-slot structural schedule for both arms: same spin, branch, contact support, polynomial degrees, and registered pole slots at each index. This isolates **parameter selection and feedback**, not the full structure-learning advantage of one agent policy. Do not let the faster arm's discoveries modify the other arm's structural menu or memory.

- A: 6.1 Sol proposes one parameter seed for the fixed structure; DE uses population 25, three generations, at most 100 points. Complete early-converged allocations with recorded broad points as in the existing protocol.
- C: 6.1 Sol proposes 75 explicit parameter points, with lossless compact transport; 25 independent broad points are added. No DE. Store complete rows, parameters, feedback and provenance.
- This cluster design supersedes the local pilot's identical-first-25-point diagnostic: A's model-selected seed and C's model-selected points are intentionally allowed to differ. The **structure, bounds, and total physical-point budgets** remain matched.
- Keep cold-start, arm-local history. Feed q, event residuals, q_bins/q_aux, numerical failures, missing responses and parameter/combination relationships back. Reward is a diagnostic, q is the objective.
- Retain A's compact legacy memory (recent rounds plus its best) and C's layered parameter/combination memory. Thus this is a comparison of the two parameter-search protocols, not an isolated test of the DE operator with identical feedback compression.
- Both single- and multi-contact structures occur early. The production B/C scheduler retains at least 25% forced exploration. The matched manifest itself is a score-independent balanced coverage control; it must not be described as adaptive structure search. C additionally retains its 25% broad parameter quota.
- Three spins, elastic/endo/exo, contact/pole/contact-plus-pole use only the existing registered grammar and capability witnesses. Loops remain disabled. No claims of complete theory-space coverage.

## Frozen scientific contract

Use the same EFT2024-moments response and current conditional background model as the preceding local pilot, the same fixed halo, parameter bounds, nuclear responses, lifetime/population treatment and finite-domain unitarity gate. Do not change any physics or background module. Verify hashes against the preceding experimental contract. Results remain `approximate_recast`, `global_pvalue=null`.

## Deployment gates

1. Local regression and complete source validation, including early multi-term coverage, fixed-manifest enforcement, provider parsing/budget/failure handling and resume without repeated work.
2. Regenerate source-bound matching/pole certificates; preserve old artifacts. Repeat essential tests in the isolated Linux deployment. Never copy a stale validation hash and call it a new validation.
3. Official endpoint only, exact model `gpt-6.1-sol`; no fallback to Claude or another model. Model-access check before generation. Read the already-authorized **new** credential file `/users/wsun47/.openai_env`; do not fall back to the old Modified Gravity key, expose secrets or upload them.
4. Stage an isolated deployment with exact input hashes; submit A/C separately with durable journals. Preserve all historical runs and existing cluster jobs.
5. Provide job IDs only after submission succeeds. Distinguish queued, testing, model preflight, real API proposal, and physical evaluation states.

## Required reporting

For each shared structure and each arm report allocated/evaluated/scored points, failure categories, wall time, best q/reward, q_bins, q_aux, science/control-bin contributions and fitted parameters. Check q=q_bins+q_aux to 1e-7 and retain raw per-bin diagnostics. Compare cumulative best q versus both attempted and successfully scored points. Do not interpret q as calibrated sigma, or q_aux as an event excess. One 100-slot campaign is a pilot, not statistical proof of search-method superiority.

## Predeployment checks

The shared schedule with seed 2026102802 has scalar/fermion/vector allocations 34/33/33 and contact/pole/contact-plus-pole allocations 36/36/28. It contains 81 distinct declared support/degree/pole signatures across 100 proposal slots; these are not 81 proven inequivalent physical theories. The first six contact counts are 1,1,1,2,2,3, with each spin reaching multiple terms on its second visit. Repeated signatures permit parameter retries; no historical fit parameters are supplied.

The first read-only official model lookup using `/users/wsun47/.openai_env` returned HTTP 401. It made zero generation requests. No old-key fallback is allowed; real A/C jobs require a successful lookup after the user updates the credential.

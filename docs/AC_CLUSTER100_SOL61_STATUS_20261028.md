# A/C cluster launch record — 2026-10-28

## Protocol

The user moved the proposed local 6-by-100-point A/C experiment to the Brown cluster: 100 proposals per arm using `gpt-6.1-sol`. The retained budget is 100 parameter attempts per proposal, at most 10,000 per arm. Each search job requests 8 CPUs, 32 GB, and 72 hours. Generation calls are capped at 100 per arm; no extra automatic paid retries or fallback model/key.

A and C share a fixed, score-independent schedule of structures, derivative degrees, kinematic branches and pole slots. This is a parameter-search/feedback comparison, not an independent adaptive structure search. A uses a model seed plus DE; C proposes 75 explicit points and receives 25 broad exploration points. Both start with empty run memory. A retains compact legacy memory; C uses layered parameter and combination feedback. The initial six contact cardinalities are 1,1,1,2,2,3. Three-spin allocation is 34/33/33. Contact/pole/contact-plus-pole allocation is 36/36/28. The 100 slots contain 81 distinct declared structural signatures, not 81 proven inequivalent theories.

## Changes and verification

- Fixed the actual three-spin B/C path to interleave contact cardinality strata. Preserved explicit legacy scheduling and the production 25% forced exploration clock.
- Added immutable matched schedules, exact-degree/pole enforcement, official OpenAI Responses transport, bounded compact C output, and provider/point journals with checkpoint replay. No execution of model-provided code.
- Known truncated/invalid proposals consume their slot without scoring; uncertain transport outcomes stop dispatch for inspection. Numerical failures and missing nuclear responses remain unscored and are not physical exclusions.
- Added reporting of total q, Poisson-bin q, auxiliary-constraint q, science/control-bin contributions, and actual usage.
- Audited all 135 source files against the pre-change snapshot. Only `joint_search.py` and `three_spin_policy.py` changed during this task; detector, background, matching, nuclear and unitarity modules did not.
- Full current-source validation: **1757 passed**, 855.26 seconds. Additional provider/matched-protocol tests: **6 passed**, 14.64 seconds. Earlier focused regression: 66 passed.
- Three fixed numerical controls (scalar S, fermion SS, vector I_S) passed locally. Their best profiled signal normalization is zero; this is not a search result. The platform comparison also checks the nonzero reference signal count (about 639.508) and partial waves. The previous simpler controls are retained.

Validated source hash: `88d01256d771474da42b86f819f8e116828673a5e9e299f77b97ccf89371467e`.

Frozen experiment hash: `7f11b13224cc5bf3ecaf10aefcf061907175d12c866d30bd46cc19b5afaab792`.

Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.

Evaluator: `deterministic-evaluator-0.28.1`. Inference tier remains `approximate_recast`; `global_pvalue=null`. Passing software/platform checks does not establish official LZ response or tail reproduction.

## Deployment state

Isolated root: `/oscar/scratch/wsun47/aimplitude_ac100_sol61_20261028/project`.

Uploaded inputs and validated code; the deployment manifest checks 3437 files. Historical projects/results are preserved. **Offline preparation job 8043630 completed successfully**, exit 0:0, in 4 minutes 1 second on 8 CPUs. Linux dependency/manifest checks and **71 tests** passed. The matching inventory and pole certificates were regenerated under the validated source. Pole Born-matrix maximum relative error was 8.94e-16 (108 points); the shared nuclear-density reduction comparison was 6.81e-14 (648 comparisons), not an independent nuclear-many-body validation. The three fixed controls passed the declared platform tolerance; maximum relative reference-count difference was 1.07e-15. The experiment hash matched exactly. This preparation made no API calls and is not one of the A/C searches.

The read-only exact-model lookup using the authorized new `/users/wsun47/.openai_env` returned **HTTP 401**. No generation request was made, and there was no old-key fallback. The user has been asked to update the new key (or identify a non-OpenAI service endpoint if applicable). **Real A/C jobs have not been submitted.** The submission helper requires both completed preparation and a successful exact-model lookup.

## Reproduction commands

Local full validation:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m pytest -q cluster/test_ac100_sol61.py
```

After Linux preparation succeeds and the user updates the credential, submit the authorized pair once from the isolated project:

```sh
module load python/3.13.5-dz6t
PYTHONPATH="$PWD/src:$PWD" .venv-cluster/bin/python -m cluster.submit_ac100_20261028
```

The helper refuses blind resubmission if its submission record already exists. Read progress and q components with `cluster/ac100_status_20261028.py`; never report mock scores or preparation controls as live search results.

# Unified amplitude-first LangGraph workflow

## Whole-point parallel DE (2026-10-19)

For the prepared eight-worker execution mode, see
[DE_PARALLEL8_USAGE_20261019.md](DE_PARALLEL8_USAGE_20261019.md) and
`configs/unified_live500_de500_parallel8_sol61_20261019.json`.
It runs complete DE parameter points concurrently with deferred generation
updates, while retaining one provider/memory/ledger coordinator. The historical
unitarity-only parallel adapter is different. New source/config validation and
a new run directory are required; the historical campaign remains paused.

Next-run DE budget (October 19): use
`configs/unified_live500_de500_sol61_20261019.json`. Its 25 population members
and 19 evolution generations allow at most 500 parameter evaluations per
continuous candidate. The 500-proposal/API ceiling is unchanged; total DE and
physics caps are 250000. This is a prepared local configuration, not a running
job. The paused 28-round campaign and its old 40-point config remain intact;
new settings require a fresh run directory and current-source validation.
See [budget details](DE500_BUDGET_20261019.md).

October 19 local policy revision: native incoming DM mass is 1--100000 GeV
for all three spins. A new proposal's `mass_GeV` DE coordinate must use
`scale: "log10"`; bounds are still supplied in GeV, so the full optimizer
interval is [0,5]. Fixed-mass controls may omit the mass coordinate. Other
registered validity domains are unchanged. See
[mass-policy goals](MASS_DOMAIN_LOG_GOALS_20261019.md) and
[verification](MASS_DOMAIN_LOG_REPORT_20261019.md). The live campaign remains
paused under its old contract; this update is not deployed or resumed there.

This entry point runs the existing spin-0, spin-1/2 and spin-1 evaluators under
one persistent LangGraph. It does not add a Lagrangian search or change the LZ
observations, ER-tail assumptions, EC efficiency inputs or neutron/atmospheric
constraints. Old search entry points and historical results remain available.

## What the agent chooses

A proposal contains a family tag (`scalar`, `fermion_local`, `fermion`, `vector`),
a native amplitude card serialized as `amplitude_json`, a rationale, and approved
continuous parameter paths/bounds. The native card contains sums of active spin
structures, proton/neutron expression ASTs and, where implemented, registered
physical exchanges/cuts. It also declares species, masses and incoming population.

This is not a menu restricted to SS, AA or a few named particles. It reuses the
finite, dimension-checked grammar already implemented in each native schema.
It is also not a claim to score every generic spin direction or an arbitrary
function: unsupported matching, nuclear responses, poles and loops stay explicit.

The JSON string is a transport accommodation for recursive AST and tuple schemas.
The provider's structured-output schema checks the outer envelope. The program
strictly parses and validates the *inner* card before physics. Neither JSON string
nor any expression is executed as code.

DE varies the declared mass, splitting, AST coefficient leaves and supported
exchange parameter leaves (including `proton.0` / `neutron.1`, fermion
`chi.0`, intermediate masses and registered-loop coupling). It cannot change the species, data, halo or population
metadata. Elastic/endo/exothermic branches are separate proposals. The default
mock run tests two active structures and varies both mass and an F coefficient
for each spin; it subsequently tests fixed-coupling Higgsino transitions with
source-free population evolution. No common-normalization fit is allowed to
undo a depleted incoming population.

## Agent + DE parameter selection and feedback

Grammar 8 adds parameter feedback to the existing interface; no additional
provider tool or unbounded optimizer is introduced. The agent chooses which
approved numeric leaves are free, their initial values, and their finite boxes.
It may also leave every coordinate fixed for an explicit fixed-point control.
DE varies only the selected leaves using the established mass/splitting maps.
Nuisance profiling and the common amplitude strength stay in the evaluator.

Each round's `optimization_feedback` now reaches memory and the next context:

* initial and best physical values, declared bounds, transformed coordinates,
  and actual bounds at the best point (including the moving endothermic limit);
* flags within 1% of either transformed boundary, labeled `proposal_box`,
  `run_domain`, `branch_zero`, or `halo_threshold`;
* population/generation budgets, evaluations, solver termination and the best
  valid reward/q so far for each evaluated generation, including initialization.

These are search diagnostics, not parameter error bars or global-optimum
certificates. All-invalid populations remain `no_scored_point` even if the
numerical solver itself reports identical objective values/convergence. Agent
replies may widen/recenter a proposal box inside the fixed domain, release an
approved fixed coefficient, explore a different region, refine, or repeat a
structure with a new initialization. Different rounds use different deterministic
DE RNG seeds. Every such action consumes the existing round/work budget; the
agent cannot authorize extra generations, paid calls or physics/data changes.
Widening a proposal box is distinct from changing a physical/halo/run boundary.
Shrinking repeatedly around one winner is not proof of global exploration.

When context is compacted, detailed coordinates/progress may be explicitly
omitted, with the full memory artifact retained; boundary and termination
summaries remain for retained entries. The scripted four-round demonstration
in `tests/test_agent_de_parameters.py` covers exploration, feedback-driven box
expansion/freeing a coefficient, refinement and restart for scalar, fermion and
vector interfaces, with resume equivalence. Its objective is a known synthetic
two-peak function. It does not establish LLM reasoning quality or LZ evidence.

The current source/grammar contract changes; historical runs cannot silently
resume under it. This update leaves the real cluster campaign paused.

## Executed graph and reward

`context -> propose -> validate -> evaluate/DE -> remember -> advance -> context`

The evaluator applies population accounting, full-spin/matching and finite-energy
partial-wave checks, nuclear response and detector folding, then the common
`FrozenExperiment(neutron_tagged)` likelihood. It profiles the same nuisance
parameters for all spins and re-evaluates one shared background-only fit. Partial
wave bounds apply to the fitted amplitude normalization, with a recorded upper
limit; they do not establish a complete all-channel S-matrix.

For a successfully scored point,

`q = 2 * (NLL_background - NLL_candidate)`

`reward = q - complexity_weight * complexity`

Complexity is explicitly a coordinate-dependent search prior: number of blocks,
plus half the canonical polynomial slots, plus four per exchange, plus the number
of DE coordinates. It is not AIC, BIC, a Bayes factor or evidence for a spin.
A fixed-particle hypothesis can have negative q. Unresolved and unsupported points
have `reward=null`; a numerical optimizer sentinel is never a physical exclusion.
The next proposal receives the fitted card, reward, population assumptions and
failure reasons. Mock feedback tests do not demonstrate LLM scientific reasoning
or train model weights.

## Two-dimensional feedback (2026-10-18)

The next proposal also receives `fit_diagnostics`: all 2,869 count bins from
the most recent scored round's best rewarded candidate. Science, prompt and
delayed each retain the frozen 17 x 56 grid in S1c [phd] and log10(S2c/phd),
flattened in C order; AC_UDT (1 bin) and MSSI_disjoint (12 bins) are indexed
controls, not two-dimensional events. The choice of candidate is explicit and
is not necessarily the historical best. If a round fails, the most recent
available scored map remains identified by its original round/candidate.

Every included bin supplies observed and jointly fitted expected counts,
absolute Poisson NLL including log(n!), signed Poisson-deviance residual and
`delta_q = 2*(NLL_null_bin - NLL_fit_bin)`. Empty bins are retained. Positive
residual means underprediction; a positive delta_q improves the likelihood.
The residual is not a Gaussian significance. The map includes re-profiled
backgrounds, so delta_q is not a pure signal contribution. Auxiliary constraints
(including their covariances) remain a separate joint term `q_aux`; they are
not allocated arbitrarily among bins. Sum(delta_q) + q_aux must reproduce the
recorded q within atol 1e-7, rtol 1e-9. A diagnostic failure is unresolved
numerics, never a physical exclusion.

Full precision null/candidate predictions, residuals, NLLs, nuisance parameters
and bin contributions are stored in immutable `work/physics/*.json` under
`value.fit_feedback`. Memory holds hashes, references, per-sample totals and the
largest remaining residuals/gains/losses. The provider receives actual arrays,
not just a file path, rounded explicitly to six significant digits. Null maps
remain in the full artifact; the rounded provider view includes fitted maps
and delta_q. Old full maps are not all resent each round. Context compaction
may shorten history but never silently removes the current complete maps.

Use `max_context_bytes=300000` for this workflow. The current complete map is
about 170 kB before grammar/history; configurations below 240000 fail before
provider work. This raises possible input-token usage in a later authorized
live run; bytes are not tokens or a cost cap. No live calls were made for this
feedback implementation. The mock uses a bounded high-minus-low-S1 residual
moment to perturb an F coefficient: this tests feedback transport, not an
inverse-physics theorem or learning capability. The score itself is unchanged.

The dedicated mixed-spin regression uses the same history for all three spins,
six proposals and one DE generation per proposal. To reproduce in a **new**
output directory (after full validation):

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/bin_feedback_campaign_20261018.py --phase start --output benchmarks/bin_feedback_my_run
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/bin_feedback_campaign_20261018.py --phase finish --output benchmarks/bin_feedback_my_run
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/bin_feedback_campaign_20261018.py --phase check --output benchmarks/bin_feedback_my_run
.venv/bin/python benchmarks/bin_feedback_check_20261018.py --output benchmarks/bin_feedback_my_run
```

These three known scored amplitude families are integration anchors, not a
restriction on the native amplitude grammar. Other spins are alternative
explanations, not simultaneous signal components in this run. In-sample residual
feedback also does not supply the missing search-strategy calibration; the
results remain approximate recasts with global_pvalue=null.

## Run and resume

From the project directory, first validate the current source:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

Check frozen detector/nuclear/background assets, the saved null-profile starting
point, installed dependencies, current-source validation and context budget:

```sh
.venv/bin/python -m dm_discovery unified-preflight \
  --config configs/unified_agent_mock_20261018.json
```

This command is read-only: no provider request, fit or new search directory. A
`blocked` result lists the exact local blocker. For an API configuration it also
checks model declaration and credential presence, but cannot verify account
access, quota or that model's availability without a live request.

Start a bounded five-round mock-provider run on the frozen real-data recast:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery unified-agent \
  --config configs/unified_agent_mock_20261018.json \
  --output benchmarks/unified_agent_my_run --pause-after-round
```

Resume in a new process (omit `--pause-after-round` to finish all remaining rounds):

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery unified-agent \
  --config configs/unified_agent_mock_20261018.json \
  --output benchmarks/unified_agent_my_run --resume
```

SQLite checkpoints persist the actual graph state. The separate append-only work
journal reserves provider, DE, physics and nuisance-fit work before execution.
Completed work is reused, including a response saved before its graph checkpoint.
An interrupted call with an unknown outcome is blocked rather than replayed.
Changing source/config/data/dependencies invalidates continuation; use a new run
with documented provenance. Do not delete reservations to regain budget.
Mock, injected API transport, assistant-file and actual live-provider runs also
have distinct provenance. Start a new output directory for the real API; do not
try to convert an offline checkpoint into a live run. This audit changed the
grammar/source hash, so historical checkpoints remain readable but cannot be
continued with the new source.

For assistant-authored proposals, choose `provider.kind=assistant_file` in a new
config. The graph pauses with a `contexts/round_N.json` request. Provide one JSON
proposal referencing that exact memory hash using `--resume --proposal path.json`.

## Real API interface (not called in this delivery)

Choose `provider.kind=openai_responses`, an exact model identifier, positive
`max_api_calls`, `max_output_tokens`, `max_context_bytes`, and timeout up to 300 s.
Configure the credential in the environment variable named by `key_env`, never in
project JSON or chat. Launch a **new** run with `--allow-live-api`. The call is
otherwise disabled. The adapter uses the Responses API with strict outer JSON
schema, `store=false`, no tools and no automatic retry. LangSmith tracing is disabled
for this runner. Offline injected-transport tests are labeled separately from
actual API requests. This delivery makes zero real provider calls.

`configs/unified_agent_live_template_20261018.json` is a deliberately incomplete
three-request template: replace `REPLACE_WITH_EXACT_MODEL_ID` with the approved
model and set `OPENAI_API_KEY` locally. Its limits are three rounds, one candidate
per round, five DE population members and one generation (at most 30 DE points).
It reserves at most 3 x 8192 output tokens; input usage is additionally billable,
so this is a call/output budget, not a dollar cap. The file does not authorize
executing paid work. First run `unified-preflight` with that config. Once the
user has authorized a model and budget, the launch command is:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery unified-agent \
  --config configs/unified_agent_live_template_20261018.json \
  --output benchmarks/unified_live_my_first_run --allow-live-api --pause-after-round
```

Inspect `summary.json`, `memory/round_1.json` and `rounds/` before resuming the
remaining already-declared budget with the same config, output and
`--resume --allow-live-api`. Do not edit the config or source inside a run.

Provider authentication/rate-limit errors, timeouts, refusals and incomplete
responses stop the run with `status=blocked`. Their safe failure code, response
ID (when supplied) and reported token usage are retained. No automatic retry is
made; a timeout has an unknown remote outcome and must not be assumed free.
Resuming a provider-failure terminal state does not send another request. Inspect
account/model/budget issues before explicitly starting a new run. Native-card or
coordinate validation errors instead become next-round repair feedback within
the existing finite proposal budget. `completed` means the graph exhausted its
rounds; check `has_scored_result` and `scored_candidates` separately.

Full memory is saved unchanged. When it cannot fit `max_context_bytes`, the
provider gets a deterministic bounded view: best entries by family, recent
history, aggregate outcomes, recent validation errors and physical-failure
witnesses. Omitted cards are explicitly marked and linked by hash/artifact path.
The provider has no file-reading tool: a linked path records provenance, it does
not retrieve the omitted card. `memory_hash` always identifies the full saved
history and must be copied verbatim; it is not the hash of the shortened view.
If even grammar plus essential feedback cannot fit, the run stops rather than
silently dropping constraints. Byte limits are not model token-window checks.

The supported external adapter is OpenAI Responses with Structured Outputs.
There is no implicit support for an arbitrary provider URL, Chat Completions,
Anthropic API or a Codex/ChatGPT subscription login. Protocol tests inject an
offline transport and do not establish live API access or scientific reasoning.

Official references: [Responses structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses),
[LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence).

## What the results establish

Local splitting policy updated October 19 (evaluator 0.21.3, grammar 7): native
cards accept -200000..1000 keV; this is a candidate envelope, not full NR
coverage. Select zero splitting separately without a delta coordinate. New
positive-branch coordinates use `scale: "endo_fraction"` with physical-keV
bounds; DE internally uses 0..1 and recomputes the exact Xe halo threshold at
each trial mass. New negative-branch coordinates use `scale: "asinh"`, meaning
asinh(delta_keV / 1); zero can be an endpoint, but must be a separate exact-zero
control. There is no positive splitting floor. Existing explicit linear cards
can be read as history, but are not new proposals. The unchanged incoming mass
domain is 1..100000 GeV with log10 search.

Exact recoil support and conservative NR expansion screens run before fitting.
No support within the frozen response window or inadequate NR validity returns
`unsupported_physics`, no reward, and a reason/witness in memory, not a physical
exclusion. Existing matching, unitarity and population gates still apply;
registered Higgsino lifetime bounds stay 500..5000 GeV and |delta|<=400 keV.
The source/version and cache contract changed. Historical runs are preserved
and cannot silently resume under this policy. The real cluster run remains
paused; fresh validation is required before any newly authorized campaign.

Mock provider + real evaluator exercises real frozen approximate-recast physics
and likelihoods, but the proposal policy is deterministic. Unit-test evaluators
are labeled synthetic and do not validate the detector. All experimental outputs
remain `approximate_recast`, `official_reproduction=false`, `global_pvalue=null`.
No new high-energy constraint is silently inferred from a nucleon-level amplitude.
No broad model-space scan, search-strategy calibration, relic abundance calculation,
new background reconstruction or live-LLM quality test is implied.

## Mandatory exploration, October 19

The latest eight-worker configuration is
`configs/unified_live500_de500_explore25_parallel8_sol61_20261019.json`.
It enables grammar 9 with `search_policy=quarter_exploration`: one quarter or
more of proposal slots explore, with novelty validation and admission debt; other
slots refine rank-weighted scored parents. All eight DE workers are shared.
See [the precise policy and limits](EXPLORATION_QUOTA_USAGE_20261019.md).
Historical configs keep the policy off; no old campaign is silently migrated.

## Optional F-family reflection, October 19

The next prepared configuration is now
`configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json`,
with grammar 10 and `family_reflection=every20`. Rounds 21, 41, ... review the
previous twenty completed proposal rounds and may include one optional F-family
construction in the existing API reply. A separately budgeted validator admits
correlated native compositions; new unimplemented analytic primitives remain
pending with explicit blockers. Registration never bypasses per-point physics.
The 25% exploration quota remains enabled and only actual evaluated uses count.
See [the construction/lifecycle contract](F_FAMILY_REFLECTION_USAGE_20261019.md).
This update does not launch the paused campaign or call an API.

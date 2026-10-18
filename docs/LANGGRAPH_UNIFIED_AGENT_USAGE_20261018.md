# Unified amplitude-first LangGraph workflow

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

## Run and resume

From the project directory, first validate the current source:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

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

For assistant-authored proposals, choose `provider.kind=assistant_file` in a new
config. The graph pauses with a `contexts/round_N.json` request. Provide one JSON
proposal referencing that exact memory hash using `--resume --proposal path.json`.

## Real API interface (not called in this delivery)

Choose `provider.kind=openai_responses`, an exact model identifier, positive
`max_api_calls`, `max_output_tokens`, `max_context_bytes`, and timeout up to 60 s.
Configure the credential in the environment variable named by `key_env`, never in
project JSON or chat. Launch a **new** run with `--allow-live-api`. The call is
otherwise disabled. The adapter uses the Responses API with strict outer JSON
schema, `store=false`, no tools and no automatic retry. LangSmith tracing is disabled
for this runner. Offline injected-transport tests are labeled separately from
actual API requests. This delivery makes zero real provider calls.

Official references: [Responses structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses),
[LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence).

## What the results establish

Mock provider + real evaluator exercises real frozen approximate-recast physics
and likelihoods, but the proposal policy is deterministic. Unit-test evaluators
are labeled synthetic and do not validate the detector. All experimental outputs
remain `approximate_recast`, `official_reproduction=false`, `global_pvalue=null`.
No new high-energy constraint is silently inferred from a nucleon-level amplitude.
No broad model-space scan, search-strategy calibration, relic abundance calculation,
new background reconstruction or live-LLM quality test is implied.

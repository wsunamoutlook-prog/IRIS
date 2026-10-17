# Competing-explanation agent usage

Run from the dm_discovery root using its existing virtual environment.
No external provider is invoked by these commands.

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/explanation_agent_run.py --config configs/explanation_agent_20261015.json --output benchmarks/explanation_new_run
```

The first invocation writes `round_01/context.json` and returns
`awaiting_assistant_proposal`. Its JSON Schema specifies an
`ExplanationProposal`. A current-chat assistant or a separately authorized
provider adapter may create a data-only JSON proposal using that exact round
and memory_hash. Submit it with:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/explanation_agent_run.py --config configs/explanation_agent_20261015.json --output benchmarks/explanation_new_run --resume --proposal /absolute/path/to/proposal.json
```

Read the next context and results before composing the next proposal. This is
the same resume command for subsequent rounds, with a fresh proposal file.
The provider consumes one file once; it never automatically sends another
chat message or makes a paid API call. Completed rounds are hash-verified and
not evaluated again. Source/config/data/goals changes require a new run.

Every proposal includes mechanism, rationale, companion_prediction, next_test
and scenario. `dm_nuclear` additionally requires the full `FCandidate` payload
under `amplitude`. `known_background` has neither amplitude nor research payload.
Research-only mechanisms require `ResearchSpec` (external_states, source_model,
amplitude_or_process, required_inputs). That text is never evaluated as code.
Research hypotheses remain useful in memory but cannot receive a data reward.

Inspect `summary.json`, `memory.json`, the append-only `journal.jsonl`, per-round
proposals/results, and `shared/` amplitude audits and profile artifacts. A
`lz_conditional_scored` result is not full experimental/UV validation. Inspect
each `external_checks` entry; `joint_score` remains null for endpoint diagnostics.
The pure background alternative fixes signal_strength to zero. A DM candidate
reports both common-reference improvement and same-background DM improvement.

The original full-F-only entry point remains available unchanged. This new
entry point is the wider hypothesis loop; it does not turn the separate legacy
elementary-vector Fermi fit into a generic annihilation evaluator.

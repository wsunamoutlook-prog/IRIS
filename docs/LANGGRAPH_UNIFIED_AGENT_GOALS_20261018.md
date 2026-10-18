# Unified amplitude-first LangGraph agent: goals and acceptance

Continue the existing project and preserve the current working tree. This round
integrates existing physics; it does not invent a new interaction basis,
Lagrangian, detector model or experimental likelihood. Do not overwrite earlier
runs. No real API calls are authorized in this round.

## Frozen physics and data

- Accept spin-0 ScalarSpace, spin-half FermionSpace and registered FCandidate
  pole/loop cards, and spin-1 VectorSpace through a tagged proposal schema.
  Preserve their dimensional, species, Hermiticity and finite-domain unitarity
  checks. Unsupported matching has no reward; complete generic basis does not
  imply all nuclear directions are scored.
- Use FrozenExperiment(neutron_tagged), including its actual neutron and
  atmospheric response/auxiliary inputs, for every spin and shared null.
  Freeze dataset 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e,
  background bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d,
  and the existing halo, detector and nuclear input contracts. Hash the complete
  likelihood configuration, not just those two identifiers.
- Preserve IncomingPopulation, source-free decay, log survival, and fixed
  pure-Higgsino normalization. No free strength may compensate a depleted state.
  Conditional abundance remains an assumption, not a relic calculation.
- Real-data runs remain approximate_recast, official_reproduction=false and
  global_pvalue=null. Mock proposals, toy evaluators and real LZ evaluations
  must be labeled separately. No new external constraint is silently added.

## Actual workflow

Use an executed LangGraph StateGraph, not a diagram or unused import:
context/memory -> provider proposal -> schema/grammar validation -> candidate
DE and physics/likelihood evaluator -> reward and feedback -> persisted memory
-> next proposal or termination. A model chooses structures/F expressions and
bounded optimization coordinates; DE optimizes only approved continuous fields.
The optimizer cannot edit observations, backgrounds, halo or species metadata.
Reward is a declared fit-improvement/complexity heuristic, not significance or
model-weight reinforcement learning.

## Persistence and providers

- Persistent checkpoints plus immutable proposals/results and durable work
  reservations. Resume preserves budgets and memory, does not repeat completed
  provider/physics/profile work, and refuses changed source/config/data.
- Unknown outcome of an interrupted API call is not retried automatically.
  Completed response saved before checkpoint must be recovered without another
  call. Budget exhaustion, malformed proposals and unsupported physics have
  explicit status and feedback.
- Mock and assistant-file providers stay available. Add a real Responses API
  adapter for the unified schema; validate it with a fake transport only.
  Exact model, finite call/token limits, environment-variable credential and
  explicit live opt-in are required for future real calls. Never log secrets.
- Keep old entry points/records intact; expose one new unified CLI command.

## Bounded acceptance campaign

First run focused tests and full prescribed validator before real-data mock
campaigns. Exercise all three spins, multi-structure proposals, DE, conditional
and decaying populations, fixed Higgsino normalization, and numerical/unsupported
failure paths. Prove feedback dependence by changing supplied feedback; prove
resume idempotence and interruption recovery with recorded counters.

Run at least three mock feedback rounds with the frozen real-data evaluator;
use small explicit DE populations/generations. Across new real-data acceptance
runs, cap DE objective reservations at 160 and nuisance profile reservations at
400. Unit tests use cheap deterministic fixtures and are counted separately.
Allow checkpoint pauses between rounds and restart the process to resume.
Do not launch an unrestricted search, toys or a paid provider.

## Deliverables

Goal MD first, original-source snapshot, implemented graph/schema/providers/
evaluator/CLI/config, meaningful tests, current-source mock run and resume
evidence, and a usage/report MD. State which outcomes validate orchestration,
which run actual physics, and what has not been tested with a real model.

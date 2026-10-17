# Bounded amplitude-first agent loop (2026-10-11)

## Authorized work

Connect proposal provider -> strict F-card -> amplitude validation -> public-input
conditional LZ likelihood -> feedback memory -> changed next proposal. Implement
the external API entry point and verify it offline. The user explicitly chose
no external API calls and asked the current assistant to act as the proposing
agent for several rounds. Record interactive assistant proposals separately
from deterministic mock proposals and real provider calls.

## Boundaries

- Continue the existing project; preserve historical inputs, sources and results.
- Amplitude-first only. No new Lagrangian compiler or expansion of theory scope.
- The automatic scoring grammar is the existing density/O1 F-card subspace,
  not a claim that all sixteen generic spin directions have nuclear matching.
- Use verified released LZ observations and pinned approximate responses.
  Include the public-rate condition and declared ER-tail/rare-background stress
  cases in feedback. Do not optimize background assumptions as model parameters.
- q0 is an uncalibrated conditional improvement; local/global p-values remain
  null. A minimum over selected stress cases is a descriptive sensitivity score,
  not a calibrated systematic envelope or a robust discovery significance.
- Missing complementary response and numerical failures are explicit, never
  pass/exclusion. XENON1T table coverage is checked for each candidate.
- Model text is data only: strict JSON, finite bounded parameters; no eval/exec,
  arbitrary functions, paths, response changes or tool calls in a proposal.

## Finite execution and persistence

Declare round/candidate/profile/provider/token budgets in configuration.
Persist proposal reservations before calling a provider; completed proposals
and candidate results are reused on resume with identical hashes. An unknown
external call outcome must not trigger an automatic paid retry. Source, config,
data and response changes forbid resuming an old run. Exact and normalization-
equivalent spectral cards are distinguished from independent spin structures.

Run the complete validation suite before real-data fits. Run small automatic
mock loops plus several proposals authored by the current assistant using the
preceding saved feedback. Independently re-evaluate fit endpoints, verify the
memory chain, repeat completed runs without new work, and inject failures in
offline tests. No external provider calls, discovery toys or unbounded searches.

## Deliverables and honest completion

Reusable provider and orchestrator, CLI/configuration, strict proposal schema,
conditional LZ evaluator, tests, preserved source/validation manifests, bounded
mock and assistant campaigns, and an evidence-based report with an executable
command. A tested automatic mock loop plus an assistant-authored feedback loop
does not establish the quality of an external LLM provider or official LZ
likelihood reproduction. Keep those remaining limits visible.

# Stage boundaries

- schemas/grammar: constrained data only; no executable model strings.
- physics/matching: deterministic formulas, explicit units and limited validity. Read docs/PHYSICS.md before edits.
- detector/likelihoods: synthetic fixtures remain synthetic; experimental acceptance cannot be inferred from a plot.
- search/storage: record every attempt, preserve budgets on resume, enforce source/config/data hashes.
- Reporting: use artifacts as source of truth; no edits to individual ranking values.

These stages are flat Python modules in v0.1; do not mistake directory layout for unimplemented functionality.

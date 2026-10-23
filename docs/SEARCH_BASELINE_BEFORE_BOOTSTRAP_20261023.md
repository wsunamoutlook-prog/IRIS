# Search baseline before the bootstrap branch

This checkpoint preserves the existing amplitude-first search before a separate
bootstrap development branch changes theory construction. It is a working
baseline with explicit coverage gaps, not a claim of a complete theory space.

## Preserved search and evidence

- Three-spin generic coordinates: 4 / 16 / 36 directions; finite contact,
  registered scalar poles and registered scalar-pair self-energy loops.
- Uniform independent direction switches, the declared exploration quota,
  current-run empirical adaptation, DE, hard unitarity gates, and separate
  unsupported / numerical / physical outcomes.
- Earlier search audits, recovery changes, local assistant trials, cluster
  deployment scripts and observations, and the latest technical note.
- Full text evidence remains versioned: contexts, round records, JSON work
  records, journals, controls, summaries, plots, source snapshots and reports.
  New `checkpoints.sqlite*` runtime databases and already ignored memory-mapped
  forward arrays remain on the original machine. This checkout is therefore
  not a byte-for-byte portable copy of a live LangGraph checkpoint; the
  completed-run JSON evidence and reproducible drivers are retained. No local
  database was deleted, and previously tracked databases were not untracked.

## Latest bounded local check

See `THREE_SPIN_CPL20_CHECK_REPORT_20261023.md` and
`../benchmarks/three_spin_cpl20_check_20261023/results.md`.

- 20 fresh proposal attempts, empty memory, seed 20261023, mock transport;
  spin 0 / 1/2 / 1 attempt counts 10 / 8 / 2.
- 13 unsupported constructions, 1 null control, 6 nonzero DE fits; only 2
  candidates obtained a scored point. There is no fair spin ranking.
- 300 screen DE points plus 200 points refining the same new winner; no real
  API calls and no new cluster run.
- Best screen q = 8.487034976981022; refined q = 8.636877852040243,
  reward = 6.861877852040243. The refined fermion CP candidate has
  m = 588.6983343630037 GeV and delta = -886.2512110357916 keV.
- The separate historical fermion control gives q = 8.873707285486262.
  Historical controls were not inserted into the fresh search memory.
- Both per-point audits and completed-run resume checks passed. Refinement
  exhausted its finite budget; it did not certify a global optimum.

## Frozen validation and inference contract

- Evaluator: `deterministic-evaluator-0.23.1`.
- Source/test/dependency fingerprint:
  `2401d6d0166113650c24c71c121e29f3287f344db064573f9cfbeb43ff08106c`.
- Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
- Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
- Full existing validation: 1356 passed, 0 failed, in the permitted local
  multiprocessing environment. An earlier sandbox IPC failure is preserved
  separately in the run logs; no physical tolerance was relaxed.
- `inference_tier=approximate_recast`, `global_pvalue=null`.
- Important gaps remain: generic s-dependent nuclear matching, independent
  loop-induced constructions, broader factorized pole coverage, stable vector
  contact coordinates, and unresolved numerical cases.

The follow-on bootstrap branch must keep these results immutable. New theory
construction must declare its assumptions, truncation, channels and validation
scope; it cannot inherit the above numerical validation after changing physics.

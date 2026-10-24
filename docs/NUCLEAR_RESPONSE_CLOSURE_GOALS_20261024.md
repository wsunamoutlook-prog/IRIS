# O3/O12/O15 nuclear-response closure

## Authorized objective and frozen boundaries

Continue the existing amplitude-first implementation on the current branch.
Connect validated natural-xenon responses for O3, O12 and O15, including their
required interference, to the active search evaluator. Do not change LZ
observations, detector-response kernels, selections, backgrounds, halo,
unitarity policy, or proposal/DE budgets. Do not alter, restart or deploy over
the running cluster campaigns. Preserve their source and result identities.
No provider calls or new large search are authorized by this task.

Frozen dataset: 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e.
Frozen background: bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d.
Baseline evaluator: deterministic-evaluator-0.25.0.

## Investigation and implementation

1. Audit existing all-current response formulas, isotope density files,
   reference calculations and tests before building anything again. Separate
   formula availability, isotope coverage, independent validation and active
   evaluator integration. Explicitly track rare isotopes and finite energy range.
2. Include Phi-double-prime, M--Phi-double-prime, transverse Phi and all required
   O3/O12/O15 self/cross contributions. Preserve complex conjugation, p/n
   conventions, momentum signs and positivity without abs, clipping or invented
   responses. A hybrid M replacement requires a consistent interference model;
   do not combine inconsistent density and cross-response matrices.
3. Reuse established one-body NR matching and its remainder/velocity gates.
   Supporting new nuclear contractions does not certify additional unmatched
   relativistic amplitudes, O2, arbitrary s dependence or higher nuclear currents.
4. Add explicit typed missing-response feedback, separate from resolved physical
   failures and numerical failures. Missing capability must have null physical
   score, persist in memory as a capability gap, and not penalize physical-family
   preference. Cover both the unified agent and the contact comparison provider.
5. Version the evaluator and record nuclear backend/input hashes so old score
   caches and resumes cannot be silently reused. Preserve the historical hybrid
   backend as a named, reproducible baseline.

## Predeclared checks and acceptance

- Compare O3/O12/O15 and interference combinations against an independent
  implementation/reference (not only two wrappers around the same contraction).
  Formula-level relative tolerance 1e-10 plus explicitly documented absolute
  roundoff floor; nuclear-bank interpolation uses its independently declared
  tolerance and cannot be relaxed to pass this run.
- Exercise proton/neutron mixtures, complex phases, cancellations, elastic and
  both signs of splitting where existing matching permits. Test that unavailable
  isotope/energy/current inputs remain explicit capability failures.
- Run detector-folded controls and a bounded frozen-data before/after evaluation
  of fixed candidates if validation permits. Report changes in nuclear physics
  separately from search improvements; do not mix old/new ranking tables.
- Assert unchanged observation/background/detector hashes. Test feedback through
  the actual agent-memory/prompt path with no paid API calls.
- Run focused regression tests, then the repository validation suite. Preserve
  all prior reports and record exact commands, outcomes and remaining blockers.

Results remain approximate_recast with global_pvalue=null; numerical/reference
agreement is not a nuclear-uncertainty calibration or official LZ reproduction.

## Resolved integration choice (before fixed-data controls)

Use the existing refined GCN bank for all eight response channels of its seven
isotopes, not Helm M combined with shell-model M-Phi interference. Keep the
historical Helm-only density for Xe124/126 only where their missing Phi-driving
currents are zero; otherwise require exact-and-NR kinematic closure or return a
typed missing-input failure. This changes the nuclear-model baseline for old
contact amplitudes too; compare it explicitly and preserve legacy_hybrid.
The new run-level policy is contacts-only, with no per-candidate fallback to a
different nuclear model when an exchange is present. Source and policy hashes
separate all new scores. No deployment over the running random500 job.

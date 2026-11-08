# C startup repair and matched local A/C diagnostic — 2026-10-28

**Subsequent user revision:** move the physical experiment to the cluster, A/C 100 proposals each, using GPT-6.1 Sol. See [AC_CLUSTER100_SOL61_GOALS_20261028.md](AC_CLUSTER100_SOL61_GOALS_20261028.md). The local 1,200-point physical scan below was not launched; its mock protocol tests and scheduling repair remain useful. This file retains the original local design for provenance.

## Authorized objective and frozen scope

Fix the three-spin B/C scheduling path used by C: single-contact and multiple-contact proposals must both appear early. Do not finish a block of single-term proposals before allowing combinations. Preserve at least 25% forced exploration and deterministic resume. A/D remain historical controls. No cluster job, paid API call, physics change, data replacement, background change, or relaxed unitarity threshold is authorized by this diagnostic.

The user selected **six shared structures per arm, 100 parameter-point attempts per structure**: 600 A + 600 C = 1,200 attempts. Failed/unsupported attempts count against the same budget; record them separately from scored points. Tests and winner rechecks are separate from this search budget.

## Scheduling rule to implement

- Retain the first 72 slots' equal three-spin allocation, the existing elastic/endo/exo cycle, and C/P/CP coverage. Here C/P/CP denotes contact/pole/contact-plus-pole, not experimental arm C.
- Interleave contact cardinality strata across branch visits from the start. Each spin can reach a multiple-contact proposal by its second visit; it need not first finish all single-contact branches.
- Cycle strata across repeated visits as well, avoiding permanent correlation between a branch, interaction class, and cardinality stratum. Record the planned contact stratum even when a pure-pole slot has zero contact terms.
- After startup retain the independent forced-exploration clock (one slot in four), balanced spin/branch/stratum coverage, and adaptive exploitation using existing memory.
- Preserve the old schedule explicitly for replay/control; never rewrite historical attempts. Tests must exercise the real three-spin path, not only the older Dirac-only scheduler.

## Matched experiment

Freeze a manifest before either arm receives a score. Use each spin's one single-contact and one three-contact structure, alternating single/multiple across the six shared slots. This is a targeted parameter-search diagnostic within the supported contact subset; production pole support remains enabled and tested separately. It is not a representative survey of all amplitudes.

Both arms use identical structure, derivative degrees, kinematic branch, parameter bounds, detector/background inputs, and evaluator. A uses DE (25 population points and three generations = 100 attempts). C uses direct assistant-proposed points without DE, with at least 25 independent broad exploration points. Give both arms an identical initial population of 25 parameter points; C can use only its own resulting feedback for its remaining 75 attempts. No historical best-fit parameters or cross-arm winner parameters are supplied to C. Save all proposals and origins. This is a current-chat assistant pilot, not a real-API benchmark or a blinded experiment.

All masses span 1–100,000 GeV with logarithmic coordinates; splitting, coefficient bounds, matching checks and finite-domain unitarity gates remain those in the production materializer/evaluator. Existing response limitations are reported, not bypassed.

## Required evidence

1. Scheduling tests: early single/multiple availability for all spins; branch/stratum/class coverage; exploration under extreme adaptive weights; deterministic resume; old schedule remains selectable.
2. Run the repository validation command before physics scans. Refresh source-bound certificates under the new source; retain old ones. Record source, config, data, response and background hashes. Verify physics module bytes remain unchanged.
3. Complete both arms at exactly 600 attempts and report scored/unsupported/numerical/physical-failure counts and wall time.
4. For every matched structure, compare best total q, q from Poisson event bins, and q from auxiliary constraints. Where available split science/control-bin contributions. Verify q = q_bins + q_aux within 1e-7.
5. Independently replay each arm's winner. Preserve all historical artifacts; results remain approximate_recast and global_pvalue=null.
6. Explain whether any A/C difference is structure selection, parameter optimization, failures, or auxiliary-constraint relief. Six structures at 100 points do not establish general algorithm superiority or a discovery significance.

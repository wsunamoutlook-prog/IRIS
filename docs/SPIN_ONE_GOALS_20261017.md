# Massive spin-one extension and frozen-data three-spin comparison

Date: 2026-10-17. Continue the existing project; amplitude-first throughout.

## Objective and immutable inputs

Add massive vector DM to the existing scalar and Dirac scattering workflow,
including elastic and both signs of dark-state mass splitting. Run bounded,
reproducible differential-evolution comparisons with the existing LZ events,
measured EC/background assumptions and detector/nuclear inputs unchanged.
This compares alternative DM spin hypotheses; it does not introduce an
unidentified mixture of three simultaneously populated DM species.

Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`.
Events: `77ee32d20a94dae39bb97e89ea7791acf0f45734a02383f5e50351ee1e4e0429`.
Background: `bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`.
All inference remains `approximate_recast`; local/global p-values remain null.
No paid provider calls. Preserve previous code/results under logs and new run
directories; increment evaluator and require fresh validation before scans.

## Coverage contract, not an assertion of completion

1. Physical massive-vector polarizations, all three states including
   longitudinal; on-shell and completeness checks; explicit normalization.
2. A generic 36-dimensional spin chart for vector+nucleon scattering, with
   rank/factorization argument and numerical tests away from exceptional
   kinematics. Coordinate degeneracy is not a physical exclusion.
3. Finite regular covariant constructions and constrained polynomial F ASTs.
   Do not mistake generic rank for a complete local contact module. Record
   derivative order, mass dimensions, species and inverse-channel conventions.
4. A verified scoring subset with identity AND rank-two vector-polarization
   structures, independent p/n couplings and interference. General 36-direction
   nuclear scoring is a separate capability and cannot be asserted by schema.
5. Exact relativistic matrices versus analytic leading NR matching at physical
   and scaled kinematics; include transition corrections. Unsupported currents,
   cancellations exceeding accuracy and missing isotopes are unscored.
6. Spin traces in nuclear responses, rather than replacing 1/2 by 1 everywhere.
   Validate new rank-two contractions independently. No abs/clipping of
   negative physical responses.
7. Finite-energy helicity partial waves with quadrature/reconstruction and
   inverse-channel checks. A necessary perturbative bound is not a global
   S-matrix or UV-completion certificate. No massless Ward identity imposed on
   a generic massive vector. No P/C/CP assumption. Real/self-conjugate vector
   constraints require separate crossing implementation.
8. Existing pole/loop constructions are not automatically valid for new
   external states. Only explicitly factorized/cut-validated sectors can score.

## Acceptance and bounded execution

Run focused independent physics tests, the project validator, and the full
regression suite. Then run multiple seeded finite DE rounds for all three
spins and all three kinematic branches. Charge actual objective evaluations,
profiling starts, final audits and failed proposals separately. Preserve
starting controls and best existing examples as separately labelled checks.
Initial budget: at most 600 DE objectives, 60 final audits and 3000 nuisance
profile starts; finite refinements only if a concrete failure requires them.
No global optimum/completeness claim from a few DE rounds.

Final report: exact implemented amplitude/F space and dimensions; validated
versus unsupported channels; tests and error tolerances; unchanged hashes;
candidate/parameter comparisons; explicit data and nuclear-response blockers.
Raw likelihood improvement is not evidence selecting the particle's spin.

## Primary references to verify against

Durieux et al., arXiv:2008.09652 (generic vs local SCT bases);
Catena, Fridell, Krauss, arXiv:1907.02910 (spin-one tensor responses);
Gondolo et al., arXiv:2008.05120 (irreducible arbitrary-spin NR responses).

Pre-change snapshot: `logs/pre_spin1_20261017/source.tar.gz` and validation.

## Follow-up gate before the final comparison

The initial 0.16.0 run uses the twelve factorized I/R/Q x S/P/V/A directions.
An additional, independently checked pair of covariants couples the vector's
covariant spin current to the nucleon vector or axial current (JV, JA). Include
them only after full-spin matching, inverse channels, partial waves and their
interference with R pass. Check the standard spin-one nuclear contraction
against the independent Fortran reference before this enlarged space is scored.
The first run retains its loaded 0.16.0 code and source snapshot; subsequent
validation and runs use 0.16.1. No first-run result will be relabelled.

The follow-up is bounded to one additional three-spin, three-branch round:
144 DE objectives, six vector full audits and six fixed old-spin rechecks.
Together with the initial 432 objectives and 54 audits this is at most 576
DE objectives and 66 audits (a documented increase from 60 to accommodate the
six fixed controls). No toys or real API calls. Raw improvements across these
adaptively selected spaces are not globally calibrated discovery statistics.

For a fair current-level follow-up, also expose the already implemented regular
Dirac AA and AV covariants in its DE coordinates. They are not new independent
spin directions: they are correlated combinations in the 16-direction chart.
Give them the same leading NR coefficient normalization as vector JA/JV.
The six old-spin follow-ups perform bounded DE as well as final rechecks, with
one finalist each; the three vector follow-ups audit two finalists each. The
overall 576-objective / 66-audit caps are unchanged.

Each follow-up initial population includes one dense coefficient vector, so
DE is able to vary every declared coordinate; a coordinate zero in every
initial member would otherwise remain frozen under differential mutation.
This enables exploration but does not establish convergence. Retain all
starting vectors and the actual varying-coordinate count. After the nine
finalists are chosen, reprofile each from three fresh nuisance starts with a
prespecified maximum q spread of 0.001. These are optimization checks, not
new hypotheses or pseudoexperiments.

## Concrete numerical failure and bounded recovery

The nine fourth-round cells and 12 final audits completed, but the subsequent
multistart check stopped on a nuisance-profile KKT residual of 5.3277e-5
(gate 5e-5). The largest interior residual was the tightly constrained
lambda_PN parameter; the NLL had stopped changing at floating-point precision.
Preserve this failure and all previous results. Permit at most 100 additional
profile starts, with no new DE objectives or theory proposals, to recheck all
nine finalists uniformly. Use a bounded diagonal-curvature restart only when
the ordinary three profile attempts fail, then require the original core KKT,
independent NLL and q-spread gates. Do not relax tolerances or alter priors.
The original 3000-profile overall budget and 576-objective / 66-audit caps
remain in force. Record the recovery and the failed attempts separately.

After fixing this concrete convergence issue, replay the two fourth-round
optimizer-failure points from their saved coordinates. They remain separately
counted numerical retries, not new agent proposals or new DE evaluations.
Use the same data, physics, bounds and KKT gate. If a replay can beat a
finalist, allow at most two additional full physical audits (total <=68)
before revising any ranking. All recovery and replay profile starts together
must remain below 100. Preserve original unscored records.

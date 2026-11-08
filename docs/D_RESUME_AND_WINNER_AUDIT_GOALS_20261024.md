# Resume D only and audit its q = 9.093816 candidate

## Authorization and frozen scope

The user requested that D continue and asked why its raw q exceeds 9. A/B/C
remain stopped. Keep D's precommitted 100 proposals, 100 parameter attempts per
constructed proposal, 10,000-point ceiling, 8 CPUs, no memory and no API calls.
Do not change amplitudes, nuclear responses, experimental data, backgrounds,
unitarity gates, scoring or the random proposal manifest. Keep the original
stopped run immutable and make a verified continuation snapshot.

## Interrupted work

First verify the old Slurm job has exited. Preserve completed round and point
results and all reservations. Missing results for already-reserved DE/physics
work receive an explicit infrastructure_interrupted record with q/reward null;
they are not numerical or physical rejections, and are not silently replayed.
Require all missing reservations to belong to the single interrupted round.
Refuse to reconcile provider or profile work automatically. Saved results with
missing completion entries are reconciled by the existing ledger. The resume
must pass the original source/input gates and relevant recovery tests. Retain
the remaining portion of the original 72-hour allocation, not a fresh 72 hours.

## Winner audit

Identify the actual highest-q parameter point, not the highest-reward point.
Compare D with the frozen C winner using the same source and input hashes.
Check uncached fixed-point reproduction, profile convergence, null likelihood,
per-bin q reconstruction, response coverage, matching and unitarity evidence.
Inspect the selected covariants and polynomial coefficients, physical recoil
shape and detector-bin signal weight. If feasible, run bounded fixed-parameter
ablations to separate kinematics, coefficient dressing and interference. These
are diagnostic evaluations in a separate ledger, not additional D search points
or independent nuclear/experimental validation. Do not feed their results into D.

Report raw q and complexity reward separately. Do not call raw q a significance,
declare an optimum, or infer that random search is intrinsically superior from
unequal structural priors. All experimental results remain approximate_recast,
global_pvalue=null. State any numerical, response or interpretation limitations.

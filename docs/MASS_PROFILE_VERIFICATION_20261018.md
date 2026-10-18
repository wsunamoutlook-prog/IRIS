# Post-scan verification, specified before independent controls

This supplements the immutable scan protocol without changing its likelihood,
data, background model, parameter space, or DE settings.

1. Re-evaluate the historical three winners and each completed mass/spin
   winner with `UnifiedEvaluator`, its original unscaled nuisance optimizer,
   and its original null-fit starting point. Require a converged native fit
   and absolute disagreement in signed q below 1e-4. Record failures rather
   than treating them as exclusion. If this tolerance fails, use the scan
   nuisance optimum as an additional native start, report both starts, and
   investigate the difference before interpretation.
2. Check every work journal and its immutable result hashes, frozen experiment
   hashes, fixed masses, branch membership, fitted partial-wave ceiling, and
   profile convergence. Count DE proposals, distinct physics evaluations,
   nuisance profiles, objective evaluations, and unfinished reservations
   separately. Report DE termination flags and bound hits separately from
   convergence of the inner nuisance fit.
3. Re-run a completed cell and require its journal hash and counters to be
   unchanged. This tests reuse without another physical evaluation.
4. A floating-point endpoint can leave the declared interval by a few ulps
   when SciPy maps its normalized DE coordinates back to physical units.
   Preserve the original unscored proposal. A separate endpoint-control job
   may clip *only* violations below 1e-10 times max(1, bound magnitude), then
   evaluate the exact endpoint with the native solver. This is numerical
   coordinate repair, not a physical alteration or clipping of a rate.
   Never change the frozen scan journal or silently replace a scan score.
5. If the three spins' best coordinates differ, evaluate common coordinates
   as an extra check before interpreting any difference as spin sensitivity.
   In these specific P/SP/I*P families the dark-spin spectator produces the
   same leading O10 response; that fact does not extend to arbitrary amplitudes.

No calibrated mass confidence intervals, sigma values, or global p-values are
derived from this finite optimization. The likelihood remains approximate_recast.

## Interruption recovery record

The original execution ended with four cells holding incomplete local DE/physics
reservations: s1/500, s1/300, s0/400, and s05/5000. The ledger correctly refused
automatic retry. Their original files were moved, without content changes, to
`benchmarks/mass_profile_20261018/interrupted_attempts_20261018/`; the checksum
manifest records 436 DE reservations, 423 physics reservations and eight unknown
outcomes. These costs are separate from the completed production campaign.

The bounded recovery launcher `benchmarks/mass_profile_interruption_replay_20261018.py`
runs exactly these four cells afresh (at most 768 additional DE evaluations),
using the identical frozen driver, source, data, seeds and per-cell settings.
It verifies the archived hashes before starting. No unknown prior score is filled
in, no completed historical result is overwritten, and no free retry is claimed.

Two later vector cells (s1/2000 and s1/3000) were owned by separate bounded
workers when the main dispatcher reached them. The per-cell lock rejected those
duplicate dispatch attempts before any new work reservation. The owners continue
the original cell calculations; these scheduling messages are not failed
physics evaluations. Their logs remain intact. After all 36 summaries exist,
`benchmarks/mass_profile_resume_check_20261018.py` reruns the canonical full-grid
command, requires exit status zero, and checks that every summary/journal hash
and work counter is unchanged.

## Completed checks

All 36 cells finished. The full-grid replay exited successfully with unchanged
journal and summary hashes, unchanged counters, and zero new physics calls.
Its `driver_sha256` denotes the replay verification script; the frozen physics
scan driver's hash is recorded separately in each cell's `contract.json`.

The final native controls passed all 39 original-versus-native q comparisons;
the largest absolute difference was 4.202775e-9 against the predeclared 1e-4
tolerance. The 36 common-coordinate comparisons also passed, with a maximum
within-mass spin spread of 7.828476e-10. All 51 roundoff endpoint comparisons
were scored; none improved on the corresponding scan winner. Comparisons can
reuse identical native cards: the control ledger records 81 physics calls and
107 profile calls, with zero unresolved work. These controls are independent
of the scaled nuisance optimizer, not independent experimental validation.

`controls/provenance.json` binds the control summary to evaluator 0.20.1, the
unchanged core source and experiment hashes, and the executed control function.
The original interrupted reservations remain unknown and separately counted.

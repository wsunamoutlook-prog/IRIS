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

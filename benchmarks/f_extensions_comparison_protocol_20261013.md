# Pre-fit protocol: F-vector extension comparison

Freeze the 2026-10-12 activity_selection measured-EC likelihood and the existing
49 detector gain kernels. Use evaluator 0.9.0 after full required validation;
the source hash is saved by the run contract. Keep the historical 0.8.1 run.

Three assistant-file feedback rounds, at most four cards per round and twelve
physics calls. No external provider, paid calls or toys. This is an assistant
choosing proposals using saved actual feedback, not a benchmark of LLM quality.

Round 1: rerun the identical historical SS/delta=350 reference and the previous
best elastic AV*x^3 card. Add AA and AV Dirac transitions at 1000 GeV and 350 keV.
The common amplitude scale and the same background/detector nuisances are
profiled. Structure, mass, splitting and polynomial choices are discrete
proposals, not a completed continuous mass/splitting scan.

Round 2: inspect round-1 feedback. Include a matched scalar-pole SP tree/one-loop
pair to isolate the effect of a declared XY self-energy. Use m_med=1 GeV,
m_X=.1 GeV, m_Y=.2 GeV, kappa=2 GeV; reject on any perturbative or angular
convergence failure. Diagnose one y-dependent F and the isolated sixteenth
direction, retaining computed free-nucleon jets and explicit nuclear blockers.
Those diagnostics cannot receive a fake reward.

Round 3: use actual feedback to select a non-SS transition family and investigate
bounded mass/splitting or momentum-dressing changes, recording the rationale.
This adaptive choice is not a pre-fixed hypothesis test.

After the run: recompute NLL and reward independently; check likelihood gradients;
restart fitted points from distinct coordinates; halve energy-integration steps.
Predeclared tolerances: independent NLL 1e-8, scaled gradient 2e-4, restart NLL
1e-3, spectrum-integrated count relative and normalized-shape TV 1e-4.
Do not relax these silently. Preserve failed checks and diagnose them.

All experimental outputs remain approximate_recast. Both p-values are null.
No discovery claim, global optimum, general UV completion, all-loop result or
precision high-q nuclear prediction is inferred from these comparisons. Fermi,
CMS and XENON are not automatically assigned a score for a new nucleon amplitude
without a validated cross-channel mapping and corresponding detector response.

## Recorded numerical repair, before the refined campaign

The 0.9.0 AA/delta360 spectrum failed the count tolerance: halving 0.5 keV to
0.25 keV changed its selected count by 1.7797e-4. The original run, diagnostics
and scores are preserved. Version 0.9.1 adds bounded response-weighted integral
convergence at 1e-5, independently tested by composite Gauss integration split
at interpolation knots and halo-support endpoints. The original 1e-4 final
count/shape tolerances are unchanged. Re-evaluate all twelve cards under a new
source contract; read each round's actual updated feedback before resubmitting
the next paired comparison/refinement. This rerun tests numerical repair, not
an additional twelve independent structures or a new search policy.

One alternate optimizer start failed its original KKT gate despite a close
NLL. The independent review now allows at most three recorded refinements from
that point, matching the production retry policy. The KKT and 1e-3 NLL criteria
are unchanged; failed attempts remain in the artifacts.

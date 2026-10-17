# Public-input conditional LZ analysis, 2026-10-11

## Authorized question

Continue with released LZ observations, published PREFIT background estimates,
and explicitly conditional response models. Measure sensitivity to background
assumptions without claiming to reconstruct unavailable calibration tails.
Keep the existing amplitude-first theory and fixed candidate cards unchanged.

## Finite scope

1. Freeze previous source/validation evidence and reuse response integrals only
   after verifying the generating source and input hashes.
2. Add a validated Gaussian constraint on a linear combination of nuisance
   parameters, so the sum of science ER group yields can use the published
   expected ER total and uncertainty. Assume independent component rate errors
   for the baseline; show the effect of doubling that uncertainty and removing
   it. Do not infer an ER spectral shape from a total-rate constraint.
3. Refit four already evaluated amplitudes: constant density at delta=300 and
   350 keV, q-squared elastic density, and the previously selected correlated
   contact card. This is conditional re-evaluation of selected candidates, not
   a new search or an independent validation sample.
4. Use a fixed moment-response baseline; separately test a 1% broad ER mixture,
   broad accidental/MSSI shapes, an MSSI rate stress, coarse ER partitioning,
   and the existing latent-response alternative. These are selected stress
   cases, not calibrated official nuisance uncertainties or an envelope with
   known statistical coverage. Keep a finite declared fit budget.
5. Save per-case fitted nuisance values, convergence diagnostics, background
   contributions near the published candidate, profile improvements, source
   and data hashes, and a readable sensitivity table/plot.

## Likelihood boundary

The science, prompt-veto and delayed-veto samples are disjoint Poisson samples
with shared nuisance parameters. Released limits/significances and Fig. 5
post-fit background estimates are comparison information only, not additional
likelihood factors for these events. Gaussian PREFIT estimates are external
constraints under declared covariance assumptions. The prompt/delayed transfer
and all selected 2D background shapes remain approximations.

The added science ER total is the sum of the published ER expected counts;
its default sigma is the quadrature sum of their published science uncertainties.
This is an assumed diagonal covariance, not a released joint covariance.
Total-rate information does not supply component spectra or extreme-tail PDFs.

## Acceptance and scientific limits

- Independent analytic and finite-difference checks for the new auxiliary term;
  strict schema rejection of invalid coefficients, covariance and references.
- Full project validation before fits. Nonconverged fits remain numerical
  failures and cannot become physical exclusions or rankings.
- Repeated-start/profile checks; a no-signal fit must be available for every
  condition. Report q0 only as an uncalibrated profile improvement, with local
  and global p-values null and official_reproduction=false.
- Candidate-bin contributions describe this histogram cell, not a continuous
  event likelihood, an event classification, or a probability that the event
  is dark matter. No discovered significance or background-only p-value.
- Preserve historical outputs. No theory expansion, paid provider calls,
  large toy ensembles, or unbounded optimization.

## Deliverables

A reproducible runner and input/protocol manifests; tests; conditional-fit
artifacts and CSV; a short report of robust and assumption-dependent results;
specific remaining detector-input gaps. Do not claim precise ER-tail validation
or the official event-level LZ likelihood.

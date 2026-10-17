# LZ EC and rare-background closure, 2026-10-12

User-authorized scope: improve EC and AC/MSSI background constraints, compare
the existing fixed amplitude candidates and fitted parameters, and validate the
calculation. Keep the amplitude, matching, nuclear response, halo and signal
response code unchanged. No external provider calls or messages.

## Deliverables and boundaries

1. Audit primary LZ and EC papers and released inputs, preserving source files,
   provenance, selection definitions and correlations. Separate measurements
   from model assumptions. Do not double count validation data and published
   priors based on the same information.
2. Construct an explicitly conditional EC line-response model using published
   energies/branching and charge-yield information where applicable. Separate
   ordinary ER from EC; missing selected branch weights or tail calibration are
   scenario assumptions, not measured constraints.
3. Use disjoint AC/MSSI control counts only with declared transfer assumptions.
   Remove overlapping rate constraints when using their underlying controls.
   Do not treat nested volumes as independent or use science-region counts twice.
4. Fit a finite fixed menu: existing SS delta=300/350 keV, elastic q-squared,
   and one existing elastic vector card. Compare baseline, rate/control-only,
   EC response and declared transfer/tail alternatives. No new theory search.
5. Run complete validation before fits; test analytic likelihoods and gradients,
   normalization and numerical convergence, independent endpoint likelihoods,
   alternative starts, diagnostic region masking and bounded synthetic recovery.
   Preserve numerical failures. Small toys are not significance calibration.
6. Report candidate ordering, fitted signal count/coupling, component counts and
   nuisance pulls, distinguishing altered auxiliaries from comparable objectives.
   Inference tier remains approximate_recast; local/global p-values are null.
7. Save a concrete missing-input list, reproducible command, source/data hashes,
   numerical evidence and historical preservation checks. Do not overwrite old
   reports, datasets or results.

Initial budget: at most 12 background conditions, 4 fixed candidates, 3 starts
per profile, 2400 objective calls per attempt, and 20 synthetic recovery fits.
Any adaptive numerical repair must be documented. No large bootstrap campaign.
Numerical targets: independent NLL agreement 1e-8; projected KKT 5e-5;
template refinement relative L1 1e-3 and tail-bin relative 1% where resolved;
repeat-fit delta NLL 1e-3. Failed checks remain failures, not exclusions.

Success means a tested conditional analysis with explicit identifiability and
data limits; matching the official significance is not an optimization target.

## Bounded follow-up declared after the endpoint fits

The 0 and 1% EC-tail endpoints changed the fitted signal materially. Add three
diagnostic fractions 0.0001, 0.001, 0.003 with the same two existing signal cards
(delta350 and elastic q-squared): three null plus six signal profiles. This is
a descriptive interpolation of an unmeasured tail scenario, not a new theory
menu, an empirical tail prior, or significance calibration. Original 12 main
conditions and all outputs remain fixed. Store this follow-up separately.

Selection audit: the listed branch probabilities leave small unlisted remainders
whose selected fractions need not be small. Compute explicit acceptance bounds
and pre/post-selection tail fractions. Compare fixed selected yields with fixed
relative activity (anchored to the same q-ratio=.9 proxy) for q-ratio=.8 and the
1% tail, using the same two cards: two null plus four signal profiles. These six
additional profiles test a normalization assumption, not a new detector calibration.

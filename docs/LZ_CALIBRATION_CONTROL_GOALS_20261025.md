# LZ response mismatch and calibration/control audit

## Authorized scope

Diagnose the published ER/NR band mismatch and ordinary-ER underprediction,
then connect only defensible calibration and control information to a bounded
diagnostic likelihood. Keep amplitude-first theory, observations, nuclear
response, unitarity and existing cluster jobs unchanged. No new theory search,
paid API calls, automatic promotion of a response, or fitting a tail width to
the anomalous event. Preserve all historical results and raw files.

## Questions and gates

1. Independently verify Fig. 2 coordinates, curve identity and percentile
   definitions; audit the exact NEST parameters, corrected/uncorrected units,
   position/field, energy spectrum and cuts. Compare discrepancies with public
   upstream simulations. A numerical match to an assumed model is not an
   experimental validation. Do not relabel percentiles to force agreement.
2. Identify whether ordinary-ER disagreement is due to response shape, the
   flat-energy approximation, slice normalization/selection or control-sample
   transfer. Save per-sample/bin contributions and reproduce likelihood values.
3. Audit which calibration observations, errors and correlations actually
   exist. Official model curves and post-fit totals are not independent
   auxiliary measurements. A plot-reading tolerance is not an experimental
   Gaussian uncertainty; do not fabricate a covariance or double-count events.
4. Use the existing disjoint prompt/delayed/control samples with their measured
   auxiliary constraints. Add an explicit held-out-region/control-only mode,
   with immutable sample masks and predictive diagnostics. Do not call a
   high-S1 science prediction constrained if its ER normalization is left
   unidentified by the controls. Exclude or label unidentifiable predictions.
5. Only after numerical tests may bounded control fits be run. Report exact
   objective reconstruction, optimizer/KKT status, and sampling uncertainty
   separately from response-model uncertainty. Missing calibrations or transfer
   matrices remain blockers, not pass. Response changes need new hashes.

## Initial finite work and evidence

Reuse the 2026-10-25 upstream MC and stored moment/non-Gaussian templates.
Use further small, independently seeded NEST checks only to resolve identified
configuration questions; no brute-force simulation of a 10^-9 tail. Start with
the stored nominal response and published gain/EC measurements. Any extra
response/spectral variation is an explicitly bounded diagnostic with source
and no fitted scientific preference. Fit controls and ordinary-ER subsets
before evaluating the reserved high-S1/NR-like region. Existing anomaly data
have already been seen: this is a retrospective diagnostic, not a blind test.

All science outputs remain approximate_recast, global_pvalue=null. No new DM
ranking or significance is required. Deliver an executable audit/test path,
clear failure localization, calibration/control provenance, and a report of
what is fixed and what still needs collaboration inputs.

## Evidence-led finite extension

The pinned public execNEST driver explicitly uses ER SkewnessER=0, while the
library-default driver used -999 (the LUX model). Test that fixed alternative
without fitting skewness to science. Its full-detector MC has already failed
the full published 10/90-band test, so this is a configuration diagnostic,
not an automatically accepted official response. Rebuild ER/EC/MSSI coherently,
retain unchanged NR, and verify quadrature before two more background-only
masked fits. No new anomaly fit or ranking. Record each branch identity and
explain zero-count Monte Carlo as an upper bound/insufficient statistics,
never a zero physical probability.

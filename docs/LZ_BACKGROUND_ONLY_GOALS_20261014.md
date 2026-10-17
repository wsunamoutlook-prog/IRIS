# LZ background-only comparison: fixed current amplitudes

## Question and scope

Can background alternatives supported or bounded by the existing public-input
analysis remove the conditional preference for approximately one DM event?
Use the same released coordinates and the same four verified amplitude endpoints
as the current paper. Freeze their masses, splittings, relative couplings,
coefficient functions, NR spectra and signal response. Fit their common signal
normalization and background/calibration nuisance parameters. No new theory
search, no API calls, and no significance toys.

This is a conditional `approximate_recast`, not an official reproduction.
Both local and global p-values remain null. No arbitrary broad-tail component,
width inflation, event-centred background component, or extra invented Gaussian
measurement is permitted.

## Inputs and preservation

- Current endpoints: `benchmarks/f_de_metadata_verified_20261013/candidate_01`
  through `candidate_04` (paper C1, C2/AA control, R3b, R3c).
- Frozen observations / measured EC response: existing
  `lz_ec_measured_bank_v3_20261012` and `LatestFEvaluator` specification.
- Hash all reused response arrays, signal arrays, endpoint records, input
  configuration and relevant source. Verify input hashes again after execution.
- Keep all historical files unchanged; write a separate driver and output tree.
- Run the project's prescribed validation before the profile comparison.

## Prespecified background conditions

1. `reference`: reproduce the current measured-input, source-activity model.
2. `split_selection`: separate bounded low/high-energy Xe124 extra survival.
3. `correlated_errors`: existing alternative L/M measurement-error correlation
   and gain correlation -0.8; unknown covariance diagnostic.
4. `I125_other_high`: unresolved higher-shell energy 36.5 rather than 35.5 keV,
   retaining the same residual branching probability.
5. `high_charge_0p8` and `high_charge_1p0`: reuse existing high-energy EC mean
   response banks. These are conditional assumptions, not a measured interval.
6. `transfer_half` and `transfer_double`: change only the MSSI control-to-main
   transfer by 0.5 and 2, as in the previous public-input audit. No measured
   confidence interval is assigned.
7. `control_contamination`: allow nonnegative additional contamination in the
   12 disjoint MSSI control bins, with the previous finite bounds. This does
   not add an unconstrained component in the science sample.

All conditions retain observed counts, auxiliary datasets and signal kernels.
Each condition gets its own refitted H0 and four refitted H1 endpoints with
identical nuisance assumptions between H0 and H1. Covariance-change conditions
must not be ranked by raw total NLL across different auxiliary models.

## Quantities to report

- H0/H1 NLL, uncalibrated q=2(NLL0-NLL1), fitted selected DM yield and common
  amplitude scale; ranking among these four fixed endpoints only.
- Background component expectations in the candidate bin and in the previously
  declared known-event diagnostic window S1c>=450, log10(S2c)<=4.
- Additive likelihood-improvement contributions from that window, the rest of
  science data, veto/control samples and auxiliary constraints.
- Measured-nuisance pulls and unknown-efficiency boundary behavior.
- H0 fits excluding BOTH counts and expectations in that window for reference,
  split-selection and high-charge-0.8 conditions. Extrapolated window counts
  are post-selection diagnostics, not a blind discovery test or tail limit.
- No interpretation of expected background counts as event-origin probability.
- State explicitly that a fixed moment response cannot certify a true rare tail.

## Finite budget and checks declared before fitting

- Nine conditions x (one H0 + four H1) = 45 primary profiles.
- Three leave-window-out H0 fits and six alternate-start checks.
- At most 90 total profile attempts, at most 5000 objective evaluations each.
  Preserve failed attempts and use at most three attempts per endpoint.
- Require optimizer convergence and KKT residual <=5e-5. An unresolved result
  is not a physical exclusion and is not assigned reward.
- Reproduce reference q within 1e-3 and yield within 1e-3 absolute.
- Independent Poisson/Gaussian NLL arithmetic agreement <=1e-8; decomposition
  closure <=1e-8; compare identical H0 predictions across candidate templates.
- Selected gradient checks: scaled finite-difference error <=2e-4.
- Alternate-start NLL agreement <=1e-3; positive finite predictions and correct
  disjoint sample counts; original source/input hashes unchanged.
- Reuse audited response banks. Direct EC quadrature checks at selected new
  endpoints: |deltaNLL|<=1e-3, normalized template L1<=1e-3, candidate-cell
  EC relative error<=1%. These validate numerics within the same response model.

Results cannot establish background completeness, an empirical confidence band
for missing tails, a DM discovery, or the identity of the particle.

## Recorded optimizer continuation

The first run reproduced all four reference endpoints, then a cold-start H0
check reached NLL within 3e-8 of the reference but failed the unchanged 5e-5
KKT threshold after three attempts. Its outputs and driver snapshot remain in
`benchmarks/lz_background_only_20261014/`. The continuation uses distinct feasible
starts displaced 20% toward the nominal initial point; a final retry can displace
a stalled solution 1% toward that point. No likelihood, physical parameter bound
or convergence tolerance changes. The 90-attempt cap includes the first run.

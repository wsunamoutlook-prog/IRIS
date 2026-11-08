# LZ calibration/control inputs needed after the configuration audit

This list concerns the locally verified v1 release and pinned public NEST
commit. It is not a claim that no other public resource exists anywhere.
No request has been sent to the collaboration.

## Smallest useful collaboration handoff

1. **One reproducible Fig. 2 generation card and its numeric curves.** Include
   NEST commit, `GetQuanta(..., SkewnessER=...)`, ER/NR yield and fluctuation
   vectors, density/field, position distribution, position correction, S1/S2
   calculation modes, energy endpoints and weighting, selection, and the exact
   conditional-mean/percentile algorithm. In particular, establish whether the
   explicit `0.` in public `execNEST` or library default `-999.` was used.
   Those choices change the ER lower tail substantially. Neither choice has
   reproduced all of the stated mean/10/90 comparisons in this audit.

2. **Calibration observations with their selection/normalization.** A binned
   ER/NR calibration histogram with observed counts, source labels, exposure or
   conditional-normalization convention, cuts and uncertainties would suffice
   initially; raw waveforms are not required. Source spectra/weights and spatial
   averaging must accompany it. Model curves alone cannot supply a calibration
   likelihood or an independently measured rare leakage probability. If only
   fitted parameters can be released, provide their covariance or nuisance
   variation templates, including the response/efficiency correlations.

3. **Selected PDFs for one fixed model and the main backgrounds**, separately
   for science, prompt veto and delayed veto: ordinary ER components, Xe124,
   I125, neutrons, neutrinos, AC, wall MSSI and reverse-field MSSI. Give bin edges,
   units, whether each PDF is normalized before/after selections, expected
   yields, and the transfer relations. One fixed O1 model would already test
   the full forward calculation. Do not need the entire discovery pipeline.

4. **High-energy NR kernel/selection variations.** Prefer selected
   `K(S1c,S2c|ER)` or its position/time-integrated equivalent around 200–330 keV,
   with efficiency and correlated variations. Public yield/width parameters,
   a nominal curve, and a 50% efficiency anchor do not determine the complete
   selected kernel or its uncertainty.

## What the present adapter actually constrains

| Input | Present use | Still missing |
|---|---|---|
| Science / prompt / delayed observations | Disjoint Poisson samples; mask can exclude all or high-S1 science | Component-specific selected PDFs and exact transfer model |
| AC UDT and disjoint MSSI controls | Existing count terms, once each | Selected shape and energy/position-dependent transfer uncertainties |
| g1/g2 errors and measured L/M charge ratios | Existing auxiliary terms; moment branch profiles their effects | Joint response covariance; high-shell EC tail calibration |
| Aggregated ER prefit constraint | Sum of published component means and variances, assuming independent errors; once | Component covariance and a source-spectrum/acceptance model connecting 17 independently normalized S1 strips |
| Xe124 half-life and I125 fractions/rate | Existing source/branch auxiliaries with their stated assumptions | Current-run selected EC distributions and I125 activation/selection information |
| Neutron tagging information | Shared partition parameters and control samples | Detailed material source/transport and selected spectra |

The current ER strip parameters count already-selected science events. They
are not the unselected ER source rate. Extrapolating a tiny raw response
probability into a selected-bin background therefore also requires a validated
source/selection model. The broad total-ER auxiliary does not resolve this.

For the held-out `500 < S1c < 550` strip, the existing delayed/science ER transfer
is 0.0294451 and the delayed sample contains zero events. A conservative
zero-count bound at a *fixed* transfer is `-log(0.05)/0.0294451 = 101.74`
science ER events. This is not a full-systematics upper limit, and the complete
joint likelihood also has the total-ER auxiliary. It illustrates why an empty
control strip cannot establish a tiny science background or calibrate its
distribution across S2.

Primary specification: [LZ analysis and Supplemental Material](https://arxiv.org/html/2609.02823v1).
Pinned code: [public NEST execNEST](https://github.com/NESTCollaboration/nest/blob/541b6430dae6ea289cf110c99f174a9187f7fdee/src/execNEST.cpp).

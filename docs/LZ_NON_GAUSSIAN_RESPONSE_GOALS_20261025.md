# LZ non-Gaussian response refinement

## Objective and boundaries

Retain the publicly specified EFT2024 recombination distribution instead of
compressing it into a two-moment S1/logS2 Gaussian. Test against independent
upstream NEST draws and the published calibration-band summaries, using fixed
parameters, never fitting a tail-width parameter to the anomalous event or q.
Keep theory, nuclear responses, halo, observations, auxiliary measurements,
agent policy and cluster jobs unchanged. Preserve all previous response bundles,
rankings and failed checks. No live API or broad theory search in this task.

## What counts as agreement

The paper defines flat-energy bands at fixed S1c and gives mean and 10–90%
curves (Fig. 2). Its textual 6.7-sigma separation does not specify the precise
conversion used for a non-Gaussian tail. Report mean, median, q10/q90 and
CDF-equivalent z separately. The old `abs(z_proxy + 6.7) < 0.5` check is not a
valid experimental acceptance test until definitions are matched. Correct that
interpretation through a new report; do not overwrite historical records.

Public sources: arXiv:2609.02823v1, especially Fig. 2 and Tables S3–S5; pinned
NEST commit 541b6430dae6ea289cf110c99f174a9187f7fdee. Use archived originals.
Inspect the actual release for numerical band/calibration data before treating
plots as measurements. Any digitized plot comparison is explicitly approximate,
with predeclared reading tolerances, and is not used to tune the model.

## Bounded work

1. Export analytic latent parameters from the unchanged upstream EFT2024
   yield/fluctuation code; identify rounding, ion-partition, skewness and
   detection assumptions. Reuse the older latent integration only where its
   assumptions are still valid. Preserve non-Gaussian recombination and exact
   log-coordinate integration. Document remaining approximations.
2. Check normalization and integration convergence, then compare whole 2D
   histograms and populated lower-tail regions to independent GetQuanta and
   binomial detection draws. Ordinary finite MC does not validate a 6-sigma
   probability. Target L1 <= 0.05 for populated histograms; tail agreement must
   account for counting uncertainty. Numerical quadrature targets: <=0.2%
   relative per-bin above 1e-12 and <=0.02% integrated relative L1, as in the
   existing latent protocol. Any changed criterion gets a new retained version.
3. Compare old moments, new moments and new latent response at fixed S1 and
   energy, reporting quantiles and available official references. Separate
   implementation validation, public-model agreement and experimental validation.
4. Only a numerically validated branch may enter finite fixed-model likelihood
   comparisons. All affected ordinary ER/EC/MSSI/NR templates must use a coherent
   response version. Preserve measured source counts; no arbitrary tail mixing.
   If full-template rebuilding is blocked, deliver the tested response and
   exact blockers; do not silently promote mixed old/new templates.
5. Keep the main search on a versioned, explicit response until the new branch
   has passed its stated gates. Run appropriate tests and full validation before
   physical fits. Cache/source identities must distinguish every changed branch.

## Deliverable

An executable bounded validation script, saved numerical and MC checks, band
comparison plot/table, fixed-model comparison if its gates pass, and a report
distinguishing what became closer to official results, what remains unverified,
and which public/selection inputs are still required. All experimental results
remain approximate_recast with global_pvalue=null; no official-reproduction claim
without the corresponding evidence.

## Bounded conditional fit protocol

After the numerical checks pass, compare the existing EFT2024 moment response
with the non-Gaussian branch at two **frozen** amplitudes: isoscalar O1 at
m=1000 GeV, delta=300 keV, and the stored D14 candidate. There is no parameter
or structure search. Both fits fix gain1_z=gain2_z=L_z=M_z=0; they profile the
remaining existing background/source/tagging and signal-normalization parameters
at the unchanged KKT tolerance. Consequently these numbers must not be directly
ranked against earlier fits that profiled those four calibration coordinates.

Rebuild ordinary ER, NR signals, neutrinos, each neutron template, EC and MSSI
together at that conditional calibration point. For EC, retain the previous
charge redistribution (Ng,Ne)->(Ng+(1-r)Ne,rNe) and apply it before detection to
the latent quanta law. The measured shell means and high-shell conditional
ratio 0.9 are unchanged. Check charge conservation, identity at r=1, covariance,
probability normalization, and quadrature. Reject unphysical transformations;
do not clip them. This is a sensitivity calculation under a declared EC shape
assumption, **not** a new EC-tail calibration or a full nuisance replacement.

Direct NEST GetS1/GetS2 simulations use the public card at a stated fixed
position, not the experiment's full position/time/selection integration. A
post-comparison exploratory check of 15.865/84.135% versus the published dashed
curves tests a possible percentile-convention discrepancy; it cannot redefine
the official 10/90% caption or replace the original acceptance test.

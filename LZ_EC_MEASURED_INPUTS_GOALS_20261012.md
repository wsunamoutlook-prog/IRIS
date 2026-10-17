# LZ EC: measured uncertainties and selection, 2026-10-12

Continue the existing analysis; do not edit theory, amplitude cards, matching, halo, nuclear response, historical results or raw inputs. No provider calls, messages, new theory search, arbitrary broad-tail mixtures, or invented uncertainty priors.

Audit primary public measurements and their dataset/selection overlap. Incorporate only applicable auxiliary data, distinguish central-model assumptions from measurements, and do not reuse science postfits as independent calibration. Keep low-energy L/M calibration separate from unmeasured KK/I125 high-energy response. Gains shared by all affected detector components; published NR acceptance must not be assigned to EC.

Construct a bounded measurement-constrained response likelihood. Apply geometrical ROI selection before normalization; couple selected rates to response/branch changes. Investigate whether the earlier independent Xe124 half-life and abundance can constrain source activity, leaving unavailable non-ROI efficiency explicit rather than treating it as measured. Unknown parameter correlations and cross-run transfers must be declared and checked. Scope of any tail bound is conditional on the chosen response law; unknown distributional tails remain uncalibrated.

Compare the same four fixed amplitude cards before/after; report normalization/coupling changes, not a new mass or spin determination. Require independent NLL/gradient, quadrature/interpolation, efficiency bookkeeping and alternate-start checks. Run full validation before fits. Preserve old results and source snapshots; bump evaluator for changed evaluation; new hash-bound outputs only.

Initial bounded budget: at most 80 data profiles (including null, alternative-start and finite diagnostic checks), at most 12 synthetic fits, 5000 objective evaluations/profile, no significance toys. Permit a documented finite expansion only for resolving actual numerical failures. Tolerances before fitting: endpoint NLL 1e-8, gradient relative/absolute 2e-4, template L1 1e-3, resolved candidate-cell probability relative 1%, alternate-start delta NLL 1e-3. If interpolation cannot meet these, use exact endpoint evaluation and refinement; numerical failure is not physical exclusion.

Deliver provenance/applicability inventory, code and tests, results/parameter comparisons, realistic statement of how much EC tail can be constrained, and exact remaining data gaps. inference_tier=approximate_recast, official_reproduction=false, local_pvalue=null, global_pvalue=null.

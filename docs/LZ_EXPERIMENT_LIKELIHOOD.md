# Theory-independent LZ experiment likelihood

`L_int` / `mathcal L_int` denotes the interaction Lagrangian. `Lik` denotes the
statistical likelihood and `NLL = -log(Lik)`. The new experiment modules do not
import `ModelSpec`, a Lagrangian grammar, nucleon matching or the Higgs portal.

## Implemented boundary

```
amplitude / UV model / NR EFT (upstream)
  -> isotope- and halo-integrated dR/dER for a specified target
  -> RecoilPrediction
  -> SelectedResponse (detector migration + selection probabilities)
  -> selected, bin-integrated signal expected counts
  -> ExperimentLikelihood (three samples + shared nuisances)
  -> fixed NLL or bounded nuisance profile + diagnostics
```

The amplitude-to-nuclear-rate calculation is intentionally upstream. This work
does not implement an amplitude search or decide what Nima-inspired construction
to use. Interfering amplitudes must be summed and spin averaged appropriately
before producing the nonnegative total rate. A negative numerical rate is an
error; the detector/likelihood code never takes its absolute value or clips it.

`RecoilPrediction` records model origin, target/isotope identity, true-energy
edges, bin-averaged differential rate in **events/kg/day/keV**, halo/nuclear
metadata and the total rate outside both ends of the energy grid. It contains
data only. `SelectedResponse` records its provenance, exact energy grid, target,
exposure, and one reconstructed-bin by true-bin probability matrix per mutually
exclusive sample. Probabilities include selection but exclude exposure. The sum
over every sample and reconstructed bin cannot exceed one for a true bin.

The convolution is

\[
 S_{ri}=\mathcal E\sum_j K_{ri,j}\,\overline{dR/dE_R}_j\,\Delta E_j.
\]

Exposure and efficiency are each applied once. The response probability is the
uniform within-true-bin average, consistent with the declared piecewise-constant
rate convention; energy-bin convergence must be checked for a physical model.
Grids and targets must match exactly. No extrapolation is implicit. A nonzero
outside-grid rate returns `response_unsupported` and no selected prediction;
unknown detector response is not zero efficiency. The contract cannot prove an
upstream assertion of zero tails; its evidence and physics metadata must be
audited for any real model. Real selected counts must also have matching sample,
selection and reconstructed-binning identities. A synthetic response is refused
for real observations by `signal_component`.

If the amplitude has already specified its physical couplings, evaluate/profile
with `signal_strength=1`. Profiling a free signal strength otherwise adds a new
normalization freedom and must be a deliberate theory choice. Any other
experiment must use that same physical prediction and normalization; independently
rescaling each experiment would not be a joint physical fit.

## Statistical definition

The current general engine is a **binned Poisson likelihood**, supporting full
2-D S1c/log10(S2c) templates or explicitly coarsened whole-sample totals. It is
not labeled as LZ's official unbinned implementation. All empty bins are kept.

For disjoint sample r and bin i,

\[
 \mu_{ri}(\theta)=\sum_c a_c\,p_{cr}(\lambda)\,T_{cri},
 \qquad
 \mathrm{NLL}=\sum_{ri}\left[\mu_{ri}-n_{ri}\log\mu_{ri}
             +\log\Gamma(n_{ri}+1)\right]
 +\frac12(\eta-y)^T\Sigma^{-1}(\eta-y)
 +\frac12\log\det(2\pi\Sigma).
\]

`T` is bin-integrated counts. Without a transfer partition, it includes all
selection and `p=1`. With a partition, the supplied template excludes that
partition, which is applied once. The same parameter name is a genuinely shared
parameter across samples. A declared affine exclusive partition must sum to one
identically and stay in [0,1]. Independent prompt/delayed veto probabilities are
not silently multiplied. The correlated Gaussian auxiliary is included once,
and its observations must be independent of the event samples. Event IDs and
sample selections are needed to rule out double counting beyond schema checks.

Poisson and auxiliary constants are retained. Absolute NLLs from different
binnings, likelihoods or previous one-candidate modes are not comparable. At a
fixed experiment definition, candidate models use the same data and background
reference. The stable near-saturation evaluation avoids subtraction of large log
terms without changing the likelihood or its normalization.

Profiling uses analytic gradients and bounded SLSQP, two deterministic starts,
an explicit evaluation budget and a KKT stationarity check including active
tagging constraints. An optimizer success message alone is insufficient.
`n>0,mu=0` returns an impossible model; missing response and numerical failure
remain distinct. Nonconverged profiles do not receive accepted Delta NLLs.
No confidence levels or discovery p-values are assigned by this module.

## Real LZ observations and the first executable baseline

The loader verifies the exact HEPData 182472 v1 archive SHA256 and reads 1710
science, 66 prompt and 55 delayed events. The saved coordinates are S1c in phd
and **log10** of S2c in phd, not S2 itself or a measured recoil-energy vector.
Any proposed 2-D binning that silently drops an event is rejected. New releases
need an explicit version audit rather than silently changing the dataset.

`configs/lz_count_prefit_inputs.json` transcribes the **Expected Events** columns
of Table 1 and Tables S1/S2 in arXiv:2609.02823v1. The real count baseline uses:

- Three independent Poisson totals, with a shared normalization for each of 13
  tabulated backgrounds. A single Gaussian per component uses Table 1's prefit
  uncertainty; it is not multiplied three times.
- Fixed cross-sample ratios for those backgrounds. Their tabulated sideband
  uncertainties are not extra independent auxiliary data. Unknown auxiliary
  cross-correlations are assumed zero for this approximation.
- An unconstrained neutron total and Gaussian tag parameters 0.05 +/- 0.01 and
  0.87 +/- 0.02, entering the declared approximate exclusive partition
  `(1-P-D, P, D)`. There is no invented neutron-rate Gaussian prior.
- A selected science signal yield, with fixed unrelated tag probabilities
  0.0001 and 0.0286 from the paper. Its prompt/delayed yields are ratios relative
  to the science survival 0.9713. This is not a coupling-to-counts prediction.
- Prompt gamma and MSSI tag uncertainties are not floated in this first count
  baseline. The generic engine supports transfer parameters, but their complete
  official dependence/covariance has not been reconstructed.

No post-fit result, limit or quoted significance is reused as an auxiliary.
There is an apparent MSSI efficiency typo in the HTML Table S1 expected column;
the paper's main text explicitly states 94 +/- 2 percent. This baseline avoids
using either as a new efficiency constraint: it retains the published prefit
counts and labels that transfer fixed.

This likelihood is a real-data **approximate_recast of totals**, not a fit to
the high-energy candidate's position. It cannot tell two models apart if they
predict the same three selected yields. It is useful to validate nuisance and
counting composition, not to establish an explanation of the 248 keV event.

## Current 2-D limitation and relation to the older joint likelihood

Real 2-D observations are loaded, but the v1 release contains no complete signal
response or background template arrays. `lz_likelihood_2d_pending.yaml` therefore
writes an explicit `missing_data` result. No PDF is fitted to the science events
and then reused as an independent background calibration. A supplied 2-D
`ExperimentSpec` must exactly match the counts, selections, binning and raw
release hash recomputed from the observations; it remains approximate until
the detector/background model has actually passed an independent benchmark.

The older `lz-joint-fit` LZ-candidate + XENON1T analysis is retained unchanged.
The new three-sample engine has **not** replaced its one-candidate term yet:
that integration requires a calibrated 2-D signal/background prediction and a
consistent common-strength definition. The existing XENON1T high-energy
coverage limitation remains. A published LZ limit table cannot be multiplied by
this same LZ event likelihood as independent data. The future three-sample term
replaces, rather than duplicates, the one-candidate term.

## Reproducible commands

After source changes, archive prior validation logs and validate:

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m dm_discovery lz-likelihood \
  --config configs/lz_likelihood_counts.yaml --output benchmarks/lz_counts_next
.venv/bin/python benchmarks/lz_likelihood_reference.py \
  --output benchmarks/lz_likelihood_reference_next
```

Outputs must not exist. Every run preserves observations, full specification,
prefit input identity, source snapshot, hashes, individual fits and diagnostics.
No physics scans, toys or LLM calls are required for these bounded checks.
`global_pvalue=null`. The separate pending 2-D command deliberately exits 2
until an appropriate template model is supplied.

Source: https://arxiv.org/html/2609.02823v1 and
https://doi.org/10.17182/hepdata.182472.v1 .

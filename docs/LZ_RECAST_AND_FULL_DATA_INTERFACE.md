# LZ event reinterpretation and the future full-data boundary

The active research entry point is `python -m dm_discovery lz-event-recast`.
Its version is `lz-one-candidate-helm-recast-1.0.0`; the earlier low-energy
`deterministic-evaluator-0.4.0` and its domain guards are unchanged. The current
inference tier is **approximate_recast**, using a real published event anchor
with an explicitly assumed statistical representation. Independent numerical
benchmarks of this representation are **synthetic_test**.

## What is being conditioned on

The hypothesis assigns the reported **248 keV** candidate to DM. It assigns
exactly one signal event in a surrogate reconstructed-energy ROI
[5.4,269.9] keV. Other recorded events and backgrounds are not fitted.
This is not a claim that LZ observed only one event in its full data set, nor
that neighboring bins were observed empty. The 2.84 tonne-year exposure is
from the publication. The high-energy S1/S2 sideband is not included because
its mapping to this scalar recoil-energy surrogate has not been validated.

For each constant acceptance a and Gaussian width s, use

`lambda(Eobs) = exposure * a * integral dER (dR/dER) Normal(Eobs | ER,s)`

`N_ROI = integral_ROI dEobs lambda(Eobs)`

`NLL = N_ROI - log(lambda(248 keV))`.

The intensity is not renormalized after the ROI cut. A free overall strength
has the analytic maximum-likelihood value `alpha=1/N_ROI(unit strength)`.
The fixed Higgsino strength is never floated. This is a signal-only surrogate
likelihood conditional on assigning that event to DM. It cannot test the
background-only hypothesis, determine a DM discovery significance, establish
interval coverage, or establish that this event was caused by DM.
`global_pvalue=null` throughout, including the targeted second grid.

Acceptance 0.5/1 and widths 23/sqrt(23²+23²) keV are sensitivity scenarios.
The second width treats the two published errors as independent Gaussian
contributions for this approximation only. These are not measured response
functions, and this treatment is not official systematic-nuisance profiling.
Varying constant acceptance tests normalization sensitivity only, not the
unknown energy dependence of selection. The v_lab=276 km/s scenario is a
static sensitivity choice, not an exposure-weighted LZ halo determination.

## Physics and constraints

The new research kernel uses all nine natural xenon isotopes, the same sourced
NIST masses, a high-q phenomenological Helm form factor and leading-order
constant O1 elastic/endothermic amplitudes. It is a separately named research
kernel, not a silent extension of the validated archived low-energy backend.
The alternative one-body GCN/JJ55 high-q calculation from rounds9–11 remains
available; it is not used here, and its missing O1 isotope densities were not
filled with invented data. High-q nuclear uncertainties are not certified.

Free isoscalar and free Z-ratio O1 are phenomenological coupling patterns of
the same operator. Their annihilation, abundance history, mediator and UV
validity are unspecified. A fitted scattering coefficient does not supply
these missing predictions. The 1.08 TeV pure-Higgsino benchmark uses the
published low-energy tree-level Z-exchange normalization:

`cn=GF/sqrt(2), cp=-(1-4 sin²thetaW) cn`.

Recorded `sigma_n` is the reference normalization `mu_n² cn²/pi` with unit
conversion; in an endothermic model it is not the total cross section after
the outgoing-state phase-space suppression, nor a published inelastic limit.

Thus `dσ/dER = GF² mA [N-(1-4 sin²thetaW)Z]² F²/(4π v²)`.
This is a fixed scattering template, not a new full electroweak Lagrangian
compiler, a neutralino mixing solver or a general Majorana matching backend.
The existing singlet Dirac Higgs portal compiler is a different model.

The solar constraint is a lookup of the published **1.08 TeV pure-Higgsino**
bound at delta>566keV, conditional on all-DM abundance and the paper's halo,
solar, annihilation and loop-thermalization assumptions. It is not an
independent solar-capture calculation and is not applied to generic O1.
Earth-frame v_lab variation does not change the fixed solar speed assumption.
Reference: [Pospelov and Ramani,2609.02775v1](https://arxiv.org/html/2609.02775v1).

The XENON1T published 90% limit curve is loaded from the existing pinned
collaboration-linked data package. It is applied only to elastic, isoscalar
SI scattering with rho=.3GeV/cm³, v0=220, vesc=544 and vE=232km/s, as specified
in the [collaboration paper](https://arxiv.org/pdf/1805.12562).
Mass interpolation is log-log and no extrapolation is permitted. This is
a constraint overlay, not a joint LZ+XENON likelihood. The previous released
binwise-likelihood benchmark is retained separately; it is not assumed valid
for an arbitrary high-energy inelastic spectrum outside its response support.

Both constraints distinguish `excluded_under_published_assumptions`,
`not_excluded_by_this_bound`, `not_applicable`, `unsupported` and
`not_evaluated`. No generic `pass` is returned. Other collider/relic/indirect
calculations remain explicit unsupported entries. Absence of an applicable
exclusion is not established global viability.

## Where complete LZ data will be connected

`EventAssumptions.backend` selects the observation representation.
`one_attributed_signal` supplies the current moments and conditional score.
`official_bundle` reserves a distinct route and takes `official_bundle_path`.
A missing file returns `missing_data`; an existing but unvalidated file returns
`unsupported`. Merely changing this label cannot generate an official result.

The future adapter must supply and validate:

1. Sample IDs, exposures, event coordinates and selection definitions;
2. Conditional S1c/S2c response and acceptance with units, domains and normalizations;
3. Background components, control data and correlations across samples;
4. Shared nuisance parameters and auxiliary likelihood terms;
5. A pinned release manifest with hashes and an independently reproduced fixed-model benchmark.

These inputs replace the current observation/scoring layer. The spectrum
kernel, model provenance and constraint applicability remain separately
versioned; the detector representation, dataset hash and evaluator identity
must change. Historical approximate results are retained. This placeholder is
not reported as an implemented full experimental likelihood.

## Bounded execution

The default run is572forward calls, including coarse/fine integration checks.
The focused second grid is396calls. Each run refuses an existing output
directory, checks the current source-validation fingerprint, saves the exact
config/protocol/data identity/source snapshot and writes every grid row and
constraint status. There are no toys, LLM calls, paid providers or old-cache
reuse. Numerical failures are reported separately from kinematic zero support.

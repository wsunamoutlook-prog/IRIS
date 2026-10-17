# Neutrons and other SM explanations: execution contract

Continue the existing LZ conditional analysis with unchanged observations and
frozen historical DM candidates. No Lagrangian construction, paid API, new DM
search, large toys, or changes to historical results. Do not equate a small
conditional likelihood with exclusion of every SM process.

## Physics and data priorities

1. Audit the current neutron proxy and obtain evaluated neutron--Xe elastic
   cross sections AND angular distributions. Compute recoil spectra from
   incident neutrons, natural-isotope mixtures and exact two-body kinematics.
   Forward-peaking must not be replaced silently by isotropic scattering.
2. Compare declared incident-energy/source mixtures and nonnegative mixtures,
   folding complete recoil spectra through the same NR detector response as DM.
   Keep measured veto information, and separately test its removal as an
   explicitly unphysical/permissive diagnostic. Never assign the alpha,n veto
   efficiency to muon-induced neutrons without qualification.
3. Revisit electron-capture, beta/gamma ER, AC and MSSI mechanisms using their
   existing measurements, full science/veto/control likelihood and identifiable
   source/response parameters. Do not invent an arbitrary bump or tail width.
   Review solar/other neutrino kinematics and missing inelastic/secondary channels.
4. Source spectra at the interaction point, material assays, scattering
   multiplicities, geometry/transport and energy-dependent veto response are
   separate from evaluated cross sections. Missing transport blocks a full
   source-specific likelihood; conditional incident-flux tests stay conditional.
5. Every no-DM scenario gets a same-background plus-DM comparison. Raw NLLs with
   different auxiliary constraints/constants must not be ranked as evidence.
   Report science/anomaly/control contributions separately. The known anomaly
   window is post-selection and supplies no new significance.

## Finite validation and budget

Run full validation before fitting. New code/version/cache identities, immutable
raw downloads with URLs/hashes, archived original source and benchmark hashes.
At most 90 profile starts in this round, each <=5000 objective evaluations.
At most four frozen DM shapes; no mass/F optimization. KKT <=5e-5, independent
NLL error <1e-8, restart NLL difference <1e-3, scaled gradient error <2e-4.
Evaluated angular PDFs must be normalized and nonnegative without absolute-value
or clipping fixes. Invalid tabulations/interpolation must be diagnosed.
Check recoil integrals independently, relative tolerance 1e-4; response/integration
convergence tolerance 1e-3 where contributions are material. Preserve failures
and distinguish negligible absolute errors from unverified relative tails.

Deliver a runnable finite comparison, tests, actual results, and a channel-by-
channel inventory: computed; conditional-only; blocked; kinematically irrelevant.
No claim of complete SM coverage. inference_tier=approximate_recast;
local_pvalue=global_pvalue=null. Do not auto-promote unverified inputs to defaults.

# LZ + released Fermi-LAT likelihood: bounded amplitude-first comparison

Date: 2026-10-12. Continue the existing project; preserve all prior outputs.

## Objective

Integrate the already downloaded Draco and Sculptor SED likelihoods into a
continuous, shared-parameter LZ/Fermi fit. Compare exactly the same eligible
amplitude candidates and parameter domains with LZ alone and with LZ+Fermi.
Keep LZ response/background assumptions fixed between each paired comparison.

## Physics and data contract

- Use the existing declared elastic Dirac/vector/quark amplitude and its physical
  propagator, factorized couplings, derived width and conserved nucleon charges.
  Do not infer quark annihilation from an arbitrary nucleon-only F function.
- The same mass, mediator and coupling parameters determine scattering and
  annihilation. No independent gamma-ray normalization. No Lagrangian compiler.
- Scalar contact/pole/loop and inelastic nucleon cards lacking an elementary
  annihilation channel remain explicitly unsupported for a joint gamma score.
- Pin the original SED, J-factor catalogue, PPPC photon yields and LZ inputs;
  verify units, interpolation, flux-scan support and the Dirac density convention.
- Profile each dwarf's log10 J auxiliary exactly once. Declare the conditional
  independence and omitted instrumental/diffuse/J/yield correlations.
- No extrapolated SED scores, fabricated data, published-limit double counting,
  or numerical failures treated as exclusions. Inspect F and data first on failure.

## Finite implementation and validation

1. Preserve source, validation and historical-output hashes before edits.
2. Validate the current project before any bounded physical comparison.
3. Add a tested joint objective/profiler and a reproducible bounded runner. Use
   identical particle-parameter bounds in LZ-only and joint fits; distinguish
   fixed-mass/pole comparisons from any actually performed parameter scan.
4. Compare the two existing mediator anchors and a finite declared extension
   within the existing vector-card validity domain, including gamma-sensitive
   points if accessible without changing that domain or detector response.
5. Independently check flux normalization, J profiling, objective additivity,
   profile minima and source/data hashes; preserve null and failed attempts.
6. Re-run appropriate tests and full validation, then report actual candidate
   ranks, coupling/J changes, data sensitivity and remaining limitations.

## Reporting boundaries

All real-data results remain `approximate_recast`; `official_reproduction=false`.
Both local and global p-values remain null. This is a finite comparison, not an
AI discovery campaign, full spin-basis search or complete SM/UV certificate.
XENON1T coverage diagnostics remain separate unless its response is sufficient.
CMS, IceCube and H.E.S.S. are not silently added. No paid API calls or large toys.
If Fermi is insensitive in the tested domain, report that numerical finding
without manufacturing a ranking change or modifying released likelihoods.

# Atmospheric-neutrino versus DM audit (2026-10-15)

Continue the existing amplitude-first project; do not expand DM theory. Replace
the atmospheric E_nu^-2 proxy with a documented public atmospheric flux and
an explicit SM elastic nuclear recoil calculation, then fold it through the
same current conditional NR detector response used for DM. Preserve all old
data, banks, fits and rankings. No API calls, broad agent search or significance
toys. This is approximate_recast, not official_reproduction.

## Comparisons declared before fitting

1. Reproduce the old null and frozen best DM candidate as a numerical baseline.
2. Construct atmospheric spectra from obtainable primary-source flux tables,
   natural-Xe isotope weights, SM weak charges, kinematics and nuclear form
   factors. Report flux support, units, omitted channels and response limits.
3. Compare no-DM and the same existing DM candidates with identical full LZ
   science/prompt/delayed/control observations, response, auxiliary measurements,
   nuisance freedom and atmospheric prescription. Profile nuisances in both.
   The DM mass/splitting/F shapes are frozen historical candidates, not freshly
   measured parameters. Do not describe their raw fit advantage as discovery.
4. Test physical flux alternatives (e.g. available solar-cycle tables) and a
   continuous mixture if defensible. Unknown shape covariance is not invented.
   Official atmospheric selected yield 0.11 +/- 0.02 is one reference constraint,
   not an additional independent measurement to multiply by a second flux prior.
5. Separately remove that normalization constraint and fit the atmospheric yield
   to the entire event distribution as a deliberately permissive diagnostic.
   Compare paired DM/no-DM fits under this SAME removal; do not compare raw NLLs
   with different auxiliary constants. Record required flux enhancement and
   lower-energy population. This is not a physically calibrated SM hypothesis.
6. Keep coherent elastic ground-state scattering distinct from incoherent,
   inelastic, neutron-producing and other atmospheric interactions. Missing
   nuclear responses or transport/veto inputs block those claims, not the
   computable elastic comparison. No free event inserted at the anomaly.

## Validation and finite budget

Run existing validation before scans. New evaluator version/cache identity;
reused detector/signal banks require checked source and input provenance.
Numerical targets: independent recoil integral relative error <1e-4 away from
zeros; selected-rate integration <1e-3; independently evaluated NLL agreement
<1e-8; derivative scaled error <2e-4; profile KKT <=5e-5; independent-start NLL
agreement <1e-3. More restrictive existing checks remain in force.
Maximum 80 profile starts, bounded optimizers; unresolved points get no ranking.
At most four previously verified DM shapes. Report profile starts, convergence
and objective calls separately. local_pvalue=global_pvalue=null.

## Deliverables

Runnable atmospheric spectrum/likelihood adapter, acquisition manifest with
hashes, meaningful tests and independent numerical checks; paired comparison
table, recoil/observable diagnostics, explicit data/physics blockers and a
Chinese report explaining whether the old conditional ranking survives.

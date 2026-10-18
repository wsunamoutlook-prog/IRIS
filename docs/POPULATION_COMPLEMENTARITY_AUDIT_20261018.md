# Incoming states, required loops and complementary observables

This is an assessment tied to the fixed LZ/background contract in
POPULATION_RELIABILITY_GOALS_20261018.md. No new external likelihood is silently
added to the LZ rankings. `unsupported` does not mean `pass` or `excluded`.

## What a named Higgsino hypothesis additionally requires

The registered Z transition supplies an on-shell scattering amplitude and fixed
gauge normalization. A generic nucleon F-vector does not supply the population,
charged partners, electromagnetic transition or annihilation amplitudes.
The pure-doublet benchmark adds those quantum-number assumptions explicitly for
its radiative lifetime. This preserves amplitude-first: additional processes
require additional on-shell information, not a Lagrangian search.

For a source-free two-state system, with one surviving daughter per decay,

    f2_number(t) = f2_number(0) exp(-t/tau)
    f1_number(t) = 1 - f2_number(t)
    r_i_mass(t) = r_total * m_i f_i_number / (m1 f1_number + m2 f2_number)
    dR_i/dER = r_i_mass * [dR_i/dER evaluated using the total local DM density]

The total PRESENT local density is an assumption. These equations are not a
thermal relic calculation or a solution of cosmological production, gravitational
transport or spatially dependent regeneration. Inverse scattering uses the same
two species and a different incoming fraction. A free coupling can often absorb
a constant fraction; a fixed named-particle gauge coupling cannot.

## Radiative lifetime: implemented, independently evaluated, not a new loop derivation

Fan and Reece, [arXiv:2609.01504v1, Eqs.47–48](https://arxiv.org/html/2609.01504v1#S6.SS2),
give the pure-Higgsino radiative lifetime. The implementation uses the first,
explicit expression in Eq.47, not the printed approximate mass-scaling expression:
the former scales as mu^2/C(mu)^2 at fixed splitting. The displayed approximation
contains a different power/ratio; it is not used to extrapolate the reference point.
The coupling convention is alpha=1/128, g^2=4 sqrt(2) GF mW^2. Natural units are
converted using hbar=6.582119569e-25 GeV s.

The loop function is checked with an independent high-precision parameter integral,
using atan(z)/z = integral_0^1 du/(1+z^2 u^2). This verifies implementation of the
published formula; it does not recompute the complete electroweak loop diagrams.
The original cited calculation is Haber and Wyler, Radiative Neutralino Decay,
[Nucl. Phys. B323 (1989) 267](https://doi.org/10.1016/0550-3213(89)90143-0).
That original article was not retrieved in this round; the implemented formula
was read in the accessible Fan–Reece paper.

At 1.1 TeV and 350 keV: tau=0.02603 s, c*tau=7803 km, and a halo particle moving
at 10^-3 c travels about 7.8 km before decaying. The source-free original excited
population is negligible today. This excludes that population assumption as the
source of an observable exothermic signal, not every possible regenerated scenario.

Earth regeneration needs upscattering, trajectories, target abundances and
subsequent survival. `population_physics_v1_20261018/regeneration_kinematics.json`
checks only thresholds: ordinary light targets can be kinematically closed at
350 keV, whereas sufficiently heavy trace elements may be open. An arbitrary
fitted excited fraction does not demonstrate that such a flux exists. The code
does not yet calculate it. Generic scalar/vector/fermion transitions can have
different lifetimes and are not rejected using the Higgsino formula.

## Which loops matter now

| Process | Present treatment | Consequence / unresolved input |
|---|---|---|
| chi2 -> chi1 gamma | Published pure-doublet W-loop partial width and independent numerical reference | Essential for incoming excited states. General mixing/coupled spectrum remains unspecified. |
| chi1 N -> chi1 N elastic weak loops | Fixed p=n leading O1 response diagnostic at sigma_SI=10^-48 cm^2, added incoherently to inelastic events | An upper benchmark, not a computed spectrum-dependent loop prediction. Missing complete weak/hadronic matching, two-body nuclear corrections and correlated SI/SD uncertainties. |
| Existing scalar self-energy cuts | Existing restricted registered constructions remain available | Not an electroweak Higgsino substitute. |
| General loop grammar | Unsupported beyond registered constructions | Need declared intermediate states, vertices, cuts and renormalization/subtractions. |

The elastic benchmark comes from [Hill–Solon, Eq.5](https://arxiv.org/pdf/1309.4092)
and is consistent with the finite-mass pure-doublet analysis of
[Chen–Hill, Secs.4–6](https://arxiv.org/html/1912.07795). Strong spin-0/spin-2
cancellations make a guessed positive loop floor unreliable. The diagnostic
therefore uses a specified upper benchmark and does not claim an irreducible
positive floor or a full-Higgsino prediction. Different final dark states have
incoherent rates; their invariant amplitudes must not be added coherently.

## Complementary constraints: audited status

| Channel | What is available | What currently blocks a defensible model score |
|---|---|---|
| Solar capture / IceCube | Official ten-year paper and public release landing page; a specific inelastic-Higgsino analysis exists | Verified release contents not downloaded (Dataverse endpoint returned HTTP403); also need solar elemental profiles, capture/thermalization/orbit evolution, annihilation channels and neutrino propagation/response or a validated published reduced likelihood. |
| Fermi-LAT dwarfs | Existing hashed `dSphs.tar.gz`, J catalogue and PPPC gamma table are local and readable | Current implemented particle adapter is a Dirac/vector/quark benchmark. PPPC **already includes W and Z columns**, but the adapter exposes quark channels only. Higgsino annihilation amplitudes/branching fractions, Sommerfeld treatment and channel mapping are not implemented/validated. This is partly a theory/integration gap, not absent photon data. |
| H.E.S.S. gamma lines | Published searches identified | No validated model-linked line/continuum spectra and response likelihood; charged-state spectrum and halo profile matter. |
| CMS | Recast metadata and analysis implementation were retained from prior work | No validated Higgsino production, charged lifetime, event simulation and acceptance for the candidate; nucleon F alone cannot determine these. |
| XENON and other direct detection | Existing previously released inputs remain untouched | Need the same inelastic model and released response-domain audit; low-energy upper-limit products do not automatically cover the high-energy LZ signal. No new external score claimed here. |

The IceCube collaboration's official release page is
[Search for high-energy neutrinos from the Sun using ten years of IceCube data](https://icecube.wisc.edu/data-releases/2025/09/search-for-high-energy-neutrinos-from-the-sun-using-ten-years-of-icecube-data/),
linking [doi:10.7910/DVN/FMNCM7](https://doi.org/10.7910/DVN/FMNCM7).
The associated [official paper](https://arxiv.org/html/2507.08457) was read.
Failure to retrieve the package must not be described as the collaboration
having released no data. No private communication was sent.

[Pospelov–Ramani, arXiv:2609.02775v1](https://arxiv.org/html/2609.02775v1)
report that solar capture excludes splittings below about 506 keV at 1.08 TeV
under their evolution model, strengthening to about 566 keV with elastic cooling.
This directly challenges the thermal Higgsino LZ interpretation. It is a
published model-dependent constraint, not our independent reproduction or an
official universal IceCube cut on every F-vector. We do not extrapolate that
single-mass threshold to all 500–5000 GeV candidates or invent a likelihood from
the two quoted numbers. Important assumptions include the solar heavy-element
distribution, post-capture orbits/cooling, annihilation rate and neutrino spectrum.

Thus even a successful LZ-only Higgsino fit is not an externally validated
particle explanation. The next necessary named-particle check is solar capture
and the associated neutrino constraint. More general amplitude candidates need
their own declared annihilation/production information before the same bounds
can be applied.

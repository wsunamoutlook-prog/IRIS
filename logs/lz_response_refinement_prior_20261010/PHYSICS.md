# Implemented physics and conventions

## LZ two-dimensional conditional recast: evaluator v0.6.1

The new `lz_2d_approx.py` compiles released science/prompt/delayed event
coordinates into the existing shared-nuisance likelihood engine. It uses
NEST quanta means/covariances and an explicitly approximate detector kernel.
Science ER yields float in 17 S1 regions; delayed ER shares their accidental
veto transfer; prompt ER yields float independently. Rare background totals
use published prefit auxiliaries once, with declared surrogate shapes.
This is a binned conditional `approximate_recast`, not the collaboration's
two-dimensional likelihood or a validated discovery statistic.

The fixed benchmark is isoscalar O1, m_chi=1000 GeV, delta=300 keV, with
delta=200/350 keV cross-checks. The existing natural-Xe Helm/static-halo
research branch is reused without extending theory. Nine background scenarios,
response/efficiency alternatives, independent quanta-MC seeds and binning
refinements are recorded separately. Gaussian log-tail integration avoids
underflow; missing shapes and failed fits are not exclusions. Efficiency anchors
used as inputs are never counted as independent validation.

See `LZ_2D_APPROX_REPORT_20261010.txt` for the likelihood definition and results.
The official fixed-model reproduction has not passed: the lower endpoint,
neighboring high-splitting point and response checks fail. All local/global
p-values remain null. Do not reuse this recast for discovery claims or precise
coupling exclusion. Historical reports/results and theory source are preserved.

## Current scope: deterministic evaluator v0.6

The October 10 additions are documented in `GAP_CLOSURE_V2_REPORT_20261010.txt`.
They certify the quotient of the enumerated elastic local d_op<=8 grammar
(Dirac ranks 10/18/36; diagonal Majorana 6/8/18 through dimensions 6/7/8),
add an analytic elastic F-chart inverse, explicit unequal-mass free amplitudes,
massive vector longitudinal terms, neutral Dirac photon vertices with a conserved
point-target current, and one scalar self-energy sector at a specified coupling
order. Finite-energy elastic partial-wave checks are necessary diagnostics, not
full coupled-channel unitarity. The exact free-spin low-momentum jet has ranks
2/8/18/30/36 through momentum orders 0/1/2/3/4. This is not yet the complete map
to the nuclear NR operator/response basis.

`amplitude-smoke-search` is a separate bounded synthetic free-fermion angular
experiment, with heuristic feedback and a random baseline. It is not an LLM
campaign, LZ analysis, or an extension of the old NR ModelSpec acceptance list.
Draco and Sculptor can be combined conditionally through their released SEDs
and separate J auxiliaries with one shared particle card. The two tested cards
produce negligible likelihood shifts; no exclusion is claimed. General UV/SM
completion, full LZ likelihood, validated CMS signal acceptance and generic
box/triangle loop construction remain unsupported. Source/version hashes
invalidate prior caches without overwriting historical results.

## Earlier v0.5 module scope

The v0.5 additions are isolated research modules, documented in
`CROSS_SCALE_V1_README.txt`: a finite elastic Dirac contact grammar and correlated
F chart, scalar pole, a subtracted bubble master-integral evaluator, and a shared
vector/quark benchmark with a public Draco SED approximate likelihood. They do
not extend the main NR search's accepted ModelSpec, certify generic unitarity,
or turn the existing LZ proxy into an official likelihood. Historical v0.4
results remain unchanged; source/version keys invalidate their use as current
evaluation caches.

Two numerical backends and six nucleon bilinear templates are implemented.
The main physical inference paths remain **synthetic_test**; neither backend is
the DMFormfactor-v6 response used by LZ. A separate XENON1T public-template
**approximate_recast** checks its released binwise likelihood, not these backends
over the full experimental domain. No precision nuclear uncertainty or full
event-level official reproduction has been certified.

| Backend / matching layer | Implemented scope | Explicit exclusions |
|---|---|---|
| Coherent Helm | Natural xenon; O1, O11 and their combination; special constant-amplitude O1 transitions | Spin responses O4/O6/O10; arbitrary inelastic operators |
| Archived WimPyDD W | Pure Xe-129 or Xe-131; elastic O1/O4/O6/O10/O11, at most two operators, pn and O4/O6 interference | Complete natural xenon; excited nuclei; inelastic or high-energy use |
| Nucleon-level matching | Dirac SS, VV, AA, SP, PS, PP at each template's leading nonzero NR order | SS+VV combinations; quark matching, RG, electroweak/UV completion, certified accuracy near cancellations |
| Fixed SM model compiler | Singlet Dirac CP-even d5 Higgs portal; tree EW, LO heavy-quark/trace-anomaly matching to SS/O1 | Arbitrary invariant enumeration, CP-odd mixing, scalar DM, full d≤7 basis, NLO/RG solver, precision hadronic uncertainties |

The six-template matching and archived W formulas appear in
[Archive response and bilinear matching](#archive-response-and-bilinear-matching).
The scalar derivation below is one independently checked example, not the full
current matching support list. Common normalization and halo conventions apply
to both backends unless a section explicitly says otherwise.

The nucleon matching row describes that module alone. The separate fixed SM
compiler supplies one concrete upstream quark/gluon matching calculation.
The canonical dimension is 6 for the old four-fermion nucleon operators and 5
for this SM invariant. O10/O11 are labels, not mass dimensions. Explicit mediator
d≤4 and a complete SM-invariant d≤7 basis remain targets, not implemented scope.

## Fixed CP-even Dirac Higgs portal

`sm_portal.HiggsPortalSpec` fixes chi to a Dirac (1,1,0) SM singlet, odd under Z2,
and H to the SM complex scalar (1,2,1/2), even. The compiler checks these
representations, the invariant contraction, real coefficients/Hermiticity, and
canonical dimension 2×3/2+2×1=5. It does not enumerate arbitrary invariants.

L = L_SM + chi_bar(i slash(partial)−m0)chi −(C/Lambda)(chi_bar chi)(H†H).

With H=(0,(v+h)/sqrt(2)), mchi=m0+C v²/(2 Lambda), ychi=C v/Lambda and the
Lagrangian chi-chi-h-h coefficient is −C/(2 Lambda). CP is even, the mixing angle
is zero, and the chosen positive-mass branch needs no chiral rotation. Stability
uses a conserved dark U(1) and Z2; the local abundance is assumed, not predicted.
The portal sign is opposite to arXiv:1404.2283; its scalar scattering limit agrees.

The evaluated tree amplitude coefficient is ychi(mq/v)/(mh²+|q|²). Integrating
out h at q=0 gives Cq=C/(Lambda mh²) multiplying (chi_bar chi) mq(qbar q).
Each c,b,t contributes mq(qbar q) → −alpha_s G²/(12 pi). Below all three heavy
thresholds Cg=−Cq/4 multiplies (alpha_s/pi)G². At retained LO, mq(qbar q) is RG
invariant; the code does no numerical RG evolution or NLO threshold corrections.
The three-flavor trace anomaly gives fN=sum_light fTq+(2/9)fTG.

Fixed isospin-symmetric light inputs are fud=.052, fs=.043 from below Table 1
of [arXiv:1708.02245v2](https://arxiv.org/html/1708.02245v2); fN=.2961111111 at
this LO. This is not the paper's NLO/two-body value. The compiler fixes these
inputs and does not fit an unconstrained hadronic nuisance. It uses the project's
common nucleon mass, so c1p=c1n=Cq mN fN exactly. It records source-model, matching,
nucleon-model and NR hashes. No independent p/n or splitting override is accepted.

`portal_amplitude` independently evaluates exact free Dirac spinors and the tree
propagator for benchmarks. Production uses the verified analytic contact template,
not repeated symbolic algebra or exact-spinor calculation at every recoil point.
The omitted contact propagator correction is at most q²/mh²≈6.39e−7 for q≤.1 GeV;
this bounds that single expansion term, not QCD/nuclear errors. Validity also
requires max(mchi,v,mh)/Lambda≤.25, |C|≤1 and positive mass 10–1000 GeV, an explicit
benchmark scope rather than a certified error bound. No relic/collider claim follows.

References: [Fedderke et al.](https://arxiv.org/abs/1404.2283), Eqs 2.1–2.3 and 6.4;
[Hoferichter et al.](https://arxiv.org/html/1708.02245v2), Eqs 2–5. Independent
pointwise checks are in benchmarks/round5_portal_final, with tolerances recorded
before comparison. Shared hadronic/nuclear assumptions are not independent nuclear
many-body validation.

The default contact guard is q <= min(q_max, 0.1 cutoff, 0.1 m_chi), which is
0.1 GeV for the default model and limits natural xenon to approximately
E_R < 39 keV. Synthetic grids end at 38 keV; the archive interface enforces
E_R <= 38 keV. A 248 keV calculation is rejected. The schema ceiling
q_max <= 0.12 GeV and the numerical guards define project scope; they are not
a precision estimate for the NR expansion or nuclear structure.

## Normalization

### External heavy-target research branch (round 17)

`external_o1.py`, version `external-heavy-target-o1-helm-1.0.0`, adds fixed
isoscalar constant-O1 endothermic predictions for Xe, CF3I, C3F8 and CaWO4.
Natural isotope masses/abundances are from NIST; compound stoichiometry determines
the number of each isotope per kg of detector material. The numerical domain is
500–5000 GeV, splitting 0–400 keV, maximum lab speed <=850 km/s, recoil <=4000 keV.
It reuses the checked mean inverse speed and phenomenological Helm factor. It
does not extend the low-energy ModelSpec backend, spin operators, or UV matching.
Independent scalar velocity integration and exact relativistic kinematics check
the declared numerical formulas, not high-q nuclear many-body accuracy.

The CRESST adapter loads real Phase-2 AR events and element-specific efficiencies
from the hash-pinned official package. Efficiencies act on reconstructed energy
AFTER energy convolution. Round-17 benchmarks use explicit resolution scenarios;
constant baseline resolution is not certified at tens of keV. Count upper bounds
use the entire published AR and unknown nonnegative backgrounds; they are separate
conditional conservative bounds, not an optimum-interval or official reproduction.
PICO's published 100-keV ceiling is a window audit only until its numerical
efficiencies/statistical input are provided. No unknown response is replaced by
zero efficiency or by a constraint pass.

Metric (+---), spinors ubar u = 2m, q = momentum delivered to the target,
v = incoming DM velocity minus target velocity, delta = m_out - m_in.
All kinematics uses GeV and v/c. N denotes a nucleon, A a nucleus.

M_rel = 4 m_chi m_N sum_i c_i^N O_i. Coefficients c_i^p,n are real GeV^-2;
no isoscalar factor of two is implicit. O1 = identity and
O11 = i S_chi dot q / m_N; m_N is the fixed mean p/n mass in physics.py.
Changing q convention flips the sign of O11; its unpolarized cross term
with O1 vanishes. Coupling values, reorderings and mass samples are not
new structures.

For the **Helm backend**, C_i^A = Z c_i^p + (A-Z)c_i^n. The coherent squared operator
is (C_1^A)^2 + q²/(4m_N²) (C_11^A)^2 for spin-1/2 DM. This follows by
averaging Tr(M M†)/2 with Pauli matrices; tests independently evaluate the
trace, including the zero O1/O11 cross term. Proton/neutron interference
is kept inside each squared sum. A common coherent form factor is justified
only for this scalar-nucleon density response. O4/O6/O10 are rejected by
Helm and require the explicitly selected archived spin-response backend.

d sigma_A / d E_R = m_A/(2 pi v²) * coherent_squared * F_Helm².
sigma_p(O1,q=0) = mu_p² c_1p²/pi. Units are GeV^-3 and GeV^-2.
Multiply the differential cross section by 0.3893793721e-27 cm²/GeV^-2
and 1e-6 GeV/keV; multiply flux by c=2.99792458e10 cm/s and time by
86400 s/day. Target atoms/kg use NIST atomic masses. Recoil kinematics
uses atomic mass minus Z electron masses, neglecting electronic binding
(below 0.02 MeV for Xe). The number-fraction and mass-fraction formulas
are compared independently in tests.

Helm: F = 3 j1(q r_n)/(q r_n) exp[-(q s)^2/2],
r_n² = c² + 7pi²a²/3 - 5s², c=1.23 A^(1/3)-0.60 fm,
a=0.52 fm, s=0.9 fm; hbar c=0.1973269804 GeV fm.
This is a phenomenological charge-density approximation, not a spin response.
Reference formulation: [Lewin and Smith](https://doi.org/10.1016/S0927-6505(96)00047-3).

## Transitions and halo

For a constant off-diagonal O1 amplitude at leading NR order, both channels
have a flat d sigma/d E_R at fixed speed on the allowed recoil interval.
The endpoints are mu_A² v²/(2m_A) [1 ± sqrt(1-2delta/(mu_A v²))]².
Integrating the implemented cross section over this interval gives
sigma_elastic * sqrt(1-2delta/(mu_A v²)), independently checking the
two-body outgoing/incoming momentum ratio. This validates the special O1
transition backend; it is not a claim that arbitrary inelastic operators
are handled by replacing v_min. O11 transitions are rejected.

v_min = |m_A E_R/mu_A + delta|/sqrt(2m_A E_R).
v_perp = v - q/(2mu_A) - delta q/q² is orthogonal to q on shell.
All |delta|/m_chi <= 1e-3; target excitations and relativistic boosted DM
are unsupported. Negative splitting has an explicit excited initial-state
fraction and makes only conditional local-abundance predictions.

The truncated Maxwellian is normalized in the Galactic frame and shifted
to the laboratory. Its piecewise analytic mean inverse speed is checked
against quadrature and the speed PDF against an independent angular
integral. Default rho=0.3 GeV/cm³, v0=220, vesc=544, vlab=232 km/s are
synthetic configuration choices, not an assertion about official LZ settings.
See [inelastic EFT](https://arxiv.org/abs/1409.0536).

The halo numerical domain additionally requires v0 >= 1e-3 km/s,
1e-4 <= vesc/v0 <= 20, and vlab/v0 >= 1e-100. These are explicit numerical
scope bounds, not observational priors. They exclude underflow-scale velocity
units and untested extreme normalization ratios; the earlier nonrelativistic
support bound vesc+vlab < 3000 km/s and 0 < vlab < vesc still applies.

Near vlab=0 the shifted distribution remains finite; it must not become zero
because of subtracting almost equal erf or exponential values. `halo_norm`
uses the integrated small-z series, `speed_pdf` uses expm1/exprel identities,
and `eta` uses stable erfc differences plus a fixed 16-point Gauss rule on
short smooth intervals near cancellation or the escape boundary. The
subtracted integrand uses expm1 and factored differences of squared
dimensionless speeds. No negative value is clipped into a physical zero: nonfinite or
negative outputs raise a numerical failure. Zero outside escape support is
physical. Small positive laboratory speeds retain the partial angular shell
at v=vesc even when floating-point z+y would round to z.

Independent radial and angular integrals, zero-lab limits and speed-PDF
integration test the normalized distribution, eta, and the escape tails.
At vmin=110 km/s the default eta remains 997.7004584408305 within 1e-14
relative tolerance; vlab=1e-15 km/s gives the correct zero-lab limit
1202.0923544395189. These checks establish numerical behavior in the declared
test cases, not astrophysical certainty about the chosen halo parameters.

## Controlled scalar matching: one of the six templates

L_int = sum_{N=p,n} C_N (bar chi chi)(bar N N), C_N real, dimension -2.
Four fermion fields have total operator dimension six. Scalar bilinears
are Lorentz and U(1)_EM invariant, Hermitian, and even under the assumed
DM Z2. The declared matching scale is <=2 GeV. This is a nucleon EFT;
no quark scalar form factors, electroweak completion or RG flow is implied.

Tree amplitude: C_N [ubar_chi(p')u_chi(p)][ubar_N(k')u_N(k)].
At leading order it is 4m_chi m_N C_N O1, hence c1N=C_N. Terms of
order v², q²/m_N² and q²/m_chi² are explicitly neglected. There are no
other operators at the retained leading order for this template.

An independent exact four-spin sum gives
averaged |M|² = C_N²(4m_chi²-t)(4m_N²-t), using the trace identity
Tr[(slash p'+m)(slash p+m)] = 4(p' dot p + m²).
Tests compare direct Dirac spinors to this identity, then its low-momentum
limit and the NR rate. This is a deterministic derived template, not an
LLM-generated matching table. General basis reference:
[Anand, Fitzpatrick, Haxton](https://arxiv.org/abs/1308.6288).

## Statistical limits of the prototype

Synthetic detector: finite Gaussian migration with efficiency multiplied
once. Binned Poisson likelihood retains empty bins and profiles a nonnegative
background normalization constrained by a synthetic Gaussian auxiliary
observation. The observation is also fluctuated in smoke toys. The finite
optimizer supports either mass plus a common signal-strength multiplier with
fixed operator ratios, or mass plus independent signed p/n coefficients within
declared finite bounds. Halo parameters are fixed during these fits. This is
not a global optimum or parameter-identifiability certification.

No Wilks significance is calculated. The `toys.json` plus-one exceedance
estimate and exact binomial interval refer only to a fixed template. The
separate `calibrate-search` command repeats the declared finite optimizer and
candidate list on background simulations; its conditional empirical tail
probability is not a general significance or nuisance-space coverage
certification. No p=0 claim is made.
[Likelihood reference](https://arxiv.org/abs/1007.1727).

## Archive response and bilinear matching

The archive backend now exports W_M, W_Sigma-double-prime, W_Sigma-prime for
explicit pure Xe-129 or Xe-131 synthetic targets. All supported operators have
A1=0 in A=A0+A1(v²-vmin²); this is checked against the upstream routine.
Using c_i=(c_ip+c_in,c_ip-c_in), Q=q²/MN_GEV² and j_chi=1/2,

A0 = 4pi/(2J+1) [c1^T W_M c1 + Q/4 c11^T W_M c11
 + (c4+Q c6)^T W_Sigma'' (c4+Q c6)/16
 + Q/4 c10^T W_Sigma'' c10 + c4^T W_Sigma' c4/16].

This keeps p/n and O4/O6 interference before rate integration. Pure-isotope
number density per kg is 1/(atomic mass in kg); kinematics uses nuclear mass.
The same cm², keV, c and day conversions as the Helm baseline are applied.
The legacy source's nuclear W tables are retained; independent comparison of
this algebra with upstream EFT amplitudes tests the adapter, not the physical
accuracy of the nuclear model. Zero-momentum charge normalization uses a
predeclared 0.5% tolerance for rounded archived nuclear polynomials.

P denotes i gamma5, A denotes gamma^mu gamma5, and vector/axial indices are
contracted with (+---). With the same mean nucleon mass for the nucleon spinors
and NR operator denominator, the retained leading **nonzero** matches are:

| Nucleon bilinears | Retained NR coefficient |
|---|---|
| SS | c1 = C_SS |
| VV | c1 = C_VV |
| AA | c4 = -4 C_AA |
| SP | c10 = -C_SP |
| PS | c11 = (m_N/m_chi) C_PS |
| PP | c6 = (m_N/m_chi) C_PP |

The q convention is momentum delivered to the nucleon. Independent complex
4x4 two-spin amplitudes, not merely squared magnitudes, are compared against
exact Dirac bilinears in CM kinematics. Tests cover masses 10/50/300 GeV and
relative AA/PP interference signs. They do not use the matching table to form
the relativistic reference. Relativistic corrections beyond each template's
leading nonzero order, two-body currents and loops remain omitted. Combining
templates is not a claim of a single UV EFT power counting. Accuracy near
leading cancellations is not certified; SS+VV combinations are rejected because
a leading cancellation would expose subleading terms. All are nucleon-level,
not quark matching or electroweak/UV completions. Only Dirac elastic templates
are enabled. See [Anand et al.](https://arxiv.org/abs/1308.6288).

The fitter now optionally varies independent signed p/n coefficients, using
explicit fixed scales and finite bounds; fixed-ratio fits remain available.
The full-search bootstrap command is a conditional synthetic calibration of
the declared finite optimizer/model list. It does not lift the statistical or
experimental restrictions in the original sections.

AImplitude for Dark Matter Search: executable feasibility stage, 2026-10-09
==========================================================================

Purpose
-------
Establish a finite F grammar that code can actually evaluate and at least one
cross-scale likelihood whose numerical inputs have actually been acquired.
This is not a completed broad theory search or a PRD-ready physics result.
Historical proposals, result folders and raw data have not been rewritten.

1. What is implemented for F
---------------------------
src/dm_discovery/amplitude_space.py takes structured, finite data. The sector is
elastic scattering of two distinguishable massive Dirac fermions. It is suitable
as a nucleon-level chi p / chi n kinematic grammar; it does not identify a nucleon
with an elementary SM quark. Inelastic transitions, Majorana/crossed-species
relations and a gauge-complete multiplet compiler are not implemented here.

We retain M=sum_{a=1}^{16} F_a A_a. A_{4(i-1)+j}=X_i N_j with
 X=(ubar u, ubar i gamma5 u, ubar slash(l) u/(2m_N),
    ubar slash(l) gamma5 u/(2m_N)),
 N=(ubar u, ubar i gamma5 u, ubar slash(k) u/(2m_chi),
    ubar slash(k) gamma5 u/(2m_chi)).
Here k=p1+p3, l=p2+p4, q=p1-p3 and g=diag(+---).
With ubar u=2m, all these A have dimension 2 in THIS normalization.

The executable correlated F class is specified by a finite construction:

  F_a(s,t) = sum_alpha R_{a alpha}(s,t;m)
            h_alpha i^{n_q} / Lambda_ref^{2+n_alpha}
            (s/Lambda_ref^2)^{r_alpha}(t/Lambda_ref^2)^{u_alpha}.

R is the change of coordinates from regular Lorentz contractions C_alpha to A.
In implementation i^{n_q} is included in regular_term rather than R. Do not
multiply it twice. n_alpha counts explicit momenta; r and u are nonnegative
integers, n_alpha+2(r+u)<=2. Every resulting amplitude has dimension zero and
every F has dimension -2. Unit-rescaling tests enforce this dimensional rule.
Lambda_ref is a normalization unit, not an inferred EFT breakdown scale. A
separate physical energy-validity/unitarity certificate is still required.

Regular contractions use both lines' S, P=i gamma5, V, A and T=i[gamma,gamma]/2,
0--2 momenta drawn from k,l,q, all index pairings with the metric, and optionally
one epsilon tensor with epsilon_0123=+1. Clifford reduction explains this choice;
two epsilons reduce to metric contractions. No P/C/CP selection is imposed.
With real h, the i factor for every q ensures the elastic reverse-channel
Hermitian relation. This is not a loop absorptive-part or full S-matrix test.

The enumerator currently emits 714 raw contractions including zero structures,
duplicates and on-shell identities. THIS IS NOT 714 independent amplitudes.
We have not certified the quotient/rank or complete d_op<=8 coverage. A maximum
of 64 terms is an explicit resource bound per input card, not a claim of
unrestricted coverage and not the old K<=3 rule. The agent is not yet connected.
Independent h, active F directions and raw contraction count differ.

This is route B from the proposal, transparently: h are regular contact
coordinates and F are their correlated images. It is not a direct independent
symbolic rational-F generator disguised with different variable names. Code
computes R by a 16x16 complex linear solve at each regular kinematic point; no
finite-interval fit is used. An analytic universal R/Q catalogue is unfinished.
The construction is broader than SS/VV/AA/PP: mixed VA/AV, tensors, derivative
contractions and polynomial dressings are present. These examples are tests,
not a final menu of interactions.

Every nonzero generated contraction is projected at a generic point in tests.
Further tests use an independent legacy spinor implementation and an analytic
SS trace. AA is also compared with the exact six-F identity already present in
the proposal appendix. At threshold/forward/backward chart degeneracy, no
inversion or truncated SVD is allowed: F is marked unavailable in that chart,
and the regular spin-resolved matrix remains the evaluator. No abs/clipping of
an unphysical rate is used. A coordinate failure is never a physical exclusion.
Numerical samples are validation, not a new analytic completeness proof.

ScalarPole implements exact spacelike exchange with residue
  (gS_chi,gP_chi) outer (gS_N,gP_N) in F indices 1,2,5,6.
Its residue has rank one and no width is inserted into spacelike transfer.
Massive vector exchange is implemented only for conserved diagonal pure vector
currents in the cross-scale card; generic axial longitudinal terms are pending.

The subtracted scalar bubble B0(z;m,m)-B0(0;m,m) is executable with the upper-rim
prescription and Im B0=pi sqrt(1-4m^2/z) above threshold. Both its real part and
cut are checked against an independent closed form. It is an isolated master
integral, NOT a complete loop-amplitude class. Coupled tree inputs, all required
cuts, rational pieces, subtraction data and perturbative-order bookkeeping are
needed before a full loop candidate can pass. Such candidates are not accepted
by the current main search. Partial-wave/coupled-channel unitarity certification
and UV anomaly cancellation are not claimed by this module.

2. What actual cross-scale calculation is possible
-------------------------------------------------
src/dm_discovery/cross_scale.py has a deliberately bounded witness model:
stable symmetric Dirac chi with a massive vector mediator and real universal
vector couplings to the six quark flavours. Parameters are m_chi, M, g_chi, g_q.
The same card fixes the spacelike quark amplitude, c1p=c1n=3g_chi*g_q/M^2,
mediator partial widths, and chi anti-chi -> q anti-q annihilation rates.
There is no independently fitted gamma-ray normalization. It is a simplified
amplitude benchmark, not an anomaly-free UV completion or Higgsino model.

For this vector example, at leading order in incoming halo speed,
  sigma v_f = 3 g_chi^2 g_q^2 (2m_chi^2+m_f^2) sqrt(1-m_f^2/m_chi^2)
              / [2pi ((M^2-4m_chi^2)^2+M^2 Gamma^2)].
Units of this expression are GeV^-2; code converts with hbar*c squared times c.
The tests independently contract initial and final relativistic Lorentz traces
and apply two-body phase space to check this expression flavour by flavour.
Total Gamma is the sum of declared open Dirac-fermion partial widths.
We restrict 200<=m_chi<=10000 GeV, M>m_chi, Gamma/M<=0.1 and stay away from
resonance. This avoids unimplemented mediator-pair final states and resonant
velocity/resummation issues; it is not a proof of global perturbative unitarity.

Draco photon flux for rho_total=rho_chi+rho_antichi is
  dPhi/dE = J/(16pi m_chi^2) sum_f (sigma v)_f dN_f/dE.
Initial DM is still slow; the final-state energy scale is ~m_chi and probes
timelike hard kinematics. Fermi is not an experiment with relativistic incoming
halo DM. This distinction matters when discussing what UV information returns.

PPPC Release 6 provides photon yields per annihilation including its EW
corrections. The code interpolates linearly in m_chi and log10(E/m_chi), converts
dN/dlog10x into dN/dE, forbids extrapolation below its grid, and sets E>m_chi
exactly to zero at the retained zero-velocity order. The initial adapter only
accepts quark-continuum spectra; line channels require different treatment.

For a single Draco SED, log Lik = sum_i interp(phi_i/ref_dnde_i,
norm_scan_i,dloglike_scan_i) - (log10J-mu_J)^2/(2 sigma_J^2).
The auxiliary measurement is Gaussian in log10J. It is applied once.
Profile range is predeclared +/-5 sigma and truncated to released flux support;
out-of-grid flux is never extrapolated or clamped. Boundary optima are reported.
The published within-bin reference spectrum is retained by using e_ref; hence
this is APPROXIMATE_RECAST, not an event-level official reproduction.

The fixed run uses two predeclared cards with equal low-q nucleon coupling and
different mediator masses. It compares predicted hard spectra and conditional
Draco likelihoods. It does not fit an LZ event, quote exclusions, optimize a
theory, stack dwarfs, or assign discovery significance. global_pvalue=null.

3. Data actually acquired, and missing inputs
-------------------------------------------
All new raw files are under data/cross_scale_v1_20261009. Production readers
pin SHA256, read archive members without extracting paths, and check units and
axes. No downloaded notebook or C++ recast file is executed.

Fermi 14-year dwarf release by the paper authors:
  https://doi.org/10.6084/m9.figshare.24058650.v2
  https://arxiv.org/abs/2311.04982
Obtained: dSphs.tar.gz, dSphs.csv (v2 corrected J values), usage notebook, release
metadata. Archive has 55 SED FITS files and precomputed TS arrays. The first run
uses one Draco SED, 26 energy bins, 20 likelihood samples per bin, and its J.
It does not label these authors' reanalysis a full Fermi collaboration workspace.

CORRECTION to the previous proposal's data-readiness note: the release webpage
reports a 1--1000 GeV mass range for precomputed TS arrays, while its supplied
notebook plots np.logspace(0,4,40), i.e. 1--10000 GeV. The previous claim of
known TS axes was premature. These TS arrays are BLOCKED until resolved. The
FITS energy axes are explicit and are the input used here. Historical audit
files remain intact, with this correction supplied separately.

PPPC theoretical yields:
  https://www.marcocirelli.net/PPPC4DMID.html
  https://arxiv.org/abs/1012.4515
  https://arxiv.org/abs/1009.0224
Obtained photon table: 62 masses (5--100000 GeV), 179 log10x nodes, 28 channels.
This is a theory yield table, not experimental data or the Fermi likelihood.

CMS EXO-20-004:
  https://cms-results.web.cern.ch/cms-results/public-results/publications/EXO-20-004/
  https://doi.org/10.14428/DVN/IRF7ZL
Obtained public MadAnalysis recast C++, header, Delphes card and .info. The .info
contains 66 monojet bins, observations, background central values and a full
66x66 positive definite covariance. This is NOT the complete monojet+mono-V
control-region likelihood. Need final-selection/acceptance validation and
verification of background conditioning. The adapter returns likelihood=null,
blocked_for_scoring, not pass. Current HEPData direct download requests returned
HTTP403, including the CMS official payload; this is access failure, not evidence
that the collaboration did not release data.

LZ:
The existing local v1 HEPData result tables are preserved. Fresh metadata and
payload requests returned HTTP403. Therefore this task cannot confirm latest
release status. We have not verified a complete detector/background/nuisance
workspace for arbitrary signals. Full LZ likelihood remains blocked. Existing
public result-table lookup and approximate proxies remain separately labelled.

HESS and disappearing tracks:
No complete numerical likelihood / validated efficiency package was obtained
for this executable stage. They remain future branches, not combined constraints.
We cannot truthfully say that all data proposed in v2 are ready for joint use.

4. Reproduction and scope of the evidence
----------------------------------------
Install project extras if necessary: .venv/bin/python -m pip install -e '.[crossscale]'
Then from project root:
  .venv/bin/python -m dm_discovery validate --config configs/validation.yaml
  .venv/bin/python benchmarks/cross_scale_v1.py --output benchmarks/cross_scale_v1_next
Use a NEW output directory on each run. The benchmark checks current-source
validation, snapshots sources, pins data hashes, records explicit tolerances,
pointwise spin comparisons, F examples, singular limits, two model cards,
photon spectra and profiled likelihood values. Counts distinguish raw generators,
fixed cards, nuisance fits, spin evaluations, LLM calls and toys.

The 45 new targeted tests are engineering/physics checks, not 45 independent
experimental validations. Existing-code spinor comparison, analytic trace,
analytic AA coordinates, bubble closed form and data-knot interpolation each
test different layers; none certifies nuclear many-body response or full CMS/LZ.

5. Next indispensable work
-------------------------
First certify and reduce the declared local contact space, including independent
dimension/order counts and on-shell relations, then build analytic F conversion
or a stable equivalent representation. Add declared factorized pole families
and actual loop amplitudes with full required cut/subtraction constraints. A
model coverage ledger must test Higgs/pseudoscalar/vector/axial portals, charged
mediators and electroweak multiplets separately before saying "most known models".
Current polynomial/contact validation does not establish that claim.

For data, the available Draco branch can be extended and compared against the
authors' reference calculations before a multi-dwarf combination. CMS requires
a validated event/acceptance chain for the same shared partonic parameters.
Neither should be filled with an assumed efficiency. Keep the LZ response slot
open and include it only at the inference tier supported by its actual inputs.

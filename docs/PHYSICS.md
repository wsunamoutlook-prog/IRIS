# Implemented physics and conventions

## Explicit SM external-state candidates (2026-11-03, evaluator 0.30.0)

The opt-in A/C SM mode now accepts `sm_process` cards independently of DM.
Neutron--Xe elastic scattering uses the archived nine-isotope ENDF/B-VIII.0
cross sections/angular probabilities to obtain the unpolarized invariant
`|M|^2 = 32 pi M K(K+2mn) d sigma/dT` in GeV units. The complete complex
neutron amplitude is not determined by these data. Incident 0.5--20 MeV
populations may contain up to four explicit energies with positive unit-sum
incoming weights; these are conditional arrival spectra, not validated sources.

The neutrino vector-charge amplitude is
`-GF Qw F/(2 sqrt(2)) [ubar gamma^mu(1-gamma5)u](P+P')_mu`.
Its independent squared-current contraction gives
`d sigma/dT = GF^2 M Qw^2 F^2/(4 pi) (1-T/Tmax)`.
The implementation retains the existing Helm charge-only convention, exact
elastic endpoint, fixed archived atmospheric flux and inherited normalization
constraint. It does not add axial/inelastic or neutron-producing channels.
Both NR channels fold into the frozen 1--700 keV response and replace the old
corresponding component, with DM strength fixed to zero. All other backgrounds,
observations, auxiliary constraints and thresholds remain unchanged.
Distinct incident species (neutron, neutrino, DM) contribute separate event
rates, not coherent cross-species amplitude interference. A future combined
DM+explicit-source comparison must use a non-duplicated component partition and
calibrated model comparison; this release's new process cards test SM-only
hypotheses with the remaining background components present.

Free-electron Compton (tree QED) and flavor-resolved neutrino--electron
(leading Fermi theory, fixed effective weak-angle convention) squared-amplitude
kernels are also implemented. LZ evaluation explicitly stops at missing
source/atomic/material/selected-ER inputs; an NR response is never substituted.
Neutron source transport, multiplicity and energy-dependent veto response also
remain missing for a source-level interpretation. This is not complete SM
coverage or an independent reproduction of the experiment.

An SM process proposal costs one explicit process point and bounded nuisance
profiles in both A/C; the DM 400-DE/750-agent-plus-250-exploration allocations
are unchanged. SM process diagnostics contain separate sample/auxiliary NLLs;
q/reward are null because the existing DM-only statistic cannot rank these
different hypotheses. Versioned caches preserve all failed attempts on resume.
See `SM_PROCESS_AMPLITUDE_GOAL_20261103.md` and its validation report.

Primary conventions: [CEvNS nuclear responses](https://arxiv.org/abs/2007.08529),
[ENDF/B-VIII.0](https://www.nndc.bnl.gov/endf-b8.0/download.html),
[neutrino-electron theory](https://arxiv.org/abs/1907.03379), and
[Geant4 Compton reference](https://geant4.web.cern.ch/documentation/dev/prm_html/PhysicsReferenceManual/electromagnetic/gamma_incident/compton/compton.html).

## Contact nuclear-response integration (2026-10-24, evaluator 0.26.0)

The default `UnifiedConfig.nuclear_response=consistent_gcn_contacts` now connects
the previously separate all-current response to the unified/contact evaluator,
including its shared-memory parallel worker path. `legacy_hybrid` remains an
explicit run-level baseline. LZ events, detector kernels, selection, background
templates/constraints, halo, matching and unitarity rules are unchanged.
Old score/resume contracts cannot be reused under the changed source/policy.
Existing cluster jobs retain their archived 0.25.0 implementations.

For contact candidates, all eight nuclear channels for Xe128/129/130/131/132/
134/136 use one common GCN density, including M, Phi-double-prime and M-Phi
interference. Consequently even old O1 predictions can change from the prior
Helm model; this is a nuclear-model change, not data tuning. The positive
quadrature includes the nuclear-bank knots as well as halo/detector knots.
Spin-0/half standard currents and the already-matched spin-1 rank-0/1/2 currents
share this dispatch; this adds no new relativistic matching certificate.

Xe124 and Xe126 still have no verified full density in the available public
dmscatter package. They retain only the historical Helm M approximation and
exact J=0 spin/parity selection rules. A nonzero Phi-driving current on an open
missing isotope blocks the whole point; it is never discarded. Both exact
two-body and retained NR thresholds must close the isotope before it can be
omitted. Correlated Phi cancellation without an exact certificate is also
unscored; an underflowed squared coefficient is not a certificate of zero.
Thus this integration is NOT complete natural-xenon coverage, especially for
elastic/exothermic Phi-coupled models. High-q nuclear uncertainties remain
uncalibrated. The response range remains 1..700 keV.

The new policy is explicitly contacts-only. Adding a pole/loop cannot select
another nuclear model for the same candidate: it returns a capability gap.
Existing registered exchange support is reproducible under an explicitly
separate `legacy_hybrid` run. General s dependence, O2 and extra intrinsic
velocity currents remain outside this closure.

Missing inputs now raise `MissingNuclearResponse`: status unsupported_physics,
failure_class missing_nuclear_response, category capability_gap, q/reward null,
physical_exclusion false. Unified and Claude-contact contexts retain a separate
capability queue and explicit instructions against negative physical-family
updates. Resolved unitarity failures and numerical failures remain distinct.
This is durable feedback, not model-weight training or a guarantee about an
LLM's reasoning. See NUCLEAR_RESPONSE_CLOSURE_GOALS_20261024.md and the report.

## Finite local-contact catalog (2026-10-23, evaluator 0.24.2)

`local_contact_space.py` gives indexed regular Dirac contact coordinates through
nucleon-level d<=8. Exact tensor antisymmetry and dummy-index/momentum relabeling
map the existing 714 raw contractions to 240 representatives (10/48/182 at
grades 6/7/8), including 186 proved raw zeros. No sampled rank is used to delete
terms. This is a redundant finite ansatz, not a minimal on-shell/SCT quotient or
a complete SM EFT. The old nine contractions and their constant/linear-t
coefficients have an exact embedding, separately for p/n and species entries.
Coefficient aggregation uses exact sums of stored binary64 values before final
rounding; nonzero range loss is a numerical failure. Existing pole objects are
preserved, not generalized. Hermitian species and finite tree/cut gates remain
necessary; catalog membership alone does not certify physical consistency.

Independent Weyl, full-spin, Lorentz, unit-rescaling, inverse-channel and cut
checks pass; pointwise rank 16 is only a diagnostic. Additional structures still
need validated nuclear matching before experimental scoring. The old adapter,
data/background and likelihood are unchanged. No new fits or API calls occurred.
See LOCAL_CONTACT_EXPANSION_REPORT_20261023.md for evidence and limitations.

## Registered correlated-F nuclear adapter (2026-10-23, evaluator 0.24.1)

`bootstrap_adapter.py` connects a declared subset of CorrelatedF to the existing
FCandidate nuclear/likelihood route. It registers real Dirac SS/SP/PS/PP/VV/VA/
AV/AA/TT contractions with constant/linear t dressing, plus factorized tree
scalar t exchange. An elastic model has only its first diagonal block; a
nondegenerate transition has both diagonal tree blocks zero. Other declared
channels, complex transitions, general s dependence, other contractions and
loops are unsupported here and are not silently removed. This coverage list
does not restrict the formal CorrelatedF construction to these nine tensors.

Each DE trial passes the inverse adapter and a forward/reverse full-spin
identity check before the unchanged native matching, population, finite-domain
unitarity hard gate, response and nuisance likelihood. Splitting is carried
separately from the pair of external masses to avoid subtracting two TeV masses.
An unrepresentable nonzero splitting is a numerical failure. Exact duplicate
polynomial cancellations are reduced before the new construction; unstable
interference remains unscored, not a physical exclusion or normalized signal.

`bootstrap_search.py` supplies a bounded offline comparison policy, not a live
LLM policy. Its correlated-construction prior differs from the independently
switched 16-direction control. Both receive the same tree/t-only restriction,
branch schedule, parameter bounds, scalar-pole controls, DE point cap and frozen
experiment. Raw q and coordinate-dependent reward must be reported separately.
No new general nuclear currents, full loops, crossed-channel certification,
spin-0/vector bootstrap adapter or complete S-matrix proof is claimed.

Data/background/halo and production physics modules are unchanged. The adapter
version and source fingerprint separate new score/resume contracts from old
results. Experimental outputs remain approximate_recast, global_pvalue=null.
See BOOTSTRAP_ADAPTER_GOALS_20261023.md for the predeclared pilot and tolerances.

## Isolated correlated-F bootstrap stage (2026-10-23, evaluator 0.24.0)

`bootstrap_f.py` constructs a finite amplitude-first grammar for two distinct
Dirac states and a point proton/neutron. Hermitian species matrices multiply
the existing redundant d<=8 Lorentz contractions; S/P scalar-pole residues are
products of declared three-point vertices. The entire F vector is the generic
chart transform of this local/pole construction. It is not independent scalar
function sampling, a minimal contact quotient, or a proven complete UV space.
Coordinate-singular points retain regular spin-resolved amplitudes and return
no F; cancellation errors remain numerical failures. The explicit legacy AA
identity has six correlated components, not a three-direction restriction.
Equal-propagator scalar residues are combined exactly as rational products of
the stored vertex parameters before checking poles. Exact zero residues carry
no pole; a one-ulp nonzero residue is retained. Distinct masses/self-energies
are not merged, and nonzero binary64 range loss raises a numerical error.

The declared distinct-X/Y scalar self-energy uses fixed value/slope subtractions
at zero, no resummation, and only order g_chi*g_N*kappa^2. In the new constructor,
an exact-threshold specialization analytically integrates the logarithmic
singularity using A-z*x*(1-x)=((mx+my)*x-my)^2. It repairs a hierarchical-mass
threshold quadrature failure without modifying the old evaluator helper.

`bootstrap_unitarity.py` projects every open declared species/helicity channel,
including explicitly supplied diagonal tree terms. S_J=I+2ia_J with
sqrt(beta_i beta_f)/(32pi) projection. Doubled quadrature, finite-angle
reconstruction and inverse-channel Hermiticity precede the hard |eig a0|<=1/2
test. It also constructs the required Im a1=a0^dagger a0 and compares forward
spin-resolved blocks to independent solid-angle two-body phase space,
dPhi2=beta dOmega/(32pi^2). This absorptive obligation is NOT a complete loop
amplitude: real dispersive terms, other cuts, counterterms and crossing remain
necessary. Tree-level real amplitudes are not tested against exact all-order
unitarity as if no higher-order absorption existed.

This stage is isolated from the production likelihood/search. The existing
spin-0/vector evaluators and LZ data, backgrounds and nuclear responses remain
unchanged. New benchmark products are synthetic_test (no observations fitted);
the old experimental inference remains approximate_recast, global_pvalue=null.
Version/source changes invalidate old caches and validation/resume contracts;
old results remain preserved. Neither a new fit ranking nor a full S-matrix
certificate is implied. Scope and evidence are in BOOTSTRAP_AMPLITUDE_REPORT_20261023.md.

## Three-spin CPL proposal integration (2026-10-22, evaluator 0.23.0)

`cpl_policy.py` samples independent generic direction masks (4/16/36), finite
contact polynomials and registered scalar t-channel poles / distinguishable
scalar-pair self-energy loops. The seven requested analytic-sector subsets are
kept in the attempt record. Existing loops contain their associated tree pole;
standalone L/CL is unsupported, never silently promoted to PL/CPL. Pure P/PL
masks outside the exact registered residue support are likewise unscored.
No arbitrary per-direction denominator or logarithm is generated. No general
loop, all-contact, SM, real-species or UV-completion coverage is implied.

The new `VectorTerm.chart_direction` exposes an equivalent Hermitian chart:
raw D_ij dyads use axes ell/ref, q/ref, epsilon(p1,p2,p3)/ref^3 with reverse
parities eta=(+,-,-). Diagonal slots remain D_ii, upper slots become
(D_ij+eta_i eta_j D_ji)/sqrt(2), lower slots become
(D_ji-eta_i eta_j D_ij)/(i sqrt(2)); each is multiplied by the four nucleon
directions. This constant invertible change preserves rank 36 on generic
patches, introduces no coordinate denominator, and has a tested inverse-channel
relation. The old raw `chart()` and historical regular tensor formulas remain.
Indexed complex-vector proposals allow explicit local grades through 12 so all
dyads fit, but do not claim a complete d<=12 contact module. Real-species indexed
crossing is unsupported. The same homogeneous five-current matcher and unchanged
residual/remainder gates attempt their nuclear embedding. Higher-velocity or
unresolved directions are rejected as unsupported, never as O1 substitutes.

Scalar contact proposals retain native dimension <=12; Dirac FCandidate uses
its separately declared degree budget. All three have bounded real polynomial
coefficients and independent p/n choices in this sampler. Independent complex
coefficient phases in transition amplitudes,
additional correlated local generating sets, general exchanges and loops remain
outside this new sampler even where older interfaces expose some examples.
Dataset/background/halo/response and finite-energy unitarity policy are unchanged.
New source/evaluator identities invalidate cache and resume contracts; historical
runs are preserved. Mock runs test orchestration, not live AI reasoning quality.

The 0.23.1 follow-up fixes the subtracted scalar-pair self-energy quadrature:
the positive spacelike integrand must converge relatively even when Pi_R is
small. An absolute-only floor previously allowed a 6e-4 relative error for a
hierarchical-mass control. The zero value is exact, the logarithm uses log1p
where appropriate, and QUADPACK nonconvergence becomes a numerical failure.
The timelike real part retains a declared absolute floor because it can cross
zero. All 152 repeated spacelike dispersion checks passed after repair, with
maximum relative discrepancy 1.324e-14 against tolerance 2e-7. This is finite-point
numerical validation of the registered loop, not general loop certification.

## Splitting search revision (2026-10-19, evaluator 0.21.3)

Native spin-0, spin-1/2 and spin-1 amplitude cards now accept delta = outgoing
minus incoming rest mass in [-200000,1000] keV, with positive outgoing mass.
This finite candidate envelope is NOT certification of the leading-NR rate
throughout it. Data, halo, background, rate formulas and matching tolerances
are unchanged. The paused real campaign is not restarted or migrated.

New unified proposals choose the branch discretely: exact zero without a
delta coordinate, positive `endo_fraction`, or negative `asinh`. JSON bounds
remain in physical keV. Endothermic fractions in [0,1] map to the declared
interval intersected with max_T(sqrt(s_T)-m_a-M_T) at the trial mass and fixed
halo maximum, capped at +1000 keV. Mass is applied first regardless of the
order of coordinates. Exothermic z=asinh(delta_keV/1) is linear near zero
and logarithmic in magnitude far away; the 1-keV crossover is a coordinate
choice. Bounds may include zero, but that exact trial is not substituted for
a separate elastic/degenerate control. No positive splitting floor, likelihood
Jacobian, Bayesian prior, equal branch quota or completeness claim is implied.
Explicit historical linear cards remain readable; current proposals require
the new transforms. Source, evaluator, grammar and per-physics cache keys change.

`splitting_domain.py` computes exact two-body lab recoil endpoints on the
natural-Xe masses before fitting. No intersection with the frozen 1..700 keV
true-recoil bank returns `unsupported_physics`, not a physical exclusion or a
fabricated score: unmodeled outside-window migration is still unavailable.
Overlapping points must additionally satisfy conservative expansion screens
|delta|/min(m_a,m_b)<=1e-3 and a final-speed upper bound <=0.1c. These are
declared implementation thresholds, NOT certified bounds on truncation error.
Existing full-spin/NR matching, population and finite-energy unitarity checks
remain mandatory. A large-splitting failure gets no reward and a structured
reason in agent memory. The registered Higgsino lifetime domain remains
500..5000 GeV and 0<|delta|<=400 keV; it is never extrapolated by this update.

See SPLITTING_DOMAIN_GOALS_20261019.md and the current note's splitting section.

## Incoming mass search revision (2026-10-19, evaluator 0.21.2)

Native ScalarSpace, FCandidate/FermionSpace and VectorSpace cards share the
incoming-mass search interval 1--100000 GeV. Newly submitted unified-agent
mass coordinates must be log10(m_a / GeV); omitted scale defaults to log10.
Explicit linear-coordinate historical cards remain readable but cannot enter
the current proposal parser. Fixed-mass controls remain possible. The original
serialized seed and endpoints survive a log-coordinate round trip exactly.

This is a finite domain and optimization-policy revision, not a thermal-relic
unitarity mass theorem, an expanded F grammar, or certification of every
existing amplitude at every mass. Registered Higgsino lifetime validity remains
500--5000 GeV. Existing matching, population, nuclear, response and finite-energy
unitarity gates remain mandatory; no extrapolation or tolerance relaxation is
introduced. Historical dedicated scan grids remain unchanged. The LZ response
bank still covers recoil energies 1--700 keV: extending DM mass does not supply
unreleased low-energy response or new scattering channels. Zero accepted
leading signal remains unscorable rather than a fabricated normalized shape.

Uniform initialization in log mass gives equal expected initial resources per
decade (apart from the fixed seed); DE subsequently adapts. No likelihood
Jacobian or Bayesian mass prior is added. Changed source/version/proposal
contracts invalidate old caches and resume. The real 28-round campaign remains
paused under its old source and mass domain; it is not silently migrated.
See MASS_DOMAIN_LOG_GOALS_20261019.md and MASS_DOMAIN_LOG_REPORT_20261019.md.

## Competing explanation agent: evaluator v0.10.0 (2026-10-15)

`explanation_agent.py` routes known-background hypotheses and existing full-F
DM amplitudes into the same measured-EC likelihood, with fixed observations,
auxiliary covariance and old response banks. `explanation_grammar.py` also
accepts bounded research descriptions of neutrino, source-driven dark,
neutron-transport and novel detector processes; these are NOT numerically
scored until a complete validated evaluator and source/data mapping exist.
Existing amplitudes, matching, nuclear rates and LZ responses are unchanged.
No Lagrangian is required; no new species or general unitarity proof is claimed.

Known EC and MSSI scenario variants are conditional diagnostics, not calibrated
tail uncertainties. The evaluator profiles the same-background H0 for every
DM alternative, separately records improvement over common reference H0, and
decomposes Poisson/Gaussian NLL by sample and known-event window. Additional
control contamination never deposits free events in the science sample.
The fixed scheduling penalty is a heuristic, not AIC or a calibrated statistic.

`explanation_xenon.py` folds the supported natural-Xe F-vector recoil spectrum
through the existing pinned XENON1T table. Piecewise Gauss integration includes
response edges, isotope kinematic endpoints and 1-keV panels, with 8/16/32-order
convergence gates. Incomplete nuclear energy support (outside 1..700 keV) or
unbounded omitted migration yields a null full score. It is an endpoint
cross-check, not a simultaneous external fit. Nucleon cards do not inherit
Fermi annihilation or CMS production amplitudes. External missing inputs never
become pass; all_constraints_satisfied and local/global p-values remain null.
All new outputs have current version/source/input contracts; old runs and
caches are retained and cannot be resumed under changed source.

## Conditional EC/rare backgrounds: evaluator v0.7.4

`lz_ec_background.py` separates Xe124 and I125 from the aggregate ER rate before
adding their individual prefit rate constraints. Listed decay energies and
branch weights come from 2503.05679v2 Table 3 and 2408.17391v2 Table 3. The
listed probabilities sum to less than one; omitted branches and unknown
branch-dependent non-ROI selection remain explicit. Low-energy DEC means use
the Thomas-Imel relation with published single-capture parameters; this is not
independent validation and is not extrapolated into a calibrated KK prediction.
The conditional high-energy charge ratios (0.8/0.9/1), moment widths and tail
mixtures are model scenarios, not measured uncertainties. Charge/light quanta
are redistributed preserving their sum and transforming their covariance.
The nominal moment detector assumptions are retained, including their limits.

MSSI adds the published 94+/-2 percent main-ROI prompt tagging constraint in
one exclusive partition. Optional AC UDT and disjoint MSSI sideband counts
REPLACE, rather than duplicate, the corresponding Gaussian rate constraints.
The main inner WS region is excluded from the control table. Table S6 outer
volumes are disjoint shells. The S6 inner prompt prediction .19 differs from
Table S1 .077 and is not used as a precision transfer; main-ROI transfers from
HE/outer samples are conditional shared-topology-scale assumptions. The 94%
tagging probability is never applied to HE controls. A free non-MSSI control
contamination branch probes the unprovided purity information.

Fixed amplitude cards and their historical NR/halo/signal predictions are
unchanged. Real-data products remain approximate_recast, with no calibrated
local/global p-value or official reproduction. New version/source identities
invalidate former cache/resume keys, preserving prior results.

## Continuous paired LZ/Fermi fit: evaluator v0.7.3

`lz_fermi_joint.py` and `lz_fermi_runner.py` connect the existing elastic Dirac
vector/quark amplitude to a continuous common-coupling likelihood. For each
fixed mass, physical pole and universal quark coupling, the selected LZ yield
mu parameterizes g_chi=g_ref sqrt(mu/S_ref). There is no separate photon
normalization. The same couplings determine the spacelike F, LO conserved
nucleon charges, timelike annihilation and narrow mediator width. Gamma changes
with the fitted coupling: the flux scales as a D_ref/D(a), a=mu/S_ref, rather
than naively as mu. Resonance, open mediator-pair and broad-width regions retain
the pre-existing unsupported-domain gates. Nucleon-only scalar/transition cards
are explicitly unscored by Fermi, not assigned zero/pass constraints.

The joint objective is the existing LZ science/prompt/delayed Poisson likelihood
and prefit auxiliaries, plus the released Draco/Sculptor SED delta NLL and one
Gaussian log10 J observation per dwarf. Both Js and LZ nuisances are profiled
continuously with the shared coupling. The scan is piecewise linear with an
analytic derivative, exact zero-flux subtraction and no extrapolation or
clipping. The complete strength/J optimization rectangle must lie in the scan.
The symmetric Dirac flux convention remains J/(16 pi m_chi^2), with per-GeV
to per-MeV conversion applied once. The 14-year SED/PPPC within-bin reference
shape approximation, missing cross-dwarf instrument/diffuse/J correlations and
unmodeled yield uncertainty remain explicit. Only two named dwarfs are used.

Paired before/after fits use identical particle bounds and LZ background
conditions. Mass/pole/g_quark choices form a finite menu; they are not continuous
mass measurements or a generic theory search. First-order convergence and
independent endpoint checks do not certify a global optimum. Published combined
limits are not multiplied into the SED product. XENON1T remains a separate
coverage diagnostic; CMS/IceCube/HESS are not included. Real inference remains
approximate_recast, official_reproduction=false, local/global p-values=null.
The new evaluator/source invalidates previous resume/cache identities and
preserves historical source snapshots and outputs.

## Bounded amplitude agent and validation guard: evaluator v0.7.2

`amplitude_agent.py` connects strict data-only proposals, the existing scalar
density F-card bridge, conditional LZ scoring and feedback memory. Mock,
assistant-authored files and the opt-in Responses API adapter are distinct
providers. Mock feedback is deterministic; it is not an LLM-quality experiment.
The scored grammar is a degree-one t-polynomial, a factorized scalar pole or
the already implemented scalar self-energy sector, with fixed SHM. It does not
replace or claim the coverage of the full certified sixteen-direction/contact
grammar. Other spin directions remain unsupported by this scoring bridge.

The evaluator profiles the public-prefit-rate baseline, a declared 1% broad ER
stress and broad rare-background shapes. Each condition has its own shared
null; the stress minimum is descriptive and has no statistical coverage. The
XENON1T released-table component at the LZ best normalization is a diagnostic,
with an explicit omitted-response bound, not a complete joint optimum. No
high-energy signal is inferred from the scalar nucleon card alone. All results
remain approximate_recast, with null local/global p-values.

The v0.7.2 guard applies the scalar finite-energy norm envelope to both p and n
couplings and enforces the loop expansion at the backward endpoints used by
the envelope, at reference and fitted normalization. The subtracted spacelike
self-energy ratio is monotone in q squared, so its largest angular ratio is at
that endpoint. This is still a necessary finite-channel check, not a complete
coupled-channel unitarity or UV certificate. Recoil/response/likelihood formulas
are unchanged. New source/evaluator identities invalidate previous evaluation
caches; old runs and their source snapshots are retained.

See AMPLITUDE_AGENT_LOOP_GOALS_20261011.md and
docs/AMPLITUDE_AGENT_USAGE_20261011.txt for finite budgets, resume semantics and
the API entry point. No external API call is authorized in this session.

## Amplitude-to-observable bridge: evaluator v0.7.0

`amplitude_observables.py` adds a strictly declared density-response subset,
without changing the full certified contact grammar. Its scalar amplitude is
F_N(t) [ubar_b u_a][ubar_N u_N], with real Hermitian elastic/transition
coefficients. F is a degree-one t-polynomial (local d<=8), a factorized scalar
propagator, or the already tested fixed-order scalar self-energy sector.
The existing elementary vector/quark card is also connected through its LO
conserved nucleon charges; no independent override of those charges is accepted.

Each F has dimension -2, each bilinear product dimension 2. The reference q
scale is a polynomial coordinate scale, not a discovered mediator or a UV
validity certificate. Scalar trace identities, mass-unit rescaling, and the
full 16-coordinate reconstruction test the free amplitude. Physical poles
and loop intermediate states/subtractions are declared, not invented chart
denominators. Leading matching retains the ENTIRE t dependence in c1^N(t).
The coherent nuclear coefficient is computed separately for each isotope,
Z F_p(-2m_T E_R)+(A-Z) F_n(-2m_T E_R), before squaring. Evaluating a common
F at an average Xe mass would be wrong near nodes and is regression-tested.

This remains a phenomenological Helm/SHM high-recoil approximation. It omits
subleading NR spin/velocity terms, finite-q nucleon form factors and nuclear
many-body uncertainties. Unsupported spin responses are not coerced into O1.
The recoil backend itself is leading-order density response; the exact free
amplitude is used for algebraic validation, not substituted for a nucleus.
XENON1T outputs distinguish its tabulated likelihood component from a score
whose omitted response is bounded. Missing response never becomes a pass.

The finite campaign is documented in AMPLITUDE_FIRST_EXECUTION_GOALS_20261011.md
at the project root. It does not claim official LZ reproduction, generic UV
completion, or calibrated local/global significance. New source/version/cache
identities preserve historical attempts.

## LZ response refinement: evaluator v0.6.2

`lz_response_latent.py` adds a deterministic NEST-informed mixture. For each
true energy it retains the skew-normal recombination fluctuation in electron
space, with the pinned NEST [0, Ni] bound. Residual total-quanta/ion-partition
fluctuations and photon/electron detection are Gaussian approximations.
Conditional means and covariance are expressed in **linear** S1/S2; the logS2
bin edges are transformed exactly before integration. DPE compound-binomial
variance, absent in the old moment proxy, is included explicitly. The Gaussian
conditional response and the full skew mixture are integrated in log space;
there is no arbitrary rate floor or negative-rate clipping.

The production audit uses 6-point Gauss rules on recombination panels of width
0.125 (ER) and 0.5 (NR), checked against finer rules. An earlier coarse rule
passed bulk moment tests but failed rare-bin convergence; it was replaced
before the paired fits. Independent pinned GetQuanta plus binomial detector MC
checks the declared approximation, including a bounded ER-tail neighborhood.
These are implementation checks, not experimental calibration or significance
toys. WS2024 NR fluctuation parameters, ER skew defaults, extraction=.70 and
single-electron width=.35 remain declared approximations.

The paired fixed-O1 recast uses a supplied total acceptance times a conditional
in-ROI shape: K_selected(E)=epsilon_input(E)*K_proxy(E)/P_proxy(ROI|E).
The half-efficiency anchors at 5.4/269.9 keV are public textual inputs. Treating
0.96 as a plateau is an assumption inspired by the paper's **average** total
efficiency over 14--250 keV; it is not a published constant outside that range.
This construction is a conditional surrogate, not a derivation of the SS,
raw-S2 or other selection cuts. Gain-error corners do not recover the missing
high-energy selection. The low-energy anchor can exceed the bare proxy ROI
probability, so it cannot be interpreted as just an additional cut on that
same unconditional proxy. Low-energy backgrounds retain this limitation.

Seventeen selected-science ER yields still float jointly with the delayed
sample. Under the null, a high-S1 ER nuisance can absorb the candidate event;
without component spectra and calibration constraints, a numerical tail
improvement cannot restore the official likelihood's identifiability.
The quoted experimental band separation in sigma is not automatically a
normal inverse-CDF convention for a skew band. Band quantiles, model CDFs,
and discovery statistics are reported separately.

See `LZ_RESPONSE_REFINEMENT_REPORT_20261010.txt` (project root) and
`LZ_RESPONSE_MISSING_INPUTS_20261010.txt` (this directory). This remains
`approximate_recast`, with `official_reproduction=false` and both p-values null.
The theoretical amplitude, NR/nuclear/halo implementation and historical runs
are unchanged. New response/source identities invalidate reuse of old caches.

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

## Measurement-conditioned LZ EC response (2026-10-12)

`lz_ec_measured.py` wraps the existing count model with shared gain and EC
mean/branch nuisances; evaluator 0.7.6. It does not change amplitude cards,
matching, halo or nuclear physics. The same moment response law is retained.
No width multiplier or broad-tail admixture is admitted in this analysis.

The current-run g1/g2 uncertainties move ER, NR and EC response together.
Single-EC L/M charge-yield ratios constrain TIB means, under a declared
same-box transfer to LL/LM/MM; they do not calibrate KK/I125 high-energy
fluctuations. I125 K/L/M errors change their residual higher-shell probability
with total probability conserved. Its unresolved residual energy is checked
at 35.5/36.5 keV, not presented as a measured spectrum.

The earlier disjoint SR1 half-life replaces (does not multiply) the old Xe124
selected-rate auxiliary. Source activity, raw geometrical ROI probability
and unknown extra survival are separate. Extra survival lies in [0,1] with
no fabricated Gaussian constraint; a low/high split diagnoses the common
survival assumption. The I125 reference-selected-rate constraint is retained
once; its selected count changes with response/branch-dependent acceptance.
Raw-S2 selection needs unpublished correction maps; NR efficiency is not EC
efficiency. Fixed NR energy acceptance and its older fluctuation proxy are
not a complete response-uncertainty model.

All likelihood comparisons are approximate_recast, not official reproduction.
The 0.8/0.9/1.0 high-energy charge ratios are inherited conditional assumptions,
not a measured confidence interval. Auxiliary-error envelopes and known-event
window masking are diagnostics, not leakage confidence bounds or significances.
The nine Xe124 branches sum to 0.9985; no tail PDF is manufactured for the
unassigned remainder. Means/covariances do not determine extreme tails.

The optimizer explicitly rejects infeasible fraction trial points. It never
clips negative physical counts or converts numerical failures into exclusions.
Failed attempts and old evaluator outputs are preserved. Details and evidence:
`docs/LZ_EC_MEASURED_INPUTS_REPORT_20261012.txt` and
`benchmarks/lz_ec_measured_review_20261012/`.

## General F-vector conditional search (2026-10-13, evaluator 0.8.1)

The new `amplitude-f-agent` path uses `f_grammar`, `f_matching`, `f_nuclear`,
`f_lz_latest` and `f_agent`. Earlier commands/benchmarks retain their historical
scope. Sixteen generic relativistic directions are exposed, as are correlated
regular Lorentz covariants with compositional invariant polynomial coefficients.
This is not a complete local/UV basis theorem or a four-bilinear menu. A symbolic
generic-rank certificate is separate from the finite contact coverage certificates.

Matching fits the leading homogeneous **full spin matrix**, tests extrapolation
and independent momenta, then checks the combined candidate for cancellations.
It is a numerical leading-NR match, not a symbolic all-orders reduction. The
declared candidate-level free-nucleon remainder tolerance is 10% through
q=0.45 GeV, with the actual errors stored per candidate. This is not an error
bound on nuclear many-body currents. Operators requiring velocity-squared
coefficient dressing or the additional U_vv/U_vcross directions are unscored.

Natural Xe uses Helm M for all nine isotopes, plus pinned dmscatter GCN odd-Xe
spin/current responses. Exact J=0 selection-rule zeros are distinguished from
missing nuclear input. O3/O12/O15 and Phi-double-prime/M interference are not
provided by this hybrid response. Supported leading NR operators are
O1/O4/O5/O6/O7/O8/O9/O10/O11/O13/O14 with their implemented interference.
The calculation is restricted to 1..700 keV and retains the existing detector
acceptance assumption. High-q nuclear and NR response accuracy is not certified.

The data/background remain the 2026-10-12 activity_selection measured-EC model.
Signal and backgrounds share gains. The positive log-response interpolator
returns probabilities from evaluate(), not logarithms. A failed null fit must
never enter the reward cache; only independently converged null/alternative
fits can receive reward. Reward is a declared complexity-penalized fit score,
not AIC, a p-value, or evidence for discovery. General nucleon amplitudes receive
no Fermi/CMS likelihood without an additional elementary-channel prediction.

Tree partial-wave tests cover specified finite momenta and a bounded elastic
channel block. Their bound constrains the fitted common normalization.
Registered bubble cut/perturbative-domain checks cover only that specified loop
contribution. No full coupled-channel S-matrix or ultraviolet certificate is
claimed. See `AMPLITUDE_F_SEARCH_SPEC.md` and
`docs/F_VECTOR_SEARCH_REPORT_20261013.md` for evidence and remaining gaps.

## F evaluator 0.9.1: non-SS transitions and finite velocity jets

This section supersedes the earlier scalar-only inelastic restriction for the
new F evaluator. The legacy evaluator and its hash-locked inputs remain intact.
The external states are massive Dirac chi_a N -> chi_b N, N=p,n, with
delta=m_b-m_a. All sixteen relativistic spin coordinates remain proposable.
No P, C or CP invariance is imposed. A real forward transition coupling has
the Hermitian-conjugate inverse channel; arbitrary Majorana transitions are
not inferred from Dirac support. The declared input interval is m_a=500..5000
GeV and delta=-400..400 keV, not a validity certificate over every such point.
For exothermic scattering the halo density refers to the incoming populated
state; this implementation does not predict its cosmological abundance.

`f_transitions.py` constructs exact unequal-mass CM momenta and checks full
spin-resolved inverse amplitudes. With q delivered into the target, the leading
change of coordinates is

    v_el_perp = v_inel_perp + delta q / |q|^2.

Thus c10 -> c10-i a c7, c11 -> c11-i a c8,
c9 -> c9-i a c12, c6 -> c6+i a(c13+c14), a=delta m_N/|q|^2.
The coefficient transformation precedes the nuclear contraction. The response
uses Re(c_tau c_tau'^*) and v_inel,T^2=v_T^2-v_min^2. It is not an elastic
formula with only v_min changed. Conventions and the inelastic construction
are checked against Barello, Chang and Newby, arXiv:1409.0536, Eqs. (5), (10),
(13), Table I and Appendix C, with their q direction reversed.

The nine SS,SP,PS,PP,VV,AA,AV,VA,TT bilinears are tested at both signs of delta.
Each accepted general regular block must independently pass a scaled
unequal-mass leading-match test. Derivative covariants can have additional
explicit delta terms; a failed transformation is unsupported, not scored as
zero. Exact longitudinal vector-exchange contractions include both the
AA-induced PP term -2(m_a+m_b)m_N/M_V^2 and the VA-induced SP term
-2i delta m_N/M_V^2, in the P=i gamma5 convention.

The leading NR match is checked against the exact full spin matrix through
|q|=.45 GeV. The predeclared norm remainder ceiling is 10%, appropriate only
to the conditional approximate recast. It is not a nuclear uncertainty or an
all-orders accuracy certificate. Strong cancellations must pass the combined
matrix check in addition to individual-block checks.

Transition partial waves use sqrt(beta_a beta_b)/(32 pi) in the Jacob--Wick
projection. The singular norm of the transition block is a necessary bound
from the Hermitian off-diagonal channel matrix. Energy points are 1,10,100 MeV
above the heavier free chi-N threshold, with quadrature doubled and full
spin-amplitude reconstruction at separate angles. Angular budgets J=8,12,16
are tried in sequence. Failure to converge is numerical_unresolved. This is
neither a complete coupled-channel S matrix nor a uniform all-energy proof.

`f_velocity_jet.py` computes a finite leading free-nucleon jet for polynomial
F(s,t), including the two previously unembedded Pauli directions. Define
u=|q|^2/m_N^2, w=v_inel,perp^2, x=-t/Lambda_ref^2 and the symmetric transition
y=[s-((m_a+m_b)/2+m_N)^2]/Lambda_ref^2. At retained NR order,

    y = m_a m_N w/Lambda_ref^2
        + (m_a+m_N)^2 m_N u/(4 m_a Lambda_ref^2)
        + m_a delta^2/(m_N Lambda_ref^2 u).

Powers of x,y are expanded algebraically, not fitted independently at a few
points. The inverse u is a transition coordinate denominator, not a mediator.
Each term records its q and velocity grading and required intrinsic derivative
order. For U_vv=(S_chi.v)(S_N.v), the transition shift gives

    U_vv -> U_vv - i(delta/m_N)/u (O13+O14)
                  + (delta/m_N)^2/u^2 O6.

The second two-velocity cross-spin structure is also retained, with its shift
checked directly using Pauli matrices. This does not complete their nuclear
embedding. Writing v_chiN=v_chiA+v_internal introduces kinetic-density and
spin-weighted rank-two derivative multipoles. The existing dmscatter response
bank has the standard M, Sigma, Delta, Phi multipoles; it does not supply the
required higher-derivative operator matrix elements. Existing OBDMs may be an
input to a future calculation, but require new single-particle operators,
ordering/center-of-mass treatment, interference and independent benchmarks.
Replacing internal velocity with halo velocity is not justified. Generic y
and isolated U_vv candidates retain free-jet artifacts but no nuclear reward.

## Registered distinguishable-pair one-loop contribution

`f_loops.py` adds an on-shell scalar cubic amplitude kappa for two declared
distinguishable real states X,Y. No Lagrangian generator is invoked. The
subtracted bubble has

    Sigma_R(t)=kappa^2/(16 pi^2) int_0^1 dx [-log(1-r-i0)-r],
    r=t x(1-x)/[m_X^2 x+m_Y^2(1-x)].

Sigma_R(0)=Sigma_R'(0)=0 defines the subtraction prescription. For
t>(m_X+m_Y)^2, 2 Im Sigma_R=kappa^2 beta_XY/(8 pi), the declared two-body cut.
This is checked against a separate complex-log integral; its spacelike real
part is checked against a twice-subtracted spectral dispersion integral. Equal
masses do not make X,Y identical: the coefficient is twice the identical-XX
sector's symmetry factor. The mass dimension of Sigma is two.

The propagator contribution is 1/D+Sigma_R/D^2, D=M^2-t, with |Sigma_R/D|<=.1.
Here M is the renormalized mass parameter in the stated subtraction scheme;
it is not asserted to equal the exact loop-corrected pole mass. The D^-2 term
is a fixed-order propagator insertion, not an additional physical double pole.
There is no Dyson resummation near a resonance. Nuclear rates retain tree
squared and tree-loop interference and explicitly subtract loop squared. A
negative fixed-order response or combined correction over 30% is unsupported;
no absolute value, clipping or invented uncertainty rescues it. General pole
and contact terms can interfere, subject to those same checks.

This constructs the specified g_chi g_N kappa^2 contribution. It does not claim
all one-loop diagrams in g_chi,g_N, boxes, triangles, all intermediate states,
all-channel optical-theorem completion or arbitrary subtraction freedom. Such
extensions need declared lower-point on-shell amplitudes and subtraction data.

Final audit artifacts and candidate comparisons are documented in
`docs/F_EXTENSIONS_REPORT_20261013.md`. Data, measured EC constraints, gain
response and reward penalty are held fixed relative to the previous F run.

Version 0.9.1 replaces the 0.9.0 fixed 0.5 keV energy integration. Near a closed
endothermic channel this failed the predeclared 1e-4 count test. The new
`f_energy.py` halves the step, bounded at 0.03125 keV, until the L1 change of
response weights times acceptance is below 1e-5. All gain kernels have the
same column acceptance. A nonconverged integration receives no reward. Separate
composite Gauss integration split at interpolation knots and halo-support
endpoints checks the final counts and shapes. This repairs numerical integration
and does not remove nuclear/detector modeling uncertainty. The earlier run is
preserved with an integration notice, and every candidate is re-evaluated.

## Evaluator 0.9.2 and bounded multi-F DE

The 2026-10-13 combination campaign changes search, not the physical/data
formulas: fixed finite polynomial contact families, simultaneous relative
spin coefficients and invariant dressing, shared p/n ratio, mass/splitting DE,
and the existing conditional nuisance profile. Screening scores are explicitly
provisional until the full matching/partial-wave/evaluator checks pass.

Version 0.9.2 repairs transition audit metadata for direct-F proposals. Their
known coefficients are used directly and chart@F is checked against the full
spin matrix; an unnecessary ill-conditioned inverse must not erase known
active directions. Regular covariants retain their representation conversion.
This correction changed no physical rates or likelihood formulas. Four audited
replays have identical selected counts and reward. The original 0.9.1 search
trajectory is preserved and is not relabeled as a 0.9.2 search.

Independent quadrature diagnoses show some previously unscored near-boundary
points can be integrated with endpoint-split Gauss methods. These diagnostics
do not silently replace the production trapezoid contract or exclude those
points. A production fallback and new-version replay are separate future work.
See `docs/F_COMBINATION_DE_REPORT_20261013.md` for exact scope and evidence.

## Atmospheric-neutrino comparison (2026-10-15, evaluator 0.11.0)

`atmospheric_neutrino.py` integrates immutable public all-direction DUNE-labeled
solar-minimum flux tables (Cheng repository revision recorded in the acquisition
manifest). Four production flavors are summed; neutral-current active-flavor
oscillations preserve that sum. The tabulated /m2/s/sr/GeV units are converted
once to angle-integrated /cm2/s/GeV. Log-linear interpolation is integrated by
positive Gauss quadrature per flux interval, with the exact vector-charge
elastic endpoint and no negative-rate clipping. The retained kernel is
GF^2 m_A Qw^2/(4 pi) [1-T/E_nu-m_A T/(2 E_nu^2)] F_Helm^2.
Natural Xe uses the existing isotope masses/abundances; the rate unit is
/kg/day/keV. Odd-A axial and other non-charge responses, inelastic excitation,
secondary neutrons and other neutrino transport are not provided by this module.
This is a charge-only elastic approximation, not all SM neutrino interactions.

The new spectrum is folded through the unchanged 1--700 keV NR response and
selection law used for DM, preserving historical banks. Energy integration
uses the linear response interpolation weights. Source tables start at 10 MeV;
missing lower energies are explicitly recorded, not silently extrapolated.
The source paper calls DUNE "Fermilab" in Sec. 3.1.2; its site is therefore
not independently certified as SURF. Solar-minimum input is not the run-weighted
flux at LZ. Missing correlated flux
uncertainties and selected-response maps are not invented.

`atmospheric_likelihood.py` replaces the whole atmospheric two-dimensional
spectrum, retaining science/prompt/delayed transfer factors, all empty bins,
other backgrounds and shared gain/EC/selection parameters. Comparisons use
paired no-DM / same-background-plus-DM likelihoods. The official selected-yield
constraint and the absolute-flux 20% scenario are alternatives, never multiplied.
Free-normalization and four independently nonnegative source-energy-band yields
are deliberately permissive diagnostics with the original atmospheric auxiliary
removed. These are not calibrated uncertainty intervals or established SM fits.
Every band contributes its full recoil distribution; none is localized to the
candidate event. Historical DM masses, splitting and relative F are frozen;
only their common strength is profiled. No parameter probability, discovery
significance, full background exclusion or new interaction identification follows.

New version/source hashes invalidate former search cache identities. Existing
physical source files and signal artifacts are hash-checked against the archived
pre-change manifest before their explicitly unchanged numerical kernels are reused.
Old reports/rankings are preserved. Numerical tests certify integrals/likelihood
implementation, not nuclear many-body accuracy or extreme detector tails.

## Evaluated elastic-neutron and joint SM challenge (2026-10-15)

`neutron_elastic.py` reads the archived NNDC ENDF/B-VIII.0 MF3/MT2 and
MF4/MT2 natural-xenon data. The official neutron archive's published MD5 is
verified; extracted isotope files have individual SHA256 hashes. The bounded
reader supports the actual CM Legendre angular representation, documented
cross-section interpolation and coefficient interpolation. No resonance
reconstruction is attempted: incident kinetic energy is restricted to 0.5--20
MeV. Nuclear mass is the ENDF AWR times neutron mass, the evaluation's atomic
target convention. For incident kinetic energy K,

```
Tmax = 2 mA K (K + 2 mn) / [(mA + mn)^2 + 2 mA K]
muCM = 1 - 2 T / Tmax
p(muCM,K) = sum_l (2 l + 1) a_l(K) P_l(muCM) / 2, a_0 = 1
d sigma/dT = 2 sigma_el(K) p(muCM,K) / Tmax
```

These quantities use common energy units before converting T to keV. The
calculation integrates natural-number-abundance-weighted isotope spectra
against the same piecewise-linear NR response used for DM. The full angular
polynomial's extrema are checked, not just a few angle bins; all selected
energy-node PDFs are normalized without taking absolute values or clipping.
No NR Helm form factor is imposed on top of an evaluated neutron cross section.
The exact-versus-nonrelativistic endpoint change is reported (up to about 1%
at 20 MeV); detector/nuclear evaluation accuracy is not certified by this test.

`sm_alternatives.py` profiles a nonnegative mixture of nine declared incident
energies. Its coefficients are selected elastic-event yields across the
science/prompt/delayed partition, not inferred material activities or fluxes.
It replaces the old neutron term and all derivatives; it does not add a second
neutron background. Full recoil distributions and all five event samples
remain present. The existing per-channel tag auxiliaries, the published total
92 +/- 4% tag summary, and the 0.02 +/- 0.02 multiple-scatter rate cross-check
are tested as separate alternatives, not multiplied as independent data.
The untagged stress removes both tag auxiliaries and forces all neutron events
into science; it is deliberately not a viable calibrated LZ source model.

New paired scenarios can simultaneously relax atmospheric source-band yields,
EC low/high selection, high-shell mean-charge scenarios and MSSI transfers or
control contamination. High-shell charge choices and transfer variants remain
conditional scenarios, never newly measured uncertainties. Beta/gamma ER
populations are the existing flexible conditional model, not individual
isotope-specific selected-tail reconstructions. Both p-values remain null.

No new DM theory, Lagrangian, large search, or paid provider is used. The four
historical DM shapes retain their masses, splitting, relative F and validated
signal banks, with only their strengths reprofiled. A negative/failed fit is
not exclusion. The current defaults are not silently switched to these
conditional SM variants. Full neutron transport, nonelastic channels,
surface-background response, official rare tails, and energy/topology-specific
veto maps remain outside the validated implementation. See the round-specific
goal, channel inventory, audit and comparison report for precise scope.

## Spin-zero extension and finite spin comparison (2026-10-15, evaluator 0.13.0)

`spin_zero.py` introduces distinguishable massive scalar external states, not a
scalar mediator on a fermion line. The regular covariants are
`(ma+mb) ubar u`, `(ma+mb) ubar i gamma5 u`, `ubar slash(k) u`, and
`ubar slash(k) gamma5 u`, with k the sum of the scalar momenta. Their explicit
normalization makes each dimension two and F dimension minus two. The 2x2
nucleon-spin matrix has four generic directions; rank is checked away from
degenerate kinematics and the regular matrix remains evaluable at forward and
threshold points. Rank checks are numerical, not a local contact-module theorem.
No parity restriction, real-scalar crossing projection, gauge-model completion
or arbitrary polynomial-contact completeness is claimed.

For M/(4 ma mN), with q into the target, the leading matching is S,V -> O1,
P -> -O10 and A -> -2 O7. In a transition the last rule includes
`+2i delta*mN/q^2 O10`, as required by v_el^perp=v_inel^perp+delta q/q^2.
Delta counts as v^2; O(delta/ma) and higher-order terms are checked rather than
silently promoted to exact identities. Exact forward/inverse relativistic
matrices, independent Dirac traces, boost-invariant spin sums and scaled NR
limits are tested for elastic, endothermic and exothermic cases. The incident
halo is assumed wholly in the incoming species; an excited-state population
model for exothermic DM is not inferred.

The nuclear score includes only O1/O7/O10 in the unchanged Helm/odd-Xe response.
These currents contain the DM identity, whose normalized spin trace is one for
either spin; no spurious factor of two is added. A cancelling S-V combination
can expose O3 and other higher orders and is blocked by the full-matrix remainder
gate. Generic s dressing, unsupplied nuclear currents and special self-conjugacy
constraints are not secretly replaced by O1. Free amplitudes and scorable
nuclear amplitudes therefore have different declared coverage.

Scalar partial waves use half-integer J, physical 2x2 helicity matrices and
sqrt(beta_in beta_out)/(32 pi). Quadrature refinement, inverse-channel relations
and angular reconstruction are checked. Both spin classes use kinetic energies
0.001, 0.01 and 0.1 GeV above the heavier two-body threshold. A singular-value
tree bound constrains fitted normalization; it is necessary on these blocks and
energies, not sufficient for a complete unitary S matrix or UV completion.

`spin_comparison.py` uses the same polynomial F AST and frozen LZ/background
banks for both spins. Positive composite Gauss integration is split at the
response/nuclear interpolation knots and halo support endpoints; successive
orders must agree in accepted-weight L1. This new integrator addresses old
near-threshold numerical limitations without overwriting old results. Log-scaled
matrix contraction is compared against direct logsumexp for every finalist;
underflowed sums are recomputed in log space, never replaced by a probability floor.

The finite comparison includes density, pseudoscalar, axial-current and mixed
families. Identical mass/delta/pn/slope bounds and DE budgets do not mean identical
physical spaces: the fermion mixed family includes A14 and AA, while the scalar
mixed family combines its A and P currents. All exact definitions are archived.
The scalar V/S leading degeneracy is tested, not interpreted as a separate
observable prediction. Spin one remains unimplemented in this extension.

The small null pilot repeats a separately specified mixed-family DE policy on
all five Poisson-fluctuated event samples, retaining the measured auxiliary
observations. It is conditional on a fitted background generator and a
data-informed, fixed grammar; it does not calibrate the earlier adaptive search,
unknown backgrounds, or the broader main comparison. Synthetic sample identities
and tiers are distinct from real observations; p-values remain null.

## Finite scalar space completion (2026-10-16, evaluator 0.14.0)

`scalar_space.py` adds a separate data-only scalar amplitude grammar, with a
seven-generator regular construction and an exact polynomial map to the four
scalar generic coordinates. The D<=8 local quotient has12 independent slots
per nucleon (six for a diagonal real scalar); this is a fixed external-state,
local nucleon-amplitude claim, not generic loop, SM or nuclear completeness.
See `SCALAR_THEORY_SPACE_20261016.md` for derivation, normalization and scope.
Its y=k.l/Lambda_ref^2 is explicitly different from the legacy threshold y.

Complex transitions conjugate reverse coefficients. Distinct real scalar
transitions enforce crossing-even real / crossing-odd imaginary coefficients;
diagonal real scalars instead keep only crossing-even real monomials.
Registered t-scalar/t-vector and s/u-fermion poles are sewn from endpoint
vertices. The vector longitudinal term and fixed-order XY scalar bubble are
retained. Resonances, missing real-scalar pole crossing closure, generic loops
and unspecified extra channels do not receive a consistency pass.

DA supplies the independent free-nucleon O3 direction; DV's transition shift
is retained consistently. Natural-Xe Phi''/M interference, Xe124/Xe126 nuclear
inputs and higher intrinsic-velocity currents remain missing. Those amplitudes
are generatable but are not given a nuclear likelihood reward. Existing
Helm/odd-Xe/data/background kernels and historical results are unchanged.
`scalar_search.py` exposes independent p/n t polynomials and transition phases
for every SPVA support, with full-spin remainder gates and partial-wave bounds
on finalists. Discrete support enumeration and finite DE are not a global
search certificate. Old score caches are invalid under the new source/version.

Evaluator0.14.1 additionally rejects unequal endpoint vertices or a negative
squared-coupling normalization for a diagonal fermion pole. It does not alter
the contact-only0.14.0 scan already running from its archived validated source.
Current-source controls explicitly re-evaluate old contact predictions.

The separate `benchmarks/scalar_closed_xe_20261016.py` pilot uses consistent GCN
M/Phi''/M-Phi''/spin densities for every open isotope. It rejects a point unless
both unavailable isotopes (124,126) are closed by the exact two-body threshold
at the maximum fixed halo speed. Open-isotope omissions are never permitted.
The contraction is compared with dmscatter including O3 interference; the
reference's lowered Maxwellian is matched for that comparison, while all LZ
fits retain the original truncated Maxwellian. This is a restricted research
backend, not a replacement for the frozen main-search nuclear model or a
calibration of high-q nuclear uncertainties.

## Shared elastic/inelastic completion (2026-10-16, evaluator 0.15.0)

`fermion_space.py` adds the finite redundant d<=8 four-fermion construction,
complex Dirac transition coefficients and the diagonal t-only Majorana
projector's matching route. See FERMION_CONTACT_SCOPE_20261016.md for the
spanning argument and explicit non-claims. Numerical matching retains the
full-spin residual gates; no zero/null or higher-order mismatch is hidden.

`complete_nuclear.py` supplies shared spin-0/half O1,O3..O15 response contractions
from consistent GCN/JJ55 densities. Missing open Xe124/126 still block this
backend. It is an explicitly selected nuclear alternative, not a silent change
to the prior hybrid response, detector kernels or LZ background model. General
s dependence and extra intrinsic-velocity responses remain unsupported.
Independent reference checks retain the original dmscatter O8/O9 isospin-order
discrepancy and a separately built, source-documented corrected reference.
All new caches and fits carry the new evaluator/source; old results remain.
# Exact Ward follow-up (2026-10-16, evaluator 0.15.1)

`on_shell_contacts.py` reduces own-line vector and axial contractions using the
unequal-mass external Dirac equations before `FermionSpace` evaluation/matching.
The formulas, phases, scope and unhandled tensor identities are documented in
`FERMION_CONTACT_SCOPE_20261016.md`. Analytically certified zeros are distinct
from failed or numerically small matches. No detector/background or nuclear
response input changes. The first bounded DE runs keep their 0.15.0 snapshots;
current-source finalist rechecks are required before reporting the new results.

## Massive vector extension (2026-10-17, evaluators 0.16.0 and 0.16.1)

`spin_one.py` adds three normalized massive-vector polarizations and a generic
36-column spin chart. The regular metric/epsilon/Clifford contact construction
has a finite d<=8 grading; its 3,984 redundant slots are not independent
operators or a proven minimal SCT quotient. All amplitudes are dimensionless
in the stated external-state normalization. See `SPIN_ONE_SPACE_20261017.md`
for the exact equations, mass/phase conventions and coordinate counts.

The 0.16.0 scored space comprises I/R/Q dark-polarization tensors times four
nucleon covariants. The 0.16.1 extension adds the JA/JV transverse spin currents
and their interference with R before the spin trace. The rank-two component of
Q is retained separately. `complete_nuclear.response` now permits j=1 for its
standard rank-zero/rank-one O1,O3..O15 contraction; the separately documented
spin-one tensor responses are not supplied by substituting j=1 alone. The
stored nuclear bank version remains unchanged; the spin-response evaluator has
a separate version. Independent Fortran comparisons include signed p/n
interference and complex coefficients under the same nuclear assumptions.

Full-spin NR remainder tests, inverse-channel Hermiticity and necessary
finite-energy helicity partial-wave bounds are required before accepted
finalist normalization. These do not certify all-energy unitarity or a UV
completion. Degenerate generic coordinates are not physical singularities.
Unsupported higher currents, general s dependence, real-vector crossing
sectors and vector pole/loop constructions do not receive a likelihood score.

All three spins reuse the frozen hybrid Helm/odd-Xe nuclear inputs, detector
folding and LZ conditional background model. The enlarged final comparison
also exposes the regular Dirac AA/AV counterparts to vector JA/JV. It compares
alternative unpolarized single-incoming-species hypotheses, not a multicomponent
DM population. `approximate_recast` and null local/global p-values are retained.
The initial 0.16.0 source snapshot and run outputs are preserved; subsequent
0.16.1 checks and candidates carry their own hashes.


## Three-spin finite extension: evaluator v0.17.0 (2026-10-17)

See [the exact extension scope](THREE_SPIN_EXTENSION_PHYSICS_20261017.md).
A shared rank-0/1/2 five-current response, regular vector TA/TV currents,
gated general vector-contact matching, explicit real-vector crossing
projectors, and a factorized scalar-pole/scalar-pair-bubble vector sector
are now available. These do not certify all 36 generic directions as
nuclearly scorable. General s dependence and additional intrinsic currents
remain unsupported. Historical 0.16.1 outputs are preserved; source and
version guards invalidate them for resume under 0.17.0. Frozen LZ inputs and
backgrounds remain unchanged and approximate_recast.

## Known-model numerical repair: evaluator 0.18.0 (2026-10-18)

See [the scope, formulas, independent references and limitations](KNOWN_MODEL_VALIDATION_REPORT_20261018.md)
and [predeclared validation goals](KNOWN_MODEL_VALIDATION_GOALS_20261018.md).
`amplitude_numerics.py` separates declared pole locations from unresolved
floating-point denominators, uses on-shell mass-difference identities for s/u
fermion exchange, and gates inter-block cancellation without clipping.
Exact opposite scalar residues use a factored propagator difference in both
the scalar/vector amplitude and matching paths. General internal cancellations
remain unsupported unless separately constructed and validated.

`derivative_born.py` supplies a registered elastic point-nucleon derivative Born
amplitude with local 80/110-digit refinement. Its independent 120-digit reference
uses pseudoscalar poles plus the correlated contact in a different gamma basis.
It is not complete QCD axion matching and is not a new scored light-DM branch.

`known_models.py` supplies scalar/Dirac/massive-vector portal control cards and a
finite `MajoranaTransition` Higgsino Z-exchange card. Only a nondegenerate,
off-diagonal dark vector current with nucleon V/A is registered for the latter.
The pure-imaginary antisymmetric species phase is carried through matching;
diagonal Majorana vector couplings remain forbidden. The vector-like current
normalization is Gn=GF/sqrt(2); the older factor-four reference discrepancy is
preserved and documented, not used to tune the amplitude. Optional fixed axial
charges do not supply missing induced-pseudoscalar or finite-q hadronic inputs.

Legacy `amplitude_lz_evaluator` retains historical data/response/source manifests
and adds explicit reviewed source compatibility pins for the changed numerical
helpers. Unreviewed changes still fail integrity checks; current fingerprints
invalidate old score/resume caches. Latest data/background/nuclear/detector
inputs are unchanged. New forward checks compare the species-phase convention
without fitting observations or producing a new candidate ranking.


## Incoming-state population and polynomial reliability (2026-10-18, evaluator 0.19.0)

The finite Expression grammar now canonicalizes polynomial coefficients exactly
as rational numbers representing stored binary64 inputs. It evaluates benign
points in binary64, with exact rational evaluation at ill-conditioned points.
Nonzero range loss raises NumericalAmplitudeError; this is not a general cure
for arbitrary functions, nuclear cancellations or every spin-tensor product.

Active ScalarSpace, FCandidate/FermionSpace and VectorSpace cards have a separate
IncomingPopulation. Conditional local mass fraction 1 preserves historical rates;
a smaller fraction multiplies rates once, never the invariant amplitude. The
hybrid and contact all-current nuclear routes propagate the population audit.
The source-free two-state option solves f2(t)=f2(0) exp(-t/tau), f1=1-f2, then
converts number to local mass fractions using the actual daughter masses. The
total PRESENT local mass density is specified, not predicted. Stable cases can
use conditional populations; arbitrary regeneration is unsupported. Extreme
survival is retained logarithmically; underflow is explicitly unscorable by the
free-amplitude evaluator and cannot be compensated with an infinite coupling.

The registered pure-Higgsino W-loop decay uses the exact expression of Fan and
Reece, arXiv:2609.01504v1 Eqs.47-48, leading in delta/mu, with alpha=1/128 and
g^2=4 sqrt(2) GF mW^2. It is a radiative partial-width benchmark, not a full
supersymmetric lifetime calculation. Only the fixed Z-transition amplitude is
eligible for this decay label. Within LatestFEvaluator its particle-normalized
count is fixed; the likelihood difference may be negative because this model
is not the free-signal nested alternative. No extra amplitude fit is allowed.
Generic nucleon amplitudes do not predict a lifetime or relic abundance.
Radiative/exchange/annihilation amplitudes need additional declared on-shell
vertices and intermediate states, without requiring a Lagrangian search.

### Unified LangGraph integration (2026-10-18)

The new `unified-agent` entry point uses existing ScalarSpace, FermionSpace /
FCandidate and VectorSpace amplitudes with one FrozenExperiment(neutron_tagged).
This integration changes orchestration/policy and bumps the evaluator contract to
0.20.0; it does not change the previous scattering or detector formulas. Full
native cards are locally validated after provider JSON parsing. DE coordinates
cannot mutate halo, species, population metadata or experimental inputs.

The incoming population is audited before the expensive forward model. Registered
pure-Higgsino decay requires fixed particle normalization. An unrepresentably
small source-free heavy-state population retains its logarithm and has no search
reward. Other profiled amplitudes have a finite-energy partial-wave ceiling on
normalization; the ceiling and any active fit boundary are recorded. This remains
a necessary finite-domain check, not an all-channel S-matrix certificate. Existing
registered scalar-pair loop discontinuities are checked in the scalar/vector
adapters as well as the native fermion audit; no generic loop grammar is added.

Every candidate uses the same event, measured-EC, neutron-tag and atmospheric
constraints. Unsupported nuclear matching or failed nuisance convergence yields
no reward. Signed likelihood improvement minus a documented coordinate-dependent
complexity cost is an optimization heuristic, not a significance or spin Bayes
factor. Mock-provider runs use real frozen approximate_recast inputs; unit-test
physics fixtures remain synthetic. `global_pvalue=null`, and no live provider is
called without an explicit model, finite budget, environment credential and live
opt-in. See LANGGRAPH_UNIFIED_AGENT_USAGE_20261018.md.

### Fixed-mass profiles below 500 GeV (2026-10-18, evaluator 0.20.1)

The native ScalarSpace, FCandidate/FermionSpace, VectorSpace and unified DE mass
coordinate floor is now 50 GeV (upper bound remains 5000 GeV). Scattering,
matching, nuclear, halo and detector/background formulas are unchanged. New
low-mass tests exercise the P/SP/I*P local families in elastic and both transition
branches. This is not certification of every existing exchange/loop at every new
mass. Legacy search-policy bounds remain explicit and are not silently expanded.
The separate mass-profile driver fixes mass, reoptimizes the declared linear F
coordinates and splitting with DE, and profiles the original background model.
New source/version contracts prevent old score-cache reuse. Nuisance warm starts
are an optimizer policy only; selected results require independent-start checks.
See MASS_PROFILE_GOALS_20261018.md for the exact finite space and interpretation.

### Finite-domain coupled-channel hard gate (2026-10-18, evaluator 0.21.0)

The unified agent now uses `unitarity_gate.py` in addition to the existing
matching/chart and registered cut checks. The run contract specifies 11 energies
from 10 keV to 500 MeV above the heavier nucleon threshold and their 10 geometric
midpoints. Each helicity projection uses doubled quadrature and angular
reconstruction, with bounded J/order refinement. This is a finite-node necessary
test, not a continuous-energy supremum or proof about all omitted partial waves.

The channel hypothesis is explicit. Elastic cards supply one complete helicity
block. Transition cards supply the forward and inverse blocks in a two-dark-state
matrix with both diagonal elastic amplitudes zero **at tree level by hypothesis**.
The reverse is evaluated independently; it is not silently replaced by the
adjoint. The coupled matrix norm equals the transition singular norm in this
minimal sector. Different proton/neutron charge sectors are checked separately.
Additional diagonal interactions, species, production/crossed/radiative channels
and loop-induced elastic pieces are not certified by this choice. No Lagrangian
or full S-matrix completion is inferred. The extension to high momentum is a
predeclared model-acceptance condition, not independent validation of point-
nucleon dynamics or nuclear/detector responses there.

The threshold max(abs(eigenvalues)) <= 1/2 is a hard constraint. Fixed-particle
violations terminate before the likelihood. Free overall amplitude is profiled
only in the feasible normalization interval and checked again afterwards; its
active cap is recorded. A good likelihood cannot compensate a failed gate.
Resolved violations, numerical nonconvergence and unsupported physics have
distinct statuses, no valid reward and structured feedback in LangGraph memory.
DE can try new coefficients of the same structure. Memory does not train model
weights or replace future checks. The 1 GeV continuation test is reported
separately and does not change the primary fit contract after seeing results.

Dataset/background/halo/nuclear/detector inputs and population conventions are
unchanged. New version/source/policy identities invalidate old score and resume
caches without overwriting historical records. See
UNITARITY_HARD_GATE_GOALS_20261018.md for budgets and acceptance requirements.

The subsequent 0.21.1 repair distinguishes mass-degenerate transition species
from a single elastic species: scalar/vector `*_transition` labels retain both
blocks even when delta=0. This prevents a spurious inverse-channel rejection of
complex transition coefficients. Both forward and inverse angular reconstructions
are checked. The completed 0.21.0 campaign contains only nonzero-splitting cards;
its records remain unchanged and its finalists are replayed under fresh source
identities. Physical failures are prioritized in bounded memory without dropping
any full failure record from the round artifacts.

### Numerical profile recovery (2026-10-20, evaluator 0.21.4)

The likelihood, measured backgrounds, response inputs, halo and amplitudes are
unchanged. The frozen `lz_ec_measured.py` module retains its original checksum.
A separate numerical solver reproduces its fixed-normalization rules and SLSQP
objective, bounds and fraction constraints. Up to three budgeted continuations
now use objective tolerances 1e-10, 1e-12 and 1e-13, while retaining the original
KKT acceptance tolerance 5e-5 and 5000-evaluation budget per attempt. This avoids
restarting with precisely the same premature function-value stopping condition.
All attempt tolerances, KKT residuals and actual evaluation counts are retained.
Numerical failures carry no physical score, remain in memory, and permit other
candidate evaluations. Unknown work and a failed shared null remain blockers.
Source/version/profile-policy identities prevent reuse of old score caches.

### Finite contact on-shell reduction and matching (2026-10-23, evaluator 0.25.0)

`contact_onshell.py` applies exact momentum contractions, unequal-mass Dirac,
Gordon and dual-Gordon identities to the 240 tensor-canonical representatives
of the 714 raw d<=8 point-nucleon Dirac constructions. The rewrite leaves 48
bare regular tensors (10/16/22 with 0/1/2 explicit momenta); 28 representatives
vanish identically for all external masses. This is not a complete minimal
SCT/Fierz quotient. In particular, an elastic-null tensor is not removed when
it remains nonzero for unequal incoming/outgoing dark masses.

`contact_adapter.py` maps only registered regular remainders and allowed
t dressing into the existing native amplitude and nuclear evaluator. It keeps
all per-point matching, higher-current rejection, cancellation, coupled-channel
unitarity and profile-convergence checks. Finite benchmark admission (45 elastic,
39 endo/exo tensors) does not certify all parameter values or mixtures. General
s dressing, missing intrinsic-velocity nuclear responses and generic loop
matching remain unsupported. No O1 surrogate or modified background is used.

The paired Claude pilot searches real Dirac contact amplitudes only, keeping
the nine old structures exactly available. Independent full-spin Weyl checks
and finite NR checks are distinct from experimental approximate_recast fits.
See LOCAL_ONSHELL_MATCHING_GOALS_20261023.md for bounds, priors and budgets.

Parallel startup certification separately requires exact scientific values,
typed outcomes, budgets and input hashes, plus successful controls for every
spin. A known numerical failure at one control point no longer falsifies
execution equivalence; missing scored controls or unknown work still fail.

### Light scalar t-pole numerics (2026-10-27, evaluator 0.28.1)

The registered spin-0/Dirac/spin-1 scalar t-exchange route uses the exact
denominator `M_phi^2-t`, including forward/inverse transitions. At fixed energy,
write it as `d+B(1-z)`, where `d=M_phi^2-t_forward>0`, `B=2 p_in p_out>0` and
`z=cos(theta)`. `pole_partials.py` factors each helicity element into its known
half-angle powers times a finite polynomial numerator. It uses orthonormal
Jacobi recurrences for Wigner functions and backward continued fractions for
the integrals of that polynomial divided by the exact denominator. Doubling
the continued-fraction depth checks integral convergence. Independent Born
integration and high-precision polynomial controls test this numerical route.

Adaptive J reaches 4096 (4096.5 for half-integer partial waves). The exact
propagator Chebyshev remainder bounds all omitted partial waves: with
`eta=acosh(1+d/B)`, the propagator tail after polynomial degree L is bounded by
`2 exp[-eta(L+1)]/[sqrt(d(d+2B)) (1-exp(-eta))]`. Multiply by the l1 norm of
the numerator's Chebyshev coefficients and the bounded half-angle factors;
the Frobenius amplitude envelope times `sqrt(beta_in beta_out)/(16 pi)` bounds
each omitted partial-wave operator norm. This is an analytic tail bound for
the finite reduced numerator. Its floating-point reduction is checked on
separate full-spin points, not claimed to be an arbitrary-function proof.
Exactly equal pole masses are combined coherently before this bound; nearby
unequal masses are not merged or assigned an artificial width.

The original four relative angular reconstruction tests, reverse-channel
checks, all 21 default energy nodes through 0.5 GeV, and eigenvalue limit 1/2
are unchanged. Added endpoint tests use an absolute, angular-amplitude-scaled
error at symmetry zeros, where relative error is undefined. This does not
alter the original tests or the physical gate. The original finite coupled
nucleon channel hypothesis remains explicit: this is not full all-channel,
continuous-energy or loop-level unitarity. The old polynomial-only path is
unchanged. Preliminary native audits and the final shared gate both dispatch
registered poles to the new numerical route.

Extreme opposite-residue cancellations can still exhaust the finite numerical
budget or fail the existing native amplitude precision check. They remain
`numerical_unresolved`, never physical exclusions and never assigned q/reward.
See LIGHT_POLE_NUMERICS_GOALS_20261027.md and the companion report for exact
controls and limitations. The evaluator/source identity invalidates old score
caches and certificates; old result files are retained. No data, background,
response, mass/parameter prior, pole grammar, or loop capability is changed.

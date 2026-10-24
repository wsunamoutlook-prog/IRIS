"""Human-readable physics conventions included in every real proposal request.

This documents existing implementations; it does not extend their physics.
"""
VERSION='amplitude-physics-contract-2'


def physics_contract():
    from .f_matching import term
    from .f_grammar import Expression
    from .fermion_space import ComplexBlock, FermionSpace
    from .scalar_space import ScalarSpace, ScalarTerm
    from .spin_one import VectorSpace, VectorTerm
    c=lambda v:Expression(op='constant',value=v)
    # Ordinary syntax examples, not fitted cards or mandatory interactions.
    examples={
        'fermion_local':FermionSpace(name='syntax_SP_transition',mass_GeV=1000,delta_keV=50,
            blocks=(ComplexBlock(contact=term('SP'),neutron=c(.4),neutron_imag=c(.02)),)),
        'scalar':ScalarSpace(name='syntax_scalar_mixture',mass_GeV=1000,
            terms=(ScalarTerm(direction='S'),ScalarTerm(direction='P',proton=c(.2),neutron=c(-.1)))),
        'vector':VectorSpace(name='syntax_vector',mass_GeV=1000,terms=(VectorTerm(tensor='I',direction='P'),))}
    return dict(version=VERSION,
        kinematics=dict(process='chi_a(p1) + N(p2) -> chi_b(p3) + N(p4), N=p,n',
            metric='+---',q='p1-p3 = p4-p2',k='p1+p3',ell='p2+p4',
            s='(p1+p2)^2',t='q^2',delta='(m_b-m_a) in keV; m_b=mass_GeV+1e-6*delta_keV > 0',
            normalization='ubar u=2m; S=1+iT; reduced 2->2 M dimension 0; stable regular matrices authoritative at singular charts'),
        F=dict(form='M_N = coefficient_GeV_minus2 * sum_b [P_b^N(x,y)+i I_b^N(x,y)] C_b + registered exchanges',
            units='C_b normalized to dimension 2; coefficient_GeV_minus2 has dimension -2; AST coefficients, x and y dimensionless; reference_GeV is a coordinate scale, not a fitted mediator mass',
            x='-t/reference_GeV^2 in all four families',
            y_by_family={'fermion':'[s-((m_a+m_b)/2+m_N)^2]/reference_GeV^2',
                'fermion_local':'[s-((m_a+m_b)/2+m_N)^2]/reference_GeV^2',
                'scalar':'k.ell/reference_GeV^2 (crossing odd)',
                'vector':'k.ell/reference_GeV^2 (crossing odd)'},
            grammar='constant, x, y, add, multiply, nonnegative integer power; bounded nodes and degree; no arbitrary division, logarithm or executable text. Zero F is legal, a wholly zero signal is not profiled as a signal.',
            complex='fermion uses real ASTs; fermion_local/scalar/vector expose proton_imag/neutron_imag. Diagonal elastic local fermion imaginary coefficients are rejected; inverse transition is conjugated.',
            local_dimension='fermion_local: 6+explicit momentum grade+2*AST degree <= max_dimension <=8. FCandidate max_degree is a separate function budget, not a mass-dimension certificate.'),
        bases=dict(
            fermion=dict(count=16,zero_based_index='direction=4*i+j, i,j=0..3; choose direction OR contact, never both',
                X=['ubar_b u_a','ubar_b i gamma5 u_a','ubar_b slash(ell)/(2m_N) u_a','ubar_b slash(ell) gamma5/(2m_N) u_a'],
                N=['ubar_Nout u_Nin','ubar_Nout i gamma5 u_Nin','ubar_Nout slash(k)/(m_a+m_b) u_Nin','ubar_Nout slash(k) gamma5/(m_a+m_b) u_Nin'],
                A='X_i*N_j; generic rank does not mean independent local contact generators',
                contact='left/right S=1,P=i gamma5,V=gamma^mu,A=gamma^mu gamma5,T=i[gamma^mu,gamma^nu]/2. Slots: all left indices, then all right indices, then each momentum in listed order. pairs contract metric; epsilon consumes four slots; every slot exactly once. k,l,q as above; each explicit q carries an additional i. Divide explicit momentum factors by reference_GeV. Set h=1, s_power=t_power=0; all coefficients/dressing belong in F.',
                examples={'VV':term('VV').model_dump(mode='json'),'AA':term('AA').model_dump(mode='json'),'SP':term('SP').model_dump(mode='json')}),
            scalar=dict(count=4,regular=['(m_a+m_b) ubar u','(m_a+m_b) ubar i gamma5 u','ubar slash(k) u','ubar slash(k) gamma5 u'],
                labels=['S','P','V','A'],extra='DV=ubar slash(D)u/ref^2; DA=ubar slash(D)gamma5 u/ref^2; DT=ubar i[slash(k),slash(D)]u/(2 ref^3); D^mu=i epsilon^{mu abc}k_a ell_b q_c. Seven redundant generators reduce to four generic coordinates.'),
            vector=dict(count=36,chart='9 dyads of physical polarizations projected on ell/ref, q/ref, epsilon(p1,p2,p3)/ref^3, each times the four scalar nucleon directions. Historical raw chart. VectorTerm.chart_direction uses vector-hermitian-dyads-1: diagonal dyads unchanged, upper slots (Dij+eta_i eta_j Dji)/sqrt(2), lower slots (Dji-eta_i eta_j Dij)/(i sqrt(2)), eta=(+,-,-). This invertible change preserves generic rank 36 and permits indexed proposals. Native dimension <=12 in this chart does not certify full local d<=12 coverage or nuclear scoring.',
                I='-eps_out*.eps_in',Q='(eps_out*.q)(eps_in.q)/ref^2',
                R='Numerical sum EPSILON[mu,nu,rho,sigma] eps_out*[mu] eps_in[nu] k[rho] q[sigma]/[(m_a+m_b)ref], EPSILON[0,1,2,3]=+1 as in vector_factors; do not insert additional lowering factors. R -> i S_chi.q/ref.',
                currents='JA/JV = (m_a+m_b) J^mu ubar gamma_mu (gamma5 or 1) u, J^mu=i epsilon^{mu nu rho sigma} eps_out*_nu eps_in_rho k_sigma/(m_a+m_b). TA/TV use J^mu=i[(eps_out*.q) eps_in^mu+eps_out*^mu(eps_in.q)]/(4ref) instead. Lowered components in the epsilon here include the +--- metric. direction must be S; these are complete contractions, not another product with nucleon S.',
                contact='Slots: eps_out*, eps_in, nucleon Clifford indices, listed k/l/q. Each slot paired once or in one four-slot epsilon. Momentum factors divided by ref^n and multiplied by (m_a+m_b). Hermitian/antihermitian reverse-channel projection and optional dark crossing projection are explicit. General contractions do not all have a nuclear score.')),
        symmetry='Poincare covariance by construction; do not impose P/C/CP universally. Scalar/vector nonzero delta requires species=complex_transition or real_transition; *_elastic requires delta=0. Dirac is the general fermion option; Majorana has separate restrictions. Real species require the declared crossing projection, including real/imaginary transition phases. Inverse amplitudes use Hermitian channel relations. Generic counts 4/16/36 are local nonsingular coordinate ranks, not complete scored model counts.',
        scoring_support=dict(
            nuclear='Read frozen_experiment.nuclear_response_policy. consistent_gcn_contacts uses all eight one-body responses from common GCN densities for Xe128..136; Xe124/126 retain only Helm M and exact J=0 zeros. Open missing Phi-double-prime/M-Phi input blocks scoring with a capability gap, never a physical rejection. Kinematically closed missing isotopes contribute exactly zero. This policy is contacts-only; exchanges require an explicitly separate legacy_hybrid run. Never switch response physics by adding a tiny exchange. High-q nuclear uncertainty remains uncalibrated.',
            common='Elastic/endo/exo are discrete proposals. Kinematic, population, matching-remainder, nuclear-response and finite coupled-channel unitarity gates all run on each trial. Unsupported/numerical failures have no score and are not exclusions.',
            fermion='Dirac t-only regular SS/SP/PS/PP and additional successfully matched covariants can be scored. Other directions pass through compiler/remainder checks, not automatic SS substitution. Pure y dressing is not generally supported. Majorana compiler coverage is restricted; schema acceptance is not scoring certification.',
            fermion_local='Independent complex transitions and t-only local mixtures, dimension <=8, subject to the same full-matrix remainder and nuclear interference checks. General s dressing and higher intrinsic-velocity currents remain unsupported.',
            scalar='Complex scalar t-only S/P/V/A and covered extensions, with real-species crossing restrictions. DT and some DA/interference combinations lack validated nuclear responses. No blanket certification of every polynomial or cancellation.',
            vector='I/R/Q times S/P/V/A and registered JA/JV/TA/TV/admitted contractions have separate current matching; general contractions/y dressing need explicit intrinsic-velocity matching. Missing nuclear interference is rejected, not filled by a surrogate.',
            poles_cuts='Only Exchange/ScalarExchange/VectorExchange registered on-shell constructions. Physical residues and registered loop cuts checked. Arbitrary poles, box/vertex loops and SM/UV completion are not certified.',
            data='Same frozen LZ approximate_recast; use supplied unitarity grid and halo. No generic collider/indirect constraints without channel information. global_pvalue=null.'),
        parameters='Agent chooses spin/species/branch, active covariants and F ASTs, then approved mass/delta/coefficient/exchange leaves, bounds and seeds for DE. Omitted parameters stay fixed in that trial but do not lose structural cost. Normalization is profiled or fixed_particle as declared; no DE coefficient_GeV_minus2. The fitted normalization must pass unitarity. Incoming population is an explicit assumption, not a relic calculation.',
        syntax_examples={k:v.model_dump(mode='json') for k,v in examples.items()},
        examples_scope='Illustrations only: not fitted winners, not a mandatory menu or proof of interval-wide scoring support')

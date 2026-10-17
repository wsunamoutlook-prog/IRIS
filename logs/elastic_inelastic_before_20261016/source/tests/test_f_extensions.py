from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
from scipy.integrate import quad
from dm_discovery.f_grammar import FCandidate,FBlock,Expression,candidate_audit
from dm_discovery.f_matching import term,compile_nr,matching_audit,point_qv,nr_matrices,matrix_nr,transition_block_check
from dm_discovery.f_transitions import transition_qv,inelastic_coefficients,transition_check,project_transition
from dm_discovery.f_nuclear import SpinBank,recoil_rate,response_amplitudes,velocity_moment
from dm_discovery.physics import MN_GEV,Halo,speed_pdf,C_KMS,vmin
from dm_discovery.amplitude_space import METRIC,regular_term
from dm_discovery.partial_waves import project

ROOT=Path(__file__).resolve().parents[1]

def candidate(name,delta=300.,**kw):
    return FCandidate(name=name,delta_keV=delta,blocks=(FBlock(contact=term(name)),),**kw)

@pytest.mark.parametrize('delta',[-.0003,0.,.0003])
def test_transition_aligned_kinematics_and_scalar_trace(delta):
    k=transition_qv(1000,.12,.002,delta);v=k.vectors()
    np.testing.assert_allclose(v[0]+v[1],v[2]+v[3],rtol=1e-12,atol=2e-12)
    np.testing.assert_allclose(np.sum(v*v*METRIC,axis=1),np.array([1000,MN_GEV,1000+delta,MN_GEV])**2,rtol=1e-12)
    assert abs(k.energy_residual)<1e-13
    M=regular_term(term('SS'),k)
    expected=((2000+delta)**2-k.t)*(4*MN_GEV**2-k.t)
    assert np.sum(abs(M)**2)/4==pytest.approx(expected,rel=1e-12)

@pytest.mark.parametrize('name',['SS','SP','PS','PP','VV','AA','AV','VA','TT'])
@pytest.mark.parametrize('delta',[-300.,300.])
def test_non_ss_transition_full_spin_and_scaled_match(name,delta):
    card=candidate(name,delta);fn,_=compile_nr(card)
    assert matching_audit(card,fn)['maximum_relative_error']<.04
    assert transition_block_check(card.blocks[0].model_dump_json(),1000,1.,delta)['maximum_error']<1e-4

def test_transition_velocity_shift_identity_full_spin_not_square():
    q=np.array([.03,-.07,.12]);v=np.cross(q,[.002,.001,.003]);delta=.0003;q2=q@q
    # Literal Pauli products with nontransverse elastic velocity are independent
    # of the coefficient transformation used in production.
    elastic=nr_matrices(q,v+delta*q/q2);inel=nr_matrices(q,v)
    for op in (1,3,4,5,6,7,8,9,10,11,12,13,14,15):
        c=np.zeros((1,15,2),complex);c[0,op-1]=.3+.2j
        shifted=inelastic_coefficients(c,np.array([q2]),delta)[0,:,0]
        got=sum(shifted[k-1]*inel[k] for k in range(1,16) if k!=2)
        np.testing.assert_allclose(got,(.3+.2j)*elastic[op],rtol=1e-12,atol=1e-16)

def test_published_av_transition_coefficients_and_missing_shift_changes_rate():
    c=candidate('AV');fn,_=compile_nr(c);q=.2;values=fn([-q*q])[0,:,0]/c.coefficient_GeV_minus2
    # Barello et al Table I row 13, converting their q to target-delivered q.
    assert values[7]==pytest.approx(2.,rel=1e-7)
    assert values[8]==pytest.approx(-2.,rel=1e-7)
    assert values[10]==pytest.approx(-2j*MN_GEV*.0003/q**2,rel=1e-7)
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');e=np.linspace(100,500,20)
    spectrum=recoil_rate(c,e,bank)
    assert np.isfinite(spectrum).all() and np.any(spectrum>0)
    # A finite delta->0 check, not exact reuse of the elastic response.
    elastic=candidate('AV',0.);small=candidate('AV',1e-4)
    np.testing.assert_allclose(recoil_rate(small,e,bank),recoil_rate(elastic,e,bank),rtol=5e-6)

def test_complex_nuclear_interference_conjugation():
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');E=np.array([20.,100.,250.]);q=np.sqrt(2*120*E*1e-6);W=bank.tables(129,E)
    c=np.zeros((3,15,2),complex);c[:,3]=[1+.3j,.2-.1j];c[:,5]=[-2+.5j,1+.2j]
    a,b=response_amplitudes(c,q,W,.5)
    conjugate=response_amplitudes(c.conj(),q,W,.5)
    np.testing.assert_allclose(a,conjugate[0],rtol=1e-14)
    # Real and imaginary amplitude components add incoherently in this real W basis.
    ar,br=response_amplitudes(c.real,q,W,.5);ai,bi=response_amplitudes(c.imag,q,W,.5)
    np.testing.assert_allclose(a,ar+ai,rtol=1e-13);np.testing.assert_allclose(b,br+bi,atol=1e-30)

def test_transition_partial_wave_elastic_limit_and_reverse_block():
    matrix=lambda k:regular_term(term('AV'),k)/100
    m,n,p=3.,2.,.7;w=np.hypot(m,p)+np.hypot(n,p)
    a,_=project_transition(matrix,m,m,n,w,j_max=4,quadrature=24)
    np.testing.assert_allclose(a,project(matrix,m,n,p,j_max=4,quadrature=24),rtol=1e-12,atol=1e-15)
    r=transition_check(matrix,3.,3.1,2.,kinetics=(.05,),j_max=4,quadrature=16)
    assert r['points'][0]['status']=='within_tested_tree_bound'
    bad=transition_check(lambda k:matrix(k)*1e8,3.,3.1,2.,kinetics=(.05,),j_max=4,quadrature=16)
    assert bad['points'][0]['status']=='violates_tested_tree_bound'

@pytest.mark.parametrize('delta',[-300.,300.])
def test_inelastic_velocity_integral_independent(delta):
    h=Halo();vm=vmin(np.array([80.,250.,500.]),1000,120,delta);vmax=(h.vesc_kms+h.vlab_kms)/C_KMS
    direct=[quad(lambda v:speed_pdf(v,h)/v*(v*v-u*u),u,vmax,epsabs=1e-13,points=[(h.vesc_kms-h.vlab_kms)/C_KMS] if u<(h.vesc_kms-h.vlab_kms)/C_KMS else None)[0] if u<vmax else 0 for u in vm]
    np.testing.assert_allclose(velocity_moment(vm,h),direct,rtol=1e-7,atol=1e-13)


def test_invariant_s_velocity_jet_dimensions_and_on_shell_limit():
    from dm_discovery.f_velocity_jet import invariant_polynomial,jet_audit,free_jet
    y=Expression(op='y');c=FCandidate(name='s_dependent',reference_GeV=.25,blocks=(FBlock(direction=0,proton=y,neutron=y),))
    f=invariant_polynomial(y,1000,.25)
    assert f[0,1]==pytest.approx(1000*MN_GEV/.25**2)
    assert f[1,0]==pytest.approx((1000+MN_GEV)**2*MN_GEV/(4000*.25**2))
    for d in (0.,300.,-300.):
        report=jet_audit(c.model_copy(update={'delta_keV':d}))
        assert report['status']=='passed_free_spin_domain'
        assert not report['nuclear_scoring_eligible'] and 2 in report['intrinsic_derivative_orders']
    # Bound-nucleon momentum cannot be silently set to zero: independent Gaussian
    # average of |V+u|^2 equals V^2+3 sigma_u^2 (a toy, not a xenon density model).
    from numpy.polynomial.hermite import hermgauss
    x,w=hermgauss(6);sigma=.05;V=.002
    average=sum(a*b*cw*((V+np.sqrt(2)*sigma*i)**2+2*sigma*sigma*(j*j+k*k)) for i,a in zip(x,w) for j,b in zip(x,w) for k,cw in zip(x,w))/np.pi**1.5
    assert average==pytest.approx(V*V+3*sigma*sigma,rel=1e-13)
    assert average/(V*V)>1000


@pytest.mark.parametrize('op',[101,102])
def test_high_velocity_transition_algebra_without_nuclear_approximation(op):
    from dm_discovery.f_velocity_jet import shifted_terms
    q=np.array([0.,0.,.13]);v=np.array([.002,0.,0.]);d=.0003;u=(q@q)/MN_GEV**2
    original=nr_matrices(q,v+d*q/(q@q))[op];new=nr_matrices(q,v)
    result=sum(c*u**power*new[o] for o,power,c in shifted_terms(op,d))
    np.testing.assert_allclose(original,result,rtol=1e-12,atol=1e-20)


def test_sixteenth_direction_high_velocity_jet_is_computed_not_fake_scored():
    from dm_discovery.f_velocity_jet import jet_audit
    c=FCandidate(name='higher_velocity',blocks=(FBlock(direction=15),))
    for delta in (0.,300.,-300.):
        report=jet_audit(c.model_copy(update={'delta_keV':delta}))
        assert report['maximum_relative_error']<.10 and any(t['operator']==101 for t in report['terms'])
        assert not report['nuclear_scoring_eligible']
        with pytest.raises(NotImplementedError,match='higher-velocity'):compile_nr(c.model_copy(update={'delta_keV':delta}))


@pytest.mark.parametrize('z',[-4.,-.13,-1e-5,0.,.01,.249,.4,2.])
def test_unequal_pair_loop_dispersion_cut_and_subtraction(z):
    from dm_discovery.f_loops import ScalarPairSelfEnergy
    loop=ScalarPairSelfEnergy(mediator_GeV=2,intermediate_GeV=.2,second_intermediate_GeV=.3,kappa_GeV=.1)
    cut=loop.cut_check(z)
    assert cut['twice_imaginary_self_energy']==pytest.approx(cut['phase_space_cut'],rel=1e-10,abs=1e-12)
    if z<=0:assert loop.self_energy(z).real==pytest.approx(loop.spacelike_dispersion(z),rel=1e-7,abs=1e-12)
    swapped=loop.model_copy(update={'intermediate_GeV':.3,'second_intermediate_GeV':.2})
    assert swapped.self_energy(z)==pytest.approx(loop.self_energy(z),rel=1e-10,abs=1e-12)
    scaled=loop.model_copy(update={'mediator_GeV':2000,'intermediate_GeV':200,'second_intermediate_GeV':300,'kappa_GeV':100})
    assert scaled.self_energy(z*1e6)==pytest.approx(loop.self_energy(z)*1e6,rel=1e-9,abs=1e-10)


def test_loop_equal_mass_statistics_factor_and_fixed_order_rate():
    from dm_discovery.f_loops import ScalarPairSelfEnergy
    from dm_discovery.amplitude_extensions import ScalarBubbleExchange
    from dm_discovery.f_grammar import Exchange
    pair=ScalarPairSelfEnergy(mediator_GeV=2,intermediate_GeV=.2,second_intermediate_GeV=.2,kappa_GeV=.3)
    identical=ScalarBubbleExchange(mediator_GeV=2,intermediate_GeV=.2,kappa_GeV=.3,g_chi=1,g_target=1)
    for z in (-.3,.001,.2):assert pair.self_energy(z)==pytest.approx(2*identical.self_energy(z),rel=1e-7,abs=1e-12)
    x=Exchange(kind='scalar_pair_self_energy',mass_GeV=2,chi=(1e-4,0.),proton=(0.,1e-4),neutron=(0.,1e-4),intermediate_GeV=.2,second_intermediate_GeV=.3,kappa_GeV=.8)
    card=FCandidate(name='loop_SP',exchanges=(x,));bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');e=np.array([100.,250.,400.])
    from dm_discovery.f_loops import tree_card
    base=recoil_rate(tree_card(card),e,bank);full,audit=recoil_rate(card,e,bank,return_audit=True)
    # Doubling kappa doubles the amplitude correction only after squaring kappa;
    # the fixed-order rate correction must scale by FOUR, with no kappa^4 piece.
    bigger=card.model_copy(update={'exchanges':(x.model_copy(update={'kappa_GeV':1.6}),)})
    rate=recoil_rate(bigger,e,bank)
    np.testing.assert_allclose(rate-base,4*(full-base),rtol=1e-8,atol=1e-30)
    assert 'loop squared omitted' in audit['loop_rate_order']
    with pytest.raises(ValueError,match='perturbative'):pair.model_copy(update={'kappa_GeV':1e4}).coefficients(-1.)


@pytest.mark.parametrize('delta',[-350.,350.])
def test_transition_vector_longitudinal_exact_ward_contractions(delta):
    from dm_discovery.f_grammar import Exchange
    from dm_discovery.f_matching import components
    c=FCandidate(name='mixed_vector',delta_keV=delta,exchanges=(Exchange(kind='vector',mass_GeV=2,chi=(.3,.7),proton=(.4,.9),neutron=(-.2,.1)),))
    k=transition_qv(c.mass_GeV,.2,.002,delta*1e-6)
    for j,n in enumerate(('proton','neutron')):
        reconstructed=sum(f(np.array([k.t]))[0,j]*b.spin_matrix(k,c.reference_GeV) for b,f in components(c))
        np.testing.assert_allclose(reconstructed,c.matrix(k,n),rtol=1e-10,atol=1e-11)


def test_all_sixteen_transition_directions_and_angular_refinement():
    from dm_discovery.amplitude_space import chart,project_f
    from dm_discovery.amplitude_extensions import TransitionPoint
    from dm_discovery.f_grammar import Exchange
    # Generic, finite unequal-mass points: numerical rank evidence, not a
    # symbolic certificate at all possible masses and degenerate kinematics.
    for d in (-.0004,.0004):
        k=TransitionPoint(m_chi=1000,m_chi_out=1000+d,m_target=MN_GEV,sqrt_s=1001.1,cos_theta=.2)
        B=chart(k);normalized=B/np.linalg.norm(B,axis=0)
        assert np.linalg.matrix_rank(normalized,tol=1e-10)==16
        M=regular_term(term('AA'),k);r=project_f(M,k)
        assert r['relative_error']<1e-8
    c=FCandidate(name='pair_SP',delta_keV=350,exchanges=(Exchange(kind='scalar_pair_self_energy',mass_GeV=1,chi=(1e-4,0),proton=(0,1e-4),neutron=(0,1e-4),intermediate_GeV=.1,second_intermediate_GeV=.2,kappa_GeV=2),))
    a=candidate_audit(c)
    assert a['status']=='passed_finite_domain'
    assert a['partial_waves']['proton']['j_max']==16
    assert len(a['partial_waves']['proton']['angular_refinement'])==3
    assert not a['full_s_matrix_certificate']


def test_near_closed_transition_energy_quadrature_against_gauss():
    from dm_discovery.f_energy import integrated_weights
    from dm_discovery.amplitude_lz_evaluator import load_prepared
    from dm_discovery.external_o1 import nuclei
    from dm_discovery.physics import C_KMS
    from scipy.special import logsumexp
    bank=SpinBank(ROOT/'benchmarks/f_spin_bank_20261013');c=candidate('AA',360.)
    grid=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')['nr_energy']
    kernel=np.load(ROOT/'benchmarks/f_signal_kernels_20261013/node_3_3.npy')
    acceptance=np.exp(logsumexp(kernel,axis=(1,2)))
    result,audit,_=integrated_weights(c,bank,grid,acceptance)
    assert audit['energy_quadrature']['accepted_step_keV']<=.0625
    # Independent composite Gauss rule, split at response/nuclear interpolation
    # knots AND exact halo-support boundaries, not another uniform trapezoid.
    knots=list(grid[(grid>=1)&(grid<=700)])+list(bank.energy)+[1.,700.]
    vmax=(c.halo.vesc_kms+c.halo.vlab_kms)/C_KMS
    for iso in nuclei('Xe'):
        mass=iso['nuclear_mass_GeV'];mu=c.mass_GeV*mass/(c.mass_GeV+mass);d=c.delta_keV*1e-6
        rad=vmax*vmax-2*d/mu
        if rad>=0:
            knots.extend(mu*mu/mass*(vmax*vmax-d/mu+sgn*vmax*np.sqrt(rad))*1e6 for sgn in (-1,1))
    knots=np.unique([k for k in knots if 1<=k<=700]);nodes,weights=np.polynomial.legendre.leggauss(8)
    lo,hi=knots[:-1],knots[1:];energy=((lo+hi)[:,None]/2+(hi-lo)[:,None]*nodes/2).ravel()
    w=((hi-lo)[:,None]*weights/2).ravel();rate=recoil_rate(c,energy,bank)
    expected=np.sum(w*rate*np.interp(energy,grid,acceptance))
    assert result@acceptance==pytest.approx(expected,rel=1e-5,abs=1e-30)

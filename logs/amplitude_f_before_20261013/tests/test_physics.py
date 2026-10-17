import numpy as np
import pytest
from scipy.integrate import quad
from scipy.special import erf
from dm_discovery.physics import *
from dm_discovery.schemas import ModelSpec, Term, Halo
from dm_discovery.matching import compile_model, scalar_spin_average


def model(ops=("O1",), **kw):
    return ModelSpec(terms=tuple(Term(operator=o,proton=1e-9,neutron=1e-9) for o in ops),**kw)


def test_units_and_isotopes():
    assert KEV_GEV==1e-6
    assert C_KMS==299792.458
    assert np.isclose(XE_ATOM_FRACTIONS.sum(),1,atol=1e-12)
    assert np.isclose(XE_MASS_FRACTIONS.sum(),1,atol=1e-12)
    # independent target number using atom fractions and mean atomic mass
    n1=XE_MASS_FRACTIONS/(XE_ATOMIC_U*AMU_GEV*GEV_KG)
    n2=XE_ATOM_FRACTIONS/(np.dot(XE_ATOM_FRACTIONS,XE_ATOMIC_U)*AMU_GEV*GEV_KG)
    np.testing.assert_allclose(n1,n2,rtol=1e-14)


@pytest.mark.parametrize("h",[Halo(),Halo(v0_kms=200,vesc_kms=500,vlab_kms=250)])
def test_halo_norm_and_independent_angular_quadrature(h):
    vmax=(h.vesc_kms+h.vlab_kms)/C_KMS
    norm=quad(lambda v:float(speed_pdf(v,h)),0,vmax,epsabs=1e-10,points=[(h.vesc_kms-h.vlab_kms)/C_KMS])[0]
    assert norm==pytest.approx(1,abs=1e-8)
    # Galactic radial integral independently normalizes 3D density.
    z=h.vesc_kms/h.v0_kms
    assert quad(lambda x:4/np.sqrt(np.pi)*x*x*np.exp(-x*x),0,z)[0]==pytest.approx(halo_norm(h),abs=1e-12)
    a,b=h.v0_kms/C_KMS,h.vlab_kms/C_KMS
    for v in [100/C_KMS,400/C_KMS,750/C_KMS]:
        upper=min(1,((h.vesc_kms/C_KMS)**2-v*v-b*b)/(2*v*b))
        val=0 if upper < -1 else quad(lambda u:2*np.pi*v*v*np.exp(-(v*v+b*b+2*v*b*u)/a**2)/(halo_norm(h)*np.pi**1.5*a**3),-1,upper)[0]
        assert speed_pdf(v,h)==pytest.approx(val,rel=1e-9,abs=1e-10)


@pytest.mark.parametrize("speed",[0.,100.,300.,600.,760.,776.,800.])
def test_eta_quadrature_and_tail(speed):
    h=Halo();lo=speed/C_KMS;hi=(h.vesc_kms+h.vlab_kms)/C_KMS
    expected=0 if lo>=hi else quad(lambda v:float(speed_pdf(v,h))/v,lo,hi,epsabs=1e-9,epsrel=1e-10,limit=200)[0]
    assert eta(lo,h)==pytest.approx(expected,rel=2e-7,abs=2e-9)


def test_elastic_limit():
    e=np.geomspace(.1,100,100);m,ma=50,120
    np.testing.assert_allclose(vmin(e,m,ma),np.sqrt(ma*e*1e-6/(2*reduced_mass(m,ma)**2)),rtol=1e-14)
    np.testing.assert_allclose(vmin(e,m,ma,1e-10),vmin(e,m,ma),rtol=1e-8)


@pytest.mark.parametrize("delta",[-20,0,20])
def test_inelastic_phase_space_and_endpoints(delta):
    m,ma,v=50.,120.,.002
    mu=reduced_mass(m,ma)
    low,high=recoil_endpoints(m,ma,v,delta)
    assert vmin(high,m,ma,delta)==pytest.approx(v,rel=1e-12)
    if low>0: assert vmin(low,m,ma,delta)==pytest.approx(v,rel=1e-12)
    assert vmin(high*1.001,m,ma,delta)>v
    # Independent two-body phase-space ratio p_out/p_in.
    dsigma=ma/(2*np.pi*v*v) # coefficient=1; GeV^-3
    total=dsigma*(high-low)*KEV_GEV
    expected=mu**2/np.pi*np.sqrt(1-2*delta*KEV_GEV/(mu*v*v))
    assert total==pytest.approx(expected,rel=1e-12)


def test_threshold_exothermic_and_transverse():
    m,ma=50.,120.;mu=reduced_mass(m,ma)
    threshold=np.sqrt(2*20e-6/mu)
    assert recoil_endpoints(m,ma,threshold*.99,20) is None
    estar=mu*20/ma
    assert vmin(estar,m,ma,-20)==pytest.approx(0.,abs=1e-18)
    q=np.array([0.,0.,.03]);delta=20e-6
    v=np.array([.001,0,q[2]/(2*mu)+delta/q[2]])
    assert vperp_inelastic(v,q,mu,delta)@q==pytest.approx(0.,abs=1e-20)


def test_forbidden_rate_is_exact_zero():
    r=recoil_rate(np.array([.1,.2]),model(splitting_keV=100))
    assert np.array_equal(r,np.zeros_like(r))


@pytest.mark.parametrize("e",[1.,5.,20.,35.])
def test_o1_absolute_rate_independent_sigma_p(e):
    m=model();sigma_p=reduced_mass(m.mass_GeV,MN_GEV)**2/np.pi*1e-18*GEV2_CM2
    total=0.
    for i,A in enumerate(XE_A):
        ma=XE_NUCLEAR_GEV[i];mu=reduced_mass(m.mass_GeV,ma)
        sigma_A=sigma_p*(mu/reduced_mass(m.mass_GeV,MN_GEV))**2*A*A
        lo=float(vmin(e,m.mass_GeV,ma));hi=(m.halo.vesc_kms+m.halo.vlab_kms)/C_KMS
        integ=quad(lambda v:float(speed_pdf(v))*v*(ma*sigma_A/(2*mu*mu*v*v))*1e-6,lo,hi,epsabs=1e-60,epsrel=1e-8)[0]
        total+=XE_ATOM_FRACTIONS[i]/(np.dot(XE_ATOM_FRACTIONS,XE_ATOMIC_U)*AMU_GEV*GEV_KG)*integ
    total*=m.halo.rho_GeV_cm3/m.mass_GeV*C_CMS*DAY_SECONDS
    assert recoil_rate([e],m,form_factor=False)[0]==pytest.approx(total,rel=3e-7)


def test_helm_zero_and_finite():
    assert helm_squared(0.,131)==pytest.approx(1.)
    assert np.all((helm_squared(np.linspace(0,.1,100),131)>=0)&(helm_squared(np.linspace(0,.1,100),131)<=1))


def test_o11_spin_trace_and_zero_cross_interference():
    # Direct Pauli spin matrices: trace(M M†)/2; no use of rate coefficients.
    sig=[np.array([[0,1],[1,0]],complex),np.array([[0,-1j],[1j,0]]),np.diag([1,-1])]
    q=np.array([.01,.02,.03]);c1=2.;c11=-3.;A=131
    amp=c1*np.eye(2)+1j*c11*sum(qi*s/2 for qi,s in zip(q,sig))/MN_GEV
    independent=np.trace(amp@amp.conj().T).real/2
    assert independent==pytest.approx(c1*c1+c11*c11*(q@q)/(4*MN_GEV**2))
    a,b=2/A,-3/A
    m=ModelSpec(terms=(Term(operator="O1",proton=a,neutron=a),Term(operator="O11",proton=b,neutron=b)))
    assert coherent_squared(m,np.array([q@q]),A)[0]==pytest.approx(independent)


def test_proton_neutron_cancellation():
    A=131
    m=ModelSpec(terms=(Term(operator="O1",proton=1.,neutron=-54/(A-54)),))
    assert coherent_squared(m,np.array([.001]),A)[0]==pytest.approx(0.,abs=1e-26)
    assert recoil_rate([10.],m)[0]>0 # multiple isotopes prevent exact xenon cancellation


def test_initial_fraction_scales_rate():
    a=model(splitting_keV=-20,initial_state_fraction=1)
    b=model(splitting_keV=-20,initial_state_fraction=.2)
    np.testing.assert_allclose(recoil_rate([2,10],b),.2*recoil_rate([2,10],a))


@pytest.mark.parametrize("ops,delta",[(('O4',),0),(('O6',),0),(('O10',),0),(('O11',),20)])
def test_unsupported_not_pass(ops,delta):
    with pytest.raises(PhysicsError,match="archived backend|Only constant"):
        recoil_rate([10],model(ops,splitting_keV=delta))


def test_domain_guard():
    with pytest.raises(PhysicsError,match="Grid exceeds"):
        recoil_rate([248],model())


@pytest.mark.parametrize("p",[0.,1e-5,1e-3,.1])
def test_exact_scalar_amplitude_matches_trace(p):
    m,mn,c,angle=50.,MN_GEV,1e-9,.8
    t=-2*p*p*(1-np.cos(angle))
    expected=c*c*(4*m*m-t)*(4*mn*mn-t)
    exact=scalar_spin_average(m,mn,p,angle,c)
    assert exact==pytest.approx(expected,rel=1e-12)
    if p<=1e-3:
        assert exact==pytest.approx(16*m*m*mn*mn*c*c,rel=1e-6)


def test_scalar_full_chain_matches_o1():
    rel=ModelSpec(model_level="relativistic_EFT",terms=(Term(operator="SS",proton=1e-9,neutron=2e-9),))
    nr,artifact=compile_model(rel)
    expected=ModelSpec(terms=(Term(operator="O1",proton=1e-9,neutron=2e-9),))
    assert nr.model_hash==expected.model_hash
    np.testing.assert_allclose(recoil_rate([1,5,20],nr),recoil_rate([1,5,20],expected),rtol=1e-14)
    assert artifact["uv_hash"] is None
    assert artifact["operator_dimension"]==6

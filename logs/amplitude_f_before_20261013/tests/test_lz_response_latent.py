"""Numerical/compound-statistics checks; no experimental-tail validation claim."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pytest
from scipy.integrate import quad
from scipy.special import ndtr
from dm_discovery.lz_response_latent import LatentResponse,detector_components,skew_quadrature
from dm_discovery.lz_2d_approx import gaussian_bins

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'benchmarks/lz_latent_response_v1_20261010'

@pytest.mark.parametrize('alpha',[-5.,0.,1.,2.22,5.])
def test_standardized_skew_against_analytic_moments(alpha):
    z,w=skew_quadrature(alpha)
    delta=alpha/np.sqrt(1+alpha**2)
    third=(4-np.pi)/2*(delta*np.sqrt(2/np.pi))**3/(1-2*delta**2/np.pi)**1.5
    assert w.sum()==pytest.approx(1,abs=1e-12)
    assert np.dot(w,z)==pytest.approx(0,abs=1e-12)
    assert np.dot(w,z*z)==pytest.approx(1,abs=1e-12)
    assert np.dot(w,z**3)==pytest.approx(third,abs=1e-11)

def test_compound_binomial_variance_and_anticorrelation():
    row=np.array([3000.,2000.,4000.,1500.,900.,800.,10000.,2.22])
    means,cov,w=detector_components(row)
    mean=w@means
    total=np.einsum('i,ijk->jk',w,cov)+np.einsum('i,ij,ik->jk',w,means-mean,means-mean)
    p=.5;ve=p*p*900;vp=1500+ve-2*p*800;ce=p*800-ve
    # Law of total variance for detection -> DPE -> SPE, independently expanded.
    detector_s1=.110*3000*((1-.110)+.214*(1-.214)/(1.214**2)+.338**2/1.214)
    detector_s2=34.5**2*2000*((1-.7)/.7+.35**2/.7)
    expected=np.array([[.110**2*(vp+10000)+detector_s1,.110*34.5*(ce-10000)],
                       [.110*34.5*(ce-10000),34.5**2*(ve+10000)+detector_s2]])
    np.testing.assert_allclose(mean,[330,69000],rtol=1e-12)
    np.testing.assert_allclose(total,expected,rtol=1e-12)

def test_tail_integral_against_independent_adaptive_quadrature():
    r=LatentResponse(DATA);row=r.parameters('ER',[70])[0]
    # Continuous latent integration with scipy.quad, independent of production
    # composite Gauss rule and Gaussian-bin routine.
    ph,el,ni,vq,vi,cqi,vr,alpha=row;d=alpha/np.sqrt(1+alpha**2)
    p=el/ni;ve=p*p*vi;vp=vq+ve-2*p*cqi;ce=p*cqi-ve
    def integrand(z):
        u=(z-d*np.sqrt(2/np.pi))/np.sqrt(1-2*d*d/np.pi)
        ne=min(ni,max(0,el+np.sqrt(vr)*u));phot=ph+el-ne
        mx=.110*phot;my=34.5*ne
        vx=.110**2*vp+.110*phot*((1-.110)+.214*.786/1.214**2+.338**2/1.214)
        vy=34.5**2*(ve+ne*(.3/.7+.35**2/.7));c=.110*34.5*ce
        sy=np.sqrt(vy-c*c/vx)
        def ix(x):
            cy=my+c/vx*(x-mx)
            prob=ndtr((10**3.975-cy)/sy)-ndtr((10**3.95-cy)/sy)
            return np.exp(-(x-mx)**2/(2*vx))/np.sqrt(2*np.pi*vx)*prob
        return 2*np.exp(-z*z/2)/np.sqrt(2*np.pi)*ndtr(alpha*z)*quad(ix,525,550,epsabs=1e-14)[0]
    reference=quad(integrand,-12,12,points=np.arange(-11,12),epsabs=1e-13,epsrel=1e-7,limit=300)[0]
    actual=r.kernel('ER',[70],[525,550],[3.95,3.975],order=24)[0,0,0]
    assert reference>1e-8
    assert actual==pytest.approx(reference,rel=2e-4)

def test_declared_tail_grid_convergence():
    coarse=LatentResponse(DATA);fine=LatentResponse(DATA,panel_width=.0625)
    a=coarse.kernel('ER',[70,80,90],[500,525,550,575,600],np.linspace(3.85,4.15,13),order=24)
    b=fine.kernel('ER',[70,80,90],[500,525,550,575,600],np.linspace(3.85,4.15,13),order=48)
    assert abs(a-b).sum()/b.sum()<2e-4
    assert np.max(abs(a[b>1e-12]/b[b>1e-12]-1))<.002

def test_exact_log_s2_boundary_change_and_row_normalization():
    r=LatentResponse(DATA);row=r.parameters('NR',[248])[0]
    m,c,w=detector_components(row)
    # All S1; S2 > 1000. Exact marginal normal CDF reference.
    reference=np.dot(w,ndtr((m[:,1]-1000)/np.sqrt(c[:,1,1])))
    got=r.kernel('NR',[248],[-np.inf,np.inf],[3,np.inf],order=48)[0,0,0]
    assert got==pytest.approx(reference,abs=1e-10)

def test_hash_guard_domain_and_numerical_card(tmp_path):
    raw=(DATA/'latents.csv').read_bytes();(tmp_path/'latents.csv').write_bytes(raw)
    (tmp_path/'manifest.json').write_text(json.dumps({'latents_sha256':hashlib.sha256(raw).hexdigest()}))
    r=LatentResponse(tmp_path)
    with pytest.raises(ValueError,match='extrapolation'):r.parameters('ER',[201.])
    with pytest.raises(ValueError):LatentResponse(tmp_path,panel_width=.3)
    with pytest.raises(ValueError):LatentResponse(tmp_path,latent_kinds=('ER',))
    assert r.sha256!=LatentResponse(tmp_path,panel_width=.25).sha256
    (tmp_path/'latents.csv').write_bytes(raw+b'\n')
    with pytest.raises(ValueError,match='hash'):LatentResponse(tmp_path)

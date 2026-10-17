import copy
import json
from pathlib import Path
import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import norm

from dm_discovery.lz_2d_approx import (cdf_difference,gaussian_bins,normalize_template,
    exponential_bins,make_spec,X_EDGES,Y_EDGES,MomentResponse,cevns_recoil_shape,
    anchor_efficiency,apply_anchor_efficiency,log_cdf_difference)
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.experiment_likelihood import ExperimentLikelihood

ROOT=Path(__file__).resolve().parents[1]

def test_independent_normal_rectangle_and_roi_loss():
    x=np.array([-1,0,2]);y=np.array([-2,.3,1.])
    a=gaussian_bins([[.2,-.1]],[[[2.,0],[0,.5]]],x,y,48)[0]
    b=np.outer(np.diff(norm.cdf(x,.2,np.sqrt(2))),np.diff(norm.cdf(y,-.1,np.sqrt(.5))))
    np.testing.assert_allclose(a,b,rtol=1e-11,atol=1e-14)
    assert a.sum()<1

@pytest.mark.parametrize('rho',[-.8,.6])
def test_correlated_rectangle_against_adaptive_scalar_quadrature(rho):
    x=[-.8,.3,1.7];y=[-1.2,.4,1.9]
    a=gaussian_bins([[0,0]],[[[1,rho],[rho,1]]],x,y,48)[0]
    for j in range(2):
        for k in range(2):
            ref=quad(lambda z:norm.pdf(z)*(norm.cdf((y[k+1]-rho*z)/np.sqrt(1-rho*rho))-
                     norm.cdf((y[k]-rho*z)/np.sqrt(1-rho*rho))),x[j],x[j+1],epsabs=1e-13)[0]
            assert a[j,k]==pytest.approx(ref,abs=2e-12)

def test_tail_integral_does_not_lose_positive_survival_probability():
    assert cdf_difference(np.array([9.]),np.array([10.]))[0]>0
    with pytest.raises(ValueError):cdf_difference(1,0)

def test_extreme_tail_conditional_pdf_survives_underflow():
    from scipy.special import log_ndtr
    assert log_cdf_difference(-100.,-99.)==pytest.approx(log_ndtr(-99.),abs=1e-10)
    k=gaussian_bins([[100.,0.]],[[[1.,0],[0,1.]]],[-1,0,1],[-2,0,2],96,logarithmic=True)
    out,b=apply_anchor_efficiency(k,np.array([269.9]),logarithmic=True)
    assert out.sum()==pytest.approx(.5)
    assert out[0,-1].sum()>.4999 and np.isfinite(out).all()

@pytest.mark.parametrize('bad',[[[1,2],[2,1]],[[1,0],[1,1]],[[1,0],[0,0]]])
def test_bad_covariance_fails_not_clipped(bad):
    with pytest.raises(ValueError):gaussian_bins([[0,0]],[bad],[-1,1],[-1,1])

def test_no_negative_or_empty_template_and_normalization():
    for a in ([0,0],[-1,2],[1,float('nan')]):
        with pytest.raises(ValueError):normalize_template(a)
    assert exponential_bins([3,20,100,600],40).sum()==pytest.approx(1)

def test_atmospheric_flux_integral_against_independent_quadrature():
    from dm_discovery.physics import XE_A,XE_NUCLEAR_GEV,XE_MASS_FRACTIONS,helm_squared
    es=np.array([5.,60.,248.,400.])
    for index in [1.,2.,3.]:
        ref=[]
        for e in es:
            s=0.
            for A,m,f in zip(XE_A,XE_NUCLEAR_GEV,XE_MASS_FRACTIONS):
                low=max(np.sqrt(m*e*1e-6/2),.005)
                value=quad(lambda en:en**(-index)*(1-m*e*1e-6/(2*en**2)),low,1.,epsabs=1e-11,epsrel=1e-10)[0]
                s+=f*((A-54)-(1-4*.23857)*54)**2*helm_squared(np.sqrt(2*m*e*1e-6),A)*value
            ref.append(s)
        np.testing.assert_allclose(cevns_recoil_shape(es,index),ref,rtol=1e-10)

def test_efficiency_anchor_constraint_is_input_not_validation():
    for w in [5.,10.,20.]:
        np.testing.assert_allclose(anchor_efficiency(np.array([5.4,269.9]),w),[.5,.5],atol=1e-13)
        eff=anchor_efficiency(np.linspace(1,700,100),w)
        assert np.all((eff>=0)&(eff<=.96))

def test_efficiency_fold_applied_once_and_unsupported_shape_rejected():
    k=np.array([[[.1,.2],[.3,.1]]]);out,b=apply_anchor_efficiency(k,np.array([269.9]))
    assert out.sum()==pytest.approx(.5)
    np.testing.assert_allclose(out/out.sum(),k/k.sum())
    with pytest.raises(ArithmeticError):apply_anchor_efficiency(k*0,np.array([269.9]))

def fixture_spec():
    data=load_observations(ROOT/DEFAULT_ARCHIVE)
    bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    x=np.array([3.,100.,600.]);y=np.array([2.75,3.8,4.15]);shape=np.ones((2,2))/4
    t=dict(x_edges=x,y_edges=y,scenario='nominal',settings={},er=np.array([[1.,4],[.5,2]]))
    for name in ['signal','neutron','atmo','solar','ac','mssi']:t[name]=shape
    return data,bg,t

def test_joint_er_yields_are_parameters_not_data_trained_auxiliaries():
    data,bg,t=fixture_spec();s=make_spec(data,t,bg)
    names=[p.name for p in s.parameters]
    assert 'er_science_0' in names and 'er_prompt_0' in names
    assert all(not n.startswith('er_') for n in s.auxiliary.names)
    s2=copy.deepcopy(data);s2['samples']['science']['events']=data['samples']['science']['events'][:100]
    altered=make_spec(s2,t,bg)
    assert s.components==altered.components and s.auxiliary==altered.auxiliary
    assert s.parameters==altered.parameters

def test_three_sample_transfer_signal_and_neutrons_conserve_counts():
    data,bg,t=fixture_spec();s=make_spec(data,t,bg);e=ExperimentLikelihood(s)
    base=dict(zip(e.names,e.initial));p=base|{'signal_strength':base['signal_strength']+1}
    a=e.evaluate(base);b=e.evaluate(p)
    # Existing evaluator's event expectations are checked directly against the
    # independently computed partition rather than against builder internals.
    _,_,mua,_=e._compute(e._vector(base));_,_,mub,_=e._compute(e._vector(p))
    assert (mub-mua).sum()==pytest.approx(1/(1-.0001-.0286))
    p=base|{'neutron_total':base['neutron_total']+1}
    _,_,mun,_=e._compute(e._vector(p))
    assert (mun-mua).sum()==pytest.approx(1)
    assert a['status']==b['status']=='finite'

def test_finer_observed_bins_preserve_same_er_nuisance_space():
    data,bg,t=fixture_spec();coarse=make_spec(data,t,bg)
    partition=t['x_edges'].copy();t['x_edges']=np.array([3.,50.,100.,350.,600.])
    for name in ['signal','neutron','atmo','solar','ac','mssi','er']:
        t[name]=np.repeat(t[name],2,axis=0)/2
    fine=make_spec(data,t,bg,partition)
    assert len(fine.parameters)==len(coarse.parameters)
    assert sum(fine.samples[0].counts)==sum(coarse.samples[0].counts)==1710
    with pytest.raises(ValueError):make_spec(data,t,bg,[3,77,600])

def test_response_provenance_and_no_extrapolation(tmp_path):
    import hashlib
    raw=b'kind,energy_keV,photons,electrons,var_photons,var_electrons,cov_photons_electrons\nER,1,10,20,3,4,-1\nER,2,20,40,6,8,-2\nNR,1,10,20,3,4,-1\nNR,2,20,40,6,8,-2\n'
    (tmp_path/'moments.csv').write_bytes(raw)
    (tmp_path/'manifest.json').write_text(json.dumps({'moments_sha256':hashlib.sha256(raw).hexdigest()}))
    r=MomentResponse(tmp_path);m,c=r.distribution('NR',np.array([1.5]))
    assert m.shape==(1,2) and np.linalg.eigvalsh(c).min()>0
    with pytest.raises(ValueError):r.distribution('NR',np.array([.9]))
    (tmp_path/'moments.csv').write_bytes(raw+b'\n')
    with pytest.raises(ValueError,match='hash'):MomentResponse(tmp_path)

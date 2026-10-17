"""Numerical/selection checks, not an empirical EC-tail validation."""
from pathlib import Path
import json
import numpy as np
import pytest
from scipy.special import gammaln,xlogy
from dm_discovery.lz_ec_measured import (LogTensor,MeasuredLikelihood,tib_from_ratio,
    source_decays,line_log_kernel,normalized)
from dm_discovery.lz_ec_background import tib_electrons,ec_distribution
from dm_discovery.lz_2d_approx import MomentResponse,gaussian_bins
from dm_discovery.experiment_likelihood import ExperimentSpec

ROOT=Path(__file__).resolve().parents[1]
CFG=json.loads((ROOT/'configs/lz_ec_measured_inputs_20261012.json').read_text())
INPUTS=json.loads((ROOT/'data/lz_ec_rare_sources_20261012/extracted_inputs.json').read_text())

@pytest.mark.parametrize('shell',['L','M'])
def test_invert_measurement_not_rounded_tib(shell):
    m=CFG['charge_ratio_measurements'][shell]
    for ratio in [m['mean']-.03,m['mean'],m['mean']+.03]:
        c=tib_from_ratio(ratio,m)
        assert tib_electrons(m['ions'],c)/m['energy_keV']/m['reference_beta_Qy']==pytest.approx(ratio,rel=1e-12)

def test_source_units_and_half_life_scaling():
    a=source_decays(CFG)
    assert a==pytest.approx(787.7684897271511)
    assert source_decays(CFG,2.18)==pytest.approx(a/2)
    assert .27<a/(4710*220/365.25)<.29
    with pytest.raises(ValueError):source_decays(CFG,0)

@pytest.mark.parametrize('dimension',[1,2,3])
def test_tensor_independent_polynomial(dimension):
    nodes=np.cos(np.pi*np.arange(5)/4)
    grid=np.meshgrid(*([nodes]*dimension),indexing='ij')
    logv=sum((i+1)*v+.2*v*v for i,v in enumerate(grid))
    t=LogTensor(logv[...,None],dimension,radius=1)
    z=np.linspace(.13,.4,dimension);v,d=t.evaluate(z)
    expected=np.exp(sum((i+1)*a+.2*a*a for i,a in enumerate(z)))
    assert v[0]==pytest.approx(expected,rel=1e-12)
    assert np.allclose(d[:,0]/v[0],np.arange(1,dimension+1)+.4*z,rtol=1e-12)
    with pytest.raises(ValueError):t.evaluate(np.ones(dimension)*1.1)

def test_normalization_derivative_and_roi_loss():
    v=np.array([.03,.07]);dv=np.array([[.01,.02]])
    p,d=normalized(v,dv)
    assert p.sum()==pytest.approx(1)
    assert d.sum()==pytest.approx(0,abs=1e-14)
    eps=1e-5
    assert np.allclose(d[0],((v+eps*dv[0])/(v+eps*dv[0]).sum()-(v-eps*dv[0])/(v-eps*dv[0]).sum())/(2*eps))

def test_measured_kernel_matches_old_law_without_broadening():
    r=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    x=[3,100,400,600];y=[2.75,3.8,4.15]
    m,c=ec_distribution(r,[64.62],.9)
    assert np.allclose(line_log_kernel(r,64.62,.9,x,y),gaussian_bins(m,c,x,y,48,logarithmic=True)[0],rtol=0,atol=1e-12)
    with pytest.raises(ValueError):line_log_kernel(r,64.62,20,x,y)

def fixture(source=True,split=False,keep=None):
    samples=['science','prompt','delayed'];params=['signal_strength','er_science_0','Xe124','I125']
    comp=[]
    for name in params:
        comp.append(dict(name='signal' if name=='signal_strength' else name,normalization=name,
            expected_counts={s:[.5,.5] for s in samples},source='synthetic-measured-test'))
    spec=ExperimentSpec.model_validate(dict(analysis_id='measured-test',inference_tier='synthetic_test',observations_kind='synthetic',
        representation='binned_s1_log10_s2',data_source_hash='fixture',
        samples=[dict(name=s,event_sample_id=s,counts=[2,1],selection_id='cut',binning_id='grid') for s in samples],
        parameters=[dict(name=n,lower=0.,upper=30.,initial=1.,role='signal' if n=='signal_strength' else 'background') for n in params],
        components=comp,auxiliary=dict(names=['I125'] if source else ['I125','Xe124'],observation=[1.] if source else [1.,1.],
            covariance=[[.3**2]] if source else [[.3**2,0],[0,.3**2]],independence='independent_of_event_samples'),
        sample_independence='conditionally_independent_disjoint_event_samples',count_convention='bin_integrated_counts_exposure_and_selection_applied_once',assumptions=[]))
    nodes=4*np.cos(np.pi*np.arange(5)/4)
    def tensor(d,offset):
        mesh=np.meshgrid(*([nodes]*d),indexing='ij')
        zz=sum((i+1)*.03*z for i,z in enumerate(mesh))
        vals=np.stack([offset+.02+zz,offset-.03-.4*zz],axis=-1)[...,None,:]
        return LogTensor(vals,d)
    keys=['er','neutron','atmo','solar','mssi','test_signal']
    vals=np.stack([tensor(2,-4-i*.1).coefficients for i in range(len(keys))],axis=2)
    bank=dict(ordinary=LogTensor.from_coefficients(vals,2),ordinary_keys=keys,hash='fixture',lines={})
    for iso in ['Xe124','I125']:
        bank['lines'][iso]=[]
        rows=INPUTS['ec_lines'][iso]+([dict(mode='higher')] if iso=='I125' else [])
        for j,line in enumerate(rows):
            shell=('M' if line['mode']=='MM' else 'L') if iso=='Xe124' and line['mode'] in ['MM','LL','LM','LN'] else None
            bank['lines'][iso].append(dict(tensor=tensor(3 if shell else 2,-8-j*.04),shell=shell))
    return MeasuredLikelihood(spec,bank,INPUTS,CFG,'test_signal',source_constraint=source,split_survival=split,keep=keep)

@pytest.mark.parametrize('source,split',[(False,False),(True,False),(True,True)])
def test_nonlinear_gradient_and_independent_nll(source,split):
    e=fixture(source,split);x=e.initial.copy();x[e.index['gain1_z']]=.3;x[e.index['L_z']]=-.4
    f,g,mu,aux=e._compute(x)
    direct=np.sum(mu-xlogy(e.counts,mu)+gammaln(e.counts+1))+aux
    assert f==pytest.approx(direct,abs=1e-12)
    for j in range(len(x)):
        h=1e-5;xp=x.copy();xm=x.copy();xp[j]+=h;xm[j]-=h
        num=(e._compute(xp)[0]-e._compute(xm)[0])/(2*h)
        assert g[j]==pytest.approx(num,rel=2e-4,abs=2e-4),e.names[j]

def test_survival_is_probability_not_second_rate_measurement():
    e=fixture();x=e.initial.copy();x[e.index['extra_survival']]=.8
    _,_,c=e.prediction(x);before=c['Xe124'].copy();a=e._compute(x)[3]
    x[e.index['extra_survival']]=.4;_,_,c=e.prediction(x)
    assert np.allclose(c['Xe124'],before/2)
    assert e._compute(x)[3]==pytest.approx(a)
    assert 'Xe124' not in e.base.spec.auxiliary.names

def test_measured_branch_errors_conserve_total_probability():
    e=fixture();x=e.initial.copy();raw,grad=e._ec(x)
    i=e.index['IK_z'];h=1e-4;xp=x.copy();xm=x.copy();xp[i]+=h;xm[i]-=h
    num=(e._ec(xp)[0]['I125']-e._ec(xm)[0]['I125'])/(2*h)
    assert np.allclose(grad['I125'][i],num,rtol=1e-6,atol=1e-14)

def test_mask_removes_prediction_and_observation():
    keep=np.array([True,False,True,True,True,True]);e=fixture(keep=keep)
    x=e.initial.copy();f,g,mu,aux=e._compute(x)
    assert f==pytest.approx(np.sum(mu[keep]-xlogy(e.counts[keep],mu[keep])+gammaln(e.counts[keep]+1))+aux)

def test_unknown_tail_width_is_not_a_nuisance():
    e=fixture()
    assert not any('width' in n or 'tail' in n for n in e.names)
    with pytest.raises(ValueError):e.profile({'tail_fraction':.01})

def test_fraction_domain_and_synthetic_provenance():
    e=fixture();x=e.initial.copy()
    assert e.evaluate(x)['inference_tier']=='synthetic_test'
    for n in ('IK_z','IL_z','IM_z'):x[e.index[n]]=4.
    with pytest.raises(ValueError,match='Fraction domain'):e.evaluate(x)

def test_optimizer_rejects_infeasible_trial_without_negative_counts(monkeypatch):
    import dm_discovery.lz_ec_measured as module
    real=module.minimize;e=fixture();fixed={'signal_strength':0.,'Xe124':1.}
    free=[i for i,n in enumerate(e.names) if n not in fixed]
    def trial_then_minimize(fun,z,**kwargs):
        bad=z.copy()
        for n in ('IK_z','IL_z','IM_z'):bad[free.index(e.index[n])]=4.
        value,gradient=fun(bad)
        assert value>=1e8 and np.isfinite(gradient).all()
        return real(fun,z,**kwargs)
    monkeypatch.setattr(module,'minimize',trial_then_minimize)
    fit=e.profile(fixed)
    assert fit['converged'] and fit['infeasible_trials_rejected']>=1
    assert min(fit['evaluation']['expected'])>=0

def test_reported_activity_uses_fitted_half_life():
    e=fixture();x=e.initial.copy();x[e.index['half_life_z']]=1.
    h=CFG['Xe124']['half_life_1e22yr']+np.hypot(.14,.05)
    assert e.evaluate(x)['source_activity_decays']==pytest.approx(source_decays(CFG,h))

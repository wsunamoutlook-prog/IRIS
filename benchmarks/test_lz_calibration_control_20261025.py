"""Independent masked likelihood/gradient checks, including data-leakage test."""
import numpy as np
import pytest
from scipy.special import gammaln
from lz_calibration_control_20261025 import engine_for,masks,poisson_terms,ROOT

@pytest.fixture(scope='module')
def context():
    engine,ev=engine_for('moments')
    with np.load(ROOT/'benchmarks/amplitude_campaign_20261011/moment_baseline.npz') as z:x=z['x_edges']
    return engine,x

@pytest.mark.parametrize('scope',['controls_only','low_s1_science_plus_controls'])
def test_disjoint_masks_preserve_all_controls(context,scope):
    engine,x=context;k,r=masks(engine,x,scope)
    assert not np.any(k&r)
    science=engine.base.slices['science']
    outside=np.ones(len(k),bool);outside[science]=False
    assert k[outside].all() and not r[outside].any()
    if scope=='controls_only':assert not k[science].any()
    assert r[science][888]

@pytest.mark.parametrize('scope',['controls_only','low_s1_science_plus_controls'])
def test_objective_has_each_auxiliary_once_and_no_withheld_data_leakage(context,scope):
    engine,x=context;keep,reserved=masks(engine,x,scope);engine.keep=keep
    p=engine.initial.copy();p[engine.index['signal_strength']]=0.
    mu,jac,_=engine.prediction(p);n=engine.counts[keep]
    direct=float((mu[keep]-n*np.log(mu[keep])+gammaln(n+1)).sum())
    a=engine.evaluate(p)
    assert a['nll']==pytest.approx(direct+a['auxiliary_nll'],abs=1e-9)
    old=engine.counts.copy()
    try:
        engine.counts[~keep]+=123
        b=engine.evaluate(p)
        assert a['nll']==pytest.approx(b['nll'],abs=1e-12)
        np.testing.assert_array_equal(a['gradient'],b['gradient'])
    finally:engine.counts[:]=old

@pytest.mark.parametrize('name',['er_science_4','er_science_15','accidentals','lambda_PN'])
def test_masked_likelihood_gradient_by_finite_difference(context,name):
    engine,x=context;engine.keep=masks(engine,x,'low_s1_science_plus_controls')[0]
    assert name in engine.index
    p=engine.initial.copy();i=engine.index[name];h=1e-5*max(1,abs(p[i]))
    p1=p.copy();p2=p.copy();p1[i]+=h;p2[i]-=h
    if p2[i]<engine.lower[i] or p1[i]>engine.upper[i]:pytest.skip('Initialization on boundary')
    numerical=(engine.evaluate(p1)['nll']-engine.evaluate(p2)['nll'])/(2*h)
    analytic=engine._compute(p)[1][i]
    assert analytic==pytest.approx(numerical,rel=2e-5,abs=2e-7)

def test_poisson_zero_bin_and_impossible_event():
    assert poisson_terms([0,2],[0,3]).tolist()==pytest.approx([0,3-2*np.log(3)+np.log(2)])
    with pytest.raises(ArithmeticError):poisson_terms([1],[0])
    with pytest.raises(ArithmeticError):poisson_terms([0],[-1])

def test_empty_delayed_strip_is_weak_constraint_not_zero_ER_prediction(context):
    engine,x=context;engine.keep=masks(engine,x,'low_s1_science_plus_controls')[0]
    p=engine.initial.copy();j=engine.index['er_science_15'];p[j]=0.
    mu,jac,_=engine.prediction(p);col=jac[:,j]
    sensitive=(col>0)&engine.keep
    assert sensitive.any() and not engine.counts[sensitive].any()
    assert 0<float(col[sensitive].sum())<.05
    a=engine.evaluate(p);p[j]=100.;b=engine.evaluate(p)
    # A published broad total-ER auxiliary also depends on this strip.
    # Isolate the counting information instead of silently dropping that prior.
    delta=(b['nll']-b['auxiliary_nll'])-(a['nll']-a['auxiliary_nll'])
    assert delta==pytest.approx(float(col[sensitive].sum()*100),abs=1e-9)
    assert delta<3.0

def test_exec_beta_changes_only_declared_ER_skew_and_identity():
    from lz_exec_beta_response_20261025 import ExecBetaResponse
    from lz_eft2024_non_gaussian import EFTLatentResponse
    a=ExecBetaResponse();b=EFTLatentResponse(panel_width=.25)
    assert a.sha256!=b.sha256
    for kind in ('ER','NR'):
        x=a.parameters(kind,[2.,10.,80.]);y=b.parameters(kind,[2.,10.,80.])
        if kind=='ER':
            np.testing.assert_array_equal(x[:,:-1],y[:,:-1]);np.testing.assert_array_equal(x[:,-1],0.)
        else:np.testing.assert_array_equal(x,y)

def test_configured_branch_manifest_and_NR_reuse():
    from lz_non_gaussian_fixed_20261025 import load
    new=ROOT/'benchmarks/lz_calibration_control_20261025/exec_beta_templates_v2'
    old=ROOT/'benchmarks/lz_non_gaussian_20261025/conditional_latent_templates_v3'
    manifest=load(new)
    assert manifest['official_reproduction'] is False
    np.testing.assert_array_equal(np.load(new/'nr.npy'),np.load(old/'nr.npy'))
    a,b=np.load(new/'ordinary.npy'),np.load(old/'ordinary.npy')
    np.testing.assert_array_equal(a[1:4],b[1:4])
    assert not np.array_equal(a[0],b[0]) and not np.array_equal(a[4],b[4])

def test_configured_branch_keeps_observations_and_auxiliary_measurements(context):
    a,_=context;b,_=engine_for('exec_beta')
    assert a.dataset_hash==b.dataset_hash
    np.testing.assert_array_equal(a.counts,b.counts)
    np.testing.assert_array_equal(a.cov,b.cov)
    assert a.config==b.config
    assert a.spec.auxiliary==b.spec.auxiliary
    assert a.spec.linear_auxiliary==b.spec.linear_auxiliary
    assert a.likelihood_hash!=b.likelihood_hash

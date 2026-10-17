"""Check conditional arithmetic and overlap guards, not experimental tails."""
from pathlib import Path
import json
import numpy as np
import pytest
from scipy.special import gammaln,xlogy
from scipy.integrate import quad
from dm_discovery.experiment_likelihood import ExperimentLikelihood,ExperimentSpec
from dm_discovery.lz_2d_approx import MomentResponse
from dm_discovery.lz_ec_background import (tib_electrons,ec_distribution,ec_templates,
    separated_ec_spec,rare_control_spec,masked_spec)

ROOT=Path(__file__).resolve().parents[1]
INPUTS=json.loads((ROOT/'data/lz_ec_rare_sources_20261012/extracted_inputs.json').read_text())

@pytest.fixture
def base():
    return ExperimentSpec.model_validate_json((ROOT/'benchmarks/lz_public_conditional_20261011/public_rates/r1_constant_delta300/likelihood_spec.json').read_text())

@pytest.fixture
def response():
    return MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')

@pytest.mark.parametrize('ions,c',[(1.,0.),(79.,.038),(370.,.045),(680.,.045),(2000.,1e-10)])
def test_tib_integral(ions,c):
    xi=ions*c/4
    assert tib_electrons(ions,c)==pytest.approx(ions*quad(lambda u:1/(1+xi*u),0,1)[0],rel=1e-12)

def test_tib_invalid():
    for n,c in [(0,.03),(10,-1),(np.nan,.03)]:
        with pytest.raises(ValueError):tib_electrons(n,c)

def test_ec_identity_and_energy_conservation(response):
    e=np.array([10.04,37.05,64.62,67.3]);m,c=ec_distribution(response,e,1.)
    a,b=response.distribution('ER',e)
    assert np.allclose(m,a,rtol=1e-14,atol=1e-14)
    assert np.allclose(c,b,rtol=1e-14,atol=1e-14)
    shifted,sc=ec_distribution(response,e,.8)
    photons=shifted[:,0]/.110
    electrons=10**(shifted[:,1]+sc[:,1,1]*np.log(10)/2)/34.5
    q=sum(np.interp(e,response.data['ER'][:,0],response.data['ER'][:,i]) for i in [1,2])
    assert np.allclose(photons+electrons,q,rtol=2e-15)
    assert np.all(shifted[:,0]>m[:,0]);assert np.all(shifted[:,1]<m[:,1])

@pytest.mark.parametrize('ratio',[.8,.9,1.])
def test_ec_templates_converge(response,ratio):
    x=np.array([3,80,200,400,500,550,600.]);y=np.linspace(2.75,4.15,57)
    shapes,d=ec_templates(response,INPUTS,x,y,high_charge_ratio=ratio,order=48)
    fine,_=ec_templates(response,INPUTS,x,y,high_charge_ratio=ratio,order=96)
    for n,a in shapes.items():
        assert a.sum()==pytest.approx(1,abs=1e-12)
        assert np.all(a>=0);assert abs(a-fine[n]).sum()<1e-3
        assert 0<d[n]['omitted_branch_probability']<.01

def test_reject_ec_domain(response):
    for e,r in [(1000,.9),(30,1.2),(30,0)]:
        with pytest.raises(ValueError):ec_distribution(response,[e],r)

def test_split_ec_prior_no_duplicate(base):
    bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    shapes={n:np.ones(len(base.samples[0].counts))/len(base.samples[0].counts) for n in ['Xe124','I125']}
    s=separated_ec_spec(base,shapes,bg)
    assert s.linear_auxiliary.observation[0]==pytest.approx(base.linear_auxiliary.observation[0]-29.9)
    assert s.linear_auxiliary.covariance[0][0]==pytest.approx(base.linear_auxiliary.covariance[0][0]-6.3**2-2.7**2)
    assert list(s.auxiliary.names).count('Xe124')==1
    assert list(s.auxiliary.names).count('I125')==1

@pytest.mark.parametrize('mode',['published_rates','control_replacement'])
def test_control_counts_exclusivity_and_independent_nll(base,mode):
    s=rare_control_spec(base,INPUTS,mode=mode);e=ExperimentLikelihood(s)
    values={p.name:p.initial for p in s.parameters};values['signal_strength']=.7
    nll,g,mu,_=e._compute(e._vector(values))
    direct=float(np.sum(mu-xlogy(e.counts,mu)+gammaln(e.counts+1)))
    for a,mat in [(s.auxiliary,None),(s.linear_auxiliary,e.linear_A)]:
        pred=np.array([values[n] for n in a.names]) if mat is None else mat@e._vector(values)
        residual=pred-np.array(a.observation);cov=np.array(a.covariance)
        direct+=float(residual@np.linalg.solve(cov,residual)/2+(np.linalg.slogdet(cov)[1]+len(residual)*np.log(2*np.pi))/2)
    assert nll==pytest.approx(direct,abs=1e-8)
    assert 'MSSI' not in s.auxiliary.names
    for name in ['MSSI_wall','MSSI_rfr','MSSI_tag','accidentals']:
        i=e.index[name];h=1e-6;x=e._vector(values);xp=x.copy();xm=x.copy();xp[i]+=h;xm[i]-=h
        derivative=(e._compute(xp)[0]-e._compute(xm)[0])/(2*h)
        assert g[i]==pytest.approx(derivative,abs=2e-6,rel=2e-5)
    if mode=='control_replacement':
        assert 'accidentals' not in s.auxiliary.names
        assert len(s.samples[-1].counts)==12
        assert sum(s.samples[-1].counts)==25
        assert s.samples[-2].counts==(3,)
        means=e.evaluate(values)['samples']['MSSI_disjoint']['expected_bins']
        assert means==pytest.approx([z['expected'] for z in INPUTS['mssi']['disjoint_controls']])

def test_overlap_rejected(base):
    d=json.loads(json.dumps(INPUTS));d['mssi']['disjoint_controls'][0]['volume']='inner4p7'
    with pytest.raises(ValueError,match='overlap'):rare_control_spec(base,d,mode='control_replacement')

def test_mask_removes_expectations(base):
    keep=np.ones(len(base.samples[0].counts),bool);keep[900:950]=False
    s=masked_spec(base,'science',keep)
    assert len(s.samples[0].counts)==len(base.samples[0].counts)-50
    for old,new in zip(base.components,s.components):
        assert np.array_equal(np.asarray(old.expected_counts['science'])[keep],new.expected_counts['science'])
    assert sum(s.samples[1].counts)==sum(base.samples[1].counts)

def test_contamination_parameters_only_affect_control(base):
    s=rare_control_spec(base,INPUTS,mode='control_replacement',free_control_contamination=True)
    e=ExperimentLikelihood(s);x=e.initial.copy();_,_,m,_=e._compute(x)
    x[e.index['control_other_3']]+=2.;_,_,changed,_=e._compute(x)
    diff=changed-m;assert np.count_nonzero(diff)==1
    assert diff[e.slices['MSSI_disjoint'].start+3]==pytest.approx(2.)


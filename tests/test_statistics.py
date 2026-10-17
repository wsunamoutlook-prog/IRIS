import numpy as np
import json
import pytest
from scipy.special import gammaln
from dm_discovery.detector import response_matrix,convolve,efficiency,synthetic_dataset
from dm_discovery.likelihoods import poisson_nll,extended_nll,profiled_nll,fit_fixed_template,smoke_toys


def test_response_probability_and_efficiency_once():
    e=np.linspace(.05,38,300)
    k=response_matrix(e,np.array([-100,100]))
    np.testing.assert_allclose(k.sum(axis=0),efficiency(e),rtol=1e-14)
    r=np.ones_like(e)
    assert convolve(e,r,[-100,100],100)[0]==pytest.approx(100*np.trapezoid(efficiency(e),e))


def test_response_migration_and_finite_roi():
    e=np.array([9.9,10.,10.1])
    k=response_matrix(e,np.array([9.,10.,11.]))
    assert np.all(k>0)
    assert np.all(k.sum(axis=0)<efficiency(e))


def test_response_grid_convergence():
    edges=np.linspace(2,30,15)
    def calc(n):
        e=np.linspace(.05,38,n);return convolve(e,np.exp(-e/10),edges,1.)
    np.testing.assert_allclose(calc(512),calc(2048),rtol=2e-6)


def test_poisson_empty_bins_and_zero():
    assert poisson_nll([0,0],[1,2])==3
    assert poisson_nll([0],[0])==0
    assert np.isinf(poisson_nll([1],[0]))
    assert poisson_nll([2,0],[3,4])==pytest.approx(7-2*np.log(3)+gammaln(3))


def test_likelihood_rejects_invalid_inputs():
    with pytest.raises(ValueError):poisson_nll([1],[-1])
    with pytest.raises(ValueError):poisson_nll([.5],[1])
    with pytest.raises(ValueError):extended_nll(-1,2,[1],[1])


def test_extended_poisson_normalization():
    assert extended_nll(2,3,[1,1],[1.5,1.5])==pytest.approx(5-2*np.log(2.5))
    assert extended_nll(0,3,[],[])==3


def test_background_profile_and_signal_injection():
    b=np.array([10.,10.,10.]);s=np.array([1.,3.,8.])
    null,_=profiled_nll(b,np.zeros(3),b)
    assert null==pytest.approx(poisson_nll(b,b),abs=1e-8)
    ts,amp=fit_fixed_template(b+10*s,s,b,1.)
    assert amp==pytest.approx(10,rel=2e-4)
    assert ts>0
    ts0,amp0=fit_fixed_template(b,s,b,1.)
    assert ts0<1e-7


def test_reproducible_synthetic_and_toys():
    assert synthetic_dataset(3,1000)==synthetic_dataset(3,1000)
    b=np.array([2.,3.]);s=np.array([1.,.3]);obs=np.array([4,5])
    a=smoke_toys(b,s,obs,10,4);c=smoke_toys(b,s,obs,10,4)
    assert a==c
    assert a["global_pvalue"] is None
    assert a["p_plus_one"]>0
    assert a["binomial_95_interval"][1]>0
    assert json.loads(json.dumps(a,allow_nan=False))==a

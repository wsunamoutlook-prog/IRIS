"""Equal float objective values must not discard a converged terminal point."""
from types import SimpleNamespace
import numpy as np
import pytest
from dm_discovery.lz_ec_measured import MeasuredLikelihood
from dm_discovery import profile_refinement as pr


def rounded_objective():
    # A large constant makes the distinct small quadratic values tie exactly in
    # binary64. The derivative remains nonzero and distinguishes stationarity.
    engine=object.__new__(MeasuredLikelihood)
    engine.source_constraint=False;engine.names=['x'];engine.index={'x':0}
    engine.initial=np.array([1e-4]);engine.lower=np.array([-1.]);engine.upper=np.array([1.])
    engine.F=np.empty((0,1));engine.offsets=np.empty(0)
    engine._compute=lambda x:(float(1e9+.5*x[0]**2),x.copy(),None,None)
    engine.evaluate=lambda x:dict(nll=engine._compute(x)[0],parameters={'x':float(x[0])})
    return engine


def optimizer(monkeypatch,terminal,*,success=True,evaluate_terminal=True,late=None):
    def minimize(fun,z0,**kwargs):
        fun(z0)
        if evaluate_terminal:fun(np.array([terminal]))
        if late is not None:fun(np.array([late]))
        return SimpleNamespace(x=np.array([terminal]),success=success,message='test termination')
    monkeypatch.setattr(pr,'minimize',minimize)


def test_equal_nll_terminal_keeps_original_kkt_threshold(monkeypatch):
    engine=rounded_objective();optimizer(monkeypatch,2e-5)
    result=pr.refined_profile(engine)
    assert result['converged'] and result['kkt']==2e-5
    assert result['kkt_tolerance']==5e-5 and result['optimizer_evaluations']==2
    assert result['evaluation']['parameters']['x']==2e-5
    assert result['terminal_selection']==dict(prior_kkt=1e-4,terminal_kkt=2e-5,
        prior_nll=1e9,terminal_nll=1e9,nll_increased=False)


@pytest.mark.parametrize('terminal,success',[(6e-5,True),(2e-5,False),(2e-4,True)])
def test_unconverged_or_unsuccessful_remains_unresolved(monkeypatch,terminal,success):
    optimizer(monkeypatch,terminal,success=success)
    result=pr.refined_profile(rounded_objective())
    assert not result['converged'] and result['kkt']>5e-5


def test_higher_nll_never_accepted_even_with_lower_kkt(monkeypatch):
    engine=rounded_objective()
    engine._compute=lambda x:(1e9 if x[0]==1e-4 else np.nextafter(1e9,np.inf),x.copy(),None,None)
    optimizer(monkeypatch,2e-5)
    result=pr.refined_profile(engine)
    assert not result['converged'] and result['evaluation']['nll']==1e9
    assert result['terminal_selection'] is None


@pytest.mark.parametrize('budget,converged,calls',[(2,False,2),(3,True,3)])
def test_terminal_recheck_respects_existing_evaluation_budget(monkeypatch,budget,converged,calls):
    optimizer(monkeypatch,2e-5,evaluate_terminal=False,late=3e-4)
    result=pr.refined_profile(rounded_objective(),max_evaluations=budget)
    assert result['converged']==converged and result['optimizer_evaluations']==calls


def test_terminal_recheck_does_not_mix_previous_kkt_with_different_best(monkeypatch):
    engine=rounded_objective()
    engine._compute=lambda x:(1e9 if x[0]==1e-4 else 1e9-1.,x.copy(),None,None)
    optimizer(monkeypatch,2e-4,evaluate_terminal=False)
    result=pr.refined_profile(engine)
    assert not result['converged'] and result['kkt']==1e-4
    assert result['evaluation']['nll']==1e9 and result['terminal_selection'] is None


def test_existing_converged_best_is_unchanged(monkeypatch):
    engine=rounded_objective();engine.initial=np.array([1e-5])
    optimizer(monkeypatch,2e-5)
    result=pr.refined_profile(engine)
    assert result['converged'] and result['kkt']==1e-5
    assert result['terminal_selection'] is None and result['optimizer_evaluations']==2

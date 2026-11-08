"""Search-only adapter parity; mathematical objectives, not physical inference."""
import numpy as np
import pytest
from scipy.optimize import differential_evolution as scipy_de
from dm_discovery.scored_de import differential_evolution


@pytest.mark.parametrize('mode',['all_scored','initially_unscorable','mixed'])
def test_guard_only_changes_all_unscorable_stopping_and_exact_budget(mode):
    bounds=[(-1.,1.),(-2.,2.)];pop=np.random.default_rng(12).uniform([-1.,-2.],[1.,2.],(25,2))
    trajectories=[];results=[]
    for guarded in (False,True):
        seen=[];scored=[]
        def objective(x):
            seen.append(x.tolist())
            if mode=='initially_unscorable' and len(seen)<=50:return 1e100
            if mode=='mixed' and x[0]<0:return 1e100
            score=float((x[0]-.31415)**2+(x[1]-.9265)**2)
            scored.append(score);return score
        kw=dict(init=pop.copy(),rng=np.random.default_rng(912),maxiter=15,
            polish=False,tol=0,atol=0,updating='deferred')
        result=(differential_evolution(objective,bounds,can_converge=lambda:bool(scored),**kw)
            if guarded else scipy_de(objective,bounds,**kw))
        trajectories.append(seen);results.append(result)
    if mode=='initially_unscorable':
        assert len(trajectories[0])==50 and results[0].success
        assert len(trajectories[1])==400 and results[1].fun<.01
        assert trajectories[0]==trajectories[1][:50]
    else:
        assert trajectories[0]==trajectories[1] and len(trajectories[1])==400
        assert results[0].fun==results[1].fun and results[0].message==results[1].message

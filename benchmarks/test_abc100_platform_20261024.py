import importlib.util
from pathlib import Path
import copy
import numpy as np
import pytest

spec=importlib.util.spec_from_file_location('check_platform',Path(__file__).with_name('abc100_platform_check_20261024.py'))
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def fixture():
    arrays={k:np.ones((2,2)) for k in ('weights','probabilities','expected')}
    arrays.update(count=np.array(1.),nll=np.array(3.))
    fit=dict(status='scored',q=2.,selected_signal_count=1.,fit=dict(nll=3.,converged=True,
        profile_diagnostics=dict(kkt_tolerance=5e-5,attempts=[{'kkt':1e-6}])))
    return arrays,fit

def test_profiled_parameter_roundoff_is_separate_from_fixed_physics():
    a,f=fixture();g=copy.deepcopy(f);g['selected_signal_count']+=1e-7
    assert module.compare(a,a,g,f,3.)['profiled_signal_strength_relative_difference']>2e-8

@pytest.mark.parametrize('bad',['weights','probabilities','expected','count','nll','q','convergence','kkt','recomputed'])
def test_physics_or_profile_mismatch_still_blocks(bad):
    a,f=fixture();b=copy.deepcopy(a);g=copy.deepcopy(f);nll=3.
    if bad in b:b[bad]=b[bad]*2
    elif bad=='q':g['q']=3.
    elif bad=='convergence':g['fit']['converged']=False
    elif bad=='kkt':g['fit']['profile_diagnostics']['attempts'][0]['kkt']=.1
    elif bad=='recomputed':nll=4.
    with pytest.raises(AssertionError):module.compare(a,b,g,f,nll)

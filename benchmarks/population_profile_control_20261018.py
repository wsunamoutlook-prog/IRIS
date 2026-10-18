"""Offline evaluator contract regression: no fake reward or coupling fit.

The likelihood is a controlled stub. This is labelled mock integration, not
an experimental fit, and cannot establish physical correctness of a spectrum.
"""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import argparse
import numpy as np
from dm_discovery.incoming_population import IncomingPopulation
from dm_discovery.known_models import higgsino_transition
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.f_nuclear import write
from dm_discovery.f_lz_latest import LatestFEvaluator

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[1];requests=[]
    class Likelihood:
        upper=np.array([100.]);index={'signal_strength':0};likelihood_hash='stub'
        def profile(self,fixed=None,warm=None):
            requests.append(fixed)
            assert fixed=={'signal_strength':2.}
            return dict(converged=True,optimizer_evaluations=1,evaluation=dict(nll=11.,parameters={'signal_strength':2.}))
    e=object.__new__(LatestFEvaluator);e.root=root;e.kernels=None;e.spinbank=None;e.contract={}
    e.null=dict(converged=True,evaluation=dict(nll=10.,parameters={'signal_strength':0.}))
    e.make=lambda signal:Likelihood()
    c=higgsino_transition().model_copy(update={'population':IncomingPopulation(mode='source_free_two_state',incoming_mass_fraction=None,age_seconds=4.35e17,decay_model='pure_higgsino_W_loop')})
    theory=dict(status='passed_finite_domain',partial_waves={'proton':{'points':[dict(max_abs_eigenvalue=.01)]}},active_chart_directions=[0])
    ns='dm_discovery.f_lz_latest.'
    with patch(ns+'candidate_audit',return_value=theory),patch(ns+'compile_nr',return_value=(None,None)),patch(ns+'matching_audit',return_value={'maximum_relative_error':0}),patch(ns+'signal_bank',return_value=(SimpleNamespace(coefficients=np.ones((1,))),dict(reference_selected_count=2.,operators=[1]),{})):
        result=e.evaluate(c,a.output/'stub_fit')
    assert result['normalization']=='fixed_particle' and result['amplitude_scale']==1.
    assert result['likelihood_improvement']==-2. and result['reward']<0
    write(a.output/'summary.json',dict(status='passed',inference_tier='synthetic_test',dataset_hash=None,
        evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(root),mock_likelihood=True,experimental_fit=False,
        assertions=['fixed particle count passed to optimizer','amplitude scale remains one','worse fixed particle allowed signed negative score, not a nested-null numerical failure'],profile_requests=requests))
    print('passed: fixed normalization and signed mock score')

if __name__=='__main__':main()

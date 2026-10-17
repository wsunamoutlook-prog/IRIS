"""Two-seed finite DE scout for F(t), a proposal heuristic, NOT a likelihood.

Maximize the smaller conditional candidate-bin probability in the two prepared
NR responses. The selected proposals must subsequently be profiled against all
science/control data. This heuristic uses the candidate and is not held-out.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
from scipy.optimize import differential_evolution
from dm_discovery.amplitude_observables import DensityAmplitude, recoil_rate
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
from amplitude_lz_campaign import ROOT, load_prepared, validate_current, write


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();validate_current();campaign=ROOT/args.campaign;out=ROOT/args.output
    memory=campaign/'memory.json';out.mkdir(parents=True,exist_ok=False)
    protocol=dict(parameter_names=['delta_keV','t_dressing_coefficient'],bounds=[[200,365],[-4,4]],
        fixed=dict(mass_GeV=1000,polynomial_constant=1,q_reference_GeV=.25),
        seeds=[20261011,20261012],maxiter=8,popsize=5,polish=False,max_objective_evaluations=180,
        objective='-log(min conditional probability of observed candidate bin across two declared NR proxies))',
        inference_tier='approximate_recast',experimental_likelihood=False,
        interpretation='Proposal heuristic; no background fit, no discovery statistic, no exclusion',
        local_pvalue=None,global_pvalue=None,provider_calls=0,
        parent_memory_sha256=hashlib.sha256(memory.read_bytes()).hexdigest(),
        dataset_hash=json.loads(memory.read_text())['dataset_hash'],
        source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION)
    write(out/'protocol.json',protocol);shutil.copy2(__file__,out/Path(__file__).name)
    prepared=[load_prepared(campaign,k) for k in ['moment_baseline','latent_both']]
    energy=prepared[0]['nr_energy'];w=np.ones(len(energy));w[[0,-1]]*=.5
    projectors=[]
    for t in prepared:
        i=np.searchsorted(t['x_edges'],540.07916)-1;j=np.searchsorted(t['y_edges'],3.966964)-1
        projectors.append((w*t['kernel'][:,i,j],w*t['kernel'].sum((1,2))))
    evaluations=[];results=[]
    for seed in protocol['seeds']:
        def objective(x):
            if len(evaluations)>=180:raise RuntimeError('Hard finite DE budget exhausted')
            card=DensityAmplitude(form='polynomial',delta_keV=float(x[0]),polynomial=(1.,float(x[1])))
            r=recoil_rate(card,energy)
            probabilities=[float(a@r/(b@r)) for a,b in projectors]
            if min(probabilities)<=0:raise ArithmeticError('Unresolved conditional spectrum')
            score=float(-np.log(min(probabilities)))
            evaluations.append(dict(seed=seed,delta_keV=float(x[0]),coefficient=float(x[1]),
                                    probabilities=probabilities,objective=score))
            return score
        fit=differential_evolution(objective,protocol['bounds'],seed=seed,maxiter=8,popsize=5,
                                   polish=False,tol=1e-5,atol=1e-8,workers=1,updating='immediate')
        results.append(dict(seed=seed,x=fit.x,objective=fit.fun,nfev=fit.nfev,
                            optimizer_success=bool(fit.success),message=str(fit.message)))
    write(out/'evaluations.json',evaluations)
    write(out/'summary.json',dict(results=results,objective_evaluations=len(evaluations),
        structures=1,experimental_profile_fits=0,global_pvalue=None,source_hash=source_fingerprint(ROOT),
        dataset_hash=protocol['dataset_hash'],evaluator_version=EVALUATOR_VERSION,
        inference_tier='approximate_recast',search_optimality_certified=False))
    print(json.dumps(dict(results=results,objective_evaluations=len(evaluations)),default=lambda x:x.tolist(),indent=2))


if __name__=='__main__':main()

import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
import json
from pathlib import Path
import numpy as np
from scipy.optimize import nnls
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.spin_one import VectorSpace
from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator,engine_for
from cluster.ac_sm200_20261103 import config
import dm_discovery.profile_refinement as pr
import sys
root=Path(sys.argv[1]);folder=Path(sys.argv[2]);run=root.parent/'prompt_campaign1/run_A'
import importlib.util
spec=importlib.util.spec_from_file_location('dm_discovery.profile_refinement_repaired',folder/'profile_refinement.py')
pr=importlib.util.module_from_spec(spec);spec.loader.exec_module(pr)
row=json.loads((run/'rounds/0003.json').read_text())
points=json.loads((run/row['points_ref']['path']).read_text())
card=VectorSpace.model_validate(next(p['result']['card'] for p in points if p['result']['status']=='numerical_unresolved'))
ledger=[json.loads(s) for s in (run/'work.jsonl').read_text().splitlines()]
records=[]
for record in ledger:
    if record['event']=='reserved' and record['kind']=='profile' and record['identity'].get('label')==card.identity:
        records.append({'reservation':record,'result':json.loads((run/'work/profile'/(record['key']+'.json')).read_text())})
records.sort(key=lambda x:x['reservation']['identity']['attempt'])
evidence={'experiment':json.loads((root/'expected_SM_experiment.json').read_text())}
evaluator=SMCompetitionEvaluator(root,js.runtime_config(config('A')),None)
print(json.dumps({'stage':'building exact frozen forward','experiment_equal':digest(evaluator.contract)==digest(evidence['experiment'])}),flush=True)
from dm_discovery.parallel_forward import attach
attach(evaluator,json.loads((run/'parallel_forward_arrays/manifest.json').read_text()))
tensor,audit,_=evaluator.forwards['vector'](card)
np.savez(folder/'failing_signal_tensor.npz',coefficients=tensor.coefficients)
engine=engine_for(evaluator.exp,tensor,'reference');engine.upper[engine.index['signal_strength']]=100.
engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,upper=100.,normalization='profiled_amplitude'))
print(json.dumps({'stage':'engine','same_likelihood':engine.likelihood_hash==records[0]['reservation']['identity']['likelihood']}),flush=True)
old=records[0]['result']['value']['evaluation']
xold=np.array([old['parameters'][n] for n in engine.names]);eold=engine.evaluate(xold)
print(json.dumps({'frozen_prediction_max_abs_error':float(np.max(np.abs(np.array(old['expected'])-eold['expected']))),'frozen_nll_error':eold['nll']-old['nll'],'frozen_gradient_max_abs_error':float(np.max(np.abs(np.array(old['gradient'])-eold['gradient'])))}),flush=True)
assert np.allclose(old['expected'],eold['expected'],rtol=1e-12,atol=1e-14)
assert abs(eold['nll']-old['nll'])<1e-9
assert np.allclose(old['gradient'],eold['gradient'],rtol=1e-8,atol=1e-9)
fixed={'neutron_total':0.,'Xe124':1.};free=np.array([i for i,n in enumerate(engine.names) if n not in fixed])
F=engine.F[:,free]
def stationary(x):
    g=engine._compute(x)[1][free];normals=[]
    for j,i in enumerate(free):
        v=np.eye(len(free))[j]
        if x[i]-engine.lower[i]<=1e-7:normals.append(v)
        if engine.upper[i]-x[i]<=1e-7:normals.append(-v)
    for j,f in enumerate(engine.offsets+engine.F@x):
        if f<=1e-7:normals.append(F[j])
        if 1-f<=1e-7:normals.append(-F[j])
    if normals:
        A=np.array(normals).T;g=g-A@nnls(A,g,maxiter=10000)[0]
    return float(np.max(np.abs(g)))
original=pr.minimize;captured=[]
def trace(fun,z0,**kw):
    r=original(fun,z0,**kw);captured.append(r);return r
pr.minimize=trace;out=[]
for record in records:
    key=record['reservation']['identity'];fit=pr.refined_profile(engine,key['fixed'],warm=key['warm'],objective_tolerance=key['objective_tolerance'],max_evaluations=5000,tolerance=5e-5)
    x=np.array([fit['evaluation']['parameters'][n] for n in engine.names]);final=x.copy();final[free]=captured[-1].x
    row={'attempt':key['attempt'],'fit_nll':fit['evaluation']['nll'],'fit_kkt':fit['kkt'],'fit_converged':fit['converged'],'terminal_nll':engine._compute(final)[0],'terminal_kkt':stationary(final),'terminal_success':bool(captured[-1].success),'max_parameter_difference':float(np.max(np.abs(x-final))),'fit':fit,'terminal_parameters':dict(zip(engine.names,map(float,final)))}
    out.append(row);print(json.dumps({k:v for k,v in row.items() if k not in ('fit','terminal_parameters')}),flush=True)
(folder/'profile_terminal_repaired_cluster_20261104.json').write_text(json.dumps({'same_likelihood_hash':engine.likelihood_hash==records[0]['reservation']['identity']['likelihood'],'frozen_prediction_equivalence_checked':True,'card_identity':card.identity,'attempts':out},indent=2))

"""Recover the saved ER-only fit with bounded conditional-coordinate warm start.

No threshold relaxation, changed likelihood or manually selected result.
Saved templates are checked against their complete original likelihood spec.
"""
import argparse,json,hashlib,shutil
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from lz_2d_fixed_model import ROOT,fit_case,write
from lz_response_refinement import HybridResponse
from dm_discovery.experiment_likelihood import ExperimentLikelihood,ExperimentSpec
from dm_discovery.lz_2d_approx import MomentResponse,make_spec
from dm_discovery.lz_response_latent import LatentResponse
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    run=ROOT/a.run;out=ROOT/a.output;out.mkdir(exist_ok=False,parents=True)
    path=run/'latent_ER_only';original=json.loads((path/'likelihood_spec.json').read_text())
    failure=json.loads((path/'failure.json').read_text())
    if failure['source_hash']!=source_fingerprint(ROOT):raise ValueError('Source changed')
    spec=ExperimentSpec.model_validate(original);engine=ExperimentLikelihood(spec)
    files=sorted(path.glob('fit_*.json'));last=json.loads(files[-1].read_text())
    x=engine._vector(last['evaluation']['parameter_values']);initial=x.copy();initial_nll=engine._compute(x)[0];calls=0
    write(out/'protocol.json',dict(reason=failure['reason'],method='Three alternating bounded conditional derivative roots for two tagging nuisances, used ONLY as initial values; all nuisances remain free in the subsequent profile.',
        gradient_tolerance_unchanged=5e-5,max_coordinate_root_iterations=50,rounding_nll_tolerance=1e-10,
        original_templates_sha256=hashlib.sha256((path/'templates.npz').read_bytes()).hexdigest(),
        source_hash=source_fingerprint(ROOT),inference_tier='approximate_recast',evaluator_version=EVALUATOR_VERSION))
    for sweep in range(3):
        for name,other in [('lambda_PN','lambda_DN'),('lambda_DN','lambda_PN')]:
            j=engine.index[name];hi=1-x[engine.index[other]]
            def gradient(v):
                nonlocal calls
                z=x.copy();z[j]=v;calls+=1
                return engine._compute(z)[1][j]
            if gradient(0)>=0:x[j]=0
            elif gradient(hi)<=0:x[j]=hi
            else:x[j]=brentq(gradient,0,hi,xtol=1e-14,rtol=1e-14,maxiter=50)
    new_nll=engine._compute(x)[0]
    if new_nll>initial_nll+1e-10:raise ArithmeticError('Warm-start polish increased NLL')
    values=dict(zip(engine.names,map(float,x)))
    write(out/'coordinate_warm_start.json',dict(initial_nll=initial_nll,polished_nll=new_nll,
        parameter_changes={n:float(x[i]-initial[i]) for i,n in enumerate(engine.names) if x[i]!=initial[i]},
        objective_calls=calls,values=values))
    old=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    er=LatentResponse(ROOT/'benchmarks/lz_latent_response_v1_20261010');response=HybridResponse(er,old)
    baseline=json.loads((run/'moment_baseline/summary.json').read_text())
    with np.load(path/'templates.npz') as a:t={k:a[k] for k in a.files}
    t.update(scenario='nominal',settings={},efficiency_model='published_anchors',high_efficiency_width=10.,
        selected_signal_at_lambda_0p01=baseline['selected_signal_at_c1s_vH2_0p1'],
        selected_extrapolated_nr_fraction=baseline['response_extrapolated_above_330_fraction'],
        selected_last_20keV_fraction=baseline['response_last_20keV_fraction'],
        response_hash=response.sha256,response_assumptions=response.assumptions)
    data=load_observations(ROOT/DEFAULT_ARCHIVE);bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    rebuilt=make_spec(data,t,bg).model_dump(mode='json')
    if rebuilt!=original:raise ValueError('Saved template reconstruction changed the likelihood')
    shutil.copy2(__file__,out/Path(__file__).name)
    shutil.copy2(ROOT/'benchmarks/lz_2d_fixed_model.py',out/'lz_2d_fixed_model.py')
    s,_=fit_case(data,bg,response,out/'latent_ER_only',prepared_templates=t,initial_values=values)
    write(out/'summary.json',dict(result=s,recovered_case='latent_ER_only',original_run=str(run),
        source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',
        response_hash=response.sha256,coordinate_objective_calls=calls,likelihood_unchanged_except_initial_values=True,
        original_failure_preserved=True,global_pvalue=None,official_reproduction=False))

if __name__=='__main__':main()

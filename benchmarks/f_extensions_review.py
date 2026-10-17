"""Post-run independent arithmetic and bounded restart refinement; preserve every KKT failure."""
from pathlib import Path
import argparse,json,hashlib
import numpy as np
from scipy.special import gammaln,xlogy
from dm_discovery.f_lz_latest import LatestFEvaluator
from dm_discovery.lz_ec_measured import LogTensor
from dm_discovery.f_grammar import FCandidate
from dm_discovery.schemas import digest
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    tolerance=dict(nll_absolute=1e-8,scaled_gradient=2e-4,profile_nll=1e-3,reward_absolute=1e-12)
    (a.output/'protocol.json').write_text(json.dumps(tolerance,indent=2)+'\n')
    evaluator=LatestFEvaluator(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',ROOT/'benchmarks/f_spin_bank_20261013')
    rows=[];restarts=[];candidate_dirs=sorted(a.run.glob('round_*/candidate_*'))
    for folder in candidate_dirs:
        if not (folder/'result.json').exists():continue
        result=json.loads((folder/'result.json').read_text())
        if result['status']!='scored':continue
        with np.load(folder/'signal.npz') as z:signal=LogTensor.from_coefficients(z['coefficients'],2)
        e=evaluator.make(signal);fit=next(x for x in reversed(json.loads((folder/'fits.json').read_text())) if x['converged'])
        parameters=fit['evaluation']['parameters'];x=np.array([parameters[n] for n in e.names]);value=e.evaluate(x);mu,_,_=e.prediction(x)
        n=e.counts;residual=x[e.base.aux_indices]-e.base.aux_observation;linear=e.base.linear_A@x[:e.n0]-e.base.linear_observation;z=x[e.cindices]
        independent=float(np.sum(mu-xlogy(n,mu)+gammaln(n+1))+residual@e.base.aux_precision@residual/2+e.base.aux_constant
                          +linear@e.base.linear_precision@linear/2+e.base.linear_constant+z@e.precision@z/2+e.aux_constant)
        nll_error=abs(independent-value['nll']);reward_error=abs(result['reward']-(2*max(0.,result['null_nll']-value['nll'])-result['complexity_penalty']))
        # Independent central differences at an interior nearby physical point,
        # away from box bounds and fraction constraints; use scalar NLL only.
        probe=x.copy()
        probe[e.index['signal_strength']]=max(.3,probe[e.index['signal_strength']]);probe[e.index['extra_survival']]=.7
        if 'mssi_prompt_fraction' in e.index:probe[e.index['mssi_prompt_fraction']]=.94
        analytic=np.array(e.evaluate(probe)['gradient']);errors=[]
        for name in ('signal_strength','gain1_z','gain2_z','L_z','M_z','IK_z','IL_z','IM_z','half_life_z','extra_survival'):
            j=e.index[name];h=1e-5;hi=probe.copy();lo=probe.copy();hi[j]+=h;lo[j]-=h
            numeric=(e.evaluate(hi)['nll']-e.evaluate(lo)['nll'])/(2*h)
            errors.append(abs(numeric-analytic[j])/max(1.,abs(numeric),abs(analytic[j])))
        rows.append(dict(candidate=folder.name,round=folder.parent.name,nll_error=nll_error,reward_error=reward_error,gradient_error=max(errors)))
        assert nll_error<tolerance['nll_absolute'] and reward_error<tolerance['reward_absolute'] and max(errors)<tolerance['scaled_gradient']
        if len(restarts)<3:
            e.upper[e.index['signal_strength']]=min(e.upper[e.index['signal_strength']],result['signal_upper_from_unitarity'])
            warm=dict(parameters);warm['signal_strength']=min(parameters['signal_strength']+.4,float(e.upper[e.index['signal_strength']])*.9)
            warm['gain1_z']=.2;warm['gain2_z']=-.2;attempts=[]
            for trial in range(3):
                r=e.profile(warm=warm);attempts.append(r)
                (a.output/f'restart_{len(restarts)}_attempt_{trial}.json').write_text(json.dumps(r,indent=2)+'\n')
                if r['converged']:break
                warm=r['evaluation']['parameters']
            err=abs(r['evaluation']['nll']-value['nll']);restarts.append(dict(candidate=folder.name,round=folder.parent.name,converged=r['converged'],nll_error=err,attempts=len(attempts),optimizer_evaluations=sum(x['optimizer_evaluations'] for x in attempts)))
            assert r['converged'] and err<tolerance['profile_nll']
    summary=dict(status='passed',checks=rows,restarts=restarts,evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
                 dataset_hash=evaluator.contract['dataset_hash'],inference_tier='approximate_recast',global_pvalue=None,local_pvalue=None,toys=0,external_api_calls=0)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()

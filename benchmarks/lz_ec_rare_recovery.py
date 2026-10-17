"""Twelve bounded synthetic recovery fits, not significance calibration."""
from pathlib import Path
import argparse,json,copy
import numpy as np
from amplitude_lz_campaign import ROOT,write,validate_current
from lz_public_conditional import fit
from dm_discovery.experiment_likelihood import ExperimentSpec,ExperimentLikelihood
from dm_discovery.search import source_fingerprint

def run(analysis,out):
    validate_current();out.mkdir(parents=True,exist_ok=False)
    cfg=json.loads((analysis/'config.json').read_text());cid='r1_constant_delta350'
    truth_spec=ExperimentSpec.model_validate_json((analysis/'EC_q0p9'/cid/'spec.json').read_text())
    alternate=ExperimentSpec.model_validate_json((analysis/'control_replacement'/cid/'spec.json').read_text())
    null=json.loads((analysis/'EC_q0p9/null/attempt_1.json').read_text())['evaluation']['parameter_values']
    e=ExperimentLikelihood(truth_spec);results=[]
    for signal in [0.,1.,5.]:
        for seed in [123,987]:
            rng=np.random.default_rng(seed+int(signal)*1000);values=null|{'signal_strength':signal}
            _,_,mu,_=e._compute(e._vector(values))
            d=truth_spec.model_dump(mode='json')
            for s in d['samples']:s['counts']=rng.poisson(mu[e.slices[s['name']]]).tolist()
            a=d['auxiliary'];center=[values[n] for n in a['names']]
            a['observation']=rng.multivariate_normal(center,a['covariance']).tolist()
            la=d['linear_auxiliary'];center=e.linear_A@e._vector(values)
            la['observation']=rng.multivariate_normal(center,la['covariance']).tolist()
            d['inference_tier']='synthetic_test';d['observations_kind']='synthetic'
            d['data_source_hash']=f'synthetic-EC-{signal}-{seed}'
            wrong=alternate.model_dump(mode='json')
            wrong['samples']=copy.deepcopy(d['samples']);wrong['inference_tier']='synthetic_test'
            wrong['observations_kind']='synthetic';wrong['data_source_hash']=d['data_source_hash']
            observed=dict(zip(a['names'],a['observation']))
            wrong['auxiliary']['observation']=[observed[n] for n in wrong['auxiliary']['names']]
            # A single consistent transformed auxiliary draw, not a second sample:
            # aggregate ER = residual ER + 21*Xe124 + 8.9*I125.
            wrong['linear_auxiliary']['observation']=[la['observation'][0]+21*observed['Xe124']+8.9*observed['I125']]
            for kind,card in [('correct_EC',d),('EC_aggregated',wrong)]:
                spec=ExperimentSpec.model_validate(card);dest=out/f'mu{signal:g}_seed{seed}_{kind}'
                dest.mkdir();write(dest/'spec.json',spec.model_dump(mode='json'))
                r=fit(spec,{},dest/'fit',cfg)
                results.append(dict(injected_signal=signal,seed=seed,model=kind,
                    recovered_signal=r['evaluation']['parameter_values']['signal_strength'],nll=r['evaluation']['nll'],
                    kkt=r['kkt_residual'],converged=r['converged']))
                write(out/'recovery.json',dict(status='in_progress',results=results,inference_tier='synthetic_test'))
                print('recovery',signal,seed,kind,flush=True)
    write(out/'recovery.json',dict(status='completed',results=results,inference_tier='synthetic_test',
        source_hash=source_fingerprint(ROOT),independent_toy_datasets=6,fits=12,global_pvalue=None,local_pvalue=None,
        limitation='Small recovery/misspecification diagnostic, no coverage, bias ensemble or significance claim.'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--analysis',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.analysis,a.output)


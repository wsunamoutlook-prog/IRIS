"""Declared finite interpolation of the EC tail stress, no calibrated tail prior."""
from pathlib import Path
import argparse,json
import numpy as np
from amplitude_lz_campaign import ROOT,write,validate_current,load_prepared,signal_template
from lz_public_conditional import fit
from lz_ec_rare import build_spec
from dm_discovery.lz_2d_approx import MomentResponse
from dm_discovery.lz_ec_background import ec_templates
from dm_discovery.lz_experiment import load_observations,DEFAULT_ARCHIVE
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.search import source_fingerprint

def run(analysis,out):
    validate_current();out.mkdir(parents=True,exist_ok=False)
    cfg=json.loads((analysis/'config.json').read_text())
    protocol=dict(fractions=[.0001,.001,.003],candidates=['r1_constant_delta350','r2_q2_elastic'],
        added_profiles=9,purpose='resolve transition between already-completed 0 and .01 endpoints',
        empirical_confidence_interval=False,source_hash=source_fingerprint(ROOT))
    write(out/'protocol.json',protocol)
    base=load_prepared(ROOT/cfg['campaign'],'moment_baseline')
    inputs=json.loads((ROOT/cfg['inputs']).read_text());bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    data=load_observations(ROOT/DEFAULT_ARCHIVE);response=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    rows=[]
    for fraction in protocol['fractions']:
        condition=dict(name='tail_'+str(fraction),controls='control_replacement',ec_ratio=.9,ec_tail=fraction)
        cd=out/condition['name'];cd.mkdir()
        shapes,diag=ec_templates(response,inputs,base['x_edges'],base['y_edges'],tail_fraction=fraction,order=48)
        fine,_=ec_templates(response,inputs,base['x_edges'],base['y_edges'],tail_fraction=fraction,order=96)
        if max(abs(shapes[n]-fine[n]).sum() for n in shapes)>1e-3:raise ArithmeticError('Quadrature')
        write(cd/'EC_response.json',diag);null=None
        for cid in protocol['candidates']:
            card=DensityAmplitude.model_validate_json((analysis/'EC_q0p9'/cid/'card.json').read_text())
            spec=build_spec(data,signal_template(card,base,.5),bg,inputs,condition,shapes)
            path=cd/cid;path.mkdir();write(path/'spec.json',spec.model_dump(mode='json'))
            if null is None:
                nd=spec.model_dump(mode='json')
                for c in nd['components']:
                    if c['normalization']=='signal_strength':c['expected_counts']={k:[0.]*len(v) for k,v in c['expected_counts'].items()}
                ns=ExperimentSpec.model_validate(nd);write(cd/'null_spec.json',ns.model_dump(mode='json'))
                null=fit(ns,{'signal_strength':0.},cd/'null',cfg)
            best=fit(spec,{},path/'fit',cfg,null['evaluation']['parameter_values'])
            dn=null['evaluation']['nll']-best['evaluation']['nll']
            if dn < -1e-6:raise ArithmeticError('Nested fit failed')
            rows.append(dict(fraction=fraction,candidate=cid,q0=2*max(dn,0.),
                selected_signal=best['evaluation']['parameter_values']['signal_strength'],
                null_nll=null['evaluation']['nll'],best_nll=best['evaluation']['nll']))
            write(out/'curve.json',dict(results=rows,inference_tier='approximate_recast',global_pvalue=None,local_pvalue=None))
            print('tail curve',fraction,cid,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--analysis',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();run(a.analysis,a.output)


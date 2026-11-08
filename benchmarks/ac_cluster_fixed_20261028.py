"""Three fixed numerical controls, no model/parameter search or API."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import argparse,json
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import ParameterPoint
from dm_discovery.three_spin_policy import catalog,materialize_point
from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
from cluster.ac100_runner_20261028 import config
from dm_discovery.schemas import digest


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--reference',type=Path);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];a.output.mkdir(parents=True,exist_ok=False)
    validation=json.loads((root/'logs/validation_summary.json').read_text())
    assert validation['status']=='passed' and validation['source_hash']==js.source_fingerprint(root)
    cfg=js.runtime_config(config('C',rounds=1,workers=1));ledger=js.JointLedger(a.output,cfg);e=ThreeSpinEvaluator(root,cfg,ledger);rows=[]
    for f,n in [('scalar','S'),('fermion','SS'),('vector','I_S')]:
        r=next(v for v in catalog() if v['family']==f and v['old_name']==n)
        pt=ParameterPoint(label='control',mass_GeV=1000,splitting_coordinate=0,
            selected=[dict(tensor_id=r['id'],degree=0,proton0=1,neutron0=1,proton1=0,neutron1=0)])
        ctx=dict(policy=dict(family=f,branch='elastic',allowed=[r],forced_support=[r['id']]))
        item=materialize_point(pt,ctx,'control_'+f,'Fixed shared NR scalar-density control; not a search seed')
        result=e.evaluate(item,item.card());js.immutable(a.output/(f+'.json'),result)
        assert result['status']=='scored'
        fb=result['fit_feedback_summary'];assert abs(result['q']-fb['q_bins']-fb['q_aux'])<1e-7
        # The profiled normalization can land at zero: also compare the
        # nonzero pre-profile signal and partial-wave calculation.
        assert result['reference_selected_count']>0
        rows.append(dict(family=f,q=result['q'],q_bins=fb['q_bins'],q_aux=fb['q_aux'],count=result['selected_signal_count'],
            reference_count=result['reference_selected_count'],partial_wave=result['unitarity']['largest']))
    if a.reference:
        ref=json.loads(a.reference.read_text());assert digest(e.contract)==ref['experiment_hash']
        for r,s in zip(rows,ref['rows']):
            assert r['family']==s['family']
            for k in ('q','q_bins','q_aux','count','reference_count','partial_wave'):assert abs(r[k]-s[k])<=1e-5*max(1.,abs(s[k])),(r,s,k)
    summary=dict(status='passed',source_hash=js.source_fingerprint(root),experiment_hash=digest(e.contract),rows=rows,
        points_outside_search_budget=3,external_api_calls=0,inference_tier='approximate_recast',global_pvalue=None,
        scope='Numerical platform controls only; no independent detector validation',comparison_tolerance=1e-5)
    js.immutable(a.output/'summary.json',summary);print(json.dumps(summary,indent=2))


if __name__=='__main__':main()

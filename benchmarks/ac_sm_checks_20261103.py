"""Bounded real-input SM integration controls; no search and no provider calls."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import argparse
import json
import time
from pathlib import Path
import numpy as np
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.joint_search import JointLedger,runtime_config,immutable
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import Halo,digest
from dm_discovery.joint_policy import ParameterPoint
from dm_discovery.three_spin_policy import catalog,materialize_point
from dm_discovery.splitting_domain import endothermic_limit_keV
from dm_discovery.sm_competition import SCENARIOS,Choice
from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
from dm_discovery.parallel_de import ParallelDEPool
from cluster.a_agent_structure import config

ROOT=Path(__file__).resolve().parents[1]


def control(family,scenario,delta=0.,mass=1000.):
    name=dict(scalar='S',fermion='SS',vector='I_S')[family]
    row=next(r for r in catalog() if r['family']==family and r['old_name']==name)
    pt=ParameterPoint(label='control',mass_GeV=mass,
        splitting_coordinate=delta/endothermic_limit_keV(mass,Halo()) if delta else 0.,
        selected=[dict(tensor_id=row['id'],degree=0,proton0=1.,neutron0=1.,proton1=0.,neutron1=0.)])
    ctx=dict(policy=dict(family=family,branch='endo' if delta else 'elastic',allowed=[row],forced_support=[row['id']]))
    return materialize_point(pt,ctx,'SM_control_'+family,'Fixed integration control, not a search seed').model_copy(update={'sm_scenario':scenario})


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--fixed-reference',type=Path,required=True);args=parser.parse_args()
    source=source_fingerprint(ROOT)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    assert validation['status']=='passed' and validation['source_hash']==source
    reference=json.loads(args.fixed_reference.read_text())
    assert reference['status']=='passed' and reference['source_hash']==source
    out=args.output;out.mkdir(parents=True,exist_ok=False)
    cfg=runtime_config(config(1,2,sm_competition=True)).model_copy(update={
        'max_de_calls':12,'max_physics_calls':12,'max_profile_calls':72,
        'max_total_reserved_evaluations':360000})
    ledger=JointLedger(out,cfg);e=SMCompetitionEvaluator(ROOT,cfg,ledger)
    immutable(out/'contract.json',e.contract);rows=[]
    def progress(stage,**data):
        row=dict(utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),stage=stage,**data)
        with (out/'progress.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
        print(json.dumps(row),flush=True)
    progress('six_background_null_profiles_start')
    nulls=e.ensure_null();immutable(out/'null_profiles.json',nulls)
    assert all(n['status']=='scored' for n in nulls.values()),{s:n['status'] for s,n in nulls.items()}
    for s in SCENARIOS:
        choice=Choice(kind='background_only',scenario=s,focus='neutron',rationale='Fixed integration check',
            companion_prediction='Joint science and independent controls',required_inputs=[])
        r=e.background(choice);immutable(out/('background_'+s+'.json'),r)
        assert r['q']==r['reward']==0. and r['diagnostics']['independent_nll_error']<1e-8
        progress('background_passed',scenario=s,nll=r['diagnostics']['nll'])
    def verify(item,row):
        assert row['status']=='scored',row
        assert row['background_scenario']==item.sm_scenario
        fb=row['fit_feedback_summary']
        assert abs(row['q']-fb['q_bins']-fb['q_aux'])<1e-7
        assert abs(row['q']-2*(row['paired_null_nll']-row['fit']['nll']))<1e-8
        assert row['paired_null_hash']==digest(nulls[item.sm_scenario]['fit'])
        assert row['global_pvalue'] is None and row['inference_tier']=='approximate_recast'
        assert row['cross_background_model_rank'] is False and row['reward'] is not None
        return dict(family=item.family,scenario=item.sm_scenario,q=row['q'],reward=row['reward'],
            q_bins=fb['q_bins'],q_aux=fb['q_aux'],count=row['selected_signal_count'],
            reference_count=row['reference_selected_count'],partial_wave=row['unitarity']['largest'])
    for family in ('scalar','fermion','vector'):
        item=control(family,'reference');progress('reference_dm_start',family=family)
        result=e.evaluate(item,item.card());immutable(out/('reference_'+family+'.json'),result)
        row=verify(item,result);old=next(r for r in reference['rows'] if r['family']==family)
        for key in ('q','q_bins','q_aux','count','reference_count','partial_wave'):
            assert abs(row[key]-old[key])<=1e-5*max(1.,abs(old[key])),(key,row,old)
        rows.append(row);progress('reference_dm_passed',**row)
    for s in SCENARIOS:
        if s=='reference':continue
        item=control('fermion',s,delta=300.);progress('stress_dm_start',scenario=s)
        result=e.evaluate(item,item.card());immutable(out/('dm_'+s+'.json'),result)
        row=verify(item,result);rows.append(row);progress('stress_dm_passed',**row)
    # Spawn the real evaluator through the same production pool. Both points
    # are fixed here, not selected/optimized by DE and not historical winners.
    item=control('vector','ec_selection_split',delta=300.,mass=1200.)
    x=item.optimizer_coordinates()[0];y=np.array(x,copy=True);y[0]+=.01
    progress('parallel_real_controls_start')
    before=ledger._counts['profile']
    with ParallelDEPool(ROOT,cfg,ledger,e) as pool:
        values=pool.evaluate(item,[x,y],round_index=1,work_kind='point')
        batches=list(pool.batches)
    for i,value in enumerate(values):
        assert value['status']=='returned',value
        immutable(out/f'parallel_{i}.json',value)
        rows.append(verify(item,value['value']))
    # No worker should refit H0: every recorded new profile has signal free.
    new_profiles=[r for r in ledger.rows if r['event']=='reserved' and r['kind']=='profile'][before:]
    assert all(r['identity']['fixed'] is None for r in new_profiles)
    assert len(batches)==1 and len(batches[0]['worker_pids'])==2
    verified=JointLedger(out,cfg)
    assert verified.reserved.keys()==verified.completed.keys()
    summary=dict(status='passed',source_hash=source,evaluator_version=EVALUATOR_VERSION,
        benchmark_hash=digest(Path(__file__).read_text()),fixed_reference_hash=digest(reference),
        dataset_hash=e.contract['dataset_hash'],contract_hash=digest(e.contract),
        null_scenarios=len(nulls),fixed_dm_points=len(rows),rows=rows,parallel=batches,
        profile_reservations=ledger._counts['profile'],external_api_calls=0,
        inference_tier='approximate_recast',global_pvalue=None,
        scope='Numerical and accounting integration controls; stress scenarios are not calibrated uncertainties. No discovery significance or scientific model ranking.')
    assert source_fingerprint(ROOT)==source
    immutable(out/'summary.json',summary);progress('passed',points=len(rows))


if __name__=='__main__':main()

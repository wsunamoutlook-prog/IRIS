"""One fresh-process physical re-evaluation of an arm's winner, no optimization."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
from pathlib import Path
import argparse,json
from benchmarks.abc_local10_20261027 import ROOT,config
from dm_discovery.joint_search import runtime_config,JointLedger
from dm_discovery.three_spin_policy import materialize_point
from dm_discovery.three_spin_poles import PolePoint
from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest

def main():
    p=argparse.ArgumentParser();p.add_argument('--arm',choices=list('ABC'),required=True)
    p.add_argument('--output',type=Path);p.add_argument('--arm-directory',type=Path);args=p.parse_args()
    base=ROOT/'benchmarks/ABC_local10_20261027';arm=base/args.arm
    if args.arm_directory:arm=args.arm_directory.resolve()
    winner=json.loads((arm/'ranking_by_q.json').read_text())[0]
    original=json.loads((arm/'best_q_full_result.json').read_text())
    source=Path(winner.get('source_directory',str(arm)))
    ctx=json.loads((source/'contexts'/f'{winner["round"]:04d}.json').read_text())
    point=PolePoint.model_validate(winner['parameters'])
    item=materialize_point(point,ctx,f'joint_{args.arm}_{winner["round"]}','Fresh-process winner verification; no parameter optimization')
    out=(args.output.resolve() if args.output else base/'winner_rechecks'/args.arm)
    out.mkdir(parents=True,exist_ok=True)
    assert not (out/'work.jsonl').exists(),'Fresh verification output required'
    cfg=runtime_config(config(args.arm,100));ledger=JointLedger(out,cfg)
    evaluator=ThreeSpinEvaluator(ROOT,cfg,ledger)
    contract=json.loads((arm/'contract.json').read_text())
    assert digest(evaluator.contract)==digest(contract['experiment'])
    result=evaluator.evaluate(item,item.card())
    immutable(out/'full_result.json',result)
    assert result['status']=='scored'
    qerror=abs(result['q']-winner['q']);counterror=abs(result['selected_signal_count']-original['selected_signal_count'])
    report=dict(status='passed' if qerror<=1e-6 and counterror<=1e-6*max(1.,original['selected_signal_count']) else 'failed',
        arm=args.arm,point=winner['id'],source_hash=contract['source_hash'],evaluator_version=contract['evaluator_version'],
        inference_tier=result['inference_tier'],dataset_hash=evaluator.contract['dataset_hash'],
        original_q=winner['q'],fresh_q=result['q'],absolute_q_error=qerror,
        absolute_count_error=counterror,tolerances=dict(q_absolute=1e-6,count_relative_to_max_one=1e-6),
        physical_points_outside_search_budget=1,external_api_calls=0,global_pvalue=None,
        scope='Numerical repeatability using unchanged evaluator; not independent physical validation')
    immutable(out/'summary.json',report);print(json.dumps(report,indent=2))
    assert report['status']=='passed'

if __name__=='__main__':main()

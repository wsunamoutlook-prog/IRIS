"""Equal-point mock workflow checks; scores are synthetic, never LZ evidence."""
import argparse
import json
from pathlib import Path

from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import run
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    rows=[]
    for seed in (2026102402,2026102403):
        for arm in 'ABC':
            cfg=JointConfig(arm=arm,seed=seed,rounds=40 if arm=='C' else 20,
                population=8,generations=1,point_budget=320,api_budget=40)
            out=args.output/f'{seed}_{arm}'
            first=run(ROOT,cfg,out,pause_after_round=True)
            assert first['status']=='paused' and first['rounds_completed']==1
            summary=run(ROOT,cfg,out,resume=True)
            journal=(out/'work.jsonl').read_bytes()
            replay=run(ROOT,cfg,out,resume=True)
            assert journal==(out/'work.jsonl').read_bytes()
            for key in ('rounds_completed','point_evaluations','de_point_evaluations','direct_point_evaluations','mock_calls','best_q'):
                assert summary[key]==replay[key]
            assert summary['status']=='completed' and summary['point_evaluations']==320
            assert summary['api_transport_attempts']==0 and summary['unresolved_work']==0
            if arm=='C':assert summary['de_point_evaluations']==0
            else:assert summary['direct_point_evaluations']==0
            rows.append(dict(seed=seed,arm=arm,**{k:summary[k] for k in
                ('rounds_completed','point_evaluations','de_point_evaluations','direct_point_evaluations',
                 'mock_calls','best_q','best_reward','relationship_counts','coverage','timing')}))
            print(json.dumps(rows[-1]),flush=True)
    write_json(args.output/'summary.json',dict(status='passed',source_hash=source_fingerprint(ROOT),
        inference_tier='synthetic_test',dataset_hash='joint-mathematical-fixture-v1',
        real_api_calls=0,global_pvalue=None,learning_quality_validated=False,rows=rows,
        scope='Three fixture coordinates only; deterministic mock uses prior point feedback. Equal 320 point attempts per arm/seed, different proposal counts; not an algorithm-quality study.'))


if __name__=='__main__':main()

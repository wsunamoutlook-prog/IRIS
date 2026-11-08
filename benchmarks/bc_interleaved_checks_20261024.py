"""Finite local mock/serialization checks; no real API or experimental fit."""
import argparse
from collections import Counter
import json
from pathlib import Path

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.joint_policy import JointConfig, policy
from dm_discovery.joint_search import run
from dm_discovery.joint_context import encoded
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    # Pure schedule test with the actual retained matching catalog. This does
    # not recertify the old inventory for current-source physical execution.
    invpath=ROOT/'benchmarks/joint_search_20261024/validated_matching_inventory/matching_inventory.json'
    raw=json.loads(invpath.read_text())
    inventory=[dict(r,max_degree=(2-len(r['tensor']['momenta']))//2)
               for r in (raw if isinstance(raw,list) else raw['inventory'])]
    plan=[];cfg=JointConfig(arm='C',rounds=100,api_budget=100,point_budget=1600)
    for r in range(1,101):plan.append(policy(cfg,r,inventory,[]))
    counts=Counter((p['branch'],p['stratum']) for p in plan[:24])
    assert len(counts)==12 and set(counts.values())=={2}
    assert all(sum(p['exploration'] for p in plan[i:i+4])==1 for i in range(24,100,4))
    write_json(args.output/'full_inventory_schedule.json',dict(inventory_hash=digest(raw),
        scope='schedule only; no amplitude or response coverage certification',plan=plan))
    rows=[]
    for arm in ('B','C'):
        cfg=JointConfig(arm=arm,rounds=100,api_budget=100,point_budget=1600,
            batch_size=8 if arm=='B' else 16,population=8,generations=1,
            complete_allocation=True)
        out=args.output/arm
        first=run(ROOT,cfg,out,pause_after_round=True)
        prefix=(out/'work.jsonl').read_bytes();old=(out/'rounds/0001.json').read_bytes()
        assert first['status']=='paused'
        done=run(ROOT,cfg,out,resume=True)
        assert done['status']=='completed' and done['rounds_completed']==100
        assert done['point_evaluations']==1600 and done['api_calls_reserved']==0
        assert done['unresolved_work']==0 and done['best_score']==done['best_q']
        assert (out/'work.jsonl').read_bytes().startswith(prefix)
        assert (out/'rounds/0001.json').read_bytes()==old
        journal=(out/'work.jsonl').read_bytes();run(ROOT,cfg,out,resume=True)
        assert (out/'work.jsonl').read_bytes()==journal
        contexts=[json.loads(p.read_text()) for p in sorted((out/'contexts').glob('*.json'))]
        for c in contexts:
            ids={p['id'] for p in c['parameter_memory']}
            for rel in c['combination_memory']+c['relationship_memory']:
                assert set(rel['evidence'])<=ids
        assert any(c['combination_memory'] for c in contexts)
        record=dict(arm=arm,rounds=100,synthetic_parameter_points=1600,
            de_points=done['de_point_evaluations'],direct_points=done['direct_point_evaluations'],
            combination_counts=done['combination_counts'],coverage=done['coverage'],
            max_context_bytes=max(len(encoded(c)) for c in contexts),
            checkpoint_prefix_preserved=True,finished_replay_added_work=False,real_api_calls=0)
        rows.append(record);print(json.dumps(record),flush=True)
    write_json(args.output/'receipt.json',dict(status='passed',source_hash=source_fingerprint(ROOT),
        evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',
        dataset_hash='joint-mathematical-fixture-v1',background_hash='no-experimental-background',
        real_api_calls=0,experimental_fits=0,global_pvalue=None,rows=rows,
        scope='Three-structure mock graph plus full-catalog scheduling. No evidence of improved experimental q or real-agent learning.'))


if __name__=='__main__':main()

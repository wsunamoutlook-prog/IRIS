"""100-proposal / 10,000-point cold mock campaign, using the real inventory.

This checks allocation and persistence, not LZ inference or real-agent quality.
"""
import argparse
import json
from pathlib import Path
from dm_discovery.contact_search import load_inventory
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import run
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import write_json

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--inventory',type=Path,required=True)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    inv=load_inventory(args.inventory,source_fingerprint(ROOT));results=[]
    for arm in 'ABC':
        cfg=JointConfig(arm=arm,rounds=100,api_budget=100,point_budget=10000,
            batch_size=100 if arm=='C' else 8,complete_allocation=True)
        out=args.output/arm
        first=run(ROOT,cfg,out,inventory=inv,pause_after_round=True)
        assert first['status']=='paused'
        result=run(ROOT,cfg,out,inventory=inv,resume=True)
        assert result['rounds_completed']==result['mock_calls']==100
        assert result['point_evaluations']==10000 and result['unresolved_work']==0
        assert result['api_transport_attempts']==0
        if arm=='C': assert result['de_point_evaluations']==0
        journal=(out/'work.jsonl').read_bytes()
        run(ROOT,cfg,out,inventory=inv,resume=True)
        assert journal==(out/'work.jsonl').read_bytes()
        results.append({k:result[k] for k in ('arm','rounds_completed','point_evaluations',
            'mock_calls','api_transport_attempts','coverage','timing')})
        print(json.dumps(results[-1]),flush=True)
    write_json(args.output/'summary.json',dict(status='passed',source_hash=source_fingerprint(ROOT),
        results=results,real_api_calls=0,inference_tier='synthetic_test',global_pvalue=None))

if __name__=='__main__':main()

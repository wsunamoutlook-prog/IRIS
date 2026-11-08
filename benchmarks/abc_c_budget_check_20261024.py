"""Offline 100-call recovery replay; no experimental or API inference."""
import argparse
import json
from pathlib import Path
from benchmarks.test_abc_c_output_recovery_20261024 import FixtureProvider
from benchmarks.abc_c_output_recovery_20261024 import reopen_checkpoint, compact_context_accounting, sha
from dm_discovery.joint_search import run
from dm_discovery.joint_policy import JointConfig
from dm_discovery.contact_search import load_inventory
from dm_discovery.search import source_fingerprint


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    p.add_argument('--inventory',required=True,type=Path);args=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    script=root/'benchmarks/abc_c_output_recovery_20261024.py';before_hash=sha(script)
    inv=load_inventory(args.inventory,source_fingerprint(root))
    cfg=JointConfig(arm='C',rounds=100,api_budget=100,point_budget=10000,batch_size=100,complete_allocation=True)
    provider=FixtureProvider();out=args.output/'run'
    before=run(root,cfg,out,provider=provider,inventory=inv)
    assert before['point_evaluations']==100 and provider.calls==[1,2,3]
    reopen_checkpoint(root,out);provider.fixed=True
    with compact_context_accounting():
        result=run(root,cfg,out,provider=provider,inventory=inv,resume=True)
        assert provider.calls==list(range(1,101)) and result['point_evaluations']==9800
        assert result['de_point_evaluations']==0 and result['unresolved_work']==0
        journal=(out/'work.jsonl').read_bytes()
        run(root,cfg,out,provider=provider,inventory=inv,resume=True)
        assert (out/'work.jsonl').read_bytes()==journal and len(provider.calls)==100
    assert sha(script)==before_hash
    report=dict(status='passed',mock_proposal_calls=100,real_api_calls=0,inference_tier='synthetic_test',
        point_attempts=9800,point_ceiling=10000,proposal_ceiling=100,prior_calls_preserved=3,
        prior_points_preserved=100,de_points=0,replay_new_calls=0,source_hash=source_fingerprint(root),
        recovery_script_sha256=before_hash)
    (args.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__': main()

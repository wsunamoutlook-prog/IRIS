"""Shared-structure A100/C1000 Sonnet campaign on the production graph."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import argparse,json,signal
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.three_spin_policy import inventory as load_inventory,catalog
from dm_discovery.schemas import digest
from cluster.ac_shared_schedule import make_schedule
from cluster.ac100_runner_20261028 import context_factory as matched_context,BoundaryPause
from cluster.joint_sonnet import SonnetProvider,load_private_key,MODEL


def config(arm,rounds=100,workers=8):
    n=1000 if arm=='C' else 100
    return JointConfig(arm=arm,theory_scope='three_spin_contact',pole_search=True,detector_response='eft2024_moments',
        search_metric='q',rounds=rounds,api_budget=rounds,point_budget=n*rounds,
        batch_size=n if arm=='C' else 24,population=25,generations=3,complete_allocation=True,
        seed=2026102802,workers=workers)


def context_factory(plan,stop=None):
    base=matched_context(plan,stop)
    def build(cfg,r,inv,memory,out,contract):
        ctx=base(cfg,r,inv,memory,out,contract)
        ctx['comparison_budget']=dict(A_points_per_structure=100,C_points_per_structure=1000,
            equal_physical_budget=False,proposal_calls_per_structure=1,intra_batch_feedback=False)
        return ctx
    return build


def run(root,out,arm,inventory,poles,plan_path,*,physical=True,provider=None,resume=False,rounds=100,workers=8,stop=None):
    root=Path(root);cfg=config(arm,rounds,workers);source=js.source_fingerprint(root)
    inv=load_inventory(inventory,source) if physical else catalog()
    plan=json.loads(Path(plan_path).read_text())
    if plan!=make_schedule(inv,rounds,cfg.seed):raise ValueError('Shared schedule changed')
    protocol=dict(version='AC-matched-Sonnet55-A100-C1000-v1',schedule_hash=digest(plan),model=MODEL,
        driver_hashes={name:digest((root/'cluster'/name).read_text()) for name in
            ('ac_sonnet_runner_20261028.py','ac100_runner_20261028.py','ac_shared_schedule.py','joint_sonnet.py')},
        parameter_points_per_slot=cfg.points_per_round,proposals_per_arm=rounds,physical_point_limit_per_arm=cfg.point_budget,
        equal_physical_budget=False,intra_batch_feedback=False,interpretation=plan['interpretation'],global_pvalue=None)
    return js.run(root,cfg,out,inventory=inventory,physical=physical,provider=provider,allow_live=physical,
        resume=resume,pole_certificate=poles,context_factory=context_factory(plan,stop),protocol=protocol)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--arm',choices=['A','C'],required=True);p.add_argument('--inventory',type=Path,required=True);p.add_argument('--poles',type=Path,required=True)
    p.add_argument('--schedule',type=Path,required=True);p.add_argument('--credential',type=Path,required=True);p.add_argument('--allow-live',action='store_true');p.add_argument('--resume',action='store_true')
    a=p.parse_args()
    if not a.allow_live:raise SystemExit('Explicit live flag required')
    stop=[False];pause_reason=['allocation_soft_limit']
    def request_pause(reason):
        stop[0]=True;pause_reason[0]=reason
    for sig in (signal.SIGUSR1,signal.SIGTERM):signal.signal(sig,lambda *_:request_pause('allocation_soft_limit'))
    provider=SonnetProvider(load_private_key(a.credential),arm=a.arm,allow_live=True,audit_dir=a.output/'provider_transport',
        on_format_failure=lambda:request_pause('three_consecutive_transport_format_failures'))
    provider.preflight()
    try:s=run(a.root,a.output,a.arm,a.inventory,a.poles,a.schedule,provider=provider,resume=a.resume,stop=stop)
    except BoundaryPause:
        js.write_json(a.output/'boundary_pause.json',dict(status='paused_at_round_boundary',reason=pause_reason[0],resume_same_output=True))
        raise SystemExit(75)
    print(json.dumps({k:s[k] for k in ('status','arm','rounds_completed','point_evaluations','best_q','api_calls_reserved','stop_reason')},indent=2))
    raise SystemExit(0 if s['status']=='completed' else 2)

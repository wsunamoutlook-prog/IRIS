"""Shared-structure A/C campaign on the production checkpointed LangGraph."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import argparse,json,signal
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.three_spin_policy import policy,base_context,inventory as load_inventory
from dm_discovery.schemas import digest
from cluster.ac_shared_schedule import make_schedule,override_policy
from cluster.joint_openai import JointOpenAIProvider,load_key,MODEL

class BoundaryPause(RuntimeError):pass


def config(arm,rounds=100,workers=8):
    return JointConfig(arm=arm,theory_scope='three_spin_contact',pole_search=True,detector_response='eft2024_moments',
        search_metric='q',rounds=rounds,api_budget=rounds,point_budget=100*rounds,
        batch_size=100 if arm=='C' else 24,population=25,generations=3,complete_allocation=True,
        seed=2026102802,workers=workers)


def context_factory(plan,stop=None):
    def build(cfg,r,inventory,memory,out,contract):
        if stop and stop[0]:raise BoundaryPause('Slurm boundary stop before any next API call')
        pol=override_policy(plan,r,policy(cfg,r,inventory,memory),inventory)
        ctx=base_context(cfg,r,inventory,memory,out,contract,policy_override=pol)
        ctx['matched_schedule']=dict(hash=digest(plan),interpretation=plan['interpretation'],fixed_slot=plan['slots'][r-1])
        ctx['allocation_protocol']=dict(adaptive=False,reason='Shared structural schedule is fixed for this parameter-search comparison')
        ctx['response_instructions']+=' This is a matched-structure control: use policy.forced_degrees exactly, fixed pole IDs and no allocation_update. Do not alter support or propose future structural weights; learn coefficients/kinematics from this arm only.'
        ctx['grammar']['instructions']=ctx['response_instructions']
        return ctx
    return build


def run(root,out,arm,inventory,poles,plan_path,*,physical=True,provider=None,resume=False,rounds=100,workers=8,stop=None):
    root=Path(root);cfg=config(arm,rounds,workers);source=js.source_fingerprint(root)
    if physical:inv=load_inventory(inventory,source)
    else:
        from dm_discovery.three_spin_policy import catalog
        inv=catalog()
    expected=make_schedule(inv,rounds,cfg.seed);plan_path=Path(plan_path)
    # Generate once outside running jobs. Both jobs must read identical bytes.
    plan=json.loads(plan_path.read_text())
    if plan!=expected:raise ValueError('Shared schedule differs from current declared inventory/seed')
    protocol=dict(version='AC-matched-Sol61-100-v1',schedule_hash=digest(plan),model=MODEL,
        driver_hashes={name:digest((root/'cluster'/name).read_text()) for name in
            ('ac100_runner_20261028.py','ac_shared_schedule.py','joint_openai.py')},
        parameter_points_per_slot=100,proposals_per_arm=rounds,physical_point_limit_per_arm=100*rounds,
        interpretation=plan['interpretation'],global_pvalue=None)
    return js.run(root,cfg,out,inventory=inventory,physical=physical,provider=provider,allow_live=physical,
        resume=resume,pole_certificate=poles,context_factory=context_factory(plan,stop),protocol=protocol)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--arm',choices=['A','C'],required=True);p.add_argument('--inventory',type=Path,required=True);p.add_argument('--poles',type=Path,required=True)
    p.add_argument('--schedule',type=Path,required=True);p.add_argument('--credential',type=Path,required=True);p.add_argument('--allow-live',action='store_true');p.add_argument('--resume',action='store_true')
    a=p.parse_args()
    if not a.allow_live:raise SystemExit('Explicit live flag required')
    stop=[False]
    for sig in (signal.SIGUSR1,signal.SIGTERM):signal.signal(sig,lambda *_:stop.__setitem__(0,True))
    provider=JointOpenAIProvider(load_key(a.credential),allow_live=True,audit_dir=a.output/'provider_transport')
    # Authentication must succeed before creating a run contract/checkpoint.
    # The graph reuses this in-process read-only receipt; no generation call.
    provider.preflight()
    try:s=run(a.root,a.output,a.arm,a.inventory,a.poles,a.schedule,provider=provider,resume=a.resume,stop=stop)
    except BoundaryPause:
        js.write_json(a.output/'boundary_pause.json',dict(status='paused_at_round_boundary',reason='allocation_soft_limit',resume_same_output=True))
        raise SystemExit(75)
    print(json.dumps({k:s[k] for k in ('status','arm','rounds_completed','point_evaluations','best_q','api_calls_reserved','stop_reason')},indent=2))
    raise SystemExit(0 if s['status']=='completed' else 2)

"""A with a 400-attempt DE allocation; separate from historical A and live C."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse
import json
import signal
from pathlib import Path

from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.three_spin_policy import catalog,inventory as load_inventory
from cluster.ac100_runner_20261028 import BoundaryPause,context_factory as matched_context
from cluster.ac_shared_schedule import make_schedule
from cluster.joint_sonnet import MODEL,SonnetProvider,load_private_key

VERSION='A-DE400-Sonnet55-20261030-v1'


def config(rounds,workers=8):
    return JointConfig(arm='A',theory_scope='three_spin_contact',pole_search=True,
        detector_response='eft2024_moments',search_metric='q',rounds=rounds,
        api_budget=rounds,point_budget=400*rounds,population=25,generations=15,
        batch_size=24,complete_allocation=True,seed=2026102802,workers=workers)


def context_factory(plan,stop=None):
    base=matched_context(plan,stop)
    def build(cfg,r,inv,memory,out,contract):
        ctx=base(cfg,r,inv,memory,out,contract)
        ctx['de_allocation']=dict(protocol=VERSION,total_parameter_attempts=400,
            population=25,maximum_generations=15,agent_initial_seeds=1,
            broad_initial_points=24,polish=False,updating='deferred',
            early_convergence_remainder='independent broad draws labelled budget_fill',
            historical_fitted_parameters_imported=False,
            interpretation='Deeper DE within A; fixed structures and arm-local feedback. No global optimum certificate.')
        return ctx
    return build


def run(root,out,inventory,poles,plan_path,*,rounds,workers=8,physical=False,
        provider=None,resume=False,stop=None,pause_after_round=False):
    root=Path(root);cfg=config(rounds,workers);source=js.source_fingerprint(root)
    inv=load_inventory(inventory,source) if physical else catalog()
    plan=json.loads(Path(plan_path).read_text())
    if plan!=make_schedule(inv,rounds,cfg.seed):
        raise ValueError('A DE400 schedule differs from the fixed inventory/seed/round budget')
    protocol=dict(version=VERSION,model=MODEL,schedule_hash=digest(plan),
        driver_hashes={name:digest((root/'cluster'/name).read_text()) for name in
            ('a_de400_20261030.py','ac100_runner_20261028.py','ac_shared_schedule.py','joint_sonnet.py')},
        parameter_points_per_slot=400,proposals_per_arm=rounds,
        physical_point_limit_per_arm=cfg.point_budget,intra_batch_feedback='DE generations only',
        initial_population=dict(agent=1,broad=24),historical_parameters_imported=False,
        comparison='Historical A used 100 points and an earlier evaluator; not an equal-budget causal comparison.',
        unscorable_objective='historical finite optimizer-only sentinel; convergence requires a scored point; physical scores stay null',
        interpretation=plan['interpretation'],global_pvalue=None)
    return js.run(root,cfg,out,inventory=inventory,physical=physical,provider=provider,
        allow_live=physical,resume=resume,pole_certificate=poles,
        context_factory=context_factory(plan,stop),protocol=protocol,pause_after_round=pause_after_round)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','output','inventory','poles','schedule','credential'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--rounds',type=int,required=True)
    p.add_argument('--workers',type=int,default=8)
    p.add_argument('--allow-live',action='store_true')
    p.add_argument('--resume',action='store_true')
    a=p.parse_args();config(a.rounds,a.workers)
    if not a.allow_live:raise SystemExit('Explicit live flag required; no provider request sent')
    stop=[False];reason=['allocation_soft_limit']
    def pause(why):stop[0]=True;reason[0]=why
    for sig in (signal.SIGUSR1,signal.SIGTERM):signal.signal(sig,lambda *_:pause('allocation_soft_limit'))
    provider=SonnetProvider(load_private_key(a.credential),arm='A',allow_live=True,
        audit_dir=a.output/'provider_transport',
        on_format_failure=lambda:pause('three_consecutive_transport_format_failures'))
    try:
        summary=run(a.root,a.output,a.inventory,a.poles,a.schedule,rounds=a.rounds,
            workers=a.workers,physical=True,provider=provider,resume=a.resume,stop=stop)
    except BoundaryPause:
        js.write_json(a.output/'boundary_pause.json',dict(status='paused_at_round_boundary',
            reason=reason[0],resume_same_output=True))
        return 75
    print(json.dumps({k:summary[k] for k in ('status','arm','rounds_completed',
        'point_evaluations','api_calls_reserved','stop_reason')},indent=2))
    return 0 if summary['status']=='completed' else 2


if __name__=='__main__':raise SystemExit(main())

"""Opt-in novel-theory-first C driver; historical matched campaigns are unchanged.

Defaults to a mathematical mock. Physical/live modes require the existing
current-source validation, inventory and pole certificate. Does not submit Slurm.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse,json,signal
from pathlib import Path
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest


class BoundaryPause(Exception):
    """Stop before reserving the next provider call after a scheduler signal."""


def proposal_repair_feedback(memory):
    """Bounded, mandatory failure evidence; never a physical score or repair.

    Optional structure memory can be crowded out by parameter examples. Keep
    recent distinct proposal failures in the essential context instead.
    """
    failures=[row for row in memory if row.get('validation_error')]
    examples=[];seen=set()
    for row in reversed(failures):
        reason=str(row['validation_error']);reason_hash=digest(reason)
        if reason_hash in seen:continue
        seen.add(reason_hash)
        examples.append(dict(source_round=row['round'],reason=reason[:800],
            reason_truncated=len(reason)>800,reason_hash=reason_hash,
            source_record_hash=digest(row),physical_exclusion=False,
            stage=(row.get('proposal_diagnostic') or {}).get('stage','proposal_validation')))
        if len(examples)==3:break
    return dict(version='C-mandatory-proposal-feedback-1',total_failed_proposals=len(failures),
        examples=examples,omitted_failure_records=len(failures)-len(examples),
        interpretation='These are rejected proposal/transport records, not negative physics scores. '
            'Read these reasons and the coordinate contract before proposing. Do not repeat a missing field, '
            'forbidden derivative or out-of-bound value. Do not clip values or reinterpret a rejected proposal '
            'as a physical exclusion. Complete immutable records remain available by source round/hash.')


def protocol(root,explicit_points=False):
    root=Path(root)
    from dm_discovery import EVALUATOR_VERSION
    result=dict(version='C-novelty-first-production-1',parameter_points_per_structure=1000,
        numerical_evaluator_version=EVALUATOR_VERSION,
        cross_round_repeat_policy='unseen finite constructions first',minimum_exploration_fraction=.25,
        intra_batch_feedback=False,global_pvalue=None,
        driver_hashes={name:digest((root/'cluster'/name).read_text()) for name in
            ('c_novelty_20261029.py','c_novelty_resume.py','joint_sonnet.py')})
    if explicit_points:
        result.update(parameter_point_policy='explicit_750_v1',required_agent_points=750,
                      coordinator_exploration_points=250,coordinator_refill=False,
                      invalid_reply_policy='charge_and_pause_at_boundary_no_retry')
    return result


def context_factory(stop=None,explicit_points=False):
    from dm_discovery.three_spin_policy import base_context
    def build(cfg,r,inv,memory,out,contract):
        if stop is not None and stop[0]:raise BoundaryPause(str(stop[0]) if isinstance(stop[0],str) else 'requested_boundary_pause')
        if explicit_points and memory and memory[-1].get('validation_error'):
            last=memory[-1]['round'];previous=Path(out)/'contexts'/f'{last:04d}.json'
            if previous.exists() and json.loads(previous.read_text()).get('explicit_agent_point_requirement')==750:
                raise BoundaryPause('explicit750_invalid_proposal_charged_no_retry')
        ctx=base_context(cfg,r,inv,memory,out,contract)
        if explicit_points:ctx['explicit_agent_point_requirement']=cfg.agent_points
        if any(row.get('policy',{}).get('policy_version')!='novel-theory-first-1' for row in memory):
            ctx['memory_scope']=('Warm continuation of this campaign: earlier policy rounds and their physical results '
                'are preserved; structural novelty policy changed. This is not a fresh cold start.')
        # Include transport instructions BEFORE the bounded memory selection.
        # The provider moves this same object into wire_format, never appends an
        # unbudgeted guide after the context has already filled its byte limit.
        from cluster.joint_sonnet import novelty_coordinate_guides,pack_coordinate_guides
        ctx['proposal_coordinate_contract']=pack_coordinate_guides(novelty_coordinate_guides(ctx),ctx)
        ctx['mandatory_proposal_repair_feedback']=proposal_repair_feedback(memory)
        from dm_discovery.joint_context import ARRAY_ENCODING
        ctx['diagnostic_array_encoding']=ARRAY_ENCODING
        from dm_discovery import EVALUATOR_VERSION
        ctx['numerical_revision']=dict(evaluator_version=EVALUATOR_VERSION,
            note='Historical exact-CM root-bracket failures are numerical, not physical exclusions. '
                 'Current bracketing expands a finite interval; matching and unitarity thresholds are unchanged. '
                 'History remains immutable; old cached physics results are not reused under the new evaluator epoch.')
        return ctx
    return build


def config(rounds=20,workers=1):
    return JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        detector_response='eft2024_moments',structure_policy='novelty_first_v1',
        search_metric='q',rounds=rounds,api_budget=rounds,point_budget=rounds*1000,
        batch_size=1000,population=25,generations=3,seed=2026102802,workers=workers)


def saved_config(output,mode):
    """Resume the saved allocation exactly; CLI defaults must not reset it."""
    contract=json.loads((Path(output)/'contract.json').read_text())
    cfg=JointConfig.model_validate(contract['config'])
    if cfg.arm!='C' or cfg.structure_policy!='novelty_first_v1' or cfg.batch_size!=1000:
        raise ValueError('Requires a prepared novelty-first C checkpoint with 1000 points per structure')
    if contract['physical']!=(mode!='mock'):
        raise ValueError('Resume mode differs from the saved experimental/mock contract')
    return cfg


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--mode',choices=['mock','physical','sonnet'],default='mock')
    parser.add_argument('--rounds',type=int,default=20)
    parser.add_argument('--workers',type=int,default=1)
    parser.add_argument('--inventory',type=Path);parser.add_argument('--poles',type=Path)
    parser.add_argument('--credential',type=Path);parser.add_argument('--allow-live',action='store_true')
    parser.add_argument('--resume',action='store_true');parser.add_argument('--pause-after-round',action='store_true')
    parser.add_argument('--explicit-agent-points',action='store_true',help='Require 750 explicit LLM points; no refill')
    a=parser.parse_args()
    cfg=saved_config(a.output,a.mode) if a.resume else config(a.rounds,a.workers)
    explicit_points=a.explicit_agent_points
    if a.resume:
        saved=json.loads((a.output/'contract.json').read_text())['protocol'].get('parameter_point_policy')=='explicit_750_v1'
        if explicit_points and not saved:parser.error('Explicit points require a declared checkpoint migration')
        explicit_points=saved
    stop=[False]
    provider=None
    if a.mode!='mock' and (a.inventory is None or a.poles is None):
        parser.error('Physical mode needs validated current-source --inventory and --poles')
    if a.mode=='sonnet':
        if not a.allow_live or a.credential is None:parser.error('Live requests require explicit --allow-live and --credential')
        from cluster.joint_sonnet import SonnetProvider,load_private_key
        provider=SonnetProvider(load_private_key(a.credential),arm='C',allow_live=True,
                                audit_dir=a.output/'provider_transport',
                                on_format_failure=(lambda:stop.__setitem__(0,'explicit750_invalid_response_charged_no_retry')) if explicit_points else None)
    for sig in (signal.SIGUSR1,signal.SIGTERM):
        signal.signal(sig,lambda *_:stop.__setitem__(0,'scheduler_signal'))
    try:
        result=js.run(a.root,cfg,a.output,inventory=a.inventory,pole_certificate=a.poles,
            physical=a.mode!='mock',provider=provider,allow_live=a.allow_live,
            resume=a.resume,pause_after_round=a.pause_after_round,
            context_factory=context_factory(stop,explicit_points),protocol=protocol(a.root,explicit_points))
    except BoundaryPause as exc:
        js.write_json(a.output/'boundary_pause.json',dict(status='paused_at_round_boundary',
            reason=str(exc),resume_same_output=True))
        raise SystemExit(75)
    print(json.dumps({k:result[k] for k in ('status','rounds_completed','point_evaluations',
        'mock_calls','api_transport_attempts','best_q','best_reward','inference_tier','coverage')},indent=2))
    if result['status']=='blocked':raise SystemExit(2)


if __name__=='__main__':main()

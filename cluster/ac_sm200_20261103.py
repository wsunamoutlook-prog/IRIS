"""Authorized A/C SM200 launcher; no submission, retry or credential fallback."""
import os
for _name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'
import argparse
import json
import signal
from pathlib import Path
from datetime import datetime, timezone

from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.sm_competition import VERSION as SM_VERSION
from cluster import a_agent_structure as A, c_agent_structure as C
from cluster.joint_sonnet import MODEL, SonnetProvider, load_private_key
from cluster.ac100_runner_20261028 import BoundaryPause as APause
from cluster.c_novelty_20261029 import BoundaryPause as CPause

VERSION='AC-SM200-context-budget-5'
ROUNDS=200
STOP='STOP_AC.json'
UNITARITY_SKIP_CODES=frozenset(('amplitude_numerics','partial_wave_not_converged','unresolved_threshold'))
NUMERICAL_POLICY=dict(version=1,status='numerical_unresolved',stages='all_evaluator_stages',
    routes=['DM_parameter','SM_process','background'],q=None,reward=None,
    require_reason=True,require_immutable_evidence=True,
    physical_exclusion=False,retry=False,budget_refund=False)
PROPOSAL_POLICY=dict(version=1,known_returned_invalid_proposal='charge_unscored_and_continue',
    physical_exclusion=False,retry=False,budget_refund=False,refill=False,
    physics_validation='unchanged',unknown_provider_or_infrastructure='stop')
CONTEXT_POLICY=dict(version='AC-readable-context-1',context_bytes=300000,
    complete_diagnostics=True,lossless_advisory_tables=True,
    native_registry_bounds_and_coverage='unchanged',
    preflight='actual_next_context_with_all_points_and_complete_diagnostics',
    known_local_capacity_failure='pause_affected_arm_without_retry',
    unknown_integrity_or_provider_failure='shared_stop')
from cluster.context_presentation import SCOREBOARD_POLICY
CONTEXT_POLICY['scoreboard_view']=dict(SCOREBOARD_POLICY)
FAULT_POLICY='skip recorded unscored numerical results and returned invalid proposals; stop for unknown provider, integrity or infrastructure faults; retain all work and budget'


def config(arm, workers=8, rounds=ROUNDS):
    if arm not in ('A','C'):raise ValueError('A/C only')
    return (A if arm=='A' else C).config(rounds,workers,sm_competition=True)


def protocol(root,arm,rounds=ROUNDS):
    names=['ac_sm200_20261103.py','a_agent_structure.py','c_agent_structure.py',
           'a_de400_20261030.py','c_novelty_20261029.py','a_history_transport.py',
           'c_agent_transport.py','joint_sonnet.py','sm_sonnet_transport.py','ac_sm200_schema_repair.py',
           'sm_prompt_json.py','ac_sm200_prompt_repair.py','ac_sm200_validation_repair.py','ac_sm200_fence_repair.py',
           'ac_sm200_unitarity_skip.py','ac_sm200_numerical_skip.py','ac_sm200_proposal_skip.py',
           'context_presentation.py','ac_sm200_context_repair.py']
    return dict(version=A.VERSION if arm=='A' else C.C_VERSION,
        deployment_protocol=VERSION,sm_competition=SM_VERSION,model=MODEL,
        coverage_detail='54',proposals_per_arm=rounds,
        parameter_points_per_DM_structure=400 if arm=='A' else 1000,
        physical_point_limit_per_arm=(400 if arm=='A' else 1000)*rounds,
        parameter_policy='DE400' if arm=='A' else '750_explicit_plus_250_exploration_no_refill',
        SM_process_points_per_proposal=1,SM_DM_quota=None,
        minimum_structural_exploration_fraction=.25,historical_parameters_imported=False,
        driver_hashes={n:digest((Path(root)/'cluster'/n).read_text()) for n in names},
        fault_policy=FAULT_POLICY,numerical_point_policy=dict(NUMERICAL_POLICY),
        invalid_proposal_policy=dict(PROPOSAL_POLICY),
        context_policy=dict(CONTEXT_POLICY),
        automatic_retry=False,automatic_monitoring=False,global_pvalue=None)


def skippable_unitarity_result(result):
    """A known unscored numerical result, never a claim of physical exclusion."""
    failure=result.get('failure') or {}
    return (result.get('status')=='numerical_unresolved' and
        result.get('failure_class')=='numerical_unresolved' and
        failure.get('failure_class')=='numerical_unresolved' and
        failure.get('stage')=='unitarity' and failure.get('code') in UNITARITY_SKIP_CODES and
        isinstance(failure.get('reason'),str) and bool(failure['reason']) and
        'q' in result and result['q'] is None and 'reward' in result and result['reward'] is None and
        result.get('optimizer_action')=='reject_parameter_point')


def skippable_numerical_result(result):
    """Skip a returned, diagnosed numerical outcome, regardless of its stage.

    Some existing evaluator routes have no nested failure class/action (notably
    the preliminary amplitude audit, SM processes and H0 fits). Their explicit
    terminal status and diagnostic reason carry the same no-score semantics.
    The bare fallback used for a failed worker has no reason and cannot pass.
    No exceptions are caught here and no result, score or budget is rewritten.
    """
    if not isinstance(result,dict):return False
    failure=result.get('failure') or {}
    if not isinstance(failure,dict):return False
    reason=result.get('reason') or failure.get('reason')
    return (result.get('status')=='numerical_unresolved' and
        result.get('failure_class','numerical_unresolved')=='numerical_unresolved' and
        failure.get('failure_class','numerical_unresolved')=='numerical_unresolved' and
        failure.get('code')!='unclassified_domain_error' and
        isinstance(reason,str) and bool(reason.strip()) and
        'q' in result and result['q'] is None and 'reward' in result and result['reward'] is None and
        result.get('physical_exclusion') in (None,False) and
        result.get('optimizer_action') not in ('accept','accept_parameter_point'))


def verified_sm_numerical(row,out):
    """SM-only rounds have no points_ref: bind the complete immutable round."""
    sm=row.get('sm_result') or {}
    if out is None or not skippable_numerical_result(sm):return False
    r=row.get('round')
    if not isinstance(r,int) or isinstance(r,bool) or r<1:return False
    path=(Path(out)/'rounds'/f'{r:04d}.json').resolve()
    if not path.is_relative_to(Path(out).resolve()):raise ValueError('Round artifact escapes output')
    if digest(json.loads(path.read_text()))!=digest(row):raise ValueError('SM round artifact differs')
    kind=(row.get('sm_choice') or {}).get('kind')
    expected=1 if kind=='sm_process' else 0
    if kind not in ('sm_process','background_only') or row.get('evaluations')!=expected:
        raise ValueError('Numerical SM route or point accounting differs')
    if (row.get('outcome_counts') or {})!=({'numerical_unresolved':1} if expected else {}):
        raise ValueError('Numerical SM outcome count differs')
    if any(row.get(k) is not None for k in ('best','best_q','best_reward')):
        raise ValueError('Unscored SM round contains a winner')
    return True


def verified_rejected_proposal(row,out):
    """A closed, returned, unscored proposal may consume its slot and advance."""
    if out is None or not row.get('validation_error') or row.get('provider_failure'):
        return False
    if (row.get('points_ref') or row.get('evaluations') not in (None,0) or row.get('outcome_counts')
            or row.get('sm_result') or any(row.get(k) is not None for k in ('best','best_q','best_reward'))):
        return False
    out=Path(out);r=row.get('round')
    if type(r) is not int or r<1:return False
    if any(not p.is_file() for p in (out/'rounds'/f'{r:04d}.json',out/'contexts'/f'{r:04d}.json',
                                     out/'contract.json',out/'work.jsonl')):return False
    if json.loads((out/'rounds'/f'{r:04d}.json').read_text())!=row:
        raise ValueError('Rejected round artifact differs')
    context=json.loads((out/'contexts'/f'{r:04d}.json').read_text())
    identity=dict(round=r,context=digest(context),version=js.VERSION);key=digest(identity)
    path=out/'work/provider'/(key+'.json')
    if not path.is_file():return False
    wrapped=json.loads(path.read_text())
    value=wrapped.get('value') or {}
    if wrapped.get('status')!='returned' or value.get('provider_failure'):return False
    contract=json.loads((out/'contract.json').read_text())
    if contract['physical'] and (value.get('transport_attempted') is not True or value.get('response_received') is not True):
        return False
    reserved=completed=0
    for line in (out/'work.jsonl').read_text().splitlines():
        entry=json.loads(line)
        if entry['kind']!='provider' and entry.get('identity',{}).get('round')==r:
            raise ValueError('Rejected proposal contains evaluated work')
        if entry['kind']=='provider' and entry['key']==key:
            if entry['event']=='reserved':
                if entry['identity']!=identity:raise ValueError('Rejected provider identity differs')
                reserved+=1
            elif entry['event']=='completed':
                if entry['result_hash']!=digest(wrapped):raise ValueError('Rejected provider result changed')
                completed+=1
    if reserved!=1 or completed!=1:raise ValueError('Rejected proposal is not closed and charged')
    return True


def fault(row,out=None):
    if row.get('provider_failure'):return dict(kind='provider_failure',detail=row['provider_failure'])
    if row.get('validation_error'):
        return None if verified_rejected_proposal(row,out) else dict(kind='invalid_proposal',detail=row['validation_error'])
    counts=row.get('outcome_counts') or {}
    bad={k:v for k,v in counts.items() if v and k not in
         ('scored','unsupported_physics','not_evaluable','physical_rejection','population_unavailable')}
    failures=row.get('failures') or []
    if out is not None and row.get('points_ref'):
        ref=row['points_ref'];path=(Path(out)/ref['path']).resolve()
        if not path.is_relative_to(Path(out).resolve()):raise ValueError('Point artifact escapes output')
        points=json.loads(path.read_text())
        if digest(points)!=ref['hash']:raise ValueError('Point artifact hash mismatch')
        failures=[p.get('result') or {} for p in points]
        numerical=[p for p in failures if p.get('status')=='numerical_unresolved']
        if len(numerical)!=counts.get('numerical_unresolved',0):
            raise ValueError('Numerical outcome count differs from immutable points')
        if numerical and all(skippable_numerical_result(p) for p in numerical):
            bad.pop('numerical_unresolved',None)
    sm=row.get('sm_result') or {}
    sm_skipped=verified_sm_numerical(row,out) if sm.get('status')=='numerical_unresolved' else False
    if sm_skipped:bad.pop('numerical_unresolved',None)
    if bad:return dict(kind='unresolved_or_unknown_point_outcomes',detail=bad)
    if any((p.get('failure') or {}).get('code')=='unclassified_domain_error' for p in failures):
        return dict(kind='unclassified_domain_error',detail='Inspect immutable point failures; not a physical exclusion')
    if sm and not sm_skipped and sm.get('status') not in ('scored','not_evaluable','research_only'):
        return dict(kind='SM_process_failure',detail={k:sm.get(k) for k in ('status','reason')})
    return None


def mark_fault(base,arm,why,round_number=None,*,local_context=False):
    """Atomic publication: the first fault wins, without overwriting evidence."""
    base=Path(base);base.mkdir(parents=True,exist_ok=True)
    value=dict(status='repair_required',arm=arm,round=round_number,reason=why,
        utc=datetime.now(timezone.utc).isoformat(),no_automatic_retry=True)
    tmp=base/f'.fault-{arm}-{os.getpid()}.json'
    with tmp.open('x') as f:
        json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
    destination=f'STOP_CONTEXT_{arm}.json' if local_context else STOP
    try:os.link(tmp,base/destination)
    except FileExistsError:pass
    finally:tmp.unlink()
    return value


class GuardPause(Exception):pass


def local_context_capacity_error(exc):
    """Recognize only a byte guard raised at a verified pre-provider site."""
    if not isinstance(exc,ValueError):return False
    message=str(exc)
    sites={
        ('dm_discovery.joint_context','bounded_context'):(
            'Fixed contract plus complete diagnostics need ',
            'Feedback receipt exceeded its reserved byte allowance',
            'Context, schema and transport envelope exceed declared bound'),
        ('dm_discovery.joint_transport','wire_context'):(
            'Essential context plus compact-wire instructions exceeds original limit',),
        (__name__,'build'):('Exact A context cannot fit with the provider envelope;',),
    }
    tb=exc.__traceback__
    while tb is not None:
        site=(tb.tb_frame.f_globals.get('__name__'),tb.tb_frame.f_code.co_name)
        if any(message.startswith(prefix) for prefix in sites.get(site,())):return True
        tb=tb.tb_next
    return False


def guarded_context(root,base,arm,stop=None):
    original=(A.context_factory('54',stop,encode_history=False) if arm=='A' else
              C.context_factory('54',stop,continue_invalid_proposals=True,encode_history=False))
    def build(cfg,r,inventory,memory,out,contract):
        if memory:
            why=fault(memory[-1],out)
            from cluster.ac_sm200_schema_repair import acknowledged_rejection
            from cluster.ac_sm200_prompt_repair import acknowledged_rejection as prompt_acknowledged
            from cluster.ac_sm200_validation_repair import acknowledged_fault as validation_acknowledged
            from cluster.ac_sm200_fence_repair import acknowledged_fault as fence_acknowledged
            if why and not (acknowledged_rejection(out,memory[-1]) or prompt_acknowledged(out,memory[-1]) or
                            validation_acknowledged(out,memory[-1]) or fence_acknowledged(out,memory[-1])):
                mark_fault(base,arm,why,memory[-1]['round'])
                raise GuardPause('Diagnosed prior-round fault; inspect STOP_AC.json')
            n=(memory[-1].get('outcome_counts') or {}).get('numerical_unresolved',0)
            if not n and (memory[-1].get('sm_result') or {}).get('status')=='numerical_unresolved':n=1
            if why is None and n:
                print(json.dumps(dict(event='continuing_after_unscored_numerical_results',arm=arm,
                    previous_round=memory[-1]['round'],count=n,physical_exclusion=False,
                    retries=0,budget_refunded=False)),flush=True)
            if why is None and memory[-1].get('validation_error'):
                print(json.dumps(dict(event='continuing_after_invalid_proposal',arm=arm,
                    previous_round=memory[-1]['round'],reason=memory[-1]['validation_error'],
                    scored_points=0,physical_exclusion=False,retries=0,budget_refunded=False)),flush=True)
        if (Path(base)/STOP).exists():raise GuardPause('Shared campaign stop marker; no next proposal')
        if (Path(base)/f'STOP_CONTEXT_{arm}.json').exists():
            raise GuardPause('This arm has a recorded local context-capacity failure')
        if (Path(out)/'STOP_AFTER_ROUND').exists():raise APause('Operator round-boundary stop')
        ctx=original(cfg,r,inventory,memory,out,contract)
        if isinstance(ctx,dict):
            from cluster.c_novelty_20261029 import proposal_repair_feedback
            ctx['mandatory_proposal_repair_feedback']=proposal_repair_feedback(memory)
            ctx['invalid_proposal_policy']=dict(PROPOSAL_POLICY)
            from cluster.context_presentation import pack as pack_presentation, bound_scoreboard
            ctx=pack_presentation(bound_scoreboard(ctx))
            if arm=='A':
                # The new exact tables replace the older whole-view layer.
                # Mandatory coordinator feedback is already present here.
                from cluster.context_presentation import wire
                if len(wire(ctx))>cfg.context_bytes-8000:
                    raise ValueError('Exact A context cannot fit with the provider envelope; no history was dropped')
        print(json.dumps(dict(event='starting_round',arm=arm,round=r,
            completed_rounds=len(memory),utc=datetime.now(timezone.utc).isoformat())),flush=True)
        return ctx
    return build


def run(root,base,arm,*,provider,inventory=None,poles=None,physical=False,resume=False,
        stop=None,workers=8,rounds=ROUNDS,pause_after_round=False,evaluator_factory=None):
    root,base=Path(root),Path(base);out=base/f'run_{arm}'
    return js.run(root,config(arm,workers,rounds),out,inventory=inventory,
        physical=physical,allow_live=physical,provider=provider,resume=resume,
        pole_certificate=poles,context_factory=guarded_context(root,base,arm,stop),
        protocol=protocol(root,arm,rounds),pause_after_round=pause_after_round,
        evaluator_factory=evaluator_factory)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','base'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--arm',choices=['A','C'],required=True)
    p.add_argument('--resume',action='store_true');p.add_argument('--allow-live',action='store_true')
    a=p.parse_args()
    if not a.allow_live:raise SystemExit('Explicit live flag required')
    from cluster.prepare_ac_sm200_20261103 import verify
    ready=verify(a.root,a.base)
    if a.resume:
        receipt=json.loads((a.base/'continuation_prepared.json').read_text())
        if (receipt.get('status')!='passed' or receipt.get('base')!=str(a.base)
                or receipt.get('preparation_hash')!=digest(ready)):
            raise ValueError('Continuation preparation is missing or changed')
    if (a.base/STOP).exists():raise SystemExit('Repair required; shared stop marker remains')
    if (a.base/f'STOP_CONTEXT_{a.arm}.json').exists():
        raise SystemExit('Repair required; this arm has a context-capacity stop')
    stop=[False]
    def pause(*_):stop[0]=True
    for sig in (signal.SIGUSR1,signal.SIGTERM):signal.signal(sig,pause)
    out=a.base/f'run_{a.arm}';out.mkdir(parents=True,exist_ok=True)
    try:
        provider=SonnetProvider(load_private_key('/users/wsun47/.anthropic_env'),
            arm=a.arm,allow_live=True,audit_dir=out/'provider_transport',sm_wire=True,sm_json_prompt=True)
        summary=run(a.root,a.base,a.arm,provider=provider,
            inventory=a.root/ready['checks']/'matching',poles=a.root/ready['checks']/'poles',
            physical=True,resume=a.resume,stop=stop)
        rows=sorted((out/'rounds').glob('*.json'))
        last=json.loads(rows[-1].read_text()) if rows else {}
        why=fault(last,out)
        if summary['status']=='blocked' or why:
            mark_fault(a.base,a.arm,why or dict(kind='blocked_run',detail=summary.get('error')),last.get('round'))
            return 2
        print(json.dumps({k:summary[k] for k in ('status','arm','rounds_completed','point_evaluations',
            'api_calls_reserved','stop_reason')},indent=2),flush=True)
        return 0 if summary['status']=='completed' else 75
    except GuardPause as exc:
        js.write_json(out/'boundary_pause.json',dict(status='paused_for_repair',reason=str(exc),budget_preserved=True))
        return 75
    except (APause,CPause):
        js.write_json(out/'boundary_pause.json',dict(status='paused_at_round_boundary',reason='operator_or_allocation_signal',budget_preserved=True))
        return 75
    except Exception as exc:
        local=local_context_capacity_error(exc)
        mark_fault(a.base,a.arm,dict(kind='local_context_capacity_failure' if local else 'launcher_or_infrastructure_failure',
            exception_type=type(exc).__name__,**({'reason':str(exc)} if local else {})),local_context=local)
        raise


if __name__=='__main__':raise SystemExit(main())

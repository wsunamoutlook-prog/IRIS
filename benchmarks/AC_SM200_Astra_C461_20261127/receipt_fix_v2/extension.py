"""Prepare C312 without generation, then run only the committed C312-C461 search."""
import json
import os
import signal
import sys
from pathlib import Path

import budget461 as budget
import control461 as ctl
import continue_astra as prior
from context461 import offline_context
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json


m, js, warm = prior.m, prior.js, prior.warm


def check_markers(out):
    paths=[out/n for n in ('STOP','STOP.json','STOP_AFTER_ROUND','boundary_pause.json')]
    paths.extend(out.parent/n for n in ('STOP_AC.json','STOP_CONTEXT_C.json'))
    if any(p.exists() for p in paths):
        raise ValueError('A stop or pause requires reconciliation in '+str(out))


def check_no_next_artifacts(out):
    for folder in ('contexts','rounds','provider_transport','points'):
        if any(int(p.name[:4])>=budget.FIRST for p in (out/folder).glob('[0-9][0-9][0-9][0-9].*')):
            raise ValueError('Existing C312 or later work in '+str(out/folder))


def terminal_totals(summary):
    counts=summary['reserved_work']
    if (summary['status']!='completed' or summary['stop_reason']!='requested_rounds'
            or summary['rounds_completed']!=budget.FIRST-1 or summary['api_calls_reserved']!=budget.FIRST-1
            or summary['unresolved_work']!=0 or summary.get('error') or summary['next_nodes']
            or set(counts)!={'provider','point','de','physics','profile'}
            or any(type(v) is not int or v<0 for v in counts.values())
            or counts['provider']!=budget.FIRST-1 or counts['point']+counts['de']!=summary['point_evaluations']):
        raise ValueError('C311 terminal summary does not close the expected ledger')
    budget.point_limit(summary['point_evaluations'])
    return counts


def check_prefix(ledger,profile,history):
    counts=profile['terminal_counts']
    length=2*sum(counts.values())
    if (len(ledger.rows)<length or ledger.rows[length-1]['hash']!=profile['journal_tail']
            or sum(row['event']=='reserved' and row['kind']=='provider' for row in ledger.rows[:length])!=261
            or digest(history[:261])!=profile['actual_C262']['history_hash']):
        raise ValueError('Original C261 paid history or journal prefix changed')


def boundary(parent,auth):
    check_markers(parent)
    check_no_next_artifacts(parent)
    if (parent/m.CLAIM).exists():
        raise ValueError('C311 has already been claimed by a continuation')
    summary=m.load(parent/'summary.json')
    counts=terminal_totals(summary)
    contract=m.load(parent/'contract.json')
    prep=m.load(parent/'astra_c311_preparation.json')
    prev=parent.parent/'maintenance/continuation'
    old_auth=m.load(prev/'authorization.json')
    grand=ctl.TOP/old_auth['parent']
    if (summary['contract']!=contract or contract['provider']!=warm.AstraProvider.provider_id
            or contract['protocol']['stage_manifest_sha256']!=auth['parent_release_sha256']
            or contract['protocol']['phase_authorization']!=old_auth
            or prep['version']!=prior.VERSION or prep['status']!='prepared' or prep['job']!=auth['parent_job']
            or prep['authorization_sha256']!=auth['parent_authorization_sha256']
            or prep['parent']!=str(grand) or prep['target']!=str(parent)
            or prep['child_contract_sha256']!=m.sha(parent/'contract.json')
            or m.load(grand/m.CLAIM)!=dict(version=prior.VERSION,target=str(parent),receipt_hash=digest(prep))
            or prep['actual_C262']!=m.load(prev/'parent_C262_context.json')
            or prep['actual_C262']!=m.load(prev/'verified_live_C262_input.json')
            or prep['journal_tail']!=old_auth['journal_tail'] or prep['terminal_counts']!=old_auth['terminal_counts']
            or m.sha(parent/'continuation_authorization.json')!=auth['prior_c197_authorization_sha256']):
        raise ValueError('Original C311 authority, checkpoint lineage or C197 disposition changed')
    _,last=read_footer(prev/(auth['parent_job']+'.out'))
    if (last.get('rounds'),last.get('points'),last.get('status'),last.get('stop_reason'))!=(
            311,summary['point_evaluations'],'completed','requested_rounds'):
        raise ValueError('C311 terminal driver footer and summary differ')
    return contract,summary,counts,prep


def read_footer(path):
    with path.open('rb') as f:
        f.seek(max(0,path.stat().st_size-65536))
        for raw in reversed(f.read().splitlines()):
            if not raw.startswith(b'{'):
                continue
            try:
                row=json.loads(raw)
            except ValueError:
                continue
            if row.get('event')=='astra_C311_driver_finished':
                return path.name,row
    raise ValueError('Missing C311 terminal footer')


def make_contract(old,cfg,auth,parent_evidence):
    contract=json.loads(json.dumps(old))
    contract.update(config=cfg.model_dump(mode='json'),runtime=js.runtime_config(cfg,True).model_dump(mode='json'))
    contract['protocol'].update(proposals_per_arm=budget.LAST,physical_point_limit_per_arm=cfg.point_budget,
        continuation_version=auth['version'],phase_authorization=auth,stage_manifest_sha256=m.sha(ctl.STAGE/'manifest.json'),
        memory_lineage=dict(parent=str(ctl.PARENT),parent_contract_hash=digest(old),
            history_hash=parent_evidence['history_hash'],parent_journal_tail=parent_evidence['journal_tail'],
            boundary_sha256=m.sha(ctl.STAGE/'C311_boundary.json')))
    return contract


def prepare():
    parent,target,stage,root=ctl.PARENT,ctl.TARGET,ctl.STAGE,ctl.PROJECT
    auth,_=ctl.release_evidence()
    owner=ctl.owner_for('prepare')
    with run_lock(parent),budget.scope():
        if target.exists() or (stage/'C311_boundary.json').exists():
            raise ValueError('Existing C461 preparation requires reconciliation')
        old,summary,counts,prior_preparation=boundary(parent,auth)
        cfg=budget.from_terminal(old['config'],summary['point_evaluations'])
        old_cfg=budget.parent.PhaseConfig.model_validate(old['config'])
        checks,inventory=prior.science_check(root,parent,old,auth)
        history=m.rows_in(parent)
        if len(history)!=311 or warm.original.fault(history[-1],parent):
            raise ValueError('Unresolved or incomplete C311 terminal round')
        warm.report('C311_closed_ledger_check_started',parent_job=auth['parent_job'])
        ledger=warm.ParentLedger(parent,js.runtime_config(old_cfg,True),recent_rounds=3)
        warm.check_providers(ledger,history,m.load(parent/'continuation_authorization.json'))
        prior.check_transports(parent,ledger)
        check_prefix(ledger,prior_preparation,history)
        if ledger._counts!=counts or ledger.rows[-1]['event']!='completed':
            raise ValueError('Closed C311 journal and summary differ')
        checkpoint=m.checkpoint_files(parent)
        evidence=dict(job_id=auth['parent_job'],slurm=ctl.require_completed(auth['parent_job']),
            contract_sha256=m.sha(parent/'contract.json'),summary_sha256=m.sha(parent/'summary.json'),
            round_311_sha256=m.sha(parent/'rounds/0311.json'),checkpoint=checkpoint,closed_counts=counts,
            point_evaluations=summary['point_evaluations'],journal_sha256=m.sha(parent/'work.jsonl'),
            journal_tail=ledger.rows[-1]['hash'],journal_rows=len(ledger.rows),history_hash=digest(history),
            effective_cumulative_points=cfg.point_budget,checked_ledger=ledger.verification_report,
            parent_preparation_sha256=m.sha(parent/'astra_c311_preparation.json'))
        write_json(stage/'C311_boundary.json',evidence,exclusive=True)
        parent_proof=offline_context(root,parent,old,cfg,inventory,history,ledger,budget.FIRST)
        write_json(stage/'parent_C312_context.json',parent_proof,exclusive=True)
        warm.report('C312_parent_offline_input_verified',**parent_proof)
        target.mkdir()
        with run_lock(target):
            def copied(_event,**info):
                warm.report('C311_history_files_copied',**info)
            stamps,count=prior.copy_history(parent,target,copied)
            contract=make_contract(old,cfg,auth,evidence)
            write_json(target/'contract.json',contract,exclusive=True)
            warm.c250.clone_cache(ledger,target,cfg,True,stamps)
            del stamps
            state_hash=warm.advance_checkpoint(target,root,cfg,ledger,history)
            actual=offline_context(root,target,contract,cfg,inventory,m.rows_in(target),ledger,budget.FIRST)
            if (actual!=parent_proof or m.sha(target/'work.jsonl')!=evidence['journal_sha256']
                    or m.checkpoint_files(parent)!=checkpoint
                    or any(m.sha(target/'lineage'/n)!=h for n,h in checkpoint.items())):
                raise ValueError('Copied memory, ledger, first Astra wire or archived checkpoint differs')
            receipt=dict(version=auth['version'],status='prepared',job_id=owner['job_id'],parent=str(parent),target=str(target),
                authorization_sha256=ctl.AUTH_SHA,manifest_sha256=m.sha(stage/'manifest.json'),
                terminal_boundary_sha256=m.sha(stage/'C311_boundary.json'),actual_context=actual,closed_counts=counts,
                parent_checkpoint_state_hash=state_hash,starting_checkpoint=m.checkpoint_files(target),
                contract_sha256=m.sha(target/'contract.json'),copied_files=count,
                copy_index_sha256=m.sha(target/'lineage/copied_sha256.jsonl'),new_paid_requests=0,new_physics_points=0)
            check_markers(parent)
            ctl.no_conflicts(ctl.queue(),{owner['job_id']})
            write_json(target/'astra_c461_preparation.json',receipt,exclusive=True)
            write_json(parent/m.CLAIM,dict(version=auth['version'],target=str(target),receipt_hash=digest(receipt)),exclusive=True)
        warm.report('C312_ready',verified_points=actual['verified_point_memory_rows'],copied_files=count,
                    effective_point_cap=cfg.point_budget,paid_requests=0)


def first_live(root,parent,target,stage,auth):
    check_markers(parent)
    check_markers(target)
    check_no_next_artifacts(target)
    r=m.load(target/'astra_c461_preparation.json')
    evidence=m.load(stage/'C311_boundary.json')
    old=m.load(parent/'contract.json')
    cfg=budget.from_terminal(old['config'],evidence['point_evaluations'])
    contract=m.load(target/'contract.json')
    if (r['status']!='prepared' or m.load(parent/m.CLAIM)!=dict(version=auth['version'],target=str(target),receipt_hash=digest(r))
            or r['authorization_sha256']!=ctl.AUTH_SHA or r['manifest_sha256']!=m.sha(stage/'manifest.json')
            or r['terminal_boundary_sha256']!=m.sha(stage/'C311_boundary.json') or r['actual_context']!=m.load(stage/'parent_C312_context.json')
            or r['closed_counts']!=evidence['closed_counts'] or r['actual_context']['history_hash']!=evidence['history_hash']
            or m.sha(parent/'contract.json')!=evidence['contract_sha256'] or m.sha(parent/'summary.json')!=evidence['summary_sha256']
            or m.sha(parent/'rounds/0311.json')!=evidence['round_311_sha256'] or m.sha(target/'contract.json')!=r['contract_sha256']
            or m.sha(target/'continuation_authorization.json')!=auth['prior_c197_authorization_sha256']
            or contract!=make_contract(old,cfg,auth,evidence) or m.checkpoint_files(target)!=r['starting_checkpoint']
            or m.sha(target/'work.jsonl')!=evidence['journal_sha256'] or digest(m.rows_in(target))!=evidence['history_hash']
            or (target/'summary.json').exists() or (stage/'verified_live_C312_input.json').exists()):
        raise ValueError('Prepared C312 boundary or original receipts changed before generation')
    checks,_=prior.science_check(root,parent,old,auth)
    return cfg,contract,checks,r['actual_context']


def live_gate(ctx,history,points,used,proof):
    n=ctx['round']
    cap=proof['budget']['points_limit']
    if (not budget.FIRST<=n<=budget.LAST or len(history)!=n-1 or used['provider_used']!=n-1
            or used['provider_limit']!=budget.LAST or used['points_limit']!=cap
            or not proof['budget']['points_used']<=used['points_used']<=cap):
        raise ValueError('Astra round or cumulative budget differs')
    if n==budget.FIRST:
        if (digest(ctx)!=proof['context_hash'] or digest(history)!=proof['history_hash'] or used!=proof['budget']
                or len(points)!=proof['verified_point_memory_rows']):
            raise ValueError('Live C312 does not reproduce the two independent offline fixtures')
        write_json(ctl.STAGE/'verified_live_C312_input.json',proof,exclusive=True)


def live():
    parent,target,stage,root=ctl.PARENT,ctl.TARGET,ctl.STAGE,ctl.PROJECT
    auth,_=ctl.release_evidence()
    owner=ctl.owner_for('live')
    stop=[False]
    def pause(*_):
        stop[0]=True
    for sig in (signal.SIGUSR1,signal.SIGTERM):
        signal.signal(sig,pause)
    with run_lock(parent),budget.scope():
        with run_lock(target):
            cfg,contract,checks,proof=first_live(root,parent,target,stage,auth)
        if stop[0]:
            raise RuntimeError('Allocation signal before first new generation')
        provider=warm.AstraProvider(warm.application_key(),allow_live=True,audit_dir=target/'provider_transport')
        provider.preflight()
        def gate(ctx,history,points,used):
            live_gate(ctx,history,points,used,proof)
        try:
            with warm.c250.policy_scope(m.load(target/'continuation_authorization.json'),target), prior.focused(gate):
                summary=js.run(root,cfg,target,provider=provider,inventory=checks/'matching',
                    pole_certificate=checks/'poles',physical=True,allow_live=True,resume=True,
                    protocol=contract['protocol'],context_factory=warm.feedback.context_factory(root,target.parent,'C',stop))
        except (warm.original.APause,warm.original.CPause) as exc:
            write_json(target/'boundary_pause.json',dict(status='paused',job=owner['job_id'],
                round=m.rows_in(target)[-1]['round'],reason=type(exc).__name__),exclusive=True)
            return 75
        last=m.rows_in(target)[-1]
        fault=warm.original.fault(last,target)
        if fault or summary['status']=='blocked':
            warm.original.mark_fault(target.parent,'C',fault or dict(kind='blocked_run'),last['round'])
            return 2
        warm.report('astra_C461_driver_finished',status=summary['status'],rounds=summary['rounds_completed'],
                    points=summary['point_evaluations'],stop_reason=summary['stop_reason'])
        return 0 if summary['status']=='completed' else 75


if __name__=='__main__':
    if sys.argv[1]=='prepare':
        prepare()
    elif sys.argv[1]=='live':
        raise SystemExit(live())
    else:
        raise SystemExit('Expected prepare or live')

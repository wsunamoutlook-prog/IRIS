"""Explicit C-only extension with one hash-bound abandoned unknown request.

Original records and charges stay immutable. Only the new child checkpoint
advances; all other unknown outcomes still stop. No submission occurs here.
"""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import threading

from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json
from cluster import ac_sm200_memory_migration as m
from cluster import ac_sm200_feedback_v2 as feedback
from cluster import ac_sm200_20261103 as original
from cluster.recent_rounds_ledger import RecentJointLedger, fingerprint, VERSION as RECENT_VERSION

VERSION = 'AC-C250-authorized-continuation-2'
RECEIPT = 'c250_migration.json'
CLAIM = m.CLAIM
FILES = (*m.DRIVERS, 'ac_sm200_c250.py', 'verify_ac_sm200_c250.py', 'recent_rounds_ledger.py',
         'ac_sm200_recent_startup.py')
_scope_lock = threading.Lock()


def manifest(root):
    return {'cluster/'+n:m.sha(Path(root)/'cluster'/n) for n in FILES}


def inherited_known_failure(row, auth):
    """Only previously closed history can retain its known rejected responses."""
    failure = row.get('provider_failure')
    return (type(row.get('round')) is int and 0 < row['round'] < auth['abandoned_round']
            and isinstance(failure, dict) and failure.get('outcome_unknown') is False)


def authorization(parent, auth, old):
    """Bind the exact user disposition to one closed failed provider artifact."""
    parent = Path(parent)
    cfg = JointConfig.model_validate(old['config'])
    rows = m.rows_in(parent)
    if (auth.get('version') != VERSION or auth.get('decision') != 'abandon_unknown_keep_charge_no_retry'
            or cfg.arm != 'C' or auth.get('arm') != 'C'
            or auth.get('parent_contract_sha256') != m.sha(parent/'contract.json')
            or auth.get('parent_history_hash') != digest(rows)
            or auth.get('old_proposal_cap') != cfg.api_budget
            or auth.get('point_cap') != cfg.point_budget
            or auth.get('old_round_cap') != cfg.rounds):
        raise ValueError('Authorization does not match this parent and original caps')
    n = auth.get('abandoned_round')
    if type(n) is not int or len(rows) != n or type(auth.get('new_proposal_cap')) is not int:
        raise ValueError('Only the exact terminal failed round can be abandoned')
    if not cfg.api_budget < auth['new_proposal_cap'] <= 500:
        raise ValueError('Explicit new proposal cap required')
    if old['physical'] and (n != 197 or cfg.rounds != 200 or cfg.api_budget != 200
            or cfg.point_budget != 200000 or auth['new_proposal_cap'] != 250):
        raise ValueError('Only the explicitly authorized C197 / 250 / 200000 transition is supported')
    request_hash=auth.get('provider_request_sha256')
    if old['physical'] or request_hash:
        if not request_hash or m.sha(parent/'provider_transport'/f'{n:04d}.request.json')!=request_hash:
            raise ValueError('Original unknown request changed or lacks authorization binding')
        if any((parent/'provider_transport'/f'{n:04d}.{suffix}.json').exists() for suffix in ('wire','receipt')):
            raise ValueError('New provider response evidence appeared; inspect before abandonment')
    row = rows[-1]
    failure = dict(code='http_error', http_status=503, outcome_unknown=True)
    if (row.get('provider_failure') != failure or row.get('evaluations', 0)
            or any(row.get(k) for k in ('points_ref','best','best_q','best_reward','sm_result','sm_choice'))
            or m.sha(parent/'rounds'/f'{n:04d}.json') != auth['failed_round_sha256']):
        raise ValueError('Abandoned round is not the exact unscored HTTP503 record')
    key = auth.get('provider_key', '')
    if len(key) != 64 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('Invalid bound provider key')
    provider_path = parent/'work/provider'/f'{key}.json'
    if m.sha(provider_path) != auth.get('provider_result_sha256'):
        raise ValueError('Abandoned provider artifact changed')
    wrapped = m.load(provider_path)
    if wrapped.get('status') != 'returned' or (wrapped.get('value') or {}).get('provider_failure') != failure:
        raise ValueError('Provider artifact does not match the authorized unknown outcome')
    unknown = [r['round'] for r in rows if r.get('provider_failure') and not inherited_known_failure(r, auth)]
    if unknown != [n]:
        raise ValueError('Additional provider failures require separate disposition')
    allowed = auth.get('stop_sha256')
    stop = parent.parent/'STOP_AC.json'
    if allowed:
        if m.sha(stop) != allowed:
            raise ValueError('Original STOP changed')
        value = m.load(stop)
        if (value.get('arm') != 'C' or value.get('round') != n
                or value.get('reason') != dict(kind='provider_failure', detail=failure)):
            raise ValueError('STOP does not describe only the authorized failed request')
    elif old['physical'] or stop.exists():
        raise ValueError('Exact original STOP evidence required')
    for path in (parent/'STOP', parent/'STOP.json', parent.parent/'STOP_CONTEXT_C.json'):
        if path.exists():raise ValueError('Additional unresolved stop: '+str(path))
    return cfg.model_copy(update={'rounds': auth['new_proposal_cap'], 'api_budget': auth['new_proposal_cap']})


def verified_release(root, path):
    from cluster.verify_ac_sm200_c250 import TESTS
    from cluster.verify_ac_sm200_feedback_v2 import environment
    r = m.load(path)
    if (r.get('version') != VERSION or r.get('status') != 'passed'
            or r.get('environment') != environment() or r.get('source_hash') != js.source_fingerprint(root)
            or r.get('driver_manifest') != manifest(root) or r.get('failed') or r.get('skipped')
            or not r.get('tests') or r.get('returncode') != 0
            or r.get('tests_sha256') != {n:m.sha(Path(root)/n) for n in TESTS}):
        raise ValueError('C250 release/environment does not match successful tests')
    for name,h in r['evidence_sha256'].items():
        p = Path(path).parent/name
        if p.resolve().parent != Path(path).resolve().parent or m.sha(p) != h:
            raise ValueError('Release evidence changed')
    return dict(path=str(Path(path).resolve()), sha256=m.sha(path), driver_manifest=manifest(root))


@contextmanager
def policy_scope(auth, out, *, recovery=None):
    """Narrow scoped hooks; no global weakening of the legacy default driver."""
    out = Path(out).resolve()
    if not _scope_lock.acquire(blocking=False):raise RuntimeError('Concurrent continuation policy scope')
    ledger_class, fault = js.JointLedger, original.fault
    owner = threading.get_ident()
    def ledger(path, cfg):
        if threading.get_ident() != owner or Path(path).resolve() != out:
            raise RuntimeError('Continuation ledger called outside its authorized run')
        obj = RecentJointLedger(path, cfg, recent_rounds=3, verified_recovery=recovery)
        write_json(out/'startup_integrity'/('c250_'+str(__import__('time').time_ns())+'.json'),
                   dict(obj.verification_report, continuation_policy=VERSION), exclusive=True)
        print(json.dumps(dict(event='c250_ledger_verified', **obj.verification_report)), flush=True)
        return obj
    def checked_fault(row, path=None):
        if (threading.get_ident() == owner and path is not None and Path(path).resolve() == out
                and row.get('round') == auth['abandoned_round']):
            if (m.sha(out/'rounds'/f'{row["round"]:04d}.json') != auth['failed_round_sha256']
                    or row != m.load(out/'rounds'/f'{row["round"]:04d}.json')
                    or m.sha(out/'work/provider'/f'{auth["provider_key"]}.json') != auth['provider_result_sha256']):
                raise ValueError('Acknowledged failed request changed')
            return None
        return fault(row, path)
    js.JointLedger, original.fault = ledger, checked_fault
    try:
        yield
    finally:
        js.JointLedger, original.fault = ledger_class, fault
        _scope_lock.release()


def boundary(root, out, old, cfg, auth, *, initial=False):
    history = m.rows_in(out)
    ledger = js.JointLedger(out, js.runtime_config(cfg, old['physical']))
    if not history or set(ledger.reserved) != set(ledger.completed):
        raise ValueError('Unfinished or empty work ledger; no replay or refund')
    providers = [p for p in ledger.reserved.values() if p['kind'] == 'provider']
    if sorted(p['identity']['round'] for p in providers) != list(range(1,len(history)+1)):
        raise ValueError('Provider reservations do not match contiguous history')
    for p in providers:
        value = m.load(ledger.result_path('provider', p['key']))
        r = p['identity']['round']; v = value.get('value') or {}; failure = v.get('provider_failure')
        if value.get('status') != 'returned':raise ValueError('Unknown adapter outcome')
        if history[r-1].get('provider_failure') != failure:raise ValueError('Provider/row mismatch')
        if failure and not inherited_known_failure(history[r-1], auth):
            if (r != auth['abandoned_round'] or p['key'] != auth['provider_key']
                    or m.sha(ledger.result_path('provider',p['key'])) != auth['provider_result_sha256']):
                raise ValueError('New or unacknowledged provider failure')
        elif not failure and old['physical'] and (not v.get('transport_attempted') or not v.get('response_received')):
            raise ValueError('Missing known provider response')
    if len(history) >= min(cfg.rounds,cfg.api_budget):raise ValueError('Proposal cap exhausted')
    if ledger._counts['point']+ledger._counts['de']+cfg.points_per_round > cfg.point_budget:
        raise ValueError('Remaining original point budget cannot fund next batch')
    n = len(history); state = m.checkpoint(out,cfg,ledger,root)
    expected_failure = history[-1].get('provider_failure') if initial else {}
    valid = ((state.next == ('context',) and state.values.get('round') == n+1)
        or (state.next in ((),('advance',)) and state.values.get('round') == n))
    if not valid or state.values.get('memory') != history or bool(state.values.get('provider_failure')) != bool(expected_failure):
        raise ValueError('Unsafe SQLite boundary')
    if initial and state.values.get('provider_failure') != expected_failure:raise ValueError('Unexpected terminal failure state')
    if any(int(p.stem)>n for p in (out/'contexts').glob('*.json')):raise ValueError('Unclosed future context')
    if old['physical'] and original.fault(history[-1],out):raise ValueError('Other unresolved last-round fault')
    points=js.read_points(history,out,{})
    diagnostics=js.latest_feedback(history,out,cfg.search_metric)
    return dict(closed_rounds=n,next_round=n+1,history_hash=digest(history),journal_hash=ledger.rows[-1]['hash'],
        counts=dict(ledger._counts),units=dict(ledger._units),checkpoint_values_hash=digest(state.values),
        checkpoint_next=list(state.next),checkpoint_files_sha256=m.checkpoint_files(out),
        verified_points=len(points),diagnostics_hash=digest(diagnostics),result_verification=ledger.verification_report),history,ledger


def clone_cache(parent_ledger, target, cfg, physical, copy_metadata):
    """Translate verified payload metadata only after independent byte-identical copying."""
    files={}
    for name,(result_hash,stamp) in parent_ledger._verified.items():
        rel='work/'+name+'.json'
        source=parent_ledger.out/rel; dest=target/rel
        evidence=copy_metadata[rel]
        if (fingerprint(source)!=stamp or evidence['parent']!=stamp
                or fingerprint(dest)!=evidence['child']):
            raise ValueError('Verified result changed while cloning: '+name)
        files[name]=[result_hash,fingerprint(dest)]
    r=dict(version=RECENT_VERSION,identity=dict(out=str(target.resolve()),
        config_hash=digest(js.runtime_config(cfg,physical).model_dump(mode='json')),
        contract_sha256=m.sha(target/'contract.json')),journal_rows=len(parent_ledger.rows),
        journal_tail=parent_ledger.rows[-1]['hash'],files=files,
        checked_at_utc=datetime.now(timezone.utc).isoformat(),
        startup_report=dict(continuation_policy=VERSION,verified_source_copy=True,
            parent_report=parent_ledger.verification_report))
    directory=target/'startup_integrity';directory.mkdir(exist_ok=True)
    write_json(directory/'migration_seed.json',r,exclusive=True)
    write_json(directory/'latest.json',dict(file='migration_seed.json',sha256=m.sha(directory/'migration_seed.json')),exclusive=True)


def prepare(root,parent,target,*,auth,inventory=None,poles=None,certificate=None,recovery=None):
    root,parent,target=map(lambda p:Path(p).resolve(),(root,parent,target))
    if target.exists() or target.is_relative_to(parent) or parent.is_relative_to(target):raise ValueError('New separate target required')
    with run_lock(parent):
        if (parent/CLAIM).exists():raise ValueError('Parent already has a continuation claim')
        old=m.load(parent/'contract.json');cfg=authorization(parent,auth,old)
        _,inv=m.scientific_inputs(root,old,inventory,poles)
        release=verified_release(root,certificate) if old['physical'] else None
        scheduler=m.scheduler_check(parent,'C') if old['physical'] else dict(status='synthetic_offline')
        print(json.dumps(dict(event='c250_parent_identity_verified',at_utc=datetime.now(timezone.utc).isoformat(),
            next_round=auth['abandoned_round']+1,proposal_cap=cfg.api_budget,point_cap=cfg.point_budget)),flush=True)
        with policy_scope(auth,parent,recovery=recovery):
            checked,history,ledger=boundary(root,parent,old,cfg,auth,initial=True)
        target.mkdir(parents=True)
        with run_lock(target):
            copied={};copy_metadata={}
            for source in sorted(parent.rglob('*')):
                rel=source.relative_to(parent)
                if source.is_symlink():raise ValueError('Symlink in parent evidence')
                if (not source.is_file() or rel.name=='.lock' or rel.parts[0].startswith('checkpoints.sqlite')
                        or rel.parts[0]=='startup_integrity'):continue
                dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True)
                stamp=fingerprint(source)
                h=hashlib.sha256()
                with source.open('rb') as src, dest.open('xb') as dst:
                    for data in iter(lambda:src.read(8*1024*1024),b''):
                        h.update(data);dst.write(data)
                    dst.flush()
                h=h.hexdigest()
                if fingerprint(source)!=stamp or m.sha(dest)!=h:raise ValueError('Clone bytes changed')
                copied[str(rel)]=h
                copy_metadata[str(rel)]=dict(parent=stamp,child=fingerprint(dest))
                if len(copied)%10000==0:
                    print(json.dumps(dict(event='c250_clone_progress',files=len(copied),
                        at_utc=datetime.now(timezone.utc).isoformat())),flush=True)
            backup=target/'parent_checkpoint_files';backup.mkdir()
            for name,h in checked['checkpoint_files_sha256'].items():
                shutil.copy2(parent/name,backup/name)
                if m.sha(backup/name)!=h:raise ValueError('Parent checkpoint changed')
            with m.sqlite_snapshot(parent) as src:
                with closing(sqlite3.connect(target/'checkpoints.sqlite')) as dst:src.backup(dst)
            write_json(target/'parent_contract.json',old,exclusive=True)
            write_json(target/'continuation_authorization.json',auth,exclusive=True)
            if auth.get('stop_sha256'):shutil.copy2(parent.parent/'STOP_AC.json',target/'parent_STOP_AC.json')
            new=json.loads(json.dumps(old));new['config']=cfg.model_dump(mode='json')
            new['runtime']=js.runtime_config(cfg,old['physical']).model_dump(mode='json')
            new.setdefault('protocol',{}).update(proposals_per_arm=cfg.rounds,physical_point_limit_per_arm=cfg.point_budget,
                historical_parameters_imported=True,feedback_policy=feedback.POLICY,
                continuation_version=VERSION,continuation_driver_manifest=manifest(root),authorization_hash=digest(auth),
                memory_lineage=dict(parent=str(parent),parent_contract_hash=digest(old),boundary=checked),
                unknown_request_disposition='C197 only: preserve unknown result and full charge; abandon without replay',
                startup_check=dict(recent_rounds=3,policy=RECENT_VERSION))
            write_json(target/'contract.json',new)
            clone_cache(ledger,target,cfg,old['physical'],copy_metadata)
            with policy_scope(auth,target):
                child_ledger=js.JointLedger(target,js.runtime_config(cfg,old['physical']))
                before=m.checkpoint(target,cfg,child_ledger,root)
                if digest(before.values)!=checked['checkpoint_values_hash']:raise ValueError('Copied SQLite differs')
                with closing(sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False)) as conn:
                    saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
                    app=js.build_graph(root,cfg,target,[],child_ledger,None,None).compile(checkpointer=saver)
                    opts=dict(configurable={'thread_id':'joint_C'})
                    app.update_state(opts,dict(round=len(history)+1,memory=history,provider_failure={},error='',
                        response={},proposal={},result={},items=[],points_ref={},sm_choice={}),as_node='advance')
                    state=app.get_state(opts)
                    if state.next!=('context',) or state.values['memory']!=history:raise ValueError('Unsafe next context')
                archived={}
                for name in ('summary.json','boundary_pause.json','STOP_AFTER_ROUND','provider_preflight.json'):
                    if (target/name).exists():
                        dest='parent_'+name
                        if (target/dest).exists():raise ValueError('Ambiguous archive')
                        (target/name).rename(target/dest);archived[name]=dest
                actual_context=m.offline_context(root,target,new,cfg,inv,history,child_ledger)
                if child_ledger.rows!=ledger.rows or child_ledger._counts!=ledger._counts:raise ValueError('Charged work changed')
            for rel,h in copied.items():
                if fingerprint(parent/rel)!=copy_metadata[rel]['parent']:raise ValueError('Parent changed during migration')
                if rel not in archived and rel!='contract.json' and fingerprint(target/rel)!=copy_metadata[rel]['child']:
                    raise ValueError('Inherited bytes changed')
                if rel in archived and m.sha(target/archived[rel])!=h:raise ValueError('Archived bytes changed')
            if m.checkpoint_files(parent)!=checked['checkpoint_files_sha256']:raise ValueError('Parent SQLite changed')
            if old['physical']:scheduler=m.scheduler_check(parent,'C')
            record=dict(version=VERSION,status='prepared_offline',parent=str(parent),target=str(target),
                old_contract_hash=digest(old),new_contract_hash=digest(new),authorization_hash=digest(auth),
                boundary=checked,copied_sha256=copied,archived=archived,scheduler=scheduler,actual_context=actual_context,
                release=release,parent_journal_sha256=m.sha(parent/'work.jsonl'),parent_journal_bytes=(parent/'work.jsonl').stat().st_size,
                parent_history_hash=digest(history),original_rows_unchanged=True,physics_cache_preserved=True,
                proposal_cap_old=auth['old_proposal_cap'],proposal_cap_new=cfg.api_budget,point_cap_unchanged=cfg.point_budget,
                abandoned_round=auth['abandoned_round'],unknown_flag_preserved=True,failed_calls_refunded=False,
                real_api_calls=0,physical_scores=0,job_submitted=False,automation_resumed=False)
            write_json(target/RECEIPT,record,exclusive=True)
            write_json(parent/CLAIM,dict(version=VERSION,target=str(target),receipt_hash=digest(record)),exclusive=True)
            print(json.dumps(dict(event='c250_prepared',next_round=actual_context['next_round'],
                files_copied=len(copied),at_utc=datetime.now(timezone.utc).isoformat())),flush=True)
            return record


def checked_target(root,target):
    target=Path(target).resolve();r=m.load(target/RECEIPT);parent=Path(r['parent'])
    auth=m.load(target/'continuation_authorization.json');old=m.load(target/'parent_contract.json')
    cfg=authorization(parent,auth,old)
    contract=m.load(target/'contract.json')
    if (r['version']!=VERSION or r['status']!='prepared_offline' or r['target']!=str(target)
            or r['authorization_hash']!=digest(auth) or digest(contract)!=r['new_contract_hash']
            or contract['config']!=cfg.model_dump(mode='json')
            or contract['protocol']['continuation_driver_manifest']!=manifest(root)
            or m.load(parent/CLAIM)!=dict(version=VERSION,target=str(target),receipt_hash=digest(r))):
        raise ValueError('Changed continuation ownership, policy or contract')
    if m.checkpoint_files(parent)!=r['boundary']['checkpoint_files_sha256']:
        raise ValueError('Parent checkpoint changed')
    if m.sha(parent/'work.jsonl')!=r['parent_journal_sha256']:
        raise ValueError('Parent charged journal changed')
    h=hashlib.sha256();remaining=r['parent_journal_bytes']
    with (target/'work.jsonl').open('rb') as f:
        while remaining:
            data=f.read(min(8*1024*1024,remaining))
            if not data:raise ValueError('Truncated inherited journal')
            h.update(data);remaining-=len(data)
    if h.hexdigest()!=r['parent_journal_sha256'] or digest(m.rows_in(target)[:auth['abandoned_round']])!=r['parent_history_hash']:
        raise ValueError('Inherited history or journal prefix changed')
    for path in (target/'STOP',target/'STOP.json',target.parent/'STOP_AC.json',target.parent/'STOP_CONTEXT_C.json'):
        if path.exists():raise ValueError('Child has a new stop marker')
    return r,contract,auth,old,cfg


def resume(root,target,*,provider,inventory=None,poles=None,allow_live=False,stop=None,pause_after_round=False):
    root,target=Path(root).resolve(),Path(target).resolve()
    receipt=m.load(target/RECEIPT)
    with run_lock(Path(receipt['parent'])):
        receipt,contract,auth,old,cfg=checked_target(root,target)
        m.scientific_inputs(root,old,inventory,poles)
        if contract['physical']:
            if not allow_live or getattr(provider,'offline',False):raise ValueError('Explicit live provider required')
            if verified_release(root,receipt['release']['path'])!=receipt['release']:raise ValueError('Release changed')
            m.scheduler_check(Path(receipt['parent']),'C')
        elif not getattr(provider,'offline',False):raise ValueError('Synthetic continuation forbids live provider')
        with policy_scope(auth,target):
            with run_lock(target):boundary(root,target,contract,cfg,auth)
            if contract['physical']:
                factory=feedback.context_factory(root,target.parent,'C',stop)
            else:
                def factory(cfg,r,inv,memory,out,experiment):
                    ctx=js.joint_base_context(cfg,r,inv,memory,out,experiment)
                    ctx['feedback_version']=feedback.VERSION
                    return ctx
            with feedback.feedback_session():
                summary=js.run(root,cfg,target,provider=provider,inventory=inventory,pole_certificate=poles,
                    physical=contract['physical'],allow_live=allow_live,resume=True,context_factory=factory,
                    protocol=contract['protocol'],pause_after_round=pause_after_round)
        return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','resume'])
    for n in ('root','target'):p.add_argument('--'+n,type=Path,required=True)
    for n in ('parent','authorization','inventory','poles','certificate','recovery','report'):p.add_argument('--'+n,type=Path)
    p.add_argument('--allow-live',action='store_true')
    a=p.parse_args()
    if a.action=='prepare':
        if not a.parent or not a.authorization or not a.report:p.error('Preparation needs parent, authorization and report')
        result=prepare(a.root,a.parent,a.target,auth=m.load(a.authorization),inventory=a.inventory,
            poles=a.poles,certificate=a.certificate,recovery=a.recovery)
        write_json(a.report,result,exclusive=True)
        print(json.dumps(dict(status=result['status'],next_round=result['actual_context']['next_round'])),flush=True)
        return 0
    if not a.allow_live:p.error('Explicit live opt-in required')
    key=os.environ.get('ANTHROPIC_API_KEY')
    if not key:raise SystemExit('Provider environment variable missing; no credential file read')
    from cluster.joint_sonnet import SonnetProvider
    stop=[False]
    def pause(*_):stop[0]=True
    for s in (signal.SIGUSR1,signal.SIGTERM):signal.signal(s,pause)
    provider=SonnetProvider(key,arm='C',allow_live=True,audit_dir=a.target/'provider_transport',sm_wire=True,sm_json_prompt=True)
    try:
        result=resume(a.root,a.target,provider=provider,inventory=a.inventory,poles=a.poles,allow_live=True,stop=stop)
        last=m.rows_in(a.target)[-1];why=original.fault(last,a.target)
        if result['status']=='blocked' or why:
            original.mark_fault(a.target.parent,'C',why or dict(kind='blocked_run'),last['round']);return 2
        print(json.dumps({k:result[k] for k in ('status','rounds_completed','stop_reason')}),flush=True)
        return 0 if result['status']=='completed' else 75
    except (original.GuardPause,original.APause,original.CPause) as exc:
        write_json(a.target/'boundary_pause.json',dict(status='paused_at_round_boundary',reason=str(exc),budget_preserved=True))
        return 75


if __name__=='__main__':raise SystemExit(main())

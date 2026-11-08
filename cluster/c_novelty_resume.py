"""Prepare a separate, closed-checkpoint policy continuation without new budgets.

No Slurm submission, credential access or provider call. Physical migrations
require new validation artifacts and an unchanged non-search source tree.
"""
import copy,json,shutil,sqlite3
from pathlib import Path
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock

SEARCH_FILES={'joint_policy.py','three_spin_policy.py','joint_search.py','joint_context.py','novel_theory.py',
              'cli.py','validation_runner.py','validation_observer.py'}
SCHEMA_REJECTION='The compiled grammar is too large, which would cause performance issues. Simplify your tool schemas or reduce the number of strict tools.'


def verified_schema_rejection(source,state,ledger):
    """One investigated known rejection, never a general HTTP retry policy.

    The complete ledger was already verified by its constructor. Require the
    checkpoint, immutable round and completed request result to agree. Preserve
    the charged request, and return evidence for advancing to the NEXT round.
    """
    failure=state.values.get('provider_failure')
    expected=dict(code='http_error',outcome_unknown=False,http_status=400,
                  error_type='invalid_request_error',message=SCHEMA_REJECTION)
    history=state.values.get('memory',[]);r=state.values.get('round')
    if state.next or failure!=expected or not history or history[-1]['round']!=r:
        raise ValueError('Not the investigated closed schema rejection')
    row=history[-1]
    if (row.get('points_ref') or state.values.get('items') or
        row.get('provider_failure')!=expected or
        json.loads((source/'rounds'/f'{r:04d}.json').read_text())!=row):
        raise ValueError('Schema rejection disagrees with immutable round')
    events=[e for e in ledger.reserved.values() if e.get('identity',{}).get('round')==r]
    if len(events)!=1 or events[0]['kind']!='provider':
        raise ValueError('Schema-rejected round must contain exactly one provider request and no physics work')
    event=events[0];pair=('provider',event['key'])
    if pair not in ledger.completed:raise ValueError('Unknown provider outcome')
    wrapped=json.loads(ledger.result_path(*pair).read_text());value=wrapped.get('value',{})
    if (wrapped.get('status')!='returned' or value.get('provider_failure')!=expected or
        value.get('response_received') is not True or value.get('transport_attempted') is not True):
        raise ValueError('Provider result is not a known completed rejection')
    return dict(rejected_round=r,charged_provider_key=event['key'],
                result_hash=ledger.completed[pair]['result_hash'],round_hash=digest(row),
                failure=expected,action='advance_next_round_no_refund_no_retry')


def clone(root,source,target,*,parent_root=None,inventory=None,poles=None,migration_tag='novelty'):
    root,source,target=map(Path,(root,source,target))
    if migration_tag not in ('novelty','named_coordinates_20261029','mandatory_feedback_20261029','schema_transport_20261029','transition_bracket_20261030','lossless_context_20261030','explicit_points_20261031'):
        raise ValueError('Undeclared continuation tag')
    if target.exists():raise ValueError('Target exists; inspect or resume it rather than resetting')
    with run_lock(source):
        old=json.loads((source/'contract.json').read_text());cfg=JointConfig.model_validate(old['config'])
        if cfg.arm!='C' or cfg.theory_scope!='three_spin_contact' or not cfg.pole_search:
            raise ValueError('Requires an existing three-spin scalar-pole C run')
        if cfg.batch_size!=1000:raise ValueError('This migration preserves the authorized 1000-point allocation')
        ledger=js.JointLedger(source,js.runtime_config(cfg,old['physical']))
        if set(ledger.reserved)!=set(ledger.completed):raise ValueError('Unknown or unfinished work must not be replayed')
        new_cfg=cfg.model_copy(update={'structure_policy':'novelty_first_v1'})
        new=copy.deepcopy(old);new['config']=new_cfg.model_dump(mode='json')
        from cluster.c_novelty_20261029 import protocol
        new['source_hash']=js.source_fingerprint(root);new['protocol']=protocol(root,explicit_points=migration_tag=='explicit_points_20261031')
        numerical_repair=None
        context_repair=None
        point_policy_change=None
        if old['physical']:
            if parent_root is None or inventory is None or poles is None:
                raise ValueError('Physical migration needs parent source, verified inventory and pole certificate')
            prior=Path(parent_root)
            if js.source_fingerprint(prior)!=old['source_hash']:raise ValueError('Parent source does not match saved contract')
            before=prior/'src/dm_discovery';after=root/'src/dm_discovery'
            files={p.relative_to(before).as_posix() for p in before.rglob('*.py')}|{p.relative_to(after).as_posix() for p in after.rglob('*.py')}
            if migration_tag=='transition_bracket_20261030':
                from cluster.c_transition_repair_20261030 import certificate
                numerical_repair=certificate(root,prior,old)
                new['evaluator_version']=numerical_repair['evaluator_version']
            elif migration_tag=='lossless_context_20261030':
                from cluster.c_lossless_context_20261030 import certificate
                context_repair=certificate(root,prior,old)
            elif migration_tag=='explicit_points_20261031':
                from cluster.c_explicit750_deploy import certificate
                point_policy_change=certificate(root,prior,old)
            else:
                for name in files-SEARCH_FILES:
                    a,b=before/name,after/name
                    if not a.exists() or not b.exists() or a.read_bytes()!=b.read_bytes():
                        raise ValueError('Non-search source changed: '+name)
            validation=json.loads((root/'logs/validation_summary.json').read_text())
            if validation.get('status')!='passed' or validation.get('source_hash')!=new['source_hash']:
                raise ValueError('Current-source validation is required')
            from dm_discovery.three_spin_policy import inventory as load_inventory
            from dm_discovery.three_spin_poles import load_certificate
            verified=load_inventory(inventory,new['source_hash'])
            if digest(verified)!=old['inventory_hash']:raise ValueError('Scientific inventory changed')
            new['pole_certificate_hash']=digest(load_certificate(poles,new['source_hash']))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,source,[],ledger,None,None).compile(checkpointer=saver)
            state=app.get_state(dict(configurable={'thread_id':'joint_C'}))
            history=state.values.get('memory',[])
            failure_recovery=None
            if state.next not in (('advance',),('context',),()):
                raise ValueError('Not a clean boundary; actual provider failures need separate investigation')
            if state.values.get('provider_failure'):
                if migration_tag!='schema_transport_20261029':
                    raise ValueError('Actual provider failures need separate investigation')
                failure_recovery=verified_schema_rejection(source,state,ledger)
            last=max((r['round'] for r in history),default=0);next_round=last+1
            if old['physical'] and migration_tag=='lossless_context_20261030':
                from cluster.c_lossless_context_20261030 import verify_closed_boundary
                verify_closed_boundary(source,state,ledger)
            if next_round>cfg.rounds or ledger._counts['provider']>=cfg.api_budget:
                raise ValueError('No authorized proposal slots remain')
            if ledger._counts['de']+ledger._counts['point']+1000>cfg.point_budget:
                raise ValueError('No complete authorized parameter allocation remains')
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('.lock','checkpoints.sqlite*'))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True) as src:
            with sqlite3.connect(target/'checkpoints.sqlite') as dst:src.backup(dst)
        with (target/f'contract.before_{migration_tag}.json').open('x') as f:json.dump(old,f,indent=2)
        (target/'contract.json').write_text(json.dumps(new,indent=2)+'\n')
        copied=js.JointLedger(target,js.runtime_config(new_cfg,old['physical']))
        with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,new_cfg,target,[],copied,None,None).compile(checkpointer=saver)
            options=dict(configurable={'thread_id':'joint_C'})
            app.update_state(options,dict(round=next_round,provider_failure={}),as_node='advance')
            after=app.get_state(options)
            assert after.next==('context',) and after.values['memory']==history
        record=dict(version='novelty-policy-continuation-1',parent=str(source),next_round=next_round,
            old_contract_hash=digest(old),new_contract_hash=digest(new),
            inherited_provider_reservations=ledger._counts['provider'],
            inherited_point_attempts=ledger._counts['de']+ledger._counts['point'],
            remaining_provider_slots=cfg.api_budget-ledger._counts['provider'],
            total_provider_cap=cfg.api_budget,total_point_cap=cfg.point_budget,
            historical_memory_preserved=True,experiment_unchanged=new['experiment']==old['experiment'],
            comparison='Warm continuation under a new structural policy; not the old matched comparison or a cold start')
        record['migration_tag']=migration_tag
        if numerical_repair:record['numerical_repair']=numerical_repair
        if context_repair:record['context_representation_repair']=context_repair
        if point_policy_change:record['parameter_policy_change']=point_policy_change
        if failure_recovery:record['known_rejection_recovery']=failure_recovery
        with (target/f'{migration_tag}_continuation.json').open('x') as f:json.dump(record,f,indent=2)
        # Replace only the derived latest summary, never any old result or ranking.
        if (target/'summary.json').exists():
            with (target/f'summary.before_{migration_tag}.json').open('xb') as f:f.write((target/'summary.json').read_bytes())
        (target/'summary.json').write_text(json.dumps(dict(status='prepared_not_started',continuation=record),indent=2)+'\n')
        return record

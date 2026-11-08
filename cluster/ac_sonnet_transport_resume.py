"""Fork a closed checkpoint for an explicit transport-only continuation.

The original directory is never edited. Work, reservations, memory and SQLite
state are copied; only two declared driver hashes and output capacity may change.
"""
import argparse,copy,json,re,shutil,sqlite3
from pathlib import Path
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock

ALLOWED={'joint_sonnet.py','ac_sonnet_runner_20261028.py'}


def clone(root,source,target,revision='transport2',known_schema_failure=False):
    if not re.fullmatch(r'transport[2-9][0-9]*',revision):raise ValueError('Invalid transport revision')
    root,source,target=map(Path,(root,source,target))
    if target.exists():raise ValueError('Continuation already exists; inspect and explicitly resume it')
    with run_lock(source):
        if not known_schema_failure:
            pause=json.loads((source/'boundary_pause.json').read_text())
            if pause['status']!='paused_at_round_boundary':raise ValueError('Requires a clean round boundary')
        old=json.loads((source/'contract.json').read_text());cfg=JointConfig.model_validate(old['config'])
        if old['source_hash']!=js.source_fingerprint(root):raise ValueError('Core source changed')
        ledger=js.JointLedger(source,js.runtime_config(cfg,old['physical']))
        if set(ledger.reserved)!=set(ledger.completed):raise ValueError('Unresolved work must not be replayed')
        if not known_schema_failure:
            # summary.json can be an inherited old failure report until the next
            # run ends. Inspect the actual checkpoint, not that stale snapshot.
            with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False) as connection:
                saver=js.SqliteSaver(connection,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
                app=js.build_graph(root,cfg,source,[],ledger,None,None,live=False).compile(checkpointer=saver)
                state=app.get_state(dict(configurable={'thread_id':'joint_'+cfg.arm}))
                if state.values.get('provider_failure'):
                    raise ValueError('Blocked checkpoint needs explicit known-schema recovery')
                if state.next not in (('context',),('advance',),()):
                    raise ValueError('Checkpoint is not at a closed round boundary')
        if known_schema_failure:
            summary=json.loads((source/'summary.json').read_text());failure=summary.get('error') or {}
            if (summary.get('status')!='blocked' or failure.get('http_status')!=400
                    or failure.get('code')!='http_error' or failure.get('outcome_unknown') is not False
                    or failure.get('error_type')!='invalid_request_error'
                    or 'compiled grammar is too large' not in failure.get('message','')):
                raise ValueError('Only the diagnosed known HTTP400 schema failure may be continued')
        new=copy.deepcopy(old)
        for name,prior in old['protocol']['driver_hashes'].items():
            current=digest((root/'cluster'/name).read_text())
            if current!=prior and name not in ALLOWED:raise ValueError('Nontransport driver changed: '+name)
            new['protocol']['driver_hashes'][name]=current
        if old['physical']:
            new['transport_output_token_limit']=32768 if cfg.arm=='A' else 65536
        # No config, physics, schedule, round or accounting mutation is allowed.
        a,b=copy.deepcopy(old),copy.deepcopy(new)
        for d in (a,b):
            d.pop('transport_output_token_limit');d['protocol'].pop('driver_hashes')
        if a!=b:raise AssertionError('Illegal continuation change')
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('.lock','checkpoints.sqlite*'))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True) as src:
            with sqlite3.connect(target/'checkpoints.sqlite') as dst:src.backup(dst)
        audit=target/f'contract.before_{revision}.json'
        with audit.open('x') as f:f.write(json.dumps(old,indent=2)+'\n')
        (target/'contract.json').write_text(json.dumps(new,indent=2)+'\n')
        copied=js.JointLedger(target,js.runtime_config(cfg,old['physical']))
        assert copied.rows==ledger.rows
        next_round=None
        if known_schema_failure:
            # Append a new checkpoint in the COPY through LangGraph's public API.
            # Do not edit past memory, results, ledger records or the parent DB.
            with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as connection:
                saver=js.SqliteSaver(connection,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
                app=js.build_graph(root,cfg,target,[],copied,None,None,live=old['physical']).compile(checkpointer=saver)
                options=dict(configurable={'thread_id':'joint_'+cfg.arm})
                before=app.get_state(options)
                if before.next or before.values.get('provider_failure')!=failure:
                    raise ValueError('Checkpoint does not match the diagnosed closed failure')
                if len(before.values['memory'])!=before.values['round']:raise ValueError('Incomplete round memory')
                next_round=before.values['round']+1
                if next_round>cfg.rounds:raise ValueError('No remaining proposal slots')
                app.update_state(options,dict(round=next_round,provider_failure={}),as_node='advance')
                after=app.get_state(options)
                assert after.next==('context',) and after.values['memory']==before.values['memory']
        record=dict(version='transport-continuation-'+revision,parent=str(source),
            old_contract_hash=digest(old),new_contract_hash=digest(new),
            provider_reservations_preserved=ledger._counts['provider'],
            parameter_attempts_preserved=ledger._counts['de']+ledger._counts['point'],
            core_source_hash=new['source_hash'],configuration_unchanged=True,
            old_token_cap=old['transport_output_token_limit'],new_token_cap=new['transport_output_token_limit'],
            known_schema_failure_preserved=known_schema_failure,next_round=next_round)
        # Keep earlier migration records copied from the parent.
        name='transport_continuation.json' if revision=='transport2' else f'{revision}_continuation.json'
        with (target/name).open('x') as f:f.write(json.dumps(record,indent=2)+'\n')
        return record


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--revision',default='transport2')
    a=p.parse_args();print(json.dumps(clone(a.root,a.source,a.output,a.revision),indent=2))

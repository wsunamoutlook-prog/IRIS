"""Exact A2/C1 known-rejection continuation; no refund, retry or science change."""
import copy
import json
import shutil
import sqlite3
from pathlib import Path

from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock
from cluster.c_novelty_resume import verified_schema_rejection
from cluster.ac_sm200_schema_repair import EXPECTED_FAILURE

VERSION='SM200-prompt-JSON-recovery-1'
RECEIPT='prompt_json_continuation.json'
EXPECTED_CALLS={'A':2,'C':1}
CHANGED_DRIVERS={'joint_sonnet.py','ac_sm200_20261103.py'}
ADDED_DRIVERS={'sm_prompt_json.py','ac_sm200_prompt_repair.py'}


def acknowledged_rejection(out,row):
    out=Path(out);path=out/RECEIPT
    if not path.exists():return False
    record=json.loads(path.read_text());arm=record.get('arm')
    recovery=record.get('known_rejection_recovery') or {}
    if (record.get('version')!=VERSION or arm not in EXPECTED_CALLS or
            row.get('round')!=EXPECTED_CALLS[arm] or row.get('provider_failure')!=EXPECTED_FAILURE or
            row.get('points_ref') or row.get('validation_error') or
            recovery.get('round_hash')!=digest(row)):
        return False
    if record['new_contract_hash']!=digest(json.loads((out/'contract.json').read_text())):
        raise ValueError('Prompt repair contract changed')
    if json.loads((out/'rounds'/f'{row["round"]:04d}.json').read_text())!=row:
        raise ValueError('Prompt repair immutable row changed')
    wrapped=json.loads((out/'work/provider'/(recovery['charged_provider_key']+'.json')).read_text())
    if (digest(wrapped)!=recovery['result_hash'] or wrapped.get('status')!='returned' or
            wrapped.get('value',{}).get('provider_failure')!=EXPECTED_FAILURE):
        raise ValueError('Prompt repair charged provider result changed')
    return True


def clone_arm(root,source,target,arm,*,inventory_hash=None,pole_hash=None):
    from cluster.ac_sm200_20261103 import config,protocol
    root,source,target=map(Path,(root,source,target));cfg=config(arm)
    if target.exists():raise ValueError('Target exists; inspect rather than replay')
    expected=EXPECTED_CALLS[arm]
    with run_lock(source):
        old=json.loads((source/'contract.json').read_text())
        if old['source_hash']!=js.source_fingerprint(root) or old['config']!=cfg.model_dump(mode='json'):
            raise ValueError('Scientific source or authorized configuration changed')
        new_protocol=protocol(root,arm);a,b=copy.deepcopy(old['protocol']),copy.deepcopy(new_protocol)
        before=a.pop('driver_hashes');after=b.pop('driver_hashes')
        if a!=b or set(before)-set(after) or set(after)-set(before) not in (set(),ADDED_DRIVERS):
            raise ValueError('Search policy or driver inventory changed')
        if any(after[n]!=h and n not in CHANGED_DRIVERS for n,h in before.items()):
            raise ValueError('Nontransport driver changed')
        if old['physical'] and (inventory_hash is None or pole_hash is None):
            raise ValueError('Physical continuation requires fresh controls')
        if inventory_hash is not None and old['inventory_hash']!=inventory_hash:
            raise ValueError('Scientific matching inventory changed')
        ledger=js.JointLedger(source,js.runtime_config(cfg,old['physical']))
        if set(ledger.reserved)!=set(ledger.completed):raise ValueError('Unknown work cannot be replayed')
        if ledger._counts['provider']!=expected or any(k!='provider' for k,_ in ledger.reserved):
            raise ValueError('Not the investigated A2/C1 boundary')
        options=dict(configurable={'thread_id':'joint_'+arm})
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,source,[],ledger,None,None).compile(checkpointer=saver)
            state=app.get_state(options);history=state.values.get('memory',[])
            recovery=verified_schema_rejection(source,state,ledger)
            rows=sorted((source/'rounds').glob('*.json'))
            if (len(history)!=expected or len(rows)!=expected or recovery['rejected_round']!=expected or
                    [json.loads(p.read_text()) for p in rows]!=history or
                    any(r.get('provider_failure')!=EXPECTED_FAILURE or r.get('points_ref') for r in history)):
                raise ValueError('Not the investigated exact rejection history')
        new=copy.deepcopy(old);new['protocol']=new_protocol
        if pole_hash is not None:new['pole_certificate_hash']=pole_hash
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('.lock','checkpoints.sqlite*'))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True) as src:
            with sqlite3.connect(target/'checkpoints.sqlite') as dst:src.backup(dst)
        js.immutable(target/'contract.before_prompt_json.json',old);js.write_json(target/'contract.json',new)
        copied=js.JointLedger(target,js.runtime_config(cfg,old['physical']))
        if copied.rows!=ledger.rows:raise ValueError('Copied ledger changed')
        with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,target,[],copied,None,None).compile(checkpointer=saver)
            app.update_state(options,dict(round=expected+1,memory=history,provider_failure={}),as_node='advance')
            state=app.get_state(options)
            if state.next!=('context',) or state.values['memory']!=history:
                raise ValueError('Copied boundary changed')
        record=dict(version=VERSION,arm=arm,parent=str(source),next_round=expected+1,
            old_contract_hash=digest(old),new_contract_hash=digest(new),
            inherited_provider_reservations=expected,inherited_point_attempts=0,
            remaining_provider_slots=cfg.api_budget-expected,total_provider_cap=cfg.api_budget,
            total_point_cap=cfg.point_budget,known_rejection_recovery=recovery,
            configuration_unchanged=True,experiment_unchanged=True,source_unchanged=True,
            historical_memory_preserved=True)
        js.immutable(target/RECEIPT,record)
        if not acknowledged_rejection(target,history[-1]):raise ValueError('Rejection not acknowledged')
        return record


def preflight(root,base,arm,ready):
    from cluster.ac_sm200_20261103 import config,guarded_context,run,APause,CPause
    from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
    from cluster.c_agent_transport import wire_schema as c_schema
    from cluster.sm_sonnet_transport import encode
    from dm_discovery.agent_structure import mock_proposal,response_schema
    from dm_discovery.sm_competition import wrap,envelope_schema,unwrap
    from dm_discovery.joint_context import bounded_context
    from dm_discovery.joint_transport import encode_proposal
    from dm_discovery.three_spin_policy import inventory
    out=base/f'run_{arm}';cfg=config(arm);checks=root/ready['checks']
    contract=json.loads((out/'contract.json').read_text())
    history=[json.loads(p.read_text()) for p in sorted((out/'rounds').glob('*.json'))]
    r=len(history)+1;ledger=js.JointLedger(out,js.runtime_config(cfg,True))
    before=(out/'work.jsonl').read_bytes();inv=inventory(checks/'matching',js.source_fingerprint(root))
    ctx=guarded_context(root,base,arm)(cfg,r,inv,history,out,contract['experiment'])
    if arm=='C':ctx=bounded_context(ctx,history,[],None,cfg,dict(provider_used=ledger._counts['provider'],
        provider_limit=200,points_used=ledger._counts['de']+ledger._counts['point'],points_limit=cfg.point_budget))
    amp=mock_proposal(ctx);raw=wrap(ctx,named_base_from_vector(encode_proposal(amp)) if arm=='C' else amp)
    native=envelope_schema(c_schema(ctx) if arm=='C' else response_schema());sent=[]
    def transport(path,key,payload):
        sent.append(payload)
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(encode(raw,native)))])
    reply=SonnetProvider('offline-placeholder',arm=arm,sm_wire=True,sm_json_prompt=True,transport=transport).propose(ctx,envelope_schema(response_schema()))
    if reply.get('format_error') or reply.get('provider_failure'):raise ValueError('Actual-history JSON preflight failed')
    _,decoded=unwrap(json.loads(reply['text']),ctx)
    if decoded!=amp:raise ValueError('Actual-history values changed')
    if 'format' in sent[0]['output_config'] or 'tools' in sent[0]:raise ValueError('Server grammar still requested')
    class NoCallProvider:
        offline=False;provider_id='anthropic:'+MODEL;max_output_tokens=65536 if arm=='C' else 32768
        def propose(self,*args):raise AssertionError('Startup preflight must not call a provider')
    try:run(root,base,arm,provider=NoCallProvider(),physical=True,resume=True,
        inventory=checks/'matching',poles=checks/'poles',stop=[True])
    except (APause,CPause):pass
    else:raise ValueError('Startup preflight did not stop')
    if before!=(out/'work.jsonl').read_bytes():raise ValueError('Preflight consumed work')
    schema=json.loads(sent[0]['messages'][0]['content'])['response_json_schema']
    return dict(status='passed',next_round=r,mock_points=len(amp['points']),actual_provider_calls=0,
        physical_points=0,startup_contract_verified=True,context_hash=digest(ctx),
        outbound_bytes=len(sent[0]['messages'][0]['content'].encode()),schema_hash=digest(schema),
        schema_bytes=len(json.dumps(schema,separators=(',',':')).encode()),server_grammar_requested=False)


def prepare_continuation(root,base,parent):
    from cluster.prepare_ac_sm200_20261103 import verify
    from dm_discovery.three_spin_policy import inventory
    from dm_discovery.three_spin_poles import load_certificate
    root,base,parent=map(Path,(root,base,parent));ready=verify(root,base)
    stop=json.loads((parent/'STOP_AC.json').read_text())
    if (stop.get('arm') not in EXPECTED_CALLS or stop.get('round')!=EXPECTED_CALLS[stop['arm']] or
            stop.get('reason')!={'kind':'provider_failure','detail':EXPECTED_FAILURE}):
        raise ValueError('Parent stop is not the investigated schema rejection')
    source=js.source_fingerprint(root);checks=root/ready['checks']
    ih=digest(inventory(checks/'matching',source));ph=digest(load_certificate(checks/'poles',source))
    records={a:clone_arm(root,parent/f'run_{a}',base/f'run_{a}',a,inventory_hash=ih,pole_hash=ph) for a in ('A','C')}
    probes={a:preflight(root,base,a,ready) for a in ('A','C')}
    js.immutable(base/'continuation_prepared.json',dict(status='passed',version=VERSION,
        parent=str(parent),project=str(root),base=str(base),arms=records,real_api_calls=0,
        source_hash=source,preparation_hash=digest(ready),actual_history_preflight=probes))
    return records


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','base','parent'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();print(json.dumps(prepare_continuation(a.root,a.base,a.parent),indent=2))

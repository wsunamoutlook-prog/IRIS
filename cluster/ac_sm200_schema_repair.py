"""Investigated SM200 first-request rejection recovery; never reset budgets.

Only copied checkpoints are advanced. The failed parent, ledger and immutable
round remain intact. This is not a general provider retry or migration entry.
"""
import copy
import json
import shutil
import sqlite3
from pathlib import Path

from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock
from cluster.c_novelty_resume import verified_schema_rejection, SCHEMA_REJECTION

VERSION = 'SM200-known-schema-recovery-1'
RECEIPT = 'schema_repair_continuation.json'
EXPECTED_FAILURE = dict(code='http_error',outcome_unknown=False,http_status=400,
    error_type='invalid_request_error',message=SCHEMA_REJECTION)
CHANGED_DRIVERS = {'ac_sm200_20261103.py','joint_sonnet.py'}
ADDED_DRIVERS = {'sm_sonnet_transport.py','ac_sm200_schema_repair.py'}


def acknowledged_rejection(out, row):
    path = Path(out)/RECEIPT
    if not path.exists():
        return False
    receipt = json.loads(path.read_text())
    if receipt.get('arm') != 'A' or receipt.get('version') != VERSION:
        return False
    recovery = receipt.get('known_rejection_recovery') or {}
    if (row.get('round') != 1 or row.get('provider_failure') != EXPECTED_FAILURE
            or row.get('points_ref') or row.get('validation_error')
            or recovery.get('round_hash') != digest(row)):
        return False
    contract = json.loads((Path(out)/'contract.json').read_text())
    if receipt.get('new_contract_hash') != digest(contract):
        raise ValueError('Schema repair contract changed')
    if json.loads((Path(out)/'rounds/0001.json').read_text()) != row:
        raise ValueError('Schema repair historical row changed')
    wrapped = json.loads((Path(out)/'work/provider'/(recovery['charged_provider_key']+'.json')).read_text())
    if (digest(wrapped) != recovery['result_hash'] or wrapped.get('status') != 'returned'
            or wrapped.get('value',{}).get('provider_failure') != EXPECTED_FAILURE):
        raise ValueError('Schema repair charged result changed')
    return True


def clone_arm(root, source, target, arm, *, inventory_hash=None, pole_hash=None):
    from cluster.ac_sm200_20261103 import config, protocol
    root,source,target = map(Path,(root,source,target))
    if target.exists():
        raise ValueError('Migration target exists; no replay or overwrite')
    cfg = config(arm)
    with run_lock(source):
        old = json.loads((source/'contract.json').read_text())
        if old['source_hash'] != js.source_fingerprint(root) or old['config'] != cfg.model_dump(mode='json'):
            raise ValueError('Scientific source or authorized configuration changed')
        new_protocol = protocol(root,arm)
        old_driver = old['protocol']['driver_hashes']
        new_driver = new_protocol['driver_hashes']
        a,b = copy.deepcopy(old['protocol']),copy.deepcopy(new_protocol)
        a.pop('driver_hashes');b.pop('driver_hashes')
        if a != b or set(new_driver)-set(old_driver) not in (set(),ADDED_DRIVERS):
            raise ValueError('Search policy changed in transport-only repair')
        if set(old_driver)-set(new_driver):raise ValueError('Historical driver omitted')
        for name,value in old_driver.items():
            if new_driver[name] != value and name not in CHANGED_DRIVERS:
                raise ValueError('Nontransport driver changed: '+name)
        if old['physical'] and (inventory_hash is None or pole_hash is None):
            raise ValueError('Physical continuation requires fresh matching and pole controls')
        if inventory_hash is not None and inventory_hash != old['inventory_hash']:
            raise ValueError('Scientific inventory changed')
        ledger = js.JointLedger(source,js.runtime_config(cfg,old['physical']))
        if set(ledger.reserved) != set(ledger.completed):
            raise ValueError('Unknown work must not be replayed')
        expected_calls = 1 if arm == 'A' else 0
        if ledger._counts['provider'] != expected_calls or any(k!='provider' for k,_ in ledger.reserved):
            raise ValueError('Not the investigated initial SM200 boundary')
        options = dict(configurable={'thread_id':'joint_'+arm})
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,source,[],ledger,None,None).compile(checkpointer=saver)
            state=app.get_state(options)
            history=state.values.get('memory',[])
            recovery=None
            if arm=='A':
                recovery=verified_schema_rejection(source,state,ledger)
                if len(history)!=1 or recovery['rejected_round']!=1:
                    raise ValueError('Not the investigated first A rejection')
            elif (history or state.values.get('provider_failure') or state.values.get('round')!=1
                    or state.next!=('context',) or list((source/'rounds').glob('*.json'))):
                raise ValueError('C must be paused before its first provider call')
        new=copy.deepcopy(old);new['protocol']=new_protocol
        if pole_hash is not None:new['pole_certificate_hash']=pole_hash
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('.lock','checkpoints.sqlite*'))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True) as src:
            with sqlite3.connect(target/'checkpoints.sqlite') as dst:src.backup(dst)
        js.immutable(target/'contract.before_schema_repair.json',old)
        js.write_json(target/'contract.json',new)
        copied=js.JointLedger(target,js.runtime_config(cfg,old['physical']))
        if copied.rows!=ledger.rows:raise ValueError('Copied ledger changed')
        with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,target,[],copied,None,None).compile(checkpointer=saver)
            app.update_state(options,dict(round=expected_calls+1,memory=history,provider_failure={}),as_node='advance')
            after=app.get_state(options)
            if after.next!=('context',) or after.values['memory']!=history:
                raise ValueError('Continuation did not preserve the boundary')
        record=dict(version=VERSION,arm=arm,parent=str(source),next_round=expected_calls+1,
            old_contract_hash=digest(old),new_contract_hash=digest(new),
            inherited_provider_reservations=expected_calls,inherited_point_attempts=0,
            remaining_provider_slots=cfg.api_budget-expected_calls,total_provider_cap=cfg.api_budget,
            total_point_cap=cfg.point_budget,known_rejection_recovery=recovery,
            configuration_unchanged=True,experiment_unchanged=True,source_unchanged=True,
            historical_memory_preserved=True)
        js.immutable(target/RECEIPT,record)
        if recovery and not acknowledged_rejection(target,history[-1]):
            raise ValueError('Known rejection acknowledgement failed')
        return record


def prepare_continuation(root,base,parent):
    from cluster.prepare_ac_sm200_20261103 import verify
    from dm_discovery.three_spin_policy import inventory
    from dm_discovery.three_spin_poles import load_certificate
    root,base,parent=map(Path,(root,base,parent))
    ready=verify(root,base)
    stop=json.loads((parent/'STOP_AC.json').read_text())
    if (stop.get('arm')!='A' or stop.get('round')!=1 or
            stop.get('reason')!={'kind':'provider_failure','detail':EXPECTED_FAILURE}):
        raise ValueError('Parent fault differs from this investigated rejection')
    checks=root/ready['checks'];source=js.source_fingerprint(root)
    ih=digest(inventory(checks/'matching',source));ph=digest(load_certificate(checks/'poles',source))
    records={a:clone_arm(root,parent/f'run_{a}',base/f'run_{a}',a,inventory_hash=ih,pole_hash=ph)
             for a in ('A','C')}
    preflights={a:preflight(root,base,a,ready) for a in ('A','C')}
    js.immutable(base/'continuation_prepared.json',dict(status='passed',version=VERSION,
        parent=str(parent),project=str(root),base=str(base),arms=records,real_api_calls=0,
        source_hash=source,preparation_hash=digest(ready),actual_history_preflight=preflights))
    return records


def preflight(root,base,arm,ready):
    """Check actual next context and startup contract with no provider dispatch."""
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
    history=[json.loads(f.read_text()) for f in sorted((out/'rounds').glob('*.json'))]
    r=len(history)+1;ledger=js.JointLedger(out,js.runtime_config(cfg,True))
    before=(out/'work.jsonl').read_bytes() if (out/'work.jsonl').exists() else b''
    inv=inventory(checks/'matching',js.source_fingerprint(root))
    ctx=guarded_context(root,base,arm)(cfg,r,inv,history,out,contract['experiment'])
    if arm=='C':
        ctx=bounded_context(ctx,history,[],None,cfg,dict(provider_used=ledger._counts['provider'],
            provider_limit=200,points_used=0,points_limit=cfg.point_budget))
    amplitude=mock_proposal(ctx)
    raw=wrap(ctx,named_base_from_vector(encode_proposal(amplitude)) if arm=='C' else amplitude)
    native=envelope_schema(c_schema(ctx) if arm=='C' else response_schema());sent=[]
    def transport(path,key,payload):
        sent.append(payload)
        return dict(model=MODEL,stop_reason='end_turn',usage={},
            content=[dict(type='text',text=json.dumps(encode(raw,native)))])
    reply=SonnetProvider('offline-placeholder',arm=arm,sm_wire=True,transport=transport).propose(ctx,envelope_schema(response_schema()))
    if reply.get('format_error') or reply.get('provider_failure'):
        raise ValueError('Actual-history offline transport failed')
    _,decoded=unwrap(json.loads(reply['text']),ctx)
    if decoded!=amplitude:raise ValueError('Actual-history transport changed parameters')
    class NoCallProvider:
        offline=False
        provider_id='anthropic:'+MODEL
        max_output_tokens=65536 if arm=='C' else 32768
        def propose(self,*args):raise AssertionError('Startup preflight must never call a provider')
    try:
        run(root,base,arm,provider=NoCallProvider(),physical=True,resume=True,
            inventory=checks/'matching',poles=checks/'poles',stop=[True])
    except (APause,CPause):pass
    else:raise ValueError('Startup preflight did not stop before dispatch')
    after=(out/'work.jsonl').read_bytes() if (out/'work.jsonl').exists() else b''
    if before!=after:raise ValueError('Preflight consumed work')
    return dict(status='passed',next_round=r,mock_points=len(decoded['points']),
        actual_provider_calls=0,physical_points=0,startup_contract_verified=True,
        context_hash=digest(ctx),outbound_bytes=len(sent[0]['messages'][0]['content'].encode()),
        schema_hash=digest(sent[0]['output_config']['format']['schema']),
        schema_bytes=len(json.dumps(sent[0]['output_config']['format']['schema'],separators=(',',':')).encode()))


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','base','parent'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();print(json.dumps(prepare_continuation(a.root,a.base,a.parent),indent=2))

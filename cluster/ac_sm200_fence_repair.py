"""Exact closed A7/C4 continuation after the investigated JSON framing fault."""
import copy
import json
import shutil
import sqlite3
from pathlib import Path

from dm_discovery import EVALUATOR_VERSION
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock

VERSION='SM200-json-fence-continuation-1'
RECEIPT='json_fence_continuation.json'
SOURCE='d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3'
STOP_HASH='e1cbf0a2202b09fa3877bae4da1490e31d2184b8b96744e5a6453b828734560d'
CALLS={'A':7,'C':4}
COUNTS={'A':dict(provider=7,de=1600,point=0,physics=1599,profile=1681),
        'C':dict(provider=4,de=0,point=2000,physics=2000,profile=2108)}
BOUNDARIES={
 'A':dict(round=7,history_hash='546f3ba556a586ec1b6b64d14a40fa4ee62b53080291241ae4fb73de25605529',
          last_round_hash='7cf659e080f67adde6a28d8604854a0cc5d5f524d8a8bfeb43fbfbae30a1f0f3',
          contract_hash='c07609f447f28711dc856143fe1f30189883275e7315548a1c702bd3369a7794',
          journal_hash='2b45fb11e6ddaa9df9b6aaeecf888e37c207fc53d9b7eb3a9d55b5cb21fee05b',
          provider_key='9cda74b51308041316cbd55afd6c20908f2e763c4e88ad7186ffb12061b110c4',
          provider_hash='ff51423ce8b0973e9ea82e03fd2b2b25b34a46bc62cd0987ffba865e5b1f04f5'),
 'C':dict(round=4,history_hash='64c0cf5a4a0f5d7c290871fadf402036867e205d71e5b32aa519417e9ff0615a',
          last_round_hash='45fe6e22dddca7951f678f62c25f1495fa4d917213abd895446bb2af6a6c7beb',
          contract_hash='eba3a25889b5a654b023770bafe612939a477c3b2781d7062fae4b661c16e661',
          journal_hash='7cc66cf748024b3ebd1e59bad194033c8bb94a76363bb5b02f9b0561e707afbf',
          provider_key='a0ac0b2f45aa68fac5a41b82ff0b52e75f8cdc770cc5916e70a7fbe3ddb07554',
          provider_hash='b815a7657226fa551da4852f57f9b27e70a025189463604299d85b5e2813219f')}
WIRE_HASH='120fc3907d6bff634b02a49cd3b8887d4e216906025c031e22447a025ff6d1d0'
CONTEXT_HASH='8a75a3204599a427c430a28bc4555eedf2eca3cac113375b9d311109da641278'
NATIVE_HASH='6a55dcaf9ea47e32777f4e76c52153f32e1e3f4fd03b37f65c60f621a66a3269'
CHANGED_DRIVERS={'ac_sm200_20261103.py','joint_sonnet.py','sm_prompt_json.py'}
ADDED_DRIVERS={'ac_sm200_fence_repair.py'}


def check_boundary(arm,state,ledger,source):
    source=Path(source);expected=BOUNDARIES[arm];history=state.values.get('memory',[])
    rows=[json.loads(p.read_text()) for p in sorted((source/'rounds').glob('*.json'))]
    if (state.next!=('context',) or state.values.get('round')!=CALLS[arm]+1 or
            state.values.get('provider_failure') or len(history)!=CALLS[arm] or history!=rows or
            digest(history)!=expected['history_hash'] or digest(history[-1])!=expected['last_round_hash']):
        raise ValueError('Not the exact closed A7/C4 checkpoint')
    if (set(ledger.reserved)!=set(ledger.completed) or ledger._counts!=COUNTS[arm] or
            ledger.rows[-1]['hash']!=expected['journal_hash']):
        raise ValueError('Unknown work, changed journal or changed charged budget')
    providers=[e for e in ledger.reserved.values() if e['kind']=='provider']
    if sorted(e['identity'].get('round') for e in providers)!=list(range(1,CALLS[arm]+1)):
        raise ValueError('Incomplete or repeated provider history')
    event=next(e for e in providers if e['identity']['round']==CALLS[arm])
    wrapped=json.loads(ledger.result_path('provider',event['key']).read_text())
    value=wrapped.get('value',{})
    if (event['key']!=expected['provider_key'] or digest(wrapped)!=expected['provider_hash'] or
            wrapped.get('status')!='returned' or value.get('provider_failure') or
            not value.get('transport_attempted') or not value.get('response_received')):
        raise ValueError('Latest provider outcome changed or unknown')
    if arm=='A' and history[-1].get('points_ref'):
        raise ValueError('A7 must remain unscored')
    return dict(expected,counts=dict(ledger._counts),next_round=CALLS[arm]+1)


def replay_original(source):
    """Validate the preserved response offline; never add work or score it."""
    from cluster.ac_sm200_20261103 import config
    from cluster.joint_sonnet import MODEL,SonnetProvider
    from dm_discovery.agent_structure import response_schema,resolve
    from dm_discovery.sm_competition import envelope_schema,unwrap
    source=Path(source)
    wire=json.loads((source/'provider_transport/0007.wire.json').read_text())
    ctx=json.loads((source/'contexts/0007.json').read_text())
    if digest(wire)!=WIRE_HASH or digest(ctx)!=CONTEXT_HASH:
        raise ValueError('Original framing evidence changed')
    texts=wire['texts']
    if len(texts)!=1 or not texts[0].startswith('```json\n') or not texts[0].endswith('\n```'):
        raise ValueError('Not the investigated single complete JSON block')
    def transport(path,key,payload):
        return dict(model=MODEL,stop_reason=wire['stop_reason'],usage=wire['usage'],
                    content=[dict(type='text',text=texts[0])])
    reply=SonnetProvider('offline-placeholder',arm='A',sm_wire=True,sm_json_prompt=True,
                         transport=transport).propose(ctx,envelope_schema(response_schema()))
    if reply.get('format_error') or reply.get('provider_failure'):
        raise ValueError('Original reply still fails transport validation')
    full=json.loads(reply['text'])
    if digest(full)!=NATIVE_HASH:raise ValueError('Decoded scientific values changed')
    _,raw=unwrap(full,ctx)
    history=[json.loads(p.read_text()) for p in sorted((source/'rounds').glob('*.json'))]
    structures={r.get('structure_id') for r in history if r.get('points_ref')}
    native,selected=resolve(raw,ctx,config('A'),structures)
    js.validate_proposal(native,selected,config('A'),structures)
    return dict(wire_hash=WIRE_HASH,context_hash=CONTEXT_HASH,native_proposal_hash=NATIVE_HASH,
                real_api_calls=0,physical_scores=0)


def acknowledged_fault(out,row):
    out=Path(out);path=out/RECEIPT
    if not path.exists():return False
    r=json.loads(path.read_text());expected=BOUNDARIES['A']
    if (r.get('version')!=VERSION or r.get('arm')!='A' or row.get('round')!=7 or
            digest(row)!=expected['last_round_hash']):return False
    if (r.get('closed_boundary')!=dict(expected,counts=COUNTS['A'],next_round=8) or
            r.get('new_contract_hash')!=digest(json.loads((out/'contract.json').read_text())) or
            json.loads((out/'rounds/0007.json').read_text())!=row):
        raise ValueError('Acknowledged fault or new contract changed')
    wrapped=json.loads((out/'work/provider'/(expected['provider_key']+'.json')).read_text())
    if digest(wrapped)!=expected['provider_hash']:raise ValueError('Charged provider result changed')
    return True


def clone_arm(root,source,target,arm,*,inventory_hash,pole_hash):
    from cluster.ac_sm200_20261103 import config,protocol
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    root,source,target=map(Path,(root,source,target));cfg=config(arm)
    if target.exists():raise ValueError('Target exists; inspect rather than replay')
    if js.source_fingerprint(root)!=SOURCE or EVALUATOR_VERSION!='deterministic-evaluator-0.30.1':
        raise ValueError('Scientific source or evaluator changed')
    with run_lock(source):
        old=json.loads((source/'contract.json').read_text())
        if (digest(old)!=BOUNDARIES[arm]['contract_hash'] or old['source_hash']!=SOURCE or
                old['config']!=cfg.model_dump(mode='json')):
            raise ValueError('Original contract, source or authorized configuration changed')
        new_protocol=protocol(root,arm);a,b=copy.deepcopy(old['protocol']),copy.deepcopy(new_protocol)
        before=a.pop('driver_hashes');after=b.pop('driver_hashes')
        if (a!=b or set(before)-set(after) or set(after)-set(before)!=ADDED_DRIVERS or
                any(after[n]!=h and n not in CHANGED_DRIVERS for n,h in before.items())):
            raise ValueError('Search policy or unrelated driver changed')
        experiment=SMCompetitionEvaluator(root,js.runtime_config(cfg,True),None).contract
        if experiment!=old['experiment'] or inventory_hash!=old['inventory_hash']:
            raise ValueError('Experiment or matching inventory changed')
        ledger=js.JointLedger(source,js.runtime_config(cfg,True))
        options=dict(configurable={'thread_id':'joint_'+arm})
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,source,[],ledger,None,None).compile(checkpointer=saver)
            boundary=check_boundary(arm,app.get_state(options),ledger,source)
        proof=replay_original(source) if arm=='A' else None
        new=copy.deepcopy(old);new.update(protocol=new_protocol,pole_certificate_hash=pole_hash)
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('.lock','checkpoints.sqlite*'))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True) as src:
            with sqlite3.connect(target/'checkpoints.sqlite') as dst:src.backup(dst)
        js.immutable(target/'contract.before_json_fence.json',old);js.write_json(target/'contract.json',new)
        copied=js.JointLedger(target,js.runtime_config(cfg,True))
        if copied.rows!=ledger.rows:raise ValueError('Copied charged journal changed')
        with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,target,[],copied,None,None).compile(checkpointer=saver)
            check_boundary(arm,app.get_state(options),copied,target)
        record=dict(version=VERSION,arm=arm,parent=str(source),next_round=CALLS[arm]+1,
            old_contract_hash=digest(old),new_contract_hash=digest(new),closed_boundary=boundary,
            remaining_provider_slots=cfg.api_budget-CALLS[arm],total_provider_cap=cfg.api_budget,
            total_point_cap=cfg.point_budget,original_reply_replay=proof,real_api_calls=0,
            scientific_source_unchanged=True,configuration_unchanged=True,experimental_inputs_unchanged=True,
            checkpoint_state_preserved=True,history_preserved=True,failed_calls_refunded=False)
        js.immutable(target/RECEIPT,record)
        if arm=='A' and not acknowledged_fault(target,json.loads((target/'rounds/0007.json').read_text())):
            raise ValueError('Exact framing fault not acknowledged')
        if (target/'summary.json').exists():
            with (target/'summary.before_json_fence.json').open('xb') as f:f.write((target/'summary.json').read_bytes())
        js.write_json(target/'summary.json',dict(status='prepared_not_started',continuation=record))
        return record


def prepare_continuation(root,base,parent):
    from cluster.prepare_ac_sm200_20261103 import verify
    from cluster.ac_sm200_prompt_repair import preflight
    from dm_discovery.three_spin_policy import inventory
    from dm_discovery.three_spin_poles import load_certificate
    root,base,parent=map(Path,(root,base,parent));ready=verify(root,base)
    if digest(json.loads((parent/'STOP_AC.json').read_text()))!=STOP_HASH:
        raise ValueError('Not the investigated parent stop')
    checks=root/ready['checks'];ih=digest(inventory(checks/'matching',SOURCE));ph=digest(load_certificate(checks/'poles',SOURCE))
    records={a:clone_arm(root,parent/f'run_{a}',base/f'run_{a}',a,inventory_hash=ih,pole_hash=ph) for a in ('A','C')}
    probes={a:preflight(root,base,a,ready) for a in ('A','C')}
    js.immutable(base/'continuation_prepared.json',dict(status='passed',version=VERSION,parent=str(parent),
        project=str(root),base=str(base),arms=records,real_api_calls=0,source_hash=SOURCE,
        preparation_hash=digest(ready),actual_history_preflight=probes))
    return records


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('root','base','parent'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();print(json.dumps(prepare_continuation(a.root,a.base,a.parent),indent=2))

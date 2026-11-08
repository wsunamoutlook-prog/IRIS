"""Exact closed A3/C2 recovery, preserving every charged call and old result."""
import copy
import hashlib
import json
import shutil
import sqlite3
from pathlib import Path
from dm_discovery import EVALUATOR_VERSION
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock

VERSION='SM200-native-bounds-terminal-tie-1'
RECEIPT='validation_repair_continuation.json'
OLD_SOURCE='9345031b6ca4f1421173c5f38c0c9ad865a03951266cb0aca4ce9c1d5a68eb27'
NEW_SOURCE='d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3'
OLD_POLICY='kkt-preserving-ftol-refinement-1'
NEW_POLICY='kkt-preserving-terminal-tie-2'
CALLS={'A':3,'C':2};POINTS={'A':400,'C':0}
ROUND_HASH={'A':'3082d73c4ce7db47b8fa5808b07a4ba7d8811bf7a0a60179e28865273ebf1baf',
            'C':'f9857ac257d9de4e982fd53ee2d18c06ee18852394e3a0a915dabc2ee73ba417'}
CONTRACT_HASH={'A':'d2ca6b1cd18f57b4c68af0aaeed3bbc82ebff65a002b2a8ea9ed1d04355d07b9',
               'C':'3d25a884c76afa06fb86a16eb2998deaf252b50f24221652d83fd8c120f7fe69'}
SOURCE_PAIRS={
 'profile_refinement.py':('fa085e8ebd04ace73c89c9edaae501059363f8da95aafd9784e3460914992c42','b88fa5c918079a90ea25b5407b34d2cca73d7f46964c329228d98a2e2462d494'),
 'unified_evaluator.py':('5d206d01918f050021b2b37e998f52a7ebdfc69b9d59967b1b52e229799400ec','54bc8edd1ff7dde8b6c5b4e5d0ee580f7e77a252dbfe3e767e4c0f95ce8c866f'),
 '__init__.py':('6a29c61cef1ab947e803552081fabbd8bf4467d2d477da50dcfe0c04a7103112','b5f377570a7a4ea63d6a4ded69caf83720127eef25a5cd5301817a52c7fe508d')}
CHANGED_DRIVERS={'ac_sm200_20261103.py','joint_sonnet.py','sm_prompt_json.py','ac_sm200_prompt_repair.py','c_agent_structure.py'}
ADDED_DRIVERS={'ac_sm200_validation_repair.py'}


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_experiment(before,after):
    expected=copy.deepcopy(before)
    if expected.get('profile_policy')!=OLD_POLICY:raise ValueError('Unexpected prior profile policy')
    expected['profile_policy']=NEW_POLICY
    if expected!=after:raise ValueError('Experimental inputs or physical policy changed')


def certificate(root,prior):
    root,prior=map(Path,(root,prior))
    if js.source_fingerprint(prior)!=OLD_SOURCE or js.source_fingerprint(root)!=NEW_SOURCE:
        raise ValueError('Not the exact investigated source pair')
    before=prior/'src/dm_discovery';after=root/'src/dm_discovery'
    files={p.relative_to(before).as_posix() for p in before.rglob('*.py')}
    if files!={p.relative_to(after).as_posix() for p in after.rglob('*.py')}:
        raise ValueError('Source inventory changed')
    for n in files:
        a,b=sha(before/n),sha(after/n)
        if (n in SOURCE_PAIRS and (a,b)!=SOURCE_PAIRS[n]) or (n not in SOURCE_PAIRS and a!=b):
            raise ValueError('Undeclared source modification: '+n)
    original=json.loads((root/'deployment_local_evidence/profile_original.json').read_text())
    repaired=json.loads((root/'deployment_local_evidence/profile_repaired.json').read_text())
    if (not original['same_likelihood_hash'] or not repaired['same_likelihood_hash'] or
            original['card_identity']!=repaired['card_identity']):
        raise ValueError('Original-cluster numerical evidence identity differs')
    a,b=original['attempts'][1],repaired['attempts'][1]
    if (a['fit_converged'] or not b['fit_converged'] or a['fit_kkt']<=5e-5 or
            b['fit_kkt']>5e-5 or a['fit_nll']!=b['fit_nll'] or
            b['fit']['kkt_tolerance']!=5e-5 or
            a['fit']['optimizer_evaluations']!=b['fit']['optimizer_evaluations'] or
            not b['fit'].get('terminal_selection') or b['fit']['terminal_selection']['nll_increased']):
        raise ValueError('Numerical repair did not preserve objective/tolerance/budget')
    if EVALUATOR_VERSION!='deterministic-evaluator-0.30.1':raise ValueError('Evaluator identity differs')
    return dict(old_source=OLD_SOURCE,new_source=NEW_SOURCE,source_pairs=SOURCE_PAIRS,
        evaluator_version=EVALUATOR_VERSION,original_evidence_hash=digest(original),
        repaired_evidence_hash=digest(repaired),same_objective=True,kkt_tolerance=5e-5,
        profile_evaluations_unchanged=True,old_results_preserved=True)


def check_boundary(arm,state,ledger,source):
    source=Path(source);expected=CALLS[arm];history=state.values.get('memory',[])
    rows=[json.loads(p.read_text()) for p in sorted((source/'rounds').glob('*.json'))]
    if (state.next!=('context',) or state.values.get('round')!=expected+1 or
            state.values.get('provider_failure') or len(history)!=expected or history!=rows or
            digest(history[-1])!=ROUND_HASH[arm]):raise ValueError('Not the exact closed A3/C2 checkpoint')
    if set(ledger.reserved)!=set(ledger.completed):raise ValueError('Unknown work cannot be replayed')
    counts=ledger._counts
    expected_counts=dict(provider=expected,de=POINTS[arm],point=0,
        physics=399 if arm=='A' else 0,profile=444 if arm=='A' else 0)
    if counts!=expected_counts:raise ValueError('Charged budget or work boundary differs')
    providers=[e for e in ledger.reserved.values() if e['kind']=='provider']
    if sorted(e['identity'].get('round') for e in providers)!=list(range(1,expected+1)):
        raise ValueError('Provider history is incomplete or repeated')
    event=next(e for e in providers if e['identity']['round']==expected)
    wrapped=json.loads(ledger.result_path('provider',event['key']).read_text())
    value=wrapped.get('value',{})
    if (wrapped.get('status')!='returned' or value.get('provider_failure') or
            not value.get('transport_attempted') or not value.get('response_received')):
        raise ValueError('Latest provider outcome is not known and returned')
    if arm=='A':
        ref=history[-1]['points_ref'];points=json.loads((source/ref['path']).read_text())
        if len(points)!=400 or digest(points)!=ref['hash']:raise ValueError('Point batch changed')
        bad=[p['result'] for p in points if p['result']['status']=='numerical_unresolved']
        if len(bad)!=1 or bad[0]['failure']['code']!='profile_kkt_not_converged':
            raise ValueError('Uninvestigated numerical failure')
    return dict(round=expected,round_hash=ROUND_HASH[arm],provider_key=event['key'],
        provider_result_hash=digest(wrapped),journal_hash=ledger.rows[-1]['hash'],
        counts=dict(counts),next_round=expected+1)


def acknowledged_fault(out,row):
    out=Path(out);path=out/RECEIPT
    if not path.exists():return False
    receipt=json.loads(path.read_text());arm=receipt.get('arm')
    if (receipt.get('version')!=VERSION or arm not in CALLS or
            row.get('round')!=CALLS[arm] or digest(row)!=ROUND_HASH[arm]):return False
    if (receipt['new_contract_hash']!=digest(json.loads((out/'contract.json').read_text())) or
            json.loads((out/'rounds'/f'{CALLS[arm]:04d}.json').read_text())!=row):
        raise ValueError('Acknowledged fault or continuation contract changed')
    boundary=receipt['closed_boundary']
    wrapped=json.loads((out/'work/provider'/(boundary['provider_key']+'.json')).read_text())
    if digest(wrapped)!=boundary['provider_result_hash']:raise ValueError('Charged provider result changed')
    return True


def clone_arm(root,prior,source,target,arm,*,inventory_hash,pole_hash):
    from cluster.ac_sm200_20261103 import config,protocol
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    root,prior,source,target=map(Path,(root,prior,source,target));cfg=config(arm)
    if target.exists():raise ValueError('Target exists; inspect rather than replay')
    proof=certificate(root,prior)
    with run_lock(source):
        old=json.loads((source/'contract.json').read_text())
        if digest(old)!=CONTRACT_HASH[arm] or old['config']!=cfg.model_dump(mode='json'):
            raise ValueError('Original contract or authorized configuration changed')
        new_protocol=protocol(root,arm);a,b=copy.deepcopy(old['protocol']),copy.deepcopy(new_protocol)
        before=a.pop('driver_hashes');after=b.pop('driver_hashes')
        if a!=b or set(before)-set(after) or set(after)-set(before)!=ADDED_DRIVERS:
            raise ValueError('Search policy or driver inventory changed')
        if any(after[n]!=h and n not in CHANGED_DRIVERS for n,h in before.items()):
            raise ValueError('Unrelated driver changed')
        if inventory_hash!=old['inventory_hash']:raise ValueError('Matching inventory changed')
        experiment=SMCompetitionEvaluator(root,js.runtime_config(cfg,True),None).contract
        check_experiment(old['experiment'],experiment)
        ledger=js.JointLedger(source,js.runtime_config(cfg,True))
        options=dict(configurable={'thread_id':'joint_'+arm})
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,source,[],ledger,None,None).compile(checkpointer=saver)
            state=app.get_state(options);boundary=check_boundary(arm,state,ledger,source)
            history=state.values['memory']
        new=copy.deepcopy(old);new.update(source_hash=NEW_SOURCE,evaluator_version=EVALUATOR_VERSION,
            protocol=new_protocol,experiment=experiment,pole_certificate_hash=pole_hash)
        # Derived forward-array cache binds the old profile metadata. Rebuild it
        # from the same frozen inputs, leaving the parent's cache untouched.
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('.lock','checkpoints.sqlite*','parallel_forward_arrays'))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True) as src:
            with sqlite3.connect(target/'checkpoints.sqlite') as dst:src.backup(dst)
        js.immutable(target/'contract.before_validation_repair.json',old);js.write_json(target/'contract.json',new)
        copied=js.JointLedger(target,js.runtime_config(cfg,True))
        if copied.rows!=ledger.rows:raise ValueError('Copied charged journal changed')
        with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,target,[],copied,None,None).compile(checkpointer=saver)
            app.update_state(options,dict(round=CALLS[arm]+1,memory=history,provider_failure={}),as_node='advance')
            check_boundary(arm,app.get_state(options),copied,target)
        record=dict(version=VERSION,arm=arm,parent=str(source),next_round=CALLS[arm]+1,
            old_contract_hash=digest(old),new_contract_hash=digest(new),closed_boundary=boundary,
            inherited_provider_reservations=CALLS[arm],inherited_point_attempts=POINTS[arm],
            remaining_provider_slots=cfg.api_budget-CALLS[arm],total_provider_cap=cfg.api_budget,
            total_point_cap=cfg.point_budget,numerical_repair=proof,configuration_unchanged=True,
            experimental_inputs_unchanged=True,historical_memory_preserved=True,
            omitted_derived_cache='parallel_forward_arrays; regenerated from unchanged inputs')
        js.immutable(target/RECEIPT,record)
        if not acknowledged_fault(target,history[-1]):raise ValueError('Exact known fault not acknowledged')
        if (target/'summary.json').exists():
            with (target/'summary.before_validation_repair.json').open('xb') as f:
                f.write((target/'summary.json').read_bytes())
        js.write_json(target/'summary.json',dict(status='prepared_not_started',continuation=record))
        return record


def prepare_continuation(root,base,parent,prior):
    from cluster.prepare_ac_sm200_20261103 import verify
    from cluster.ac_sm200_prompt_repair import preflight
    from cluster.ac_sm200_20261103 import fault
    from dm_discovery.three_spin_policy import inventory
    from dm_discovery.three_spin_poles import load_certificate
    root,base,parent,prior=map(Path,(root,base,parent,prior));ready=verify(root,base)
    stop=json.loads((parent/'STOP_AC.json').read_text())
    crow=json.loads((parent/'run_C/rounds/0002.json').read_text())
    if (stop.get('arm')!='C' or stop.get('round')!=2 or digest(crow)!=ROUND_HASH['C'] or
            stop.get('reason')!=fault(crow,parent/'run_C')):raise ValueError('Parent stop differs')
    checks=root/ready['checks'];ih=digest(inventory(checks/'matching',NEW_SOURCE));ph=digest(load_certificate(checks/'poles',NEW_SOURCE))
    records={a:clone_arm(root,prior,parent/f'run_{a}',base/f'run_{a}',a,inventory_hash=ih,pole_hash=ph) for a in ('A','C')}
    probes={a:preflight(root,base,a,ready) for a in ('A','C')}
    js.immutable(base/'continuation_prepared.json',dict(status='passed',version=VERSION,parent=str(parent),
        project=str(root),base=str(base),arms=records,real_api_calls=0,source_hash=NEW_SOURCE,
        preparation_hash=digest(ready),actual_history_preflight=probes))
    return records


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('root','base','parent','prior'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();print(json.dumps(prepare_continuation(a.root,a.base,a.parent,a.prior),indent=2))

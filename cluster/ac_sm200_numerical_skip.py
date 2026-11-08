"""Preserve the closed A11/C7 history while changing only point-stop policy."""
import copy
import json
import shutil
import sqlite3
from pathlib import Path

from dm_discovery import EVALUATOR_VERSION
from dm_discovery import joint_search as js
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock
from cluster.ac_sm200_fence_repair import SOURCE

VERSION='SM200-numerical-skip-continuation-1'
RECEIPT='numerical_skip_continuation.json'
EVIDENCE='deployment_local_evidence/numerical_skip_parent_boundary_20261105.json'
CALLS={'A':11,'C':7}
OLD_POLICY='skip classified unscored unitarity points; stop both arms for other diagnosed faults; retain all work and budget'


def check_protocol(old,new):
    """Change only the operational numerical-point guard and migration helper."""
    from cluster.ac_sm200_20261103 import VERSION as NEW_VERSION,NUMERICAL_POLICY,FAULT_POLICY
    a,b=copy.deepcopy(old),copy.deepcopy(new)
    if (a.pop('deployment_protocol')!='AC-SM200-point-unitarity-skip-2' or
            a.pop('fault_policy')!=OLD_POLICY or
            b.pop('deployment_protocol')!=NEW_VERSION or b.pop('fault_policy')!=FAULT_POLICY):
        raise ValueError('Unexpected operational policy transition')
    old_policy=a.pop('unitarity_numerical_policy')
    if old_policy!=dict(version=1,codes=['amplitude_numerics','partial_wave_not_converged','unresolved_threshold'],
            stage='unitarity',status='numerical_unresolved',q=None,reward=None,
            physical_exclusion=False,retry=False,budget_refund=False):
        raise ValueError('Parent point policy changed')
    if b.pop('numerical_point_policy')!=NUMERICAL_POLICY:
        raise ValueError('Unscored point policy changed')
    before=a.pop('driver_hashes');after=b.pop('driver_hashes')
    if (a!=b or set(before)-set(after) or set(after)-set(before)!={'ac_sm200_numerical_skip.py'} or
            any(after[n]!=h and n!='ac_sm200_20261103.py' for n,h in before.items())):
        raise ValueError('Unrelated search policy or driver changed')


def check_boundary(arm,state,ledger,source,expected):
    source=Path(source);history=state.values.get('memory',[])
    rows=[json.loads(p.read_text()) for p in sorted((source/'rounds').glob('*.json'))]
    if (state.next!=('context',) or state.values.get('round')!=CALLS[arm]+1 or
            state.values.get('provider_failure') or len(history)!=CALLS[arm] or rows!=history or
            digest(history)!=expected['history_hash'] or digest(history[-1])!=expected['last_round_hash']):
        raise ValueError('Not the verified closed A11/C7 boundary')
    if (set(ledger.reserved)!=set(ledger.completed) or ledger._counts!=expected['counts'] or
            ledger.rows[-1]['hash']!=expected['journal_hash']):
        raise ValueError('Pending work or changed charged budget/journal')
    events=[v for v in ledger.reserved.values() if v['kind']=='provider']
    if sorted(e['identity'].get('round') for e in events)!=list(range(1,CALLS[arm]+1)):
        raise ValueError('Incomplete or repeated provider history')
    last=next(e for e in events if e['identity']['round']==CALLS[arm])
    result=json.loads(ledger.result_path('provider',last['key']).read_text())
    value=result.get('value',{})
    if (last['key']!=expected['provider_key'] or digest(result)!=expected['provider_hash'] or
            result.get('status')!='returned' or value.get('provider_failure') or value.get('format_error') or
            not value.get('transport_attempted') or not value.get('response_received')):
        raise ValueError('Latest provider result changed or unknown')
    from cluster.ac_sm200_20261103 import fault
    if fault(history[-1],source) is not None:
        raise ValueError('Latest round has another fault; not covered by point-skip policy')
    if arm=='A' and (history[-1].get('outcome_counts') or {}).get('numerical_unresolved')!=2:
        raise ValueError('Expected original A11 unscored point was changed')
    return dict(expected,next_round=CALLS[arm]+1)


def clone_arm(root,source,target,arm,expected,*,inventory_hash,pole_hash):
    from cluster.ac_sm200_20261103 import config,protocol
    from dm_discovery.sm_competition_evaluator import SMCompetitionEvaluator
    root,source,target=map(Path,(root,source,target));cfg=config(arm)
    if target.exists():raise ValueError('Target already exists; inspect rather than replay')
    if js.source_fingerprint(root)!=SOURCE or EVALUATOR_VERSION!='deterministic-evaluator-0.30.1':
        raise ValueError('Scientific source or evaluator changed')
    with run_lock(source):
        old=json.loads((source/'contract.json').read_text())
        if (digest(old)!=expected['contract_hash'] or old['source_hash']!=SOURCE or
                old['config']!=cfg.model_dump(mode='json') or not old['physical']):
            raise ValueError('Original contract, source or authorized configuration changed')
        new_protocol=protocol(root,arm);check_protocol(old['protocol'],new_protocol)
        experiment=SMCompetitionEvaluator(root,js.runtime_config(cfg,True),None).contract
        if experiment!=old['experiment'] or inventory_hash!=old['inventory_hash']:
            raise ValueError('Experiment or matching inventory changed')
        ledger=js.JointLedger(source,js.runtime_config(cfg,True))
        options=dict(configurable={'thread_id':'joint_'+arm})
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,source,[],ledger,None,None).compile(checkpointer=saver)
            boundary=check_boundary(arm,app.get_state(options),ledger,source,expected)
        new=copy.deepcopy(old);new.update(protocol=new_protocol,pole_certificate_hash=pole_hash)
        shutil.copytree(source,target,ignore=shutil.ignore_patterns('.lock','checkpoints.sqlite*'))
        with sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True) as src:
            with sqlite3.connect(target/'checkpoints.sqlite') as dst:src.backup(dst)
        js.immutable(target/'contract.before_numerical_skip.json',old);js.write_json(target/'contract.json',new)
        copied=js.JointLedger(target,js.runtime_config(cfg,True))
        if copied.rows!=ledger.rows:raise ValueError('Copied charged journal changed')
        with sqlite3.connect(target/'checkpoints.sqlite',check_same_thread=False) as conn:
            saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=js.build_graph(root,cfg,target,[],copied,None,None).compile(checkpointer=saver)
            check_boundary(arm,app.get_state(options),copied,target,expected)
        record=dict(version=VERSION,arm=arm,parent=str(source),closed_boundary=boundary,
            next_round=CALLS[arm]+1,old_contract_hash=digest(old),new_contract_hash=digest(new),
            remaining_provider_slots=cfg.api_budget-CALLS[arm],total_provider_cap=cfg.api_budget,
            total_point_cap=cfg.point_budget,scientific_source_unchanged=True,configuration_unchanged=True,
            experimental_inputs_unchanged=True,history_preserved=True,checkpoint_state_preserved=True,
            real_api_calls=0,physical_scores=0,failed_calls_refunded=False,unscored_points_replayed=False)
        js.immutable(target/RECEIPT,record)
        if (target/'summary.json').exists():
            with (target/'summary.before_numerical_skip.json').open('xb') as f:f.write((target/'summary.json').read_bytes())
        js.write_json(target/'summary.json',dict(status='prepared_not_started',continuation=record))
        return record


def prepare_continuation(root,base,parent):
    from cluster.prepare_ac_sm200_20261103 import verify
    from cluster.ac_sm200_prompt_repair import preflight
    from dm_discovery.three_spin_policy import inventory
    from dm_discovery.three_spin_poles import load_certificate
    root,base,parent=map(Path,(root,base,parent));ready=verify(root,base)
    evidence=json.loads((root/EVIDENCE).read_text())
    stop=json.loads((parent/'STOP_AC.json').read_text())
    if (evidence['parent']!=str(parent) or digest(stop)!=evidence['stop_hash'] or
            stop.get('arm')!='A' or stop.get('round')!=11 or
            stop.get('reason')!={'kind':'unresolved_or_unknown_point_outcomes','detail':{'numerical_unresolved':2}}):
        raise ValueError('Not the verified A11 numerical stop')
    checks=root/ready['checks'];ih=digest(inventory(checks/'matching',SOURCE));ph=digest(load_certificate(checks/'poles',SOURCE))
    records={a:clone_arm(root,parent/f'run_{a}',base/f'run_{a}',a,evidence['arms'][a],
        inventory_hash=ih,pole_hash=ph) for a in ('A','C')}
    probes={a:preflight(root,base,a,ready) for a in ('A','C')}
    js.immutable(base/'continuation_prepared.json',dict(status='passed',version=VERSION,parent=str(parent),
        project=str(root),base=str(base),arms=records,real_api_calls=0,source_hash=SOURCE,
        preparation_hash=digest(ready),parent_evidence_hash=digest(evidence),actual_history_preflight=probes))
    return records


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('root','base','parent'):parser.add_argument('--'+n,type=Path,required=True)
    args=parser.parse_args();print(json.dumps(prepare_continuation(args.root,args.base,args.parent),indent=2))

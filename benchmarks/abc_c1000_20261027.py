"""Local C continuation: macro rounds 7--10, ten feedback batches of 100 each.

The six original allocations remain immutable. This experimental coordinator
uses the production materializer, physical evaluator, gates, work ledger and
point memory. No API, hidden DE, new detector response or extra physics budget.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
from collections import Counter
from contextlib import nullcontext
import argparse, json, sqlite3, time
import numpy as np
from dm_discovery import joint_search as js
from dm_discovery.joint_context import bounded_context
from dm_discovery.joint_policy import JointConfig, signature, weight_update
from dm_discovery.three_spin_policy import inventory as load_inventory, response_schema, catalog
from dm_discovery.three_spin_poles import load_certificate
from dm_discovery.search_objective import specification
from dm_discovery.schemas import digest
from benchmarks.abc_local10_20261027 import AssistantFileProvider, ROOT, CERT

BASE=ROOT/'benchmarks/ABC_local10_20261027'
VERSION='C-local-1000-continuation-1'

def config(workers=2):
    return JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        detector_response='eft2024_moments',rounds=46,point_budget=4000,api_budget=40,
        batch_size=100,population=25,generations=3,workers=workers,seed=2026102707,
        complete_allocation=True,search_metric='q')

def allocation(r):
    if not 7<=r<=46:raise ValueError('Continuation batch index must be 7..46')
    return 7+(r-7)//10, 1+(r-7)%10

def import_history(source,out):
    """Copy verified point/round records only, never pollute the new work cache."""
    contract=json.loads((source/'contract.json').read_text())
    history=[];files=[]
    for r in range(1,7):
        row=json.loads((source/'rounds'/f'{r:04d}.json').read_text())
        points=js.read_points([row],source)
        if row.get('evaluations')!=100 or len(points)!=100 or row.get('provider_failure'):
            raise ValueError('Original six complete 100-point allocations are required')
        js.immutable(out/'points'/f'{r:04d}.json',points)
        js.immutable(out/'rounds'/f'{r:04d}.json',row)
        files.append(dict(round=r,row_hash=digest(row),points_hash=digest(points)))
        history.append(row)
    manifest=dict(source=str(source),contract_hash=digest(contract),files=files,
        original_points=600,feedback_resolution='Imported round feedback is read and hash-checked in source/work/physics; no imported work reservations or cached physics in the continuation.')
    js.immutable(out/'import_manifest.json',manifest)
    return history,contract,manifest

def feedback(history,out,source):
    new=[r for r in history if r['round']>=7 and (r.get('best') or {}).get('fit_feedback_ref')]
    return js.latest_feedback(new,out,'q') if new else js.latest_feedback([r for r in history if r['round']<=6],source,'q')

def enforce_lock(proposal,ctx):
    if proposal.allocation_update is not None:raise ValueError('No allocation updates inside a fixed macro allocation')
    sid=js.structure_id(ctx['policy']['branch'],proposal.points[0],ctx['policy']['family'])
    if ctx.get('locked_structure_id') and sid!=ctx['locked_structure_id']:
        raise ValueError('Support, polynomial degree and pole slots must remain fixed for all 1000 points')
    return sid

def graph(cfg,out,source,inventory,ledger,evaluator,provider,parallel):
    cache={}
    def context(state):
        r=state['round'];macro,within=allocation(r);history=state['memory'];ledger.assert_unchanged()
        # The startup structure policy runs on MACRO index, not on batch index.
        ctx=js.joint_base_context(cfg,macro,inventory,history,out,evaluator.contract)
        ctx.update(round=r,macro_round=macro,batch_within_macro=within,
            budget_revision=dict(points_per_structure=1000,batches=10,points_per_batch=100,
                prior_points=600,new_point_budget=4000,total_C_points=4600,
                A_points=1000,B_points=1000,equal_arm_budget=False),
            memory_scope='This C pilot only, including its six original rounds; no A/B or older winners.')
        same=[v for v in history if v.get('macro_round')==macro]
        ctx['locked_structure_id']=same[0]['structure_id'] if same else None
        if same:ctx['locked_signature']=same[0]['signature']
        ctx=bounded_context(ctx,history,js.read_points(history,out,cache),feedback(history,out,source),cfg,
            dict(provider_used=ledger._counts['provider'],provider_limit=40,
                 points_used=ledger._counts['point'],points_limit=4000,prior_points=600))
        ctx['response_instructions']+=' Keep support, degrees and pole slots fixed within this macro allocation. Vary only parameters; 25 independent broad points are added by the coordinator after each 75-point assistant proposal.'
        if len(json.dumps(ctx,allow_nan=False,separators=(',',':')).encode())>cfg.context_bytes:raise ValueError('Context exceeds configured budget')
        js.immutable(out/'contexts'/f'{r:04d}.json',ctx)
        return dict(context=ctx,error='',provider_failure={},items=[],proposal={},result={},points_ref={})
    def propose(state):
        if ledger._counts['provider']>=40:raise js.BudgetExceeded('Offline batch proposal budget exhausted')
        identity=dict(round=state['round'],context=digest(state['context']),version=VERSION)
        return dict(response=ledger.perform('provider',identity,
            lambda:provider.propose(state['context'],response_schema(True))))
    def validate(state):
        response=state['response']
        if response['status']!='returned':return dict(provider_failure=dict(code='offline_provider_failed'))
        p,items,_=js.validate_proposal(js.strict_json(response['value']['text']),state['context'],cfg,
            {r.get('structure_id') for r in state['memory']})
        enforce_lock(p,state['context'])
        return dict(proposal=p.model_dump(mode='json'),items=[x.model_dump(mode='json') for x in items])
    def evaluate(state):
        r=state['round'];p=js.proposal_type(cfg).model_validate(state['proposal']);ctx=state['context']
        items=[js.UnifiedCandidate.model_validate(v) for v in state['items']];item=items[0]
        reserved_this=sum(e['event']=='reserved' and e['kind']=='point' and e['identity'].get('round')==r for e in ledger.rows)
        if ledger._counts['point']-reserved_this+100>4000:raise js.BudgetExceeded('No complete 100-point batch remains')
        bounds=np.asarray(item.optimizer_coordinates()[1]);seeds=np.asarray([i.optimizer_coordinates()[0] for i in items])
        if len(seeds)!=75:raise ValueError('Exactly 75 assistant points are required')
        pop=js.rng_for(cfg,r,'parameter').uniform(bounds[:,0],bounds[:,1],size=(100,len(bounds)))
        pop[:75]=seeds
        js.immutable(out/'initial_points'/f'{r:04d}.json',dict(population=pop.tolist(),agent_points=75,broad_points=25,bounds=bounds.tolist()))
        if parallel:parallel.evaluate(item,pop,r,work_kind='point')
        else:
            for index,x in enumerate(pop):
                ledger.perform('point',dict(round=r,candidate=item.identity,index=index,x=x.tolist()),
                    lambda x=x:evaluator.evaluate(item,item.at(x)))
        selected=p.points[0].model_dump(mode='json')['selected'];branch=ctx['policy']['branch']
        sid=enforce_lock(p,ctx);labels=[x.label for x in p.points]+['explore_'+str(i) for i in range(75,100)]
        points=js._point_rows(ledger,r,item,selected,branch,sid,labels,75,100)
        if len(points)!=100:raise RuntimeError('Incomplete physical batch')
        js.immutable(out/'points'/f'{r:04d}.json',points)
        result=dict(evaluations=100,optimizer='agent_direct',optimizer_point_attempts=100,
            budget_fill_point_attempts=0,DE_converged=None,global_optimum_certified=False,
            selected=selected,poles=[v.model_dump(mode='json') for v in p.points[0].poles],
            structure_id=sid,signature=signature(p.points[0]),
            interaction_class=('C' if selected else '')+('P' if p.points[0].poles else ''),
            outcome_counts=dict(Counter(v['status'] for v in points)),
            failures=js.failure_memory([v['result'] for v in points if v['status']!='scored']),
            search_objective=specification('q'))
        for key,metric in [('best','q'),('best_q','q'),('best_reward','reward')]:
            best=js.winner(points,metric);result[key]=None if best is None else best['result']
        return dict(result=result,points_ref=dict(path=f'points/{r:04d}.json',hash=digest(points)))
    def remember(state):
        r=state['round'];macro,within=allocation(r);ctx=state['context']
        row=dict(state['result'],round=r,macro_round=macro,batch_within_macro=within,
            candidate_id=f'local_C_macro{macro}_batch{within}',family=ctx['policy']['family'],
            branch=ctx['policy']['branch'],policy=ctx['policy'],points_ref=state['points_ref'],
            validation_error=None,provider_failure=state['provider_failure'] or None)
        if state['items']:
            p=js.proposal_type(cfg).model_validate(state['proposal'])
            current=js.read_points([row],out,cache);past=js.read_points(state['memory'],out,cache)
            row.update(weights=weight_update(p,ctx['policy']['allowed']),
                relationships=js.compare_relationships(p.relationships,current,past),
                combination_feedback=js.combination_feedback(current,past),accepted_allocation_update=None)
        js.immutable(out/'rounds'/f'{r:04d}.json',row)
        print(json.dumps(dict(event='batch_completed',batch=r,macro=macro,within=within,
            point_attempts=ledger._counts['point'],best_q=(row.get('best_q') or {}).get('q'))),flush=True)
        return dict(memory=state['memory']+[row])
    g=js.StateGraph(js.State)
    for name,fn in [('context',context),('propose',propose),('validate',validate),('evaluate',evaluate),('remember',remember),('advance',lambda s:dict(round=s['round']+1))]:g.add_node(name,fn)
    g.add_edge(js.START,'context');g.add_edge('context','propose');g.add_edge('propose','validate')
    g.add_conditional_edges('validate',lambda s:'evaluate' if s['items'] else 'remember')
    g.add_edge('evaluate','remember');g.add_conditional_edges('remember',lambda s:js.END if s['round']>=46 or s['provider_failure'] else 'advance')
    g.add_edge('advance','context');return g

def run(out,source,*,physical=True,resume=False,pause=False,provider=None,workers=2):
    started=time.monotonic();out=Path(out).resolve();source=Path(source).resolve();out.mkdir(parents=True,exist_ok=True)
    cfg=config(workers);fingerprint=js.source_fingerprint(ROOT)
    if physical:
        v=json.loads((ROOT/'logs/validation_summary.json').read_text())
        if v['status']!='passed' or v['source_hash']!=fingerprint:raise ValueError('Full current-source validation required')
        inv=load_inventory(CERT/'contact_inventory_final',fingerprint)
        pole=load_certificate(CERT/'born_matching_v2',fingerprint)
    else:inv=catalog();pole=None
    provider=provider or AssistantFileProvider(out)
    if not getattr(provider,'offline',False):raise ValueError('This local continuation forbids paid providers')
    with js.run_lock(out):
        history,old,manifest=import_history(source,out)
        runtime=js.runtime_config(cfg);ledger=js.JointLedger(out,runtime)
        if physical:
            from dm_discovery.three_spin_evaluator import ThreeSpinEvaluator
            evaluator=ThreeSpinEvaluator(ROOT,runtime,ledger)
        else:evaluator=js.MockEvaluator(ROOT,runtime,ledger)
        if physical and (old['source_hash']!=fingerprint or digest(old['experiment'])!=digest(evaluator.contract)):
            raise ValueError('Original physics/data/background contract changed')
        contract=dict(version=VERSION,source_hash=fingerprint,evaluator_version=js.EVALUATOR_VERSION,
            driver_hash=digest(Path(__file__).read_text()),config=cfg.model_dump(mode='json'),
            experiment=evaluator.contract,physical=physical,original_contract_hash=digest(old),
            import_manifest_hash=digest(manifest),pole_certificate_hash=digest(pole),
            external_api_calls=0,DE_points=0,new_budget=4000,original_budget=600,global_pvalue=None,
            protocol='Four structures, ten sequential 75-assistant + 25-broad batches per structure; unequal arm budgets')
        path=out/'contract.json'
        if path.exists() and not resume:raise ValueError('Explicit resume required')
        if path.exists() and resume:
            original=json.loads(path.read_text())
            if original['driver_hash']!=contract['driver_hash']:
                receipt=json.loads((out/'coordinator_patch.json').read_text())
                if (receipt['from_driver_hash']!=original['driver_hash'] or receipt['to_driver_hash']!=contract['driver_hash']
                    or receipt['source_hash']!=fingerprint or receipt['scope']!='compact_context_size_check_only'
                    or dict(contract,driver_hash=original['driver_hash'])!=original):
                    raise ValueError('Uncertified coordinator change; original physics/config/budget must match')
                js.immutable(out/'execution_versions'/(contract['driver_hash']+'.json'),receipt)
                # Preserve the original immutable run contract; the separately
                # hashed execution receipt identifies the coordinator repair.
                contract=original
        js.immutable(out/'contract.json',contract)
        pool=js.ParallelDEPool(ROOT,runtime,ledger,evaluator) if workers>1 else None
        g=graph(cfg,out,source,inv,ledger,evaluator,provider,pool)
        with sqlite3.connect(out/'checkpoints.sqlite',check_same_thread=False) as conn:
            app=g.compile(checkpointer=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[])))
            opts=dict(configurable={'thread_id':'C1000'},recursion_limit=500)
            before=app.get_state(opts)
            if resume and not before.values:raise ValueError('No checkpoint to resume')
            with js.tracing_context(enabled=False),(pool if pool else nullcontext()):
                if not (before.values and not before.next):
                    app.invoke(None if before.values else dict(round=7,memory=history),opts,
                        interrupt_after=['remember'] if pause else None,durability='sync')
            after=app.get_state(opts);memory=after.values['memory']
        new=[r for r in memory if r['round']>=7 and r.get('evaluations')==100]
        summary=dict(status='blocked' if after.values.get('provider_failure') else 'paused' if after.next else 'completed',
            contract=contract,new_batches_completed=len(new),macro_allocations_completed=6+len(new)//10,
            original_points=600,new_points=ledger._counts['point'],total_C_points=600+ledger._counts['point'],
            broad_points=25*len(new),assistant_points=75*len(new),de_points=ledger._counts['de'],
            external_api_calls=0,offline_batch_proposals=ledger._counts['provider'],
            best_q=max((r['best_q']['q'] for r in memory if r.get('best_q')),default=None),
            outcomes=dict(sum((Counter(r.get('outcome_counts',{})) for r in memory),Counter())),
            inference_tier=evaluator.contract['inference_tier'],global_pvalue=None,
            next_nodes=list(after.next),work=ledger.counters(),invocation_seconds=time.monotonic()-started)
        js.write_json(out/'summary.json',summary);return summary

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=BASE/'C1000/C')
    p.add_argument('--source',type=Path,default=BASE/'C');p.add_argument('--resume',action='store_true')
    p.add_argument('--pause-after-batch',action='store_true');args=p.parse_args()
    s=run(args.output,args.source,resume=args.resume,pause=args.pause_after_batch)
    print(json.dumps(s,indent=2),flush=True)

if __name__=='__main__':main()

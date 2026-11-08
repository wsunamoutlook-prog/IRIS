"""Executed LangGraph + SQLite checkpoints + immutable budgeted work journal."""
import json
import sqlite3
from contextlib import nullcontext, ExitStack
from pathlib import Path
from typing import TypedDict
from collections import Counter
import numpy as np
from .scored_de import differential_evolution
from langgraph.graph import StateGraph,START,END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import interrupt,Command
from .schemas import digest
from .storage import write_json,run_lock
from langsmith import tracing_context
from importlib.metadata import version
from .search import source_fingerprint,snapshot_sources
from .amplitude_agent import immutable,BudgetExceeded,IncompleteWork
from .unified_schema import UnifiedCandidate,parse_proposal
from .unified_ledger import WorkLedger
from .unified_provider import grammar,make_provider,GRAMMAR_VERSION
from .unified_context import bounded_context
from .fit_feedback import latest_feedback,check_feedback_budget
from .search_objective import value as score_value, winner, specification
from .unified_evaluator import UnifiedEvaluator
from .optimization_feedback import summarize as optimization_summary
from . import EVALUATOR_VERSION


class State(TypedDict,total=False):
    round:int
    memory:list
    context:dict
    response:dict
    candidates:list
    results:list
    candidate_index:int
    validation_error:str
    provider_failure:dict
    search_audits:list
    family_reflection:dict
    construction_failure:dict


def compact(row):
    keys=('status','reward','q','reason','family','spin','card','selected_signal_count','amplitude_scale','population','normalization','profile_limit_active',
          'failure_class','failure','optimizer_action','unitarity_summary','normalization_cap','fitted_partial_wave',
          'fit_feedback_summary','fit_feedback_ref','complexity','background_scenario','scenario_tier',
          'paired_null_hash','paired_null_nll','q_definition','cross_background_model_rank')
    return {k:row[k] for k in keys if k in row}


def failure_memory(rows,limit=6):
    # Do not let repeated early numerical failures hide a later physical one.
    distinct={}
    for row in rows:
        failure=row.get('failure',{});witness=failure.get('witness') or failure
        key=(row.get('status'),failure.get('code'),witness.get('nucleon'))
        distinct.setdefault(key,compact(row))
    # Multiple distinct numerical codes must not crowd a physical witness out
    # of the finite context. Every full failure remains in the round artifact.
    priority={'physical_rejection':0,'numerical_unresolved':1,'unsupported_physics':2}
    ordered=sorted(distinct.values(),key=lambda r:priority.get(r.get('status'),3))
    # Reserve one place for a capability gap when numerical codes are numerous.
    gap=next((r for r in ordered if r.get('failure',{}).get('category')=='capability_gap'),None)
    kept=ordered[:limit]
    if gap is not None and limit>1 and not any(r is gap for r in kept):kept[-1]=gap
    return kept


def policy_module(config):
    if config.search_policy=='three_spin_cpl':
        from . import cpl_policy
        return cpl_policy
    if config.search_policy=='f16_uniform_adaptive':
        from . import f16_policy
        return f16_policy
    from . import exploration_policy
    return exploration_policy


def optimize(item,config,ledger,evaluator,round_index,parallel=None,initial_population=None):
    if config.de_workers>1 and parallel is None:
        from .parallel_de import ParallelDEPool
        with ParallelDEPool(getattr(evaluator,'root',Path.cwd()),config,ledger,evaluator) as pool:
            return optimize(item,config,ledger,evaluator,round_index,parallel=pool,initial_population=initial_population)
    initial,bounds=item.optimizer_coordinates();rows=[];visited_cells=set();scored_count=0
    def consume(x,result):
        nonlocal scored_count
        row=result['value'] if result['status']=='returned' else dict(status='unresolved',reward=None,q=None,reason=result.get('reason',result['error_type']))
        rows.append(dict(x=x,**row))
        if config.search_policy != 'off':
            from .exploration_policy import parameter_cell
            try:visited_cells.add(parameter_cell(item.at(x)))
            except (ValueError,KeyError,TypeError,ArithmeticError):pass
        # An optimizer sentinel is never saved as a physical score/reward.
        score=score_value(row,config.search_metric)
        if score is not None:scored_count+=1
        return -score if score is not None else 1e100
    def objective(x):
        x=np.asarray(x).tolist()
        ident=dict(round=round_index,candidate=item.identity,index=len(rows),x=x)
        def calculate():
            try:card=item.at(x)
            except (ValueError,KeyError,TypeError) as e:return dict(status='invalid_parameter_point',reward=None,q=None,reason=str(e)[:500])
            return evaluator.evaluate(item,card)
        result=ledger.perform('de',ident,calculate)
        return consume(x,result)
    def ordered_map(_function,iterable):
        points=[np.asarray(x).tolist() for x in iterable]
        results=parallel.evaluate(item,points,round_index,len(rows))
        return [consume(x,result) for x,result in zip(points,results)]
    success=False
    solver=dict(success=False,generations=0,evaluations=0,message='Fixed point; DE not run')
    if bounds:
        rng=np.random.default_rng(config.seed+round_index*100+int(item.identity[:8],16))
        bb=np.asarray(bounds);pop=rng.uniform(bb[:,0],bb[:,1],size=(config.de_population,len(bounds)));pop[0]=initial
        if initial_population is not None:
            proposed=np.asarray(initial_population,dtype=float)
            if (proposed.shape!=pop.shape or not np.isfinite(proposed).all()
                    or np.any(proposed<bb[:,0]) or np.any(proposed>bb[:,1])):
                raise ValueError('Initial population must have the configured shape and stay inside coordinate bounds')
            pop=proposed.copy()
        de=differential_evolution(objective,bounds,init=pop,rng=rng,maxiter=config.de_generations,polish=False,tol=0,atol=0,
            workers=ordered_map if parallel is not None else 1,updating=config.de_updating,
            can_converge=lambda:scored_count>0)
        success=bool(de.success)
        solver=dict(success=success,generations=int(de.nit),evaluations=int(de.nfev),message=str(de.message))
    elif parallel is not None:ordered_map(None,[[]])
    else:objective([])
    solver['updating']=config.de_updating
    solver['convergence_requires_scored_point']=True
    valid=[r for r in rows if score_value(r,config.search_metric) is not None]
    best=winner(valid,config.search_metric)
    feedback=optimization_summary(item,rows,best,config,solver)
    result=dict(candidate_id=item.id,proposal=item.model_dump(mode='json'),evaluations=len(rows),scored=len(valid),
        best=compact(best) if best else None,best_coordinates=best['x'] if best else None,
        DE_converged=bool(success and best is not None),DE_solver_success=success,
        optimizer_status=feedback['optimizer_status'],global_optimum_certified=False,
        optimization_feedback=feedback,
        outcome_counts=dict(Counter(r['status'] for r in rows)),
        failures=[compact(r) for r in rows if score_value(r,config.search_metric) is None],point_hashes=[digest(r) for r in rows])
    result.update(search_objective=specification(config.search_metric),
        best_q=compact(winner(rows,'q')) if winner(rows,'q') is not None else None,
        best_reward=compact(winner(rows,'reward')) if winner(rows,'reward') is not None else None)
    if config.search_policy != 'off':result['visited_parameter_cells']=sorted(visited_cells)
    if item.family_runtime_json and best is not None:
        result['fitted_family_candidate']=item.fitted(best['x']).model_dump(mode='json')
    return result


def build_graph(config,ledger,evaluator,provider,out,parallel=None):
    def node(name,fn):
        def execute(s):
            value=fn(s)
            with (out/'graph_trace.jsonl').open('a') as f:f.write(json.dumps(dict(node=name,round=s['round']))+'\n')
            return value
        return execute
    def context(s):
        memory=s['memory'];ctx=dict(round=s['round'],memory=memory,memory_hash=digest(memory),candidate_budget=config.candidates_per_round,
            grammar=grammar(),search_objective=specification(config.search_metric),reward=dict(role='primary' if config.search_metric=='reward' else 'post_fit_diagnostic',formula='Only feasible scored candidates: signed q minus complexity_weight * evaluated_structural_cost',complexity_weight=config.complexity_weight,
                version='evaluated-structural-cost-2',cost='nonzero canonical native covariants + 0.5 real polynomial slots + 4 exchanges + mass + normalization + nonzero splitting; independent of DE subset/seed; not AIC/BIC',
                hard_gate='Physical rejection, numerical failure and unsupported physics cannot buy acceptance with fit improvement',
                unitarity_policy=config.unitarity.model_dump(mode='json')),
            frozen_experiment=evaluator.contract,budgets=ledger.counters(),run_bounds=config.model_dump(exclude={'provider'}))
        diagnostics=latest_feedback(memory,out,config.search_metric)
        from .response_capability import capability_queue,FEEDBACK_RULE
        ctx['capability_gaps']=capability_queue(memory)
        ctx['capability_feedback_rule']=FEEDBACK_RULE
        if diagnostics is not None:ctx['fit_diagnostics']=diagnostics
        if config.search_policy != 'off':
            ctx['search_policy']=policy_module(config).select_context(memory,s['round'],config)
        if config.family_reflection != 'off':
            from .f_family_reflection import context as family_context
            ctx['family_reflection']=family_context(memory,s['round'],config)
        ctx=bounded_context(ctx,config.provider.max_context_bytes)
        immutable(out/'contexts'/f'round_{s["round"]}.json',ctx)
        return dict(context=ctx,candidates=[],results=[],candidate_index=0,validation_error='',provider_failure={},search_audits=[],family_reflection={},construction_failure={})
    def propose(s):
        # If work completed before a checkpoint was written, ledger reuse must
        # precede the file-provider availability check.
        identity=dict(round=s['round'],context_hash=digest(s['context']))
        reserved=('provider',digest(identity)) in ledger.reserved
        if not reserved and provider.kind=='assistant_file' and not provider.available():
            interrupt(dict(status='awaiting_assistant_proposal',context=str(out/'contexts'/f'round_{s["round"]}.json')))
            if not provider.available():raise ValueError('Resume requires --proposal')
        r=ledger.perform('provider',identity,lambda:provider.propose(s['context']),units=config.provider.max_output_tokens)
        return dict(response=r)
    def validate(s):
        from .cpl_policy import UnsupportedConstruction
        r=s['response']
        if r['status']!='returned':
            return dict(validation_error='provider_failed:'+r['error_type'],provider_failure=dict(code='adapter_exception',
                action='Inspect the saved provider result; no automatic retry.',outcome_unknown=True))
        if r['value'].get('provider_failure'):
            return dict(validation_error='provider_failed:'+r['value']['provider_failure']['code'],provider_failure=r['value']['provider_failure'])
        audits=[]
        try:
            from .f_family_reflection import registry_from_memory
            # The optional field has its own validator/lifecycle. Do not throw
            # away an ordinary candidate because that optional object is bad.
            from .agent_providers import strict_json
            raw=strict_json(r['value']['text']);raw['reflection_json']=None
            p=parse_proposal(json.dumps(raw),s['context'],config,registry=registry_from_memory(s['memory']))
            if config.search_policy != 'off':
                audits=[policy_module(config).check_candidate(c,s['context']['search_policy'],s['memory']) for c in p.candidates]
        except UnsupportedConstruction as e:
            return dict(validation_error=str(e)[:1500],construction_failure=dict(status=e.status,code=e.code,reason=str(e),reward=None,q=None))
        except (ValueError,KeyError,TypeError) as e:return dict(validation_error=str(e)[:1500])
        return dict(candidates=[c.model_dump(mode='json') for c in p.candidates],search_audits=audits)
    def reflect(s):
        if config.family_reflection=='off' or s['response']['status']!='returned' or s['response']['value'].get('provider_failure'):
            return {}
        from .f_family_reflection import process
        audit=process(s['response'],s['context'],s['memory'],config,ledger)
        if audit is not None:immutable(out/'family_reflections'/f'round_{s["round"]}.json',audit)
        return dict(family_reflection=audit or {})
    def evaluate(s):
        item=UnifiedCandidate.model_validate(s['candidates'][s['candidate_index']])
        if config.search_policy in ('f16_uniform_adaptive','three_spin_cpl') and s['search_audits'][s['candidate_index']]['all_zero']:
            from .f16_policy import null_result
            result=null_result(item,config)
        else:result=optimize(item,config,ledger,evaluator,s['round'],parallel=parallel)
        if config.search_policy != 'off':
            result['search_audit']=dict(s['search_audits'][s['candidate_index']],visited_cells=result['visited_parameter_cells'])
            if result.get('fitted_family_candidate'):
                result['search_audit']['fitted_family_candidate']=result['fitted_family_candidate']
        immutable(out/'rounds'/f'{s["round"]}_{item.id}.json',result)
        return dict(results=s['results']+[result],candidate_index=s['candidate_index']+1)
    def remember(s):
        def champion_ref(result,metric):
            best=result.get('best_'+metric)
            if best is None:return None
            # Full winners already live in the immutable round artifact. Avoid
            # tripling large cards/bin diagnostics in every graph checkpoint.
            return dict(status=best['status'],q=best.get('q'),reward=best.get('reward'),
                card_hash=digest(best['card']) if 'card' in best else None,
                full_result_ref=f'rounds/{s["round"]}_{result["candidate_id"]}.json',
                result_field='best_'+metric)
        entries=[dict(round=s['round'],candidate_id=r['candidate_id'],family=r['proposal']['family'],best=r['best'],evaluations=r['evaluations'],
            best_q=champion_ref(r,'q'),best_reward=champion_ref(r,'reward'),
            search_objective=specification(config.search_metric),
            optimization_feedback=r['optimization_feedback'],
            failures=failure_memory(r['failures']),outcome_counts=r['outcome_counts']) for r in s['results']]
        if config.search_policy != 'off':
            for entry,result,audit in zip(entries,s['results'],s['search_audits']):
                entry['search_audit']=result['search_audit']
        if s['validation_error']:
            entry=dict(round=s['round'],best=None,validation_error=s['validation_error'])
            if config.search_policy != 'off':
                entry['search_audit']=dict(mode=s['context']['search_policy']['mode'],admitted=False)
                if config.search_policy=='f16_uniform_adaptive':
                    policy=s['context']['search_policy']
                    entry['search_audit'].update({k:policy[k] for k in ('version','phase','uniform','draw_hash')})
                if config.search_policy=='three_spin_cpl':
                    entry['search_audit']=policy_module(config).audit_draw(s['context']['search_policy'])
            if s.get('construction_failure'):
                entry['construction_failure']=s['construction_failure']
                entry['outcome_counts']={s['construction_failure']['status']:1}
                entry['failures']=[s['construction_failure']]
            if s.get('provider_failure'):entry['provider_failure']=s['provider_failure']
            entries.append(entry)
        if s.get('family_reflection'):
            entries[0]['family_reflection']=s['family_reflection']
        memory=s['memory']+entries
        immutable(out/'memory'/f'round_{s["round"]}.json',dict(memory=memory,memory_hash=digest(memory)))
        return dict(memory=memory)
    graph=StateGraph(State)
    for name,fn in [('context',context),('propose',propose),('reflect',reflect),('validate',validate),('evaluate',evaluate),('remember',remember),('advance',lambda s:dict(round=s['round']+1))]:
        graph.add_node(name,node(name,fn))
    graph.add_edge(START,'context');graph.add_edge('context','propose')
    if config.family_reflection!='off':
        graph.add_edge('propose','reflect');graph.add_edge('reflect','validate')
    else:graph.add_edge('propose','validate')
    graph.add_conditional_edges('validate',lambda s:'evaluate' if s['candidates'] else 'remember')
    graph.add_conditional_edges('evaluate',lambda s:'evaluate' if s['candidate_index']<len(s['candidates']) else 'remember')
    graph.add_conditional_edges('remember',lambda s:END if s.get('provider_failure') or s['round']>=config.max_rounds else 'advance')
    graph.add_edge('advance','context')
    return graph


def _run(root,config,out,*,resume=False,proposal_path=None,allow_live=False,pause_after_round=False,evaluator_factory=UnifiedEvaluator,provider=None,session=None):
    root=Path(root);out=Path(out)
    source=source_fingerprint(root)
    if evaluator_factory is UnifiedEvaluator:
        check_feedback_budget(config.provider.max_context_bytes)
        validated=json.loads((root/'logs/validation_summary.json').read_text())
        if validated['status']!='passed' or validated['source_hash']!=source:raise ValueError('Run full validate for current source before scanning')
        if resume and not (out/'contract.json').exists():raise ValueError('Cannot resume missing contract')
    out.mkdir(parents=True,exist_ok=True)
    # Exact model/call budget and opt-in are checked before any provider work.
    provider=provider or make_provider(config.provider,proposal_path,allow_live)
    reused=session is not None and bool(session.resources)
    if reused:
        ledger,evaluator,runtime,old_contract=session.resources
        ledger.assert_unchanged()
    else:
        ledger=WorkLedger(out,config);evaluator=evaluator_factory(root,config,ledger)
    if evaluator_factory is UnifiedEvaluator and config.provider.kind=='openai_responses':
        # Verify lazy detector/nuclear assets before a provider can incur cost.
        evaluator.load_forward()
        warm=json.loads((root/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json').read_text())['evaluation']['parameters']
        if not isinstance(warm,dict) or set(warm)!=set(evaluator.exp.make(evaluator.dummy,config.background).names):
            raise ValueError('Saved null-profile names differ from frozen likelihood; run unified-preflight')
    contract=dict(version=GRAMMAR_VERSION,source_hash=source,evaluator_version=EVALUATOR_VERSION,search_objective=specification(config.search_metric),
        config=config.model_dump(mode='json'),experiment=evaluator.contract,
        dependencies={name:version(name) for name in ('langgraph','langgraph-checkpoint','langgraph-checkpoint-sqlite','numpy','scipy')},
        provider_evidence='offline_transport' if getattr(provider,'offline',False) else config.provider.kind)
    if resume and json.loads((out/'contract.json').read_text())!=contract:raise ValueError('Resume source/config/data/provider contract mismatch')
    if reused and contract!=old_contract:raise ValueError('Active session contract mismatch')
    immutable(out/'contract.json',contract)
    if not reused:snapshot_sources(root,out)
    from .parallel_de import ParallelDEPool
    if not reused:
        runtime=ParallelDEPool(root,config,ledger,evaluator) if config.de_workers>1 else None
        if session is not None:
            if runtime is not None:session.stack.enter_context(runtime)
            session.resources=(ledger,evaluator,runtime,contract)
    graph=build_graph(config,ledger,evaluator,provider,out,parallel=runtime)
    with sqlite3.connect(out/'checkpoints.sqlite',check_same_thread=False) as conn:
        # Checkpoints contain plain JSON state only, not imported Python objects.
        saver=SqliteSaver(conn,serde=JsonPlusSerializer(allowed_msgpack_modules=[]))
        app=graph.compile(checkpointer=saver)
        # Each round has context/propose/validate/remember/advance plus at most
        # candidates_per_round evaluate nodes. The former constant 500 stopped
        # otherwise valid long campaigns before their declared budgets.
        options=dict(configurable={'thread_id':config.analysis_id},
            recursion_limit=max(500,config.max_rounds*(7+config.candidates_per_round)+10))
        before=app.get_state(options)
        if resume and before.values:
            inp=Command(resume=True) if any(t.interrupts for t in before.tasks) else None
        else:inp=dict(round=1,memory=[])
        error=None
        try:
            with runtime if runtime is not None and session is None else nullcontext():
                if not (resume and before.values and not before.next):
                    app.invoke(inp,options,interrupt_after=['remember'] if pause_after_round else None,durability='sync')
        except (BudgetExceeded,IncompleteWork) as e:error=dict(type=type(e).__name__,reason=str(e))
        after=app.get_state(options);state=after.values
        interrupted=any(t.interrupts for t in after.tasks)
        if state.get('provider_failure'):error=dict(type='ProviderFailure',**state['provider_failure'])
        status='blocked' if error else ('awaiting_assistant_proposal' if interrupted else ('paused' if after.next else 'completed'))
        summary=dict(status=status,contract=contract,rounds_completed=len({r['round'] for r in state.get('memory',[])}),
            memory=state.get('memory',[]),next_nodes=list(after.next),counters=ledger.counters(),error=error,
            inference_tier=evaluator.contract.get('inference_tier'),global_pvalue=None,live_quality_validated=False)
        memory=state.get('memory',[])
        summary['search_metric']=config.search_metric
        summary['best_score']=max((r['best'][config.search_metric] for r in memory if score_value(r.get('best'),config.search_metric) is not None),default=None)
        for metric in ('q','reward'):
            summary['best_'+metric]=max((r['best_'+metric][metric] for r in memory if score_value(r.get('best_'+metric),metric) is not None),default=None)
        summary['scored_candidates']=sum(bool(r.get('best')) for r in memory)
        summary['has_scored_result']=summary['scored_candidates']>0
        summary['proposal_validation_failures']=sum(bool(r.get('validation_error')) and not r.get('provider_failure') and not r.get('construction_failure') for r in memory)
        summary['unsupported_construction_attempts']=sum(bool(r.get('construction_failure')) for r in memory)
        if config.search_policy != 'off':
            summary['search_allocation']=policy_module(config).report(memory)
        if config.family_reflection!='off':
            from .f_family_reflection import report as family_report
            summary['family_extensions']=family_report(memory)
        if getattr(provider,'offline',False):
            summary['counters']['offline_api_transport_calls']=summary['counters']['reserved_api_calls'];summary['counters']['real_api_calls']=0
        write_json(out/'summary.json',summary)
    return summary


class CampaignSession:
    """One locked coordinator lifetime; checkpoints still commit every round.

    A new instance reloads and validates the full ledger. Nothing is reused
    across processes or contracts, and unknown paid work is never replayed.
    """
    def __init__(self,**run_options):
        self.options=run_options;self.stack=ExitStack();self.resources=None
        self.identity=None;self.provider=None

    def __enter__(self):return self

    def __exit__(self,*args):return self.stack.__exit__(*args)

    def run(self,root,config,out,**kwargs):
        root=Path(root);out=Path(out)
        identity=(str(root.resolve()),str(out.resolve()),config.model_dump_json())
        options=dict(self.options,**kwargs)
        if self.identity is None:
            if out.exists() and not options.get('resume',False):raise ValueError('Output exists; use --resume or a new directory')
            out.mkdir(parents=True,exist_ok=True)
            self.stack.enter_context(run_lock(out))
            self.stack.enter_context(tracing_context(enabled=False))
            self.identity=identity
            self.provider=options.get('provider') or make_provider(config.provider,options.get('proposal_path'),options.get('allow_live',False))
        elif identity!=self.identity:
            raise ValueError('Cannot change active session root/config/output')
        options['provider']=self.provider
        if hasattr(self.provider,'check_ready'):self.provider.check_ready()
        return _run(root,config,out,session=self,**options)


def run(root,config,out,**kwargs):
    out=Path(out)
    if out.exists() and not kwargs.get('resume',False):raise ValueError('Output exists; use --resume or a new directory')
    provider=kwargs.get('provider') or make_provider(config.provider,kwargs.get('proposal_path'),kwargs.get('allow_live',False))
    if hasattr(provider,'check_ready'):provider.check_ready()
    kwargs['provider']=provider
    out.mkdir(parents=True,exist_ok=True)
    with run_lock(out),tracing_context(enabled=False):
        return _run(root,config,out,**kwargs)

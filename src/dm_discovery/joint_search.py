"""One checkpointed LangGraph for legacy A, informed-DE B and direct-agent C.

The experimental evaluator is shared and unchanged. The default CLI is a
mathematical mock, not a physical search. Live requests require explicit opt-in.
"""
import argparse
from collections import Counter
from contextlib import nullcontext
import json
import math
from pathlib import Path
import sqlite3
import time
from typing import TypedDict

import numpy as np
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langsmith import tracing_context

from . import EVALUATOR_VERSION
from .agent_providers import ProviderConfig, strict_json
from .amplitude_agent import immutable, BudgetExceeded, IncompleteWork
from .contact_adapter import ContactNuclearEvaluator
from .contact_search import (make_context, materialize, mock_response, response_schema as legacy_schema,
                             load_inventory, DATA, BG)
from .contact_claude import ClaudeContactProvider, load_private_key, MODEL
from .fit_feedback import latest_feedback
from .joint_policy import (JointConfig, JointProposal, ParameterPoint, VERSION, response_schema,
                           joint_base_context, validate_proposal, structure_id, rng_for,
                           legacy_context, legacy_materialize)
from .joint_memory import read_points, retrieve, provider_points, compare_relationships, point_record, combination_feedback
from .parallel_de import ParallelDEPool
from .schemas import digest
from .search import source_fingerprint
from .storage import run_lock, write_json
from .unified_agent import optimize, compact, failure_memory
from .unified_schema import UnifiedConfig, UnifiedCandidate
from .unified_ledger import WorkLedger
from .search_objective import winner, specification


class JointLedger(WorkLedger):
    kinds=WorkLedger.kinds+('point',)


class State(TypedDict, total=False):
    round: int
    memory: list
    context: dict
    response: dict
    proposal: dict
    items: list
    result: dict
    error: str
    provider_failure: dict
    points_ref: dict
    sm_choice: dict


def proposal_type(cfg):
    if cfg.theory_scope=='three_spin_contact':
        from .three_spin_policy import proposal_class
        return proposal_class(cfg.pole_search)
    return JointProposal


def runtime_config(cfg, live=False):
    return UnifiedConfig(analysis_id='joint_'+cfg.arm,seed=cfg.seed,max_rounds=cfg.rounds,search_metric=cfg.search_metric,
        provider=ProviderConfig(kind='assistant_file' if live else 'mock',max_output_tokens=8192),
        de_population=cfg.population,de_generations=cfg.generations,de_workers=cfg.workers,
        de_updating='deferred',max_de_calls=cfg.point_budget,max_physics_calls=cfg.point_budget,
        max_profile_calls=min(750003,7*cfg.point_budget+3),
        max_total_reserved_evaluations=min(3750015000,5000*(7*cfg.point_budget+3)),
        max_polynomial_degree=1,nuclear_response='consistent_gcn_contacts',detector_response=cfg.detector_response)


def mock_inventory():
    from .contact_onshell import regular_remainders
    from .f_matching import term
    return [dict(id=k,tensor=t.model_dump(mode='json'),old_name=next(n for n in ('SS','VV','AA') if term(n)==t),
        max_degree=1,pilot_branches=['elastic','endo','exo'])
        for k,t in regular_remainders() if t in [term(n) for n in ('SS','VV','AA')]]


class MockEvaluator:
    """Explicit synthetic objective with structure-dependent coefficients."""
    def __init__(self,root,config,ledger):
        self.root=Path(root); self.ledger=ledger
        self.contract=dict(inference_tier='synthetic_test',dataset_hash='joint-mathematical-fixture-v1',
                           background_hash='no-experimental-background',nuclear_response_policy=config.nuclear_response)

    def evaluate(self,item,card):
        def calculate():
            from .polynomial_numerics import exact_polynomial
            from .local_contact_space import tensor_id
            penalty=0.
            for b in getattr(card,'blocks',getattr(card,'terms',())):
                key=tensor_id(b.contact) if hasattr(card,'blocks') else digest(b.model_dump(exclude={'proton','neutron'}))
                sign=1 if int(key[-1],16)%2 else -1
                pn=[float(dict(exact_polynomial(getattr(b,n))).get((0,0),0)) for n in ('proton','neutron')]
                penalty+=(pn[0]-sign)**2+(pn[1]-.5*pn[0])**2
            if card.exchanges:
                from .three_spin_poles import parameters as pole_parameters
                for e in pole_parameters(card):
                    penalty+=(math.log10(e['mass_GeV'])-.2)**2+(e['dark_s']-.5)**2+(e['proton_s']-e['neutron_s'])**2
            q=10-(math.log10(card.mass_GeV)-2.7)**2-.1*penalty
            return dict(status='scored',q=q,reward=q-.05*len(getattr(card,'blocks',getattr(card,'terms',()))),card=card.model_dump(mode='json'),
                        family=item.family,inference_tier='synthetic_test',global_pvalue=None)
        return self.ledger.perform('physics',dict(card=card.identity),calculate)['value']


class MockProvider:
    offline=True
    def propose(self,context,schema):
        if context.get('agent_structure'):
            from .agent_structure import mock_proposal
            raw=mock_proposal(context)
            if context.get('sm_competition'):
                from .sm_competition import wrap
                raw=wrap(context,raw)
            return dict(text=json.dumps(raw),mock=True,transport_attempted=False,response_received=False)
        if context['policy'].get('novelty'):
            from .novel_theory import mock_proposal
            return dict(text=json.dumps(mock_proposal(context)),mock=True,transport_attempted=False,response_received=False)
        if context.get('pole_search'):
            from .three_spin_poles import mock_proposal
            return dict(text=json.dumps(mock_proposal(context)),mock=True,transport_attempted=False,response_received=False)
        if context['arm']=='A' and context.get('theory_scope')!='three_spin_contact':return mock_response(context)
        support=context['policy']['forced_support']
        if support is None:support=context['policy']['suggested_support']
        if not support:return dict(text=json.dumps('null_draw'),mock=True,transport_attempted=False,response_received=False)
        allowed={r['id']:r for r in context['policy']['allowed']}
        matching=[p for p in context.get('parameter_memory',[]) if p['status']=='scored'
                  and p['branch']==context['policy']['branch']
                  and {s['tensor_id'] for s in p['parameters']['selected']}==set(support)]
        previous=winner(matching,context['search_objective']['metric'])
        if previous:
            base=dict(previous['parameters']); base['selected']=[dict(s) for s in base['selected']]
        else:
            base=dict(mass_GeV=1000.,splitting_coordinate=0. if context['policy']['branch']=='elastic' else .3,
                selected=[dict(tensor_id=k,degree=0,proton0=.5,neutron0=.5,proton1=0.,neutron1=0.) for k in sorted(support)])
        points=[]
        probe_index=next((i for i,s in enumerate(base['selected']) if any(s[k] for k in
                         ('proton0','neutron0','proton1','neutron1'))),0)
        for i in range(context['optimizer']['agent_batch']):
            p=json.loads(json.dumps(base));p['label']='a'+str(i)
            if len(support)>1 and i in (1,2):
                for key in ('proton0','neutron0','proton1','neutron1'):
                    p['selected'][probe_index][key] *= 0 if i==1 else -1
            elif i:
                p['selected'][0]['proton0']=float(np.clip(p['selected'][0]['proton0']+(-1 if i%2 else 1)*.2*((i+1)//2),-4,4))
                # Preserve a controlled probe unless clipping produces a duplicate.
                if i>2 or any(p['selected']==old['selected'] for old in points):
                    logm=math.log10(base['mass_GeV'])
                    p['mass_GeV']=10**(logm+(-1 if logm>2.5 else 1)*.0001*i)
            if any({k:v for k,v in p.items() if k!='label'}=={k:v for k,v in old.items() if k!='label'} for old in points):
                logm=math.log10(base['mass_GeV'])
                p['mass_GeV']=10**(logm+(-1 if logm>2.5 else 1)*.0001*i)
            points.append(p)
        response=dict(round=context['round'],memory_hash=context['memory_hash'],
            rationale='Deterministic feedback-consuming mock; not a real learning-performance experiment',
            mode='new',revisit_structure=None,points=points,k_weights=[],structure_weights=[],
            relationships=[dict(hypothesis='Local controlled coefficient probe predicts point a1 improves on a0',
                                left='batch:a1',right='batch:a0',metric='q',expected='greater')])
        if context.get('theory_scope')=='three_spin_contact':response['allocation_update']=None
        return dict(text=json.dumps(response),mock=True,transport_attempted=False,response_received=False,
                    mock_parent_point=None if previous is None else previous['id'])


def _point_rows(ledger, round_index, item, selected, branch, sid, labels, agent_count, initial_count):
    rows=[]
    for entry in ledger.rows:
        identity=entry.get('identity',{})
        if entry['event']!='reserved' or entry['kind'] not in ('de','point') or identity.get('round')!=round_index:continue
        wrapped=json.loads(ledger.result_path(entry['kind'],entry['key']).read_text())
        value=wrapped.get('value') if wrapped['status']=='returned' else dict(status='numerical_unresolved',q=None,reward=None)
        index=identity['index']; origin='agent' if index<agent_count else 'broad' if index<initial_count else 'de'
        label=labels[index] if index<len(labels) else 'de_'+str(index)
        rows.append(point_record(index,round_index,item,identity['x'],value,selected,branch,sid,origin,label))
    return sorted(rows,key=lambda p:p['id'])


def build_graph(root,cfg,out,inventory,ledger,evaluator,provider,parallel=None,live=False,context_factory=None):
    runtime=runtime_config(cfg,live); cache={}
    def traced(name,fn):
        def execute(state):
            value=fn(state)
            with (out/'graph_trace.jsonl').open('a') as f:f.write(json.dumps(dict(node=name,round=state['round']))+'\n')
            return value
        return execute

    def context(state):
        history=state['memory']; r=state['round']; ledger.assert_unchanged()
        if cfg.arm=='A' and cfg.theory_scope=='dirac_contact':
            ctx=legacy_context(r,inventory,history,out,evaluator.contract,cfg.search_metric)
            ctx.update(arm='A',version=VERSION)
            ctx['optimizer'].update(max_points=cfg.points_per_round,population=cfg.population,generations=cfg.generations)
            ctx['grammar']['instructions']=ctx['grammar']['instructions'].replace('500-point DE',f'{cfg.points_per_round}-point DE')
        else:
            ctx=(context_factory or joint_base_context)(cfg,r,inventory,history,out,evaluator.contract)
            points=read_points(history,out,cache) if cfg.arm in ('B','C') else []
            from .joint_context import bounded_context
            if cfg.arm in ('B','C'):ctx=bounded_context(ctx,history,points,latest_feedback(history,out,cfg.search_metric),cfg,
                dict(provider_used=ledger._counts['provider'],provider_limit=cfg.api_budget,
                     points_used=ledger._counts['de']+ledger._counts['point'],points_limit=cfg.point_budget))
        if len(json.dumps(ctx,allow_nan=False,separators=(',',':')).encode())>cfg.context_bytes:
            raise ValueError('Essential context exceeds declared byte budget')
        immutable(out/'contexts'/f'{r:04d}.json',ctx)
        return dict(context=ctx,items=[],proposal={},result={},error='',provider_failure={},points_ref={},sm_choice={})

    def propose(state):
        if cfg.arm=='D':
            from .three_spin_policy import random_proposal
            return dict(response=dict(status='returned',value=dict(text=json.dumps(random_proposal(state['context'],cfg)),nonadaptive=True)))
        if ledger._counts['provider']>=cfg.api_budget:
            # Completed provider reservations may still be replayed after a graph interruption.
            identity=dict(round=state['round'],context=digest(state['context']),version=VERSION)
            if ('provider',digest(identity)) not in ledger.reserved:raise BudgetExceeded('Proposal-call budget exhausted')
        identity=dict(round=state['round'],context=digest(state['context']),version=VERSION)
        if cfg.theory_scope=='three_spin_contact':
            from .three_spin_policy import response_schema as schema_factory
            schema=schema_factory(cfg.pole_search)
            if cfg.structure_policy in ('agent_structure_v1','agent_structure_c_v1'):
                from .agent_structure import response_schema as agent_schema
                schema=agent_schema()
        else:schema=legacy_schema() if cfg.arm=='A' else response_schema()
        if cfg.sm_competition:
            from .sm_competition import envelope_schema
            schema=envelope_schema(schema)
        reply=ledger.perform('provider',identity,lambda:provider.propose(state['context'],schema),units=getattr(provider,'max_output_tokens',16384))
        return dict(response=reply)

    def validate(state):
        reply=state['response']
        if reply['status']!='returned':return dict(provider_failure=dict(code='provider_adapter_failed',outcome_unknown=True))
        if reply['value'].get('provider_failure'):return dict(provider_failure=reply['value']['provider_failure'])
        if (state['context']['policy'].get('novelty') or cfg.structure_policy=='agent_structure_c_v1') and (reply['value'].get('format_error') or reply['value'].get('known_output_failure')):
            reason=reply['value'].get('format_error') or reply['value']['known_output_failure']
            return dict(error='proposal_transport: '+str(reason)[:2000],result=dict(
                proposal_diagnostic=dict(stage='transport',reason=str(reason)[:2000],physical_exclusion=False)))
        try:
            if cfg.theory_scope=='three_spin_contact' and state['context']['policy']['forced_support']==[] and not (
                cfg.pole_search and state['context']['policy'].get('forced_interaction_class')=='P'):
                return dict(error='null_draw: precommitted empty support; no resampling')
            if cfg.arm=='A' and cfg.theory_scope=='dirac_contact':
                item,p=legacy_materialize(strict_json(reply['value']['text']),state['context'])
                return dict(items=[] if item is None else [item.model_dump(mode='json')],proposal=p.model_dump(mode='json'),
                            error='null_draw' if item is None else '')
            max_bytes=16*1048576 if cfg.arm=='C' and cfg.batch_size>100 else 1048576 if cfg.theory_scope=='three_spin_contact' else 65536
            raw=strict_json(reply['value']['text'],max_bytes=max_bytes)
            sm_choice={}
            if cfg.sm_competition:
                from .sm_competition import unwrap
                choice,raw=unwrap(raw,state['context'])
                sm_choice=choice.model_dump(mode='json')
                if raw is None:return dict(sm_choice=sm_choice,proposal={},items=[])
            structures={r.get('structure_id') for r in state['memory'] if r.get('points_ref')}
            selected_context=state['context']
            if cfg.structure_policy in ('agent_structure_v1','agent_structure_c_v1'):
                from .agent_structure import resolve
                raw,selected_context=resolve(raw,state['context'],cfg,structures)
            p,items,weights=validate_proposal(raw,selected_context,cfg,structures)
            if selected_context.get('matched_schedule') and p.allocation_update is not None:
                raise ValueError('Shared structural schedule cannot be reallocated by one arm')
            if cfg.theory_scope=='three_spin_contact':
                from .three_spin_policy import allocation_update
                allocation_update(p,selected_context,read_points(state['memory'],out,cache),cfg.arm)
            if sm_choice:
                items=[i.model_copy(update={'sm_scenario':sm_choice['scenario']}) for i in items]
            result=dict(items=[i.model_dump(mode='json') for i in items],proposal=p.model_dump(mode='json'),sm_choice=sm_choice)
            if cfg.structure_policy in ('agent_structure_v1','agent_structure_c_v1'):result['context']=selected_context
            return result
        except (ValueError,KeyError,TypeError,NotImplementedError) as exc:
            return dict(error=type(exc).__name__+': '+str(exc)[:1500])

    def evaluate(state):
        if state.get('sm_choice') and not state['items']:
            from .sm_competition import Choice,research_result
            choice=Choice.model_validate(state['sm_choice'])
            if choice.kind=='sm_process':
                identity=dict(round=state['round'],sm_process=choice.process.model_dump(mode='json'))
                reserved=('point',digest(identity)) in ledger.reserved
                if ledger._counts['de']+ledger._counts['point']>=cfg.point_budget and not reserved:
                    raise BudgetExceeded('SM process point budget exhausted')
                work=ledger.perform('point',identity,lambda:evaluator.process(choice))
                if work['status']!='returned':raise RuntimeError('SM process point failed: '+str(work))
                result=work['value']
                return dict(result=dict(sm_result=result,evaluations=1,
                    outcome_counts={result['status']:1},best=None,best_q=None,best_reward=None))
            result=research_result(choice) if choice.kind=='research_only' else evaluator.background(choice)
            return dict(result=dict(sm_result=result,evaluations=0,outcome_counts={},best=None,best_q=None,best_reward=None))
        r=state['round'];items=[UnifiedCandidate.model_validate(i) for i in state['items']]
        item=items[0];branch=state['context']['policy']['branch']
        if cfg.arm=='A' and cfg.theory_scope=='dirac_contact':
            selected=state['proposal']['selected'];labels=['a0']; agent_count=1
            p=ParameterPoint(label='a0',**{k:state['proposal'][k] for k in ('mass_GeV','splitting_coordinate','selected')})
        else:
            proposal=proposal_type(cfg).model_validate(state['proposal']);p=proposal.points[0]
            selected=p.model_dump(mode='json')['selected'];labels=[x.label for x in proposal.points];agent_count=len(items)
        sid=structure_id(branch,p,state['context']['policy'].get('family'))
        used=ledger._counts['de']+ledger._counts['point']
        reserved_this=sum(e['event']=='reserved' and e['kind'] in ('de','point')
                          and e.get('identity',{}).get('round')==r for e in ledger.rows)
        if used-reserved_this+cfg.points_per_round>cfg.point_budget:
            raise BudgetExceeded('Insufficient point budget for another complete batch/DE allocation')
        if cfg.arm in ('A','D'):
            result=optimize(item,runtime,ledger,evaluator,r,parallel=parallel)
            initial_count=cfg.population
        else:
            seeds=np.array([i.optimizer_coordinates()[0] for i in items]);bounds=np.array(item.optimizer_coordinates()[1])
            count=cfg.population if cfg.arm=='B' else cfg.batch_size
            population=rng_for(cfg,r,'parameter').uniform(bounds[:,0],bounds[:,1],size=(count,len(bounds)))
            population[:len(seeds)]=seeds
            if cfg.structure_policy in ('novelty_first_v1','agent_structure_c_v1'):
                # Seed rows have been deduplicated by the transport. Fill the
                # declared allocation with genuine broad draws, never agent labels.
                identities={digest(x.tolist()) for x in seeds}
                if len(identities)!=len(seeds):raise ValueError('Duplicate expanded optimizer seeds')
                fill_rng=rng_for(cfg,r,'novelty-broad-refill')
                for index in range(len(seeds),count):
                    for _ in range(1000):
                        key=digest(population[index].tolist())
                        if key not in identities:break
                        population[index]=fill_rng.uniform(bounds[:,0],bounds[:,1])
                    else:raise ValueError('Unable to draw a distinct broad parameter point')
                    identities.add(key)
            labels+=['explore_'+str(i) for i in range(len(seeds),count)]
            initial_count=count
            immutable(out/'initial_points'/f'{r:04d}.json',dict(population=population.tolist(),
                agent_points=len(seeds),broad_points=count-len(seeds),bounds=bounds.tolist()))
            if cfg.arm=='B':
                result=optimize(item,runtime,ledger,evaluator,r,parallel=parallel,initial_population=population)
            else:
                if parallel is not None:
                    # Keep queued pipes and queue-time exposure bounded for
                    # 1000-point C allocations. This is dispatch only: all
                    # points were proposed before any within-round feedback.
                    for start in range(0,count,100):
                        parallel.evaluate(item,population[start:start+100],r,start,work_kind='point')
                else:
                    for index,x in enumerate(population):
                        identity=dict(round=r,candidate=item.identity,index=index,x=x.tolist())
                        ledger.perform('point',identity,lambda x=x:evaluator.evaluate(item,item.at(x)))
                result=dict(evaluations=count,optimizer='agent_direct',DE_converged=None,global_optimum_certified=False)
        optimizer_points = result.get('evaluations', cfg.points_per_round)
        if cfg.arm in ('A','B','D') and cfg.complete_allocation and optimizer_points < cfg.points_per_round:
            bounds = np.asarray(item.optimizer_coordinates()[1])
            fill = rng_for(cfg,r,'budget_fill').uniform(bounds[:,0],bounds[:,1],
                size=(cfg.points_per_round-optimizer_points,len(bounds)))
            if parallel is not None:
                parallel.evaluate(item,fill,r,optimizer_points)
            else:
                for index,x in enumerate(fill,start=optimizer_points):
                    identity=dict(round=r,candidate=item.identity,index=index,x=x.tolist())
                    ledger.perform('de',identity,lambda x=x:evaluator.evaluate(item,item.at(x)))
        points=_point_rows(ledger,r,item,selected,branch,sid,labels,agent_count,initial_count)
        for point in points[optimizer_points:]:
            point['origin']='budget_fill'
        result['optimizer_point_attempts']=optimizer_points
        result['budget_fill_point_attempts']=len(points)-optimizer_points
        if cfg.arm=='D':
            for point in points:point['origin']='random_initial' if int(point['id'].split('_p')[-1])<cfg.population else point['origin']
        immutable(out/'points'/f'{r:04d}.json',points)
        best=winner(points,cfg.search_metric)
        best_q=winner(points,'q')
        best_reward=winner(points,'reward')
        result.update(best=None if best is None else best['result'],best_q=None if best_q is None else best_q['result'],
            best_reward=None if best_reward is None else best_reward['result'],
            search_objective=specification(cfg.search_metric),
            selected=selected,poles=getattr(p,'poles',()) and [v.model_dump(mode='json') for v in p.poles] or [],
            interaction_class=('C' if selected else '')+('P' if item.card().exchanges else ''),structure_id=sid,evaluations=len(points),
            point_wall_seconds=sum(json.loads(ledger.result_path(e['kind'],e['key']).read_text()).get('duration_seconds',0.) for e in ledger.rows if e['event']=='reserved' and e['kind'] in ('de','point') and e.get('identity',{}).get('round')==r),
            outcome_counts=dict(Counter(p['status'] for p in points)),
            failures=failure_memory([p['result'] for p in points if p['status']!='scored']))
        if cfg.structure_policy in ('novelty_first_v1','agent_structure_c_v1'):
            result['proposal_diagnostic']=dict(stage='accepted_transport',physical_exclusion=False,
                point_selection=state['response']['value'].get('point_selection'),
                actual_agent_points=agent_count,broad_points=initial_count-agent_count,
                added_broad_points=cfg.agent_points-agent_count,source='coordinator_uniform_not_agent')
        return dict(result=result,points_ref=dict(path=f'points/{r:04d}.json',hash=digest(points)))

    def remember(state):
        row=dict(state['result'],round=state['round'],candidate_id=f'joint_{cfg.arm}_{state["round"]}',family=state['context']['policy'].get('family','fermion'),
            branch=state['context']['policy']['branch'],policy=state['context']['policy'],
            validation_error=state['error'] or None,provider_failure=state.get('provider_failure') or None,
            points_ref=state.get('points_ref') or None)
        if state.get('sm_choice'):
            row['sm_choice']=state['sm_choice']
            if not state['items']:row.update(family=None,branch=None)
        if cfg.structure_policy in ('agent_structure_v1','agent_structure_c_v1'):
            row['agent_selection']=state['context'].get('agent_selection')
        if cfg.arm in ('B','C') and state['items']:
            proposal=proposal_type(cfg).model_validate(state['proposal'])
            from .joint_policy import weight_update
            row['weights']=weight_update(proposal,state['context']['policy']['allowed'])
            current=read_points([row],out,cache);history=read_points(state['memory'],out,cache)
            if cfg.theory_scope=='three_spin_contact':
                from .three_spin_policy import allocation_update
                row['accepted_allocation_update']=allocation_update(proposal,state['context'],history,cfg.arm)
            row['relationships']=compare_relationships(proposal.relationships,current,history)
            row['combination_feedback']=combination_feedback(current,history)
        immutable(out/'rounds'/f'{state["round"]:04d}.json',row)
        return dict(memory=state['memory']+[row])

    def route(state):
        used=ledger._counts['de']+ledger._counts['point']
        return END if (state.get('provider_failure') or state['round']>=cfg.rounds
                       or used+cfg.points_per_round>cfg.point_budget
                       or (cfg.arm!='D' and ledger._counts['provider']>=cfg.api_budget)) else 'advance'

    graph=StateGraph(State)
    for name,fn in [('context',context),('propose',propose),('validate',validate),('evaluate',evaluate),
                    ('remember',remember),('advance',lambda s:dict(round=s['round']+1))]:
        graph.add_node(name,traced(name,fn))
    graph.add_edge(START,'context');graph.add_edge('context','propose');graph.add_edge('propose','validate')
    graph.add_conditional_edges('validate',lambda s:'evaluate' if s['items'] or s.get('sm_choice') else 'remember')
    graph.add_edge('evaluate','remember');graph.add_conditional_edges('remember',route);graph.add_edge('advance','context')
    return graph


def run(root,cfg,out,*,inventory=None,physical=False,provider=None,allow_live=False,resume=False,
        pause_after_round=False,evaluator_factory=None,pole_certificate=None,context_factory=None,protocol=None):
    started=time.monotonic();cpu_started=time.process_time()
    root=Path(root);out=Path(out)
    if cfg.arm=='D' and provider is not None:raise ValueError('D forbids any provider')
    provider=provider or MockProvider()
    if (context_factory is None)!=(protocol is None):raise ValueError('Custom context requires an explicit immutable protocol')
    if cfg.structure_policy=='agent_structure_v1' and (context_factory is None or
            protocol.get('version')!='A-agent-structure-1'):
        raise ValueError('Agent structural search requires its explicit immutable protocol and context')
    if cfg.structure_policy=='agent_structure_c_v1' and (context_factory is None or
            protocol.get('version')!='C-agent-structure-1'):
        raise ValueError('C agent structural search requires its explicit immutable protocol and context')
    if cfg.sm_competition:
        from .sm_competition import VERSION as SM_VERSION
        if not protocol or protocol.get('sm_competition')!=SM_VERSION:
            raise ValueError('SM competition requires its explicit versioned protocol')
    live=not getattr(provider,'offline',False)
    if live and (not allow_live or not physical):raise ValueError('Live provider requires explicit opt-in and physical evaluator')
    source=source_fingerprint(root)
    pole_proof=None
    if physical and cfg.pole_search:
        from .three_spin_poles import load_certificate
        pole_proof=load_certificate(pole_certificate,source)
    if physical:
        from .fit_feedback import check_feedback_budget
        check_feedback_budget(cfg.context_bytes)
        validation=json.loads((root/'logs/validation_summary.json').read_text())
        if validation['status']!='passed' or validation['source_hash']!=source:
            raise ValueError('Run full current-source validation before physical search')
        if inventory is None:raise ValueError('Verified current-source matching inventory required')
        if cfg.theory_scope=='three_spin_contact':
            from .three_spin_policy import inventory as load_three
            inventory=load_three(inventory,source)
        else:inventory=load_inventory(inventory,source)
    elif inventory is None:
        if cfg.theory_scope=='three_spin_contact':
            from .three_spin_policy import catalog
            inventory=catalog()
        else:inventory=mock_inventory()
    out.mkdir(parents=True,exist_ok=True)
    with run_lock(out):
        runtime=runtime_config(cfg,live);ledger=JointLedger(out,runtime)
        if physical and cfg.theory_scope=='three_spin_contact':
            from .three_spin_evaluator import ThreeSpinEvaluator
            default_evaluator=ThreeSpinEvaluator
            if cfg.sm_competition:
                from .sm_competition_evaluator import SMCompetitionEvaluator
                default_evaluator=SMCompetitionEvaluator
        else:default_evaluator=ContactNuclearEvaluator if physical else MockEvaluator
        if cfg.sm_competition and not physical and evaluator_factory is None:
            from .sm_mock import SMMockEvaluator
            default_evaluator=SMMockEvaluator
        evaluator=(evaluator_factory or default_evaluator)(root,runtime,ledger)
        if physical and cfg.detector_response=='legacy_moments' and (evaluator.contract['dataset_hash']!=DATA or evaluator.contract['background_hash']!=BG):
            raise ValueError('Frozen experimental inputs differ')
        contract=dict(version=VERSION,source_hash=source,evaluator_version=EVALUATOR_VERSION,search_objective=specification(cfg.search_metric),
            config=cfg.model_dump(mode='json'),runtime=runtime.model_dump(mode='json'),
            inventory_hash=digest(inventory),experiment=evaluator.contract,
            provider='none' if cfg.arm=='D' else getattr(provider,'provider_id','claude:'+MODEL) if live else type(provider).__name__,physical=physical,
            transport_output_token_limit=getattr(provider,'max_output_tokens',16384) if live else None,
            global_pvalue=None,learning_quality_validated=False)
        if protocol is not None:contract['protocol']=protocol
        if cfg.pole_search:
            from .three_spin_poles import contract as pole_contract
            contract.update(pole_grammar=pole_contract(),pole_certificate_hash=None if pole_proof is None else digest(pole_proof))
        path=out/'contract.json'
        if path.exists() and not resume:raise ValueError('Output exists; explicit resume required')
        immutable(path,contract)
        if live and hasattr(provider,'preflight'):
            receipt=out/'provider_preflight.json'
            if not receipt.exists():immutable(receipt,provider.preflight())
        parallel=ParallelDEPool(root,runtime,ledger,evaluator) if cfg.workers>1 else None
        graph=build_graph(root,cfg,out,inventory,ledger,evaluator,provider,parallel,live,context_factory)
        with sqlite3.connect(out/'checkpoints.sqlite',check_same_thread=False) as conn:
            saver=SqliteSaver(conn,serde=JsonPlusSerializer(allowed_msgpack_modules=[]))
            app=graph.compile(checkpointer=saver)
            options=dict(configurable={'thread_id':'joint_'+cfg.arm},recursion_limit=max(500,cfg.rounds*8+10))
            before=app.get_state(options);error=None
            if resume and not before.values:raise ValueError('No saved graph state to resume')
            try:
                with tracing_context(enabled=False), (parallel if parallel is not None else nullcontext()):
                    if not (before.values and not before.next):
                        app.invoke(None if before.values else dict(round=1,memory=[]),options,
                            interrupt_after=['remember'] if pause_after_round else None,durability='sync')
            except (BudgetExceeded,IncompleteWork) as exc:error=dict(type=type(exc).__name__,reason=str(exc))
            after=app.get_state(options);memory=after.values.get('memory',[])
        wrapped=[json.loads(ledger.result_path('provider',k).read_text()) for kind,k in ledger.completed if kind=='provider']
        replies=[r['value'] for r in wrapped if r['status']=='returned']
        counts=ledger.counters();failure=after.values.get('provider_failure')
        summary=dict(status='blocked' if error or failure else 'paused' if after.next else 'completed',
            arm=cfg.arm,rounds_completed=len(memory),next_nodes=list(after.next),error=error or failure,
            contract=contract,point_evaluations=ledger._counts['de']+ledger._counts['point'],
            de_point_evaluations=ledger._counts['de'],direct_point_evaluations=ledger._counts['point'],
            reserved_work=counts['reserved'],unresolved_work=counts['unresolved'],
            mock_calls=ledger._counts['provider'] if not live else 0,
            api_calls_reserved=ledger._counts['provider'] if live else 0,
            api_transport_attempts=sum(bool(r.get('transport_attempted')) for r in replies) if live else 0,
            reported_tokens={k:sum(r.get('usage',{}).get(k,0) for r in replies) for k in ('input_tokens','output_tokens')},
            best_q=max((r['best_q']['q'] for r in memory if r.get('best_q')),default=None),
            best_reward=max((r['best_reward']['reward'] for r in memory if r.get('best_reward')),default=None),
            search_metric=cfg.search_metric,
            best_score=max((r['best'][cfg.search_metric] for r in memory if r.get('best')),default=None),
            outcome_counts=dict(sum((Counter(r.get('outcome_counts',{})) for r in memory),Counter())),
            relationship_counts=dict(Counter(x['status'] for r in memory for x in r.get('relationships',[]))),
            combination_counts=dict(Counter(x['kind'] for r in memory for x in r.get('combination_feedback',[]))),
            inference_tier=evaluator.contract['inference_tier'],global_pvalue=None,learning_quality_validated=False)
        if cfg.sm_competition:
            from .sm_competition import SCENARIOS
            by_background={}
            for scenario in SCENARIOS:
                rows=[r for r in memory if r.get('sm_choice',{}).get('scenario')==scenario]
                best=max((r['best_q'] for r in rows if r.get('best_q')),key=lambda v:v['q'],default=None)
                reward_best=max((r['best_reward'] for r in rows if r.get('best_reward')),key=lambda v:v['reward'],default=None)
                by_background[scenario]=dict(best_q_candidate=best,best_reward_candidate=reward_best,
                    background_results=[dict(round=r['round'],result=r['sm_result']) for r in rows if r.get('sm_result') and r.get('sm_choice',{}).get('kind')=='background_only'],
                    process_results=[dict(round=r['round'],result=r['sm_result']) for r in rows if r.get('sm_result') and r.get('sm_choice',{}).get('kind')=='sm_process'])
            summary.update(best_q=None,best_reward=None,best_score=None,
                sm_competition=dict(by_background=by_background,
                    completed_dm_batches=sum(bool(r.get('points_ref')) for r in memory),
                    background_rounds=sum(r.get('sm_choice',{}).get('kind')=='background_only' for r in memory),
                    research_rounds=sum(r.get('sm_choice',{}).get('kind')=='research_only' for r in memory),
                    process_rounds=sum(r.get('sm_choice',{}).get('kind')=='sm_process' for r in memory),
                    process_point_attempts=sum(r.get('evaluations',0) for r in memory if r.get('sm_choice',{}).get('kind')=='sm_process'),
                    cross_scenario_ranking=False))
        summary['coverage']=dict(unique_supports=len({r['structure_id'] for r in memory if r.get('structure_id')}),
            phases=dict(Counter(r['policy'].get('phase','legacy') for r in memory)),
            proposed_K=dict(Counter(str(len(r.get('selected',[]))) for r in memory if r.get('points_ref'))),
            forced_structure_exploration=sum(bool(r['policy'].get('exploration',r['policy'].get('uniform'))) for r in memory))
        if cfg.theory_scope=='three_spin_contact':
            from .three_spin_policy import allocations
            summary['spin_allocation']=allocations(memory,cfg.points_per_round)
            summary['main_search_arm']='A' if cfg.structure_policy=='agent_structure_v1' else 'C'
            summary['allocation_updates']=sum(bool(r.get('accepted_allocation_update')) for r in memory)
            summary['memory_enabled']=cfg.arm!='D'
        summary['stop_reason']=('provider_or_infrastructure_failure' if error or failure else
            'checkpoint_pause' if after.next else 'requested_rounds' if len(memory)>=cfg.rounds else
            'point_budget' if ledger._counts['de']+ledger._counts['point']+cfg.points_per_round>cfg.point_budget else
            'proposal_budget')
        summary['timing']=dict(this_invocation_wall_seconds=time.monotonic()-started,
            coordinator_cpu_seconds=time.process_time()-cpu_started,worker_cpu_seconds=None,
            worker_cpu_note='Not measured; do not infer total CPU cost from coordinator CPU time',
            completed_point_wall_seconds=sum(json.loads(ledger.result_path(k,h).read_text()).get('duration_seconds',0.)
                                             for k,h in ledger.completed if k in ('de','point')))
        write_json(out/'summary.json',summary)
        return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm',choices=['A','B','C'],required=True)
    parser.add_argument('--search-metric',choices=['q','reward'],default='q')
    parser.add_argument('--structure-policy',choices=['interleaved_v1','legacy_sequential','novelty_first_v1'],default='interleaved_v1')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--mode',choices=['mock','physical','claude'],default='mock')
    parser.add_argument('--rounds',type=int,default=20);parser.add_argument('--point-budget',type=int,default=2000)
    parser.add_argument('--api-budget',type=int,default=20);parser.add_argument('--workers',type=int,default=1)
    parser.add_argument('--batch-size',type=int,default=8);parser.add_argument('--population',type=int,default=25)
    parser.add_argument('--generations',type=int,default=3);parser.add_argument('--seed',type=int,default=2026102402)
    parser.add_argument('--complete-allocation',action='store_true')
    parser.add_argument('--inventory',type=Path);parser.add_argument('--credential',type=Path)
    parser.add_argument('--allow-live',action='store_true');parser.add_argument('--resume',action='store_true')
    parser.add_argument('--pause-after-round',action='store_true')
    args=parser.parse_args()
    cfg=JointConfig(**{k:getattr(args,k) for k in ('arm','rounds','point_budget','api_budget','workers','batch_size','population','generations','seed','complete_allocation','search_metric','structure_policy')})
    provider=None
    if args.mode=='claude':
        if not args.allow_live or args.credential is None:parser.error('Claude requires --allow-live, --credential and a finite --api-budget')
        if cfg.arm=='C':
            from .joint_transport import CompactCProvider
            provider=CompactCProvider(key=load_private_key(args.credential),allow_live=True,audit_dir=args.output/'compact_transport')
        else:provider=ClaudeContactProvider(key=load_private_key(args.credential),allow_live=True)
    summary=run(Path.cwd(),cfg,args.output,inventory=args.inventory,physical=args.mode!='mock',provider=provider,
        allow_live=args.allow_live,resume=args.resume,pause_after_round=args.pause_after_round)
    print(json.dumps(summary,indent=2))
    if summary['status']=='blocked':raise SystemExit(1)


if __name__=='__main__':main()

"""Bounded provider view of full, immutable search memory; no learned summary."""
from .search_objective import value as score_value
from collections import Counter
import copy
import json
import math
from .schemas import digest
from .search_semantics import coverage_view, representative_indices, row_description


def encode_context(context):
    return json.dumps(context,allow_nan=False,sort_keys=True,separators=(',',':'))


def _small_failure(row):
    out={k:v for k,v in row.items() if k not in ('card','population')}
    if 'card' in row:out.update(card_omitted=True,card_hash=digest(row['card']))
    return out


def _small_entry(row, *, keep_card=True):
    out=copy.deepcopy(row)
    for name in ('best_q','best_reward'):
        if out.get(name):
            out[name].pop('population',None)
            card=out[name].pop('card',None)
            if card is not None:out[name].update(card_omitted=True,card_hash=digest(card))
    if out.get('family_reflection'):
        audit=out['family_reflection']
        out['family_reflection']={k:audit[k] for k in ('status','reason','family_id','required_support') if k in audit}
        out['family_reflection']['full_ref']=f'family_reflections/round_{row["round"]}.json'
    if not keep_card and out.get('search_audit',{}).get('fitted_family_candidate'):
        out['search_audit'].pop('fitted_family_candidate')
    if not keep_card and 'optimization_feedback' in out:
        feedback=out['optimization_feedback']
        feedback.pop('coordinates',None)
        feedback.pop('progress',None)
        feedback['details_omitted']=True
    if out.get('best'):
        # Population audit and amplitude are stored in the complete artifact.
        out['best'].pop('population',None)
        if not keep_card and 'card' in out['best']:
            card=out['best'].pop('card')
            out['best'].update(card_omitted=True,card_hash=digest(card))
    if keep_card and out.get('optimization_feedback'):
        f=out['optimization_feedback'];trace=f.get('progress',[])
        f['progress']=trace[:1]+trace[-1:] if len(trace)>1 else trace
        f['progress_selection']='initial and final generation; complete trace retained on disk'
        f['coordinates']=[{k:v for k,v in c.items() if k in ('path','scale','initial_value','best_value','declared_bounds','effective_bounds_at_best','near_boundary')}
                          for c in f.get('coordinates',[])]
    if out.get('search_audit'):
        out['search_audit'].pop('coordinates',None)  # same bounds retained in optimization feedback
    out['failures']=[_small_failure(x) for x in out.get('failures',[])[:4]]
    out['full_entry_ref']=f'memory/round_{row["round"]}.json'
    return out


def bounded_context(context, max_bytes):
    """The hash always identifies full memory, even when the sent view is smaller."""
    memory=context['memory'];out=dict(context)
    metric=context.get('search_objective',{}).get('metric','q')
    out['physics_coverage']=coverage_view(memory,metric=metric)
    if out.get('search_policy'):
        out['search_policy']=dict(out['search_policy'])
        out['search_policy'].pop('coverage',None)
        out['search_policy']['coverage_ref']='physics_coverage in this same request'
    out['memory_selection']=dict(compacted=False,total_entries=len(memory),sent_entries=len(memory),
        hash_scope='memory_hash identifies the full persisted history, not necessarily this view')
    if len(encode_context(out).encode())<=max_bytes:return out
    totals=Counter();best={};failures={};validation=[]
    for i,row in enumerate(memory):
        totals.update(row.get('outcome_counts',{}))
        b=row.get('best');score=score_value(b,metric)
        if score is not None:
            family=row.get('family',b.get('family','unknown'))
            if family not in best or score>memory[best[family]]['best'][metric]:best[family]=i
        for failure in row.get('failures',[]):
            f=failure.get('failure',{});w=f.get('witness',f)
            key=(failure.get('status'),f.get('code'),w.get('nucleon'))
            failures[key]=dict(round=row['round'],candidate_id=row.get('candidate_id'),**_small_failure(failure))
        if row.get('validation_error'):
            validation.append(dict(round=row['round'],validation_error=row['validation_error'][:700]))
    priority={'physical_rejection':0,'numerical_unresolved':1,'unsupported_physics':2}
    witnesses=sorted(failures.values(),key=lambda r:(priority.get(r.get('status'),3),-r['round']))[:4]
    representatives=representative_indices(memory,metric)
    out.update(memory=[],history_summary=dict(outcome_counts=dict(totals),failure_witnesses=witnesses,
        physical_representatives=[dict(round=memory[i]['round'],candidate_id=memory[i].get('candidate_id'),
            sector=row_description(memory[i])['sector'],mechanism_id=row_description(memory[i])['mechanism_id'],
            q=(memory[i].get('best') or {}).get('q'),reward=(memory[i].get('best') or {}).get('reward')) for i in representatives[:32]],
        recent_validation_errors=validation[-2:],
        best_by_family={family:dict(candidate_id=memory[i].get('candidate_id'),round=memory[i]['round'],
            metric=metric,reward=memory[i]['best'].get('reward'),q=memory[i]['best'].get('q')) for family,i in best.items()}))
    out['memory_selection'].update(compacted=True,sent_entries=0,selected_indices=[])
    if len(encode_context(out).encode())>max_bytes:
        raise ValueError('Context budget cannot hold grammar and essential feedback (including complete bin maps when present); raise max_context_bytes before a new run')
    # Best of each family, then recent history. Full history remains in the
    # append-only artifacts; omitted cards are explicitly marked, never mangled.
    order=list(dict.fromkeys(representatives+list(best.values())+list(reversed(range(len(memory))))))
    selected={}
    for i in order:
        for keep_card in (True,False):
            candidate=_small_entry(memory[i],keep_card=keep_card)
            trial=dict(selected,**{str(i):candidate})
            indices=sorted(map(int,trial))
            out['memory']=[trial[str(k)] for k in indices]
            out['memory_selection'].update(sent_entries=len(indices),selected_indices=indices)
            if len(encode_context(out).encode())<=max_bytes:
                selected=trial;break
        else:
            indices=sorted(map(int,selected));out['memory']=[selected[str(k)] for k in indices]
            out['memory_selection'].update(sent_entries=len(indices),selected_indices=indices)
    assert len(encode_context(out).encode())<=max_bytes
    return out

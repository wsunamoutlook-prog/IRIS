"""Evidence-backed point memory. Hypotheses cannot edit physical measurements."""
import json
import math
from pathlib import Path

from .schemas import digest
from .polynomial_numerics import exact_polynomial
from .local_contact_space import tensor_id
from .splitting_domain import endothermic_limit_keV
from .unified_agent import compact
from .unified_schema import SPINS


def parameters(card, selected, label):
    degrees = {s['tensor_id']:s['degree'] for s in selected}
    rows = []
    blocks=getattr(card,'blocks',getattr(card,'terms',()))
    if hasattr(card,'blocks'):
        pairs=[(tensor_id(b.contact),b) for b in blocks]
    else:
        # New materializer orders native terms by catalog ID; never reinterpret
        # scalar/vector tensors as Dirac bilinears.
        pairs=list(zip(sorted(degrees),blocks))
        if len(pairs)!=len(degrees):raise ValueError('Native term/support mismatch')
    for key,block in pairs:
        row=dict(tensor_id=key,degree=degrees[key])
        for n in ('proton','neutron'):
            values=dict(exact_polynomial(getattr(block,n)))
            row[n+'0']=float(values.get((0,0),0)); row[n+'1']=float(values.get((1,0),0))
        rows.append(row)
    delta=card.delta_keV
    f=(0. if delta==0 else delta/endothermic_limit_keV(card.mass_GeV,card.halo)
       if delta>0 else math.asinh(-delta)/math.asinh(200000.))
    result=dict(label=label,mass_GeV=card.mass_GeV,splitting_coordinate=f,selected=rows)
    if card.exchanges:
        from .three_spin_poles import parameters as pole_parameters
        result['poles']=pole_parameters(card)
    return result


def point_record(index, round_index, item, x, result, selected, branch, sid, origin, label):
    card=item.at(x)
    return dict(id=f'r{round_index:04d}_p{index:04d}',round=round_index,structure_id=sid,
        family=item.family,spin=SPINS[item.family],
        **({} if item.sm_scenario is None else {'background_scenario':item.sm_scenario}),
        branch=branch,origin=origin,label=label,parameters=parameters(card,selected,label),
        delta_keV=card.delta_keV,coordinate_values=list(x),status=result.get('status','unresolved'),
        q=result.get('q'),reward=result.get('reward'),result=compact(result),
        active_terms=sum(any(v for k,v in r.items() if k not in ('tensor_id','degree'))
                         for r in parameters(card,selected,label)['selected']))


def read_points(memory, out, cache=None):
    cache={} if cache is None else cache
    all_points=[]
    for row in memory:
        ref=row.get('points_ref')
        if ref is None: continue
        path=Path(out)/ref['path']
        if path.resolve().parent!=(Path(out)/'points').resolve():
            raise ValueError('Untrusted point-memory path')
        key=(ref['path'],ref['hash'])
        if key not in cache:
            raw=json.loads(path.read_text())
            if digest(raw)!=ref['hash']:raise RuntimeError('Changed point-memory artifact')
            cache[key]=raw
        all_points.extend(cache[key])
    return all_points


def retrieve(points, support, limit, metric='q'):
    """Related successes, low scores and diverse failure classes; no invented scores."""
    from .search_objective import value
    wanted=set(support); scored=[p for p in points if value(p,metric) is not None]
    def relevance(p):
        own={s['tensor_id'] for s in p['parameters']['selected']}
        return len(own&wanted)/max(len(own|wanted),1)
    chosen=[]
    def take(p):
        if p['id'] not in {x['id'] for x in chosen}:chosen.append(p)
    # A different related support must not hide the run's actual champion.
    if scored:take(max(scored,key=lambda p:p[metric]))
    # Include actual parameter counterexamples, not only winning cards.
    for order in (sorted(scored,key=lambda p:(relevance(p),p[metric]),reverse=True),
                  sorted(scored,key=lambda p:(-relevance(p),p[metric])),list(reversed(points))):
        for p in order[:max(1,limit//4)]:take(p)
    seen=set()
    for p in reversed(points):
        if p['status']=='scored':continue
        f=p['result'].get('failure') or {}
        key=(p['status'],p['result'].get('failure_class'),f.get('code'))
        if key not in seen:take(p);seen.add(key)
        if len(seen)>=4:break
    for p in sorted(scored,key=lambda p:p[metric],reverse=True):
        if len(chosen)>=limit:break
        take(p)
    return chosen[:limit]


def provider_points(points):
    return [{k:p[k] for k in ('id','round','structure_id','branch','origin','parameters','delta_keV','status','q','reward')}
            | {'failure':p['result'].get('failure'), 'failure_class':p['result'].get('failure_class'),
               'fit_feedback_summary':p['result'].get('fit_feedback_summary'),
               'background_scenario':p.get('background_scenario')} for p in points]


def flattened(p):
    d={k:p['parameters'][k] for k in ('mass_GeV','splitting_coordinate')}
    d['branch']=p['branch'];d['delta_keV']=p['delta_keV']
    if 'family' in p:d['family']=p['family']
    for s in p['parameters']['selected']:
        for k,v in s.items():
            if k!='tensor_id':d[s['tensor_id']+'.'+k]=v
    for s in p['parameters'].get('poles',[]):
        for k,v in s.items():
            if k!='id':d['pole:'+s['id']+'.'+k]=v
    return d


def compare_relationships(claims, current, history, tolerance=1e-5):
    refs={'batch:'+p['label']:p for p in current if p['origin']=='agent'}
    refs.update({'history:'+p['id']:p for p in history})
    results=[]
    for claim in claims:
        row=claim.model_dump(mode='json')
        a,b=refs.get(claim.left),refs.get(claim.right)
        row.update(status='inconclusive',scope='local evaluated ordering; not a universal/causal law',
                   tolerance=tolerance,evidence=[])
        if a is None or b is None:
            row['reason']='unknown_evidence_reference'
        else:
            row['evidence']=[a['id'],b['id']]
            fa,fb=flattened(a),flattened(b)
            row['changed_coordinates']=sorted(k for k in fa.keys()|fb.keys() if fa.get(k)!=fb.get(k))
            row['same_structure']=a['structure_id']==b['structure_id']
            row['controlled_single_coordinate']=(a.get('family')==b.get('family') and row['same_structure'] and len([k for k in row['changed_coordinates'] if k!='delta_keV'])==1)
            row['evidence_hashes']=[digest(a),digest(b)]
            row['combination_diagnostic']=combination_comparison(a,b,tolerance)
            if a.get('background_scenario')!=b.get('background_scenario'):
                row['reason']='different_background_scenarios_not_a_controlled_q_comparison'
            elif a['status']!='scored' or b['status']!='scored':
                row['reason']='unscored_point_not_negative_physical_evidence'
            elif not row['changed_coordinates']:
                row['reason']='no_parameter_or_structure_change'
            else:
                delta=a[claim.metric]-b[claim.metric]; row['observed_difference']=delta
                if abs(delta)<=tolerance:row['reason']='difference_within_comparison_tolerance'
                else:
                    agrees=(delta>0)==(claim.expected=='greater')
                    row['status']='supported_ordering' if agrees else 'contradicted_ordering'
                    row['reason']='measured_point_pair_only'
        results.append(row)
    return results


def coefficients(point):
    """Canonical coefficient vectors; absent and explicitly zero blocks agree."""
    return {s['tensor_id']:tuple(float(s.get(k,0.)) for k in
            ('proton0','neutron0','proton1','neutron1'))
            for s in point['parameters']['selected']
            if any(s.get(k,0.) != 0 for k in ('proton0','neutron0','proton1','neutron1'))}


def combination_comparison(left, right, tolerance=1e-5):
    """Measured local comparison, never a surrogate amplitude/likelihood."""
    from .search_objective import value
    a,b=coefficients(left),coefficients(right); zero=(0.,)*4
    same_kinematics=(left.get('family')==right.get('family') and left['branch']==right['branch'] and
        math.isclose(left['parameters']['mass_GeV'],right['parameters']['mass_GeV'],rel_tol=1e-12,abs_tol=1e-12) and
        math.isclose(left['delta_keV'],right['delta_keV'],rel_tol=1e-12,abs_tol=1e-9))
    changed=sorted(k for k in a.keys()|b.keys() if a.get(k,zero)!=b.get(k,zero))
    added=sorted(a.keys()-b.keys());removed=sorted(b.keys()-a.keys())
    kind='uncontrolled_change'
    if same_kinematics:
        if not changed: kind='identical_amplitude_coordinates'
        elif added and not removed and set(changed)==set(added):kind='block_addition'
        elif removed and not added and set(changed)==set(removed):kind='block_ablation'
        elif not added and not removed and all(a[k]==tuple(-x for x in b[k]) for k in changed):
            kind='global_sign_flip' if set(changed)==set(a) else 'relative_block_sign_flip'
        elif len(changed)==1 and not added and not removed:kind='block_coefficient_change'
    controlled=kind in ('block_addition','block_ablation','relative_block_sign_flip','block_coefficient_change')
    pa={p['id']:p for p in left['parameters'].get('poles',[])}
    pb={p['id']:p for p in right['parameters'].get('poles',[])}
    if pa!=pb:
        kind='exchange_change';controlled=False
        if same_kinematics and not changed:
            if not pa or not pb:kind='pole_addition_or_ablation';controlled=True
            elif pa.keys()==pb.keys():kind='pole_parameter_change';controlled=True
    qa,qb=value(left,'q'),value(right,'q')
    same_background=left.get('background_scenario')==right.get('background_scenario')
    if not same_background:controlled=False;kind='background_scenario_change'
    scored=same_background and qa is not None and qb is not None
    delta=qa-qb if scored else None
    return dict(kind=kind,controlled=controlled,same_kinematics=same_kinematics,
        changed_blocks=changed,added_blocks=added,removed_blocks=removed,
        changed_poles=sorted(k for k in pa.keys()|pb.keys() if pa.get(k)!=pb.get(k)),
        active_terms_left=len(a),active_terms_right=len(b),
        evidence=[left['id'],right['id']],evidence_hashes=[digest(left),digest(right)],
        delta_q=delta,status='measured_local_difference' if scored and controlled and abs(delta)>tolerance else 'inconclusive',
        reason='unscored_endpoint' if not scored else 'kinematics_changed' if not same_kinematics else
               'uncontrolled_or_equivalent_change' if not controlled else 'within_tolerance' if abs(delta)<=tolerance else 'evaluated_pair',
        tolerance=tolerance,coefficient_comparison='exact, zero-padded; no tolerance-based deletion',
        kinematic_tolerance=dict(relative=1e-12,mass_absolute_GeV=1e-12,delta_absolute_keV=1e-9),
        scope='Same frozen evaluator; nuisance and overall normalization reprofiled at each point. Not an isolated interference term, significance, universal law or sum of single-term q.')


def combination_feedback(current, history, limit=12):
    """Bounded actual seed/point comparisons, without extra evaluations."""
    seeds=[p for p in current if p['origin']=='agent']
    if not seeds:return []
    anchor=seeds[0];pairs=[(p,anchor) for p in seeds[1:]]
    # Exact matched comparisons are useful; do not scan all O(N^2) point pairs.
    related=[p for p in history if p['branch']==anchor['branch'] and
             math.isclose(p['parameters']['mass_GeV'],anchor['parameters']['mass_GeV'],rel_tol=1e-12,abs_tol=1e-12) and
             math.isclose(p['delta_keV'],anchor['delta_keV'],rel_tol=1e-12,abs_tol=1e-9)]
    pairs.extend((anchor,p) for p in related[-24:])
    measured=[];seen=set()
    for a,b in pairs:
        row=combination_comparison(a,b)
        if not row['controlled']:continue
        key=tuple(sorted(row['evidence']))
        if key in seen:continue
        seen.add(key);measured.append(row)
        if len(measured)>=limit:break
    return measured


def layered_candidates(points, support, branch, metric='q'):
    """Priority lanes with reserved multi-term evidence ahead of single winners.

    Returned ordering has per-lane caps; context admission separately accounts
    for bytes and records omissions. No old-run or hypothetical points are added.
    """
    from .search_objective import value
    wanted=set(support);scored=[p for p in points if value(p,metric) is not None]
    def similarity(p):
        own=set(coefficients(p))
        return (p['branch']==branch,len(own&wanted)/max(1,len(own|wanted)))
    def ranked(rows,reverse=True):return sorted(rows,key=lambda p:(similarity(p),p[metric]),reverse=reverse)
    multi=[p for p in scored if len(coefficients(p))>1]
    singles=[p for p in scored if len(coefficients(p))==1 and set(coefficients(p))<=wanted]
    poor_multi=sorted(multi,key=lambda p:(tuple(-v for v in similarity(p)),p[metric]))
    failures=[];seen=set()
    for p in reversed(points):
        if value(p,metric) is not None:continue
        f=(p.get('result') or {}).get('failure') or {}
        key=(p['status'],f.get('category'),f.get('code'))
        if key not in seen:seen.add(key);failures.append(p)
    separate=any(p.get('background_scenario') is not None for p in points)
    champions=([max([p for p in scored if p.get('background_scenario')==s],key=lambda p:p[metric])
                for s in sorted({p['background_scenario'] for p in scored})] if separate
               else [max(scored,key=lambda p:p[metric])] if scored else [])
    lanes=[('conditional_background_champions' if separate else 'global_champion',champions,len(champions) if separate else 1),
           ('multiterm_good',ranked(multi),2),('multiterm_counterexample',poor_multi,2),
           ('constituent_single',ranked(singles),3),('failure_category',failures,3),
           ('recent',list(reversed(points)),2),('related',ranked(scored),8)]
    return lanes

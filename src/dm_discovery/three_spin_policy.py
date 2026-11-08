"""Finite three-spin contact registry and budgeted allocation, not a spin posterior.

Construction coordinates are redundant. Per-point native matching and unitarity
remain mandatory; a catalog entry does not certify a nuclear response.
"""
from collections import Counter
import copy
import json
import math
from pathlib import Path
import numpy as np
from pydantic import Field
from .schemas import Strict, digest, Halo
from .joint_policy import JointProposal, Weight, ParameterPoint, rng_for, cardinality_strata
from .contact_search import BRANCHES
from .unified_schema import UnifiedCandidate, Coordinate, SPINS
from .splitting_domain import endothermic_limit_keV
from .f_grammar import Expression, FCandidate, FBlock
from .scalar_space import ScalarSpace, ScalarTerm, LABELS, DIMENSIONS
from .spin_one import VectorSpace, VectorTerm

VERSION='three-spin-joint-contact-pole-3'
FAMILIES=('scalar','fermion','vector')
STARTUP=72


class AllocationUpdate(Strict):
    weights: tuple[Weight,...] = Field(min_length=3,max_length=3)
    rationale: str = Field(min_length=1,max_length=800)
    evidence: tuple[str,...] = Field(min_length=2,max_length=8)


class ThreeSpinProposal(JointProposal):
    allocation_update: AllocationUpdate | None = None


from .three_spin_poles import PolePoint


class ThreeSpinPoleProposal(ThreeSpinProposal):
    points: tuple[PolePoint,...] = Field(min_length=1,max_length=750)


def proposal_class(poles=False):
    return ThreeSpinPoleProposal if poles else ThreeSpinProposal


def response_schema(poles=False):
    schema=proposal_class(poles).model_json_schema()
    def visit(obj):
        if isinstance(obj,dict):
            for k in ('default','minimum','maximum','exclusiveMinimum','minLength','maxLength','minItems','maxItems','pattern','title'):
                obj.pop(k,None)
            if obj.get('type')=='object':obj['required']=list(obj.get('properties',{}))
            for v in obj.values():visit(v)
        elif isinstance(obj,list):
            for v in obj:visit(v)
    visit(schema)
    return schema


def catalog():
    from .contact_onshell import regular_remainders
    from .f_matching import term
    from .bootstrap_adapter import REGISTERED
    rows=[]
    def add(family,key,tensor,degree,name,scope):
        rows.append(dict(id=key,family=family,spin=SPINS[family],tensor=tensor,
            max_degree=degree,old_name=name,pilot_branches=list(BRANCHES),
            certificate='construction_only; native per-point matching still required',scope=scope))
    for label in LABELS:
        add('scalar','s0_'+label,dict(direction=label),min(1,(12-DIMENSIONS[label])//2),label,
            'Seven regular scalar generators, generic rank four; declared d<=12 envelope, t dressing degree<=1')
    for key,t in regular_remainders():
        add('fermion',key,t.model_dump(mode='json'),(2-len(t.momenta))//2,
            next((n for n in REGISTERED if term(n)==t),None),
            '48 on-shell reduced regular Dirac constructions, nucleon d<=8, not an independent SCT basis')
    regular=[dict(tensor=t,direction=n) for t in ('I','R','Q') for n in ('S','P','V','A')]
    regular += [dict(tensor=t,direction='S') for t in ('JA','JV','TA','TV')]
    for t in regular:
        obj=VectorTerm(**t)
        add('vector','s1_'+t['tensor']+'_'+t['direction'],t,
            min(1,(8-obj.operator_dimension)//2),t['tensor']+'_'+t['direction'],
            'Regular vector currents, d<=8; tested native irreducible matcher required')
    for i in range(36):
        obj=VectorTerm(chart_direction=i)
        add('vector',f's1_H{i:02d}',dict(chart_direction=i),min(1,(12-obj.operator_dimension)//2),None,
            'All 36 Hermitian generic chart directions, d<=12 envelope; not a complete local d<=12 module')
    if any(r['max_degree']<0 for r in rows):raise RuntimeError('Invalid catalog derivative budget')
    return rows


def inventory(path,source):
    d=Path(path);s=json.loads((d/'summary.json').read_text())
    rows=json.loads((d/'matching_inventory.json').read_text())
    if (s.get('status')!='passed' or s.get('source_hash')!=source or
        s.get('catalog_hash')!=digest(catalog()) or digest(rows)!=s.get('inventory_hash')):
        raise ValueError('Three-spin matching inventory missing, changed or for another source')
    if [{k:r[k] for k in template} for r,template in zip(rows,catalog())]!=catalog() or len(rows)!=len(catalog()):
        raise ValueError('Inventory does not cover the full declared catalog')
    return rows


def allocations(memory,points_per_round):
    separate=any(r.get('sm_choice') for r in memory)
    result={f:dict(proposals=0,allocated_points=0,attempted_points=0,scored_points=0,
                  outcomes={},best_q=None,point_wall_seconds=0.) for f in FAMILIES}
    for r in memory:
        f=r.get('family')
        if f not in result:continue
        a=result[f];a['proposals']+=1;a['allocated_points']+=points_per_round
        a['attempted_points']+=r.get('evaluations',0)
        for k,v in r.get('outcome_counts',{}).items():a['outcomes'][k]=a['outcomes'].get(k,0)+v
        a['scored_points']+=r.get('outcome_counts',{}).get('scored',0)
        q=(r.get('best_q') or {}).get('q')
        if q is not None:
            if separate:
                scenario=r['sm_choice']['scenario'];by=a.setdefault('best_by_background',{})
                if scenario not in by or q>by[scenario]['q']:
                    by[scenario]=dict(q=q,reward=r['best_q'].get('reward'),round=r['round'])
            else:a['best_q']=q if a['best_q'] is None else max(q,a['best_q'])
        a['point_wall_seconds']+=r.get('point_wall_seconds',0.)
    return result


def select_family(cfg,r,memory):
    weights={f:1. for f in FAMILIES}
    for row in memory:
        if row.get('accepted_allocation_update'):
            weights=dict(row['accepted_allocation_update']['weights'])
    startup=r<=STARTUP
    forced=startup or (r-STARTUP-1)%4==0
    if startup or cfg.arm in ('A','D'):
        family=FAMILIES[(r-1)%3]
    elif forced:
        family=FAMILIES[((r-STARTUP-1)//4)%3]
    else:
        w=np.array([weights[f] for f in FAMILIES]);w/=w.sum()
        family=str(rng_for(cfg,r,'spin_allocation').choice(FAMILIES,p=w))
    return family,forced,weights


def exploration_stratum(slot,strata,schedule):
    """Interleave branches and K; do not alias three K strata with C/P/CP.

    `slot` is the spin-local exploration clock, never the number of scored
    points. Failures cannot hold the scheduler in the single-term stratum.
    A full C/P/CP cycle adds a shift when there are three strata; otherwise
    scalar K would be permanently fixed for each (branch, interaction class).
    """
    if schedule=='legacy_sequential':return strata[(slot//3)%len(strata)]
    if schedule!='interleaved_v1':raise ValueError('Unknown structure schedule')
    branch_visit=slot%3;cycle=slot//3
    extra=cycle//3 if len(strata)==3 else 0
    return strata[(branch_visit+cycle+extra)%len(strata)]


def policy(cfg,r,inventory,memory):
    if cfg.structure_policy=='novelty_first_v1':
        from .novel_theory import policy as novelty_policy
        base=policy(cfg.model_copy(update={'structure_policy':'interleaved_v1'}),r,inventory,memory)
        return novelty_policy(cfg,r,inventory,memory,base)
    family,forced,spin_weights=select_family(cfg,r,memory)
    own=[row for row in memory if row.get('family')==family]
    # Failed slots advance coverage too. Force a separate branch/stratum cycle
    # on exploration, so adaptive branch visits cannot starve an exploration cell.
    if r<=STARTUP or cfg.arm in ('A','D'):
        slot=(r-1)//3;branch=BRANCHES[slot%3]
    elif forced:
        slot=((r-STARTUP-1)//4)//3;branch=BRANCHES[slot%3]
    else:
        slot=len(own);branch=BRANCHES[slot%3]
    registered=[row for row in inventory if row['family']==family and branch in row['pilot_branches']]
    # An elementary tensor is not automatically a usable nuclear-scoring route.
    # This operational capability mask is not a physical exclusion or proof
    # about correlated combinations outside the finite witnessed subset.
    def witnessed(row):
        checks=row.get('finite_controls')
        return checks is None or any(p['branch']==branch and p['status']=='passed_finite_matching' for p in checks)
    allowed=[row for row in registered if witnessed(row)]
    blocked=[dict(id=row['id'],family=family,branch=branch,
                  witness=next(p for p in row['finite_controls'] if p['branch']==branch),physical_exclusion=False)
             for row in registered if not witnessed(row)]
    if not allowed:raise ValueError('No registered construction for spin/branch')
    ids=[x['id'] for x in allowed];strata=cardinality_strata(len(ids));rng=rng_for(cfg,r,'structure')
    kw={str(k):1. for k in range(1,len(ids)+1)};sw={k:1. for k in ids}
    for row in own if cfg.arm in ('B','C') else []:
        if row.get('branch')!=branch:continue
        previous=row.get('weights') or {}
        kw.update({k:v for k,v in previous.get('K',{}).items() if k in kw})
        sw.update({k:v for k,v in previous.get('structures',{}).items() if k in sw})
    if cfg.arm=='D':
        support=[k for k in ids if rng.random()<.5];k=len(support);stratum='bernoulli_half'
        forced=True
    elif cfg.arm=='A':
        support=[k for k in ids if rng.random()<.5];k=len(support);stratum='legacy_bernoulli_half'
        forced=(r-1)%4==0
        if not support and not forced:support=[str(rng.choice(ids))];k=1
    elif forced:
        stratum,choices=exploration_stratum(slot,strata,cfg.structure_policy);k=int(rng.choice(choices))
        support=sorted(rng.choice(ids,k,replace=False).tolist())
    else:
        prior={k:1/len(ks) for _,ks in strata for k in ks}
        w=np.array([kw[str(k)]*prior[k] for k in range(1,len(ids)+1)]);w/=w.sum()
        k=int(rng.choice(np.arange(1,len(ids)+1),p=w))
        stratum=next(s for s,ks in strata if k in ks)
        w=np.array([sw[k] for k in ids]);w/=w.sum()
        support=sorted(rng.choice(ids,k,replace=False,p=w).tolist())
    result=dict(family=family,spin=SPINS[family],branch=branch,phase='balanced_three_spin_startup' if r<=STARTUP else 'adaptive',
        exploration=forced,K=k,stratum=stratum,forced_support=support if forced else None,
        suggested_support=support,allowed=allowed,round=r,policy_version=VERSION,
        unavailable_constructions=blocked,capability_mask='Finite matching witness only; all combinations/parameters are checked again. Registry retained; masked entries are not physically excluded.',
        applied_weights=dict(K=kw,structures=sw),spin_weights=spin_weights,
        startup_slots=STARTUP,allocation=allocations(memory,cfg.points_per_round),
        resource_unit='allocated parameter-point slots, shared CPU pool; actual work and CPU times reported separately',
        sampling_measure='Balanced spin/branch and stratified K startup; 25% forced balanced exploration thereafter. D uses independent Bernoulli support and no memory.',
        minimum_exploration_fraction=.25,minimum_long_run_spin_fraction=1/12 if cfg.arm in ('B','C') else 1/3)
    result.update(contact_cardinality_schedule=cfg.structure_policy if cfg.arm in ('B','C') else 'legacy_bernoulli',
        planned_contact_K=k,planned_contact_stratum=stratum)
    if cfg.pole_search:
        # Orthogonal deterministic class coverage within each spin/branch.
        kind=('C','P','CP')[(slot//3)%3]
        result.update(suggested_interaction_class=kind,
            forced_interaction_class=kind if forced else None,
            suggested_pole_count=0 if kind=='C' else 1+(slot//9)%2,
            pole_class_measure='C/P/CP cyclic per spin/branch in forced slots; free choice in exploitation')
        if kind=='P':
            result.update(suggested_support=[],forced_support=[] if forced else None,K=0,stratum='pole_only')
    return result


def materialize_point(point,context,candidate_id,rationale):
    pol=context['policy'];family=pol['family'];allowed={r['id']:r for r in pol['allowed']}
    selected=sorted(point.selected,key=lambda s:s.tensor_id)
    ids=[s.tensor_id for s in selected]
    if len(ids)!=len(set(ids)) or not set(ids)<=set(allowed):raise ValueError('Duplicate or undeclared spin construction')
    if pol['forced_support'] is not None and set(ids)!=set(pol['forced_support']):raise ValueError('Forced support may not be changed')
    poles=getattr(point,'poles',())
    if pol.get('forced_pole_ids') is not None and [p.id for p in poles]!=pol['forced_pole_ids']:
        raise ValueError('Matched structural control requires the fixed ordered pole IDs')
    if poles and not context.get('pole_search',False):raise ValueError('Poles disabled in contact-only control')
    if context.get('pole_search'):
        from .three_spin_poles import interaction_class
        kind=interaction_class(point)
        if pol.get('forced_interaction_class') not in (None,kind):
            raise ValueError('Forced C/P/CP class may not be changed')
        if kind in ('P','CP') and pol.get('forced_interaction_class') and len(poles)!=pol['suggested_pole_count']:
            raise ValueError('Forced pole count may not be changed')
    if not selected and not poles:raise ValueError('Null support is not a normalized signal')
    coords=[Coordinate(path='mass_GeV',lower=1,upper=100000,scale='log10')];terms=[]
    for i,s in enumerate(selected):
        row=allowed[s.tensor_id]
        if pol.get('forced_degrees') is not None and s.degree!=pol['forced_degrees'].get(s.tensor_id):
            raise ValueError('Matched structural control requires the fixed polynomial degrees')
        if s.degree>row['max_degree'] or (s.degree==0 and (s.proton1 or s.neutron1)):
            raise ValueError('Declared derivative truncation violated')
        kw={}
        for n in ('proton','neutron'):
            c0=Expression(op='constant',value=getattr(s,n+'0'))
            if s.degree:
                c1=Expression(op='constant',value=getattr(s,n+'1'))
                kw[n]=Expression(op='add',args=(c0,Expression(op='multiply',args=(c1,Expression(op='x')))))
                suffixes=('args.0.value','args.1.args.0.value')
            else:kw[n]=c0;suffixes=('value',)
            for suffix in suffixes:
                coords.append(Coordinate(path=f'{"blocks" if family=="fermion" else "terms"}.{i}.{n}.{suffix}',lower=-4,upper=4))
        terms.append(FBlock(contact=row['tensor'],**kw) if family=='fermion' else
                     (ScalarTerm if family=='scalar' else VectorTerm)(**row['tensor'],**kw))
    f=point.splitting_coordinate;branch=pol['branch']
    if branch=='elastic':
        if f!=0:raise ValueError('Elastic splitting coordinate must be zero')
        delta=0.
    else:
        if not 0<f<=1:raise ValueError('Transition splitting coordinate must be positive')
        delta=f*endothermic_limit_keV(point.mass_GeV,Halo()) if branch=='endo' else (-200000. if f==1 else -math.sinh(f*math.asinh(200000.)))
        coords.append(Coordinate(path='delta_keV',lower=0 if branch=='endo' else -200000,
            upper=1000 if branch=='endo' else 0,scale='endo_fraction' if branch=='endo' else 'asinh'))
    common=dict(name=candidate_id,mass_GeV=point.mass_GeV,delta_keV=delta,reference_GeV=.25,coefficient_GeV_minus2=1e-8)
    if poles:
        from .three_spin_poles import native
        exchanges,pole_coords=native(point,family);common['exchanges']=exchanges;coords.extend(pole_coords)
    if family=='fermion':
        card=FCandidate(**common,blocks=tuple(terms),max_degree=1)
        from .contact_adapter import from_native
        from_native(card)
    else:
        card=(ScalarSpace if family=='scalar' else VectorSpace)(**common,terms=tuple(terms),max_dimension=12,
                species='complex_elastic' if branch=='elastic' else 'complex_transition')
    return UnifiedCandidate(id=candidate_id,family=family,amplitude_json=card.model_dump_json(),coordinates=tuple(coords),rationale=rationale)


def allocation_update(proposal,context,history_points,arm):
    update=proposal.allocation_update
    if update is None:return None
    if arm not in ('B','C'):raise ValueError('Only B/C can adapt spin allocation')
    keys=[w.key for w in update.weights]
    if len(set(keys))!=3 or set(keys)!=set(FAMILIES):raise ValueError('Allocation requires all three spin-family weights')
    if context['round']<=STARTUP:raise ValueError('Startup allocation is fixed at one third per spin')
    lookup={'history:'+p['id']:p for p in history_points}
    if any(k not in lookup or lookup[k]['status']!='scored' or lookup[k].get('q') is None for k in update.evidence):
        raise ValueError('Spin reallocation must cite already-scored history, not missing/numerical failures')
    evidence=[lookup[k] for k in update.evidence]
    if len({p.get('family') for p in evidence})<2:raise ValueError('Spin reallocation requires evidence from at least two spins')
    return dict(weights={w.key:w.value for w in update.weights},rationale=update.rationale,
                evidence=list(update.evidence),evidence_hashes=[digest(p) for p in evidence],
                effective='future exploitation only; forced balanced exploration cannot be changed',physical_spin_posterior=False)


def base_context(cfg,r,inventory,memory,out,contract,policy_override=None):
    from .contact_search import make_context
    from .search_objective import specification
    pol=policy(cfg,r,inventory,memory) if policy_override is None else copy.deepcopy(policy_override)
    # Only borrow invariant kinematic/halo/likelihood explanations. Replace the
    # legacy Dirac grammar completely before it can reach a provider.
    dirac=[x for x in inventory if x['family']=='fermion']
    ctx=make_context('expanded',1,dirac,[],out,contract,cfg.search_metric)
    ctx.update(version=VERSION,theory_scope=cfg.theory_scope,pole_search=cfg.pole_search,arm=cfg.arm,round=r,memory_hash=digest(memory),policy=pol,
        memory_scope='Only this version/input/arm; cold start, no previous-run winners',
        optimizer=dict(method='agent_direct' if cfg.arm=='C' else 'DE',agent_batch=cfg.agent_points,
            total_batch=cfg.batch_size,point_budget=cfg.point_budget,points_per_round=cfg.points_per_round),
        response_instructions='Return one joint JSON proposal with exactly the requested numerical batch. All points share support/degree. '
            'Obey forced support. Choose legal coefficients, mass and splitting. Zero/sign probes consume ordinary points. '
            'Optional allocation_update may only cite scored history from >=2 spins after round 72; it affects future exploitation, never exploration. '
            'Use new, weighted or revisit mode: weighted obeys suggested_support; revisit cites an evaluated structure_id. '
            'Single-term scores do not bound combination scores. For a multi-term batch consider a base, a block-zeroed point, and a block-sign-reversed point with all other parameters fixed. '
            'Relationship hypotheses cite batch:a0 or history:<point id> BEFORE measuring the new batch. These are local comparisons, not causal laws. '
            'Unknown nuclear responses are capability gaps, not poor spin fits. No code, new poles, logs, detector edits or undeclared structures.',
        allocation_protocol=dict(startup_rounds=STARTUP,initial_shares={f:1/3 for f in FAMILIES},
            adaptive=cfg.arm in ('B','C'),update_schema=AllocationUpdate.model_json_schema(),
            floor='Every four post-startup slots includes one forced explorer; explorers rotate spins. Resource weights are not probabilities that a spin is true.'))
    g=ctx['grammar']
    g.update(formula='M_N = 1e-8 GeV^-2 sum_alpha (c_alpha0^N + c_alpha1^N x) C_alpha; x=-t/(0.25 GeV)^2',
        covariants='Use exact tensor objects in policy.allowed. Scalar: S/P/V/A/DV/DA/DT regular covariants. Dirac: regular on-shell-reduced contractions. Vector: regular currents plus all 36 Hermitian chart directions; native polarizations and reverse-channel relations.',
        dimension='Each native covariant has dimension 2 under this mass/reference normalization; [M]=0. Per-entry max_degree is binding.',
        scope='Spin '+str(pol['spin'])+' in this proposal. Complex scalar/vector or Dirac; real coefficients in minimal elastic/transition sectors; no imposed P/CP. Not full real/Majorana species coverage.',
        redundancy='Generic ranks are 4/16/36; catalog entries are redundant construction coordinates, not independent theories. No all-theory completeness claim.',
        degrees='Real constant/linear-t coefficients; entry max_degree enforced. Scalar/vector d<=12 envelopes include established chart/regular directions; Dirac d<=8. These unequal local truncations are explicit, not matched complete EFT spaces.',
        contact_only='Contacts-only controlled comparison. Existing pole/cut implementations are not scored under this common contact nuclear-response policy.',
        instructions=ctx['response_instructions'])
    if cfg.arm=='A':
        scored=[x for x in memory if x.get('best_q')]
        chosen=memory[-3:]+([max(scored,key=lambda x:x['best_q']['q'])] if scored else [])
        ctx['memory']=[{k:x.get(k) for k in ('round','family','branch','selected','best_q','validation_error','outcome_counts')} for x in chosen]
    if cfg.arm=='D':
        ctx['memory_hash']=digest([]);ctx['policy']=policy(cfg,r,inventory,[])
        ctx['memory']=[];ctx['memory_scope']='D receives no fit history, no learned weights and no provider'
    if cfg.pole_search:
        from .three_spin_poles import contract
        ctx['pole_grammar']=contract()
        ctx['response_instructions']=ctx['response_instructions'].replace('No code, new poles, logs, detector edits or undeclared structures.',
            'Only registered scalar t poles, no loops, arbitrary residues, code, detector edits or undeclared structures. '
            'All batch points share contact support/degrees AND ordered pole ids. Obey forced C/P/CP class and pole count; '
            'otherwise choose C, P or CP freely. P has empty selected, C has empty poles. '
            'Vary mediator mass and endpoint coordinates; scalar/vector dark_p must be zero. '
            'Preserve pole parameters when making a controlled contact comparison. Pole masses are not DM masses.')
        g.pop('contact_only',None)
        g.update(formula='M_N = G_ref sum (c0+c1*x) C_alpha + sum J_chi J_N/(M_phi^2-t); coherent amplitude, never an incoherent rate sum.',
            interaction_space='Finite C/P/CP; at most two factorized scalar t poles, loops disabled',instructions=ctx['response_instructions'])
    if pol.get('novelty'):
        ctx['response_instructions']=(
            'Choose one theory from policy.novelty.frontier using learned structure/parameter/combination evidence. '
            'Use new mode until global_exhausted; do not return an already evaluated construction family with only new numbers. '
            'An exploration slot forces its displayed support/degrees/poles independently of q. '
            'All parameter points must use the chosen entry exactly. Retain the 1000-point allocation and propose up to 750 agent points. '
            'Explain the choice and useful coefficient correlations, including counterexamples; low q at sampled points does not exclude a theory. '
            'Within-batch duplicate points are deduplicated with labels/provenance retained; the coordinator replaces the shortfall '
            'with explicitly labelled uniform exploration, never invented agent outputs. Broad exploration is at least 25%. '
            'No new physics rules, loops, input data, backgrounds or unitarity changes. '
            'A finite frontier or a completed budget is not exhaustion of all physics. '
            'Invalid output is a transport failure, not evidence against a physical family.')
        g['instructions']=ctx['response_instructions']
        ctx['allocation_protocol']['structural_exploration']='Every fourth proposal from the beginning; uniform unseen constructions in the scheduled spin/branch'
    return ctx


def random_proposal(context,cfg):
    pol=context['policy'];ids=pol['forced_support'];allowed={x['id']:x for x in pol['allowed']}
    if ids is None:raise ValueError('D requires deterministic precommitted support')
    if not ids and not (cfg.pole_search and pol.get('forced_interaction_class')=='P'):return None
    rng=rng_for(cfg,context['round'],'D_seed');selected=[]
    for key in sorted(ids):
        degree=int(rng.integers(allowed[key]['max_degree']+1))
        selected.append(dict(tensor_id=key,degree=degree,proton0=float(rng.uniform(-4,4)),neutron0=float(rng.uniform(-4,4)),
            proton1=float(rng.uniform(-4,4)) if degree else 0.,neutron1=float(rng.uniform(-4,4)) if degree else 0.))
    point=dict(label='a0',mass_GeV=float(10**rng.uniform(0,5)),splitting_coordinate=0. if pol['branch']=='elastic' else float(rng.uniform(np.nextafter(0.,1.),1.)),selected=selected)
    if cfg.pole_search:
        from .three_spin_poles import sample_poles
        point['poles']=sample_poles(pol['family'],pol['suggested_pole_count'],rng)
    return dict(round=context['round'],memory_hash=context['memory_hash'],rationale='Nonadaptive D: precommitted random support and parameter draw; no feedback',
        mode='new',revisit_structure=None,k_weights=[],structure_weights=[],relationships=[],allocation_update=None,
        points=[point])

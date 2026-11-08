"""Finite joint contact proposals. This changes search coordinates, not physics."""
import math
from typing import Literal

import numpy as np
from pydantic import Field, model_validator

from .schemas import Strict, digest
from .contact_search import Selection, Proposal, BRANCHES, SEED, materialize, make_context

VERSION = 'joint-structure-coefficient-5'


class JointConfig(Strict):
    sm_competition: bool = False
    arm: Literal['A', 'B', 'C', 'D']
    theory_scope: Literal['dirac_contact', 'three_spin_contact'] = 'dirac_contact'
    pole_search: bool = False
    detector_response: Literal['legacy_moments', 'eft2024_moments'] = 'legacy_moments'
    search_metric: Literal['q', 'reward'] = 'q'
    structure_policy: Literal['interleaved_v1', 'legacy_sequential', 'novelty_first_v1', 'agent_structure_v1', 'agent_structure_c_v1'] = 'interleaved_v1'
    rounds: int = Field(default=20, ge=1, le=500)
    seed: int = Field(default=2026102402, ge=0, le=2**31-1)
    batch_size: int = Field(default=8, ge=4, le=1000)
    complete_allocation: bool = False
    population: int = Field(default=25, ge=5, le=32)
    generations: int = Field(default=3, ge=0, le=20)
    point_budget: int = Field(default=2000, ge=1, le=250000)
    api_budget: int = Field(default=20, ge=1, le=500)
    workers: int = Field(default=1, ge=1, le=8)
    memory_points: int = Field(default=24, ge=4, le=64)
    context_bytes: int = Field(default=300000, ge=10000, le=300000)

    @model_validator(mode='after')
    def limits(self):
        if self.sm_competition and self.structure_policy not in ('agent_structure_v1','agent_structure_c_v1'):
            raise ValueError('SM competition requires the new agent-selected A/C protocol')
        if self.structure_policy=='agent_structure_v1' and not (self.arm=='A' and self.theory_scope=='three_spin_contact' and self.pole_search):
            raise ValueError('Agent structural choice requires three-spin A with registered poles')
        if self.structure_policy=='agent_structure_c_v1' and not (self.arm=='C' and self.theory_scope=='three_spin_contact' and self.pole_search and self.batch_size==1000):
            raise ValueError('C agent structural choice requires three-spin poles and 750+250 points')
        if self.structure_policy=='novelty_first_v1' and not (self.arm=='C' and self.theory_scope=='three_spin_contact' and self.pole_search):
            raise ValueError('Novel-theory-first currently requires three-spin C with registered poles')
        if self.batch_size>100 and not (self.arm=='C' and self.theory_scope=='three_spin_contact'):
            raise ValueError('Batches above 100 require unified three-spin direct C')
        if self.pole_search and self.theory_scope!='three_spin_contact':
            raise ValueError('Registered poles require the unified three-spin protocol')
        if self.detector_response=='eft2024_moments' and self.theory_scope!='three_spin_contact':
            raise ValueError('EFT2024 requires the unified three-spin response adapter')
        if self.theory_scope=='three_spin_contact' and self.search_metric!='q':
            raise ValueError('Three-spin A/B/C/D uses the common q objective; reward is diagnostic')
        if self.arm == 'D' and self.theory_scope != 'three_spin_contact':
            raise ValueError('New D requires the explicit three-spin protocol; historical D is unchanged')
        if self.arm == 'B' and self.agent_points > self.population-math.ceil(self.population/4):
            raise ValueError('B must leave at least one quarter of the DE population for broad exploration')
        if self.point_budget < self.points_per_round:
            raise ValueError('Point budget must fund at least one complete allocation before calling a provider')
        return self

    @property
    def agent_points(self):
        if self.arm in ('A', 'D'): return 1
        return self.batch_size-math.ceil(self.batch_size/4)

    @property
    def points_per_round(self):
        return self.batch_size if self.arm == 'C' else self.population*(self.generations+1)


class ParameterPoint(Strict):
    label: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,31}$')
    mass_GeV: float = Field(ge=1, le=100000, allow_inf_nan=False)
    splitting_coordinate: float = Field(ge=0, le=1, allow_inf_nan=False)
    selected: tuple[Selection, ...] = Field(min_length=1, max_length=64)


class Weight(Strict):
    key: str = Field(min_length=1, max_length=100)
    value: float = Field(ge=1e-6, le=1000000, allow_inf_nan=False)


class Relationship(Strict):
    hypothesis: str = Field(min_length=1, max_length=600)
    left: str = Field(min_length=1, max_length=100)
    right: str = Field(min_length=1, max_length=100)
    metric: Literal['q', 'reward'] = 'q'
    expected: Literal['greater', 'less']


class JointProposal(Strict):
    round: int = Field(ge=1, le=500)
    memory_hash: str = Field(pattern='^[0-9a-f]{64}$')
    rationale: str = Field(min_length=1, max_length=2500)
    mode: Literal['new', 'weighted', 'revisit'] = 'new'
    revisit_structure: str | None = None
    points: tuple[ParameterPoint, ...] = Field(min_length=1, max_length=750)
    k_weights: tuple[Weight, ...] = Field(default=(), max_length=64)
    structure_weights: tuple[Weight, ...] = Field(default=(), max_length=64)
    relationships: tuple[Relationship, ...] = Field(default=(), max_length=8)


def response_schema():
    schema = JointProposal.model_json_schema()
    def visit(obj):
        if isinstance(obj, dict):
            for key in ('default','minimum','maximum','exclusiveMinimum','minLength','maxLength','minItems','maxItems','pattern','title'):
                obj.pop(key, None)
            if obj.get('type') == 'object':
                obj['required'] = list(obj.get('properties', {}))
            for value in obj.values(): visit(value)
        elif isinstance(obj, list):
            for value in obj: visit(value)
    visit(schema)
    return schema


class LongLegacyProposal(Proposal):
    """New campaign envelope; the historical 20-round parser is unchanged."""
    round: int = Field(ge=1, le=500)


def legacy_context(round_index, inventory, memory, out, contract, metric='q'):
    import copy
    import json
    if not 1 <= round_index <= 500:
        raise ValueError('Outside extended campaign')
    compiler_round = round_index if round_index <= 20 else 1
    try:
        context = make_context('expanded', compiler_round, inventory, memory, out, contract, metric)
        if len(json.dumps(context).encode()) > 295000:
            raise ValueError('Essential context exceeds provider budget')
    except ValueError as exc:
        if str(exc) != 'Essential context exceeds provider budget':
            raise
        # Keep the old prior and physical feedback. Only remove duplicated
        # historical encodings, with provenance; never truncate bin arrays.
        bounded = copy.deepcopy(memory)
        scored = [r for r in bounded if r.get('best')]
        keep = {r['round'] for r in scored[-1:]}
        if scored: keep.add(max(scored,key=lambda r:r['best'][metric])['round'])
        for row in bounded:
            row['selected'] = [{k:s[k] for k in ('tensor_id','degree')} for s in row.get('selected',[])]
            for value in [row.get('best') or {}, *row.get('failures',[])]:
                if 'card' in value and not (value is row.get('best') and row['round'] in keep):
                    card = value.pop('card')
                    value['card_hash'] = digest(card)
                    value['fitted_mass_GeV'] = card.get('mass_GeV')
                    value['fitted_delta_keV'] = card.get('delta_keV')
                # This field duplicates the full latest bin map below.
                if 'fit_feedback_summary' in value:
                    value['fit_feedback_summary_hash'] = digest(value.pop('fit_feedback_summary'))
        while True:
            try:
                context = make_context('expanded', compiler_round, inventory, bounded, out, contract, metric)
                if len(json.dumps(context).encode()) <= 270000: break
            except ValueError as retry:
                if str(retry) != 'Essential context exceeds provider budget': raise
            index = next((i for i,r in enumerate(bounded[:-8]) if r['round'] not in keep),None)
            if index is None: raise ValueError('Essential bounded legacy context exceeds provider budget')
            bounded.pop(index)
        context['memory_hash'] = digest(memory)
        original = {r['round']:r for r in memory}
        for row in context['memory']:
            prior = original[row['round']]
            row['history_artifact'] = dict(path=f'rounds/{row["round"]:04d}.json',hash=digest(prior))
            if row.get('best') and 'card' not in row['best'] and (prior.get('best') or {}).get('card'):
                card = prior['best']['card']
                row['best'].update(card_hash=digest(card),fitted_mass_GeV=card.get('mass_GeV'),
                                   fitted_delta_keV=card.get('delta_keV'))
        context['memory_encoding'] = dict(version='long-legacy-context-1',
            total_rounds=len(memory),returned_rounds=len(bounded),omitted_rounds=len(memory)-len(bounded),
            selected='Tensor ids and polynomial degrees; full coefficients in immutable rounds and points.',
            cards='Repeated historical native cards hashed; fitted mass/splitting retained.',
            full_records='rounds/*.json and points/*.json in this run',
            feedback='Full latest valid per-bin feedback retained; no bin truncation.')
    if round_index <= 20:
        return context
    branch = BRANCHES[(round_index-1) % 3]
    rows = [r for r in inventory if branch in r['pilot_branches']]
    uniform = (round_index-1) % 4 == 0
    rng = np.random.default_rng(int(digest(dict(seed=SEED, arm='expanded', round=round_index))[:16],16))
    context.update(round=round_index)
    context['policy'].update(round=round_index, branch=branch, uniform=uniform,
        forced_support=[r['id'] for r in rows if rng.random()<.5] if uniform else None,
        allowed=[{k:r[k] for k in ('id','tensor','old_name','max_degree')} for r in rows])
    return context


def legacy_materialize(raw, context):
    import json
    p = LongLegacyProposal.model_validate(raw)
    if p.round != context['round'] or p.memory_hash != context['memory_hash']:
        raise ValueError('Stale round/memory')
    if p.round <= 20:
        return materialize(json.dumps(raw), context)
    envelope = p.model_dump(mode='json'); envelope['round'] = 1
    compiler_context = dict(context, round=1, policy=dict(context['policy'], round=1))
    item, _ = materialize(json.dumps(envelope), compiler_context)
    if item is not None:
        name = f'expanded_{p.round:02d}'
        card = json.loads(item.amplitude_json); card['name'] = name
        item = item.model_copy(update=dict(id=name, amplitude_json=json.dumps(card)))
    return item, p


def signature(point):
    return sorted((s.tensor_id, s.degree) for s in point.selected) + [
        ('scalar_t:'+p.id,0) for p in getattr(point,'poles',())]


def structure_id(branch, point, family=None):
    d=dict(branch=branch,support=signature(point))
    if hasattr(point,'poles'):d['family']=family
    return digest(d)


def rng_for(cfg, round_index, purpose):
    # B/C share policy draws when their histories agree; arm is deliberately absent.
    return np.random.default_rng(int(digest([cfg.seed, round_index, purpose])[:16], 16))


def legacy_policy(cfg, round_index, inventory, memory):
    branch = BRANCHES[(round_index-1) % 3]
    allowed = [r for r in inventory if branch in r['pilot_branches']]
    if not allowed: raise ValueError('Empty declared branch inventory')
    history = [r for r in memory if r['branch'] == branch and r.get('points_ref')]
    n, m = len(history), len(allowed)
    rng = rng_for(cfg, round_index, 'structure')
    phase = 'single_coverage' if n < m else 'balanced_cardinality' if n < 2*m else 'adaptive'
    exploration = phase != 'adaptive' or (n-2*m) % 4 == 0
    kw = {str(k): 1. for k in range(1, m+1)}
    sw = {r['id']: 1. for r in allowed}
    for previous_row in history:
        previous=previous_row.get('weights') or {}
        kw.update(previous.get('K', {})); sw.update(previous.get('structures', {}))
    if phase == 'single_coverage': k = 1
    elif phase == 'balanced_cardinality': k = n-m+1
    elif exploration:
        count = sum(r['policy']['phase']=='adaptive' and r['policy']['exploration'] for r in history)
        k = count % m+1
    else:
        w = np.array([kw[str(k)] for k in range(1,m+1)])
        k = int(rng.choice(np.arange(1,m+1), p=w/w.sum()))
    ids = [r['id'] for r in allowed]
    if phase == 'single_coverage': support = [ids[n]]
    else:
        weights = None if exploration else np.array([sw[i] for i in ids])
        support = sorted(rng.choice(ids, k, replace=False,
                         p=None if weights is None else weights/weights.sum()).tolist())
    return dict(branch=branch, phase=phase, exploration=exploration, K=k,
        forced_support=support if exploration else None, suggested_support=support,
        allowed=[{key:r[key] for key in ('id','tensor','old_name','max_degree')} for r in allowed],
        applied_weights=dict(K=kw, structures=sw),
        rule='Systematic singles, balanced K, then >=25% forced uniform exploration; K is coordinate support, not independent physics dimension')


def cardinality_strata(maximum):
    """Explicit stratified prior, not uniform over the power set."""
    return [(name, list(range(lo, min(hi, maximum)+1)))
            for name, lo, hi in [('single',1,1),('small',2,3),('medium',4,8),('large',9,maximum)]
            if lo <= maximum]


def policy(cfg, round_index, inventory, memory):
    if cfg.theory_scope == 'three_spin_contact':
        from .three_spin_policy import policy as three_policy
        return three_policy(cfg, round_index, inventory, memory)
    if cfg.structure_policy == 'legacy_sequential':
        return legacy_policy(cfg, round_index, inventory, memory)
    branch = BRANCHES[(round_index-1) % 3]
    allowed = [r for r in inventory if branch in r['pilot_branches']]
    if not allowed: raise ValueError('Empty declared branch inventory')
    ids = [r['id'] for r in allowed]; m = len(ids)
    strata = cardinality_strata(m); rng = rng_for(cfg, round_index, 'structure')
    startup = round_index <= 24
    exploration = startup or (round_index-25) % 4 == 0
    kw = {str(k):1. for k in range(1,m+1)}; sw = {i:1. for i in ids}
    for row in memory:
        if row.get('branch') != branch: continue
        weights = row.get('weights') or {}
        kw.update({k:v for k,v in weights.get('K',{}).items() if k in kw})
        sw.update({k:v for k,v in weights.get('structures',{}).items() if k in sw})
    if exploration:
        slot = (round_index-1)//3 if startup else (round_index-25)//4
        stratum, choices = strata[slot % len(strata)]
        k = int(rng.choice(choices)); support = sorted(rng.choice(ids,k,replace=False).tolist())
    else:
        # Start with equal stratum mass. Learned K weights modify it, but never
        # affect the forced 25% channel or remove a structure from the grammar.
        prior = {k:1/len(choices) for _,choices in strata for k in choices}
        weights = np.array([kw[str(k)]*prior[k] for k in range(1,m+1)])
        k = int(rng.choice(np.arange(1,m+1),p=weights/weights.sum()))
        stratum = next(name for name,choices in strata if k in choices)
        weights = np.array([sw[i] for i in ids])
        support = sorted(rng.choice(ids,k,replace=False,p=weights/weights.sum()).tolist())
    return dict(branch=branch,phase='interleaved_startup' if startup else 'adaptive',
        exploration=exploration,K=k,stratum=stratum,policy_version='interleaved-v1',
        forced_support=support if exploration else None,suggested_support=support,
        allowed=[{key:r[key] for key in ('id','tensor','old_name','max_degree')} for r in allowed],
        applied_weights=dict(K=kw,structures=sw),
        sampling_measure='Uniform K within scheduled stratum, uniform subset conditional on K in forced slots; adaptive suggestions use bounded weights.',
        minimum_adaptive_exploration_fraction=.25,startup_slots=24,
        rule='Interleaved K strata from the start; after slot 24 every fourth proposal is forced exploration. Invalid attempts consume their slot. No single-term elimination of combinations.')


def weight_update(proposal, allowed):
    permitted = {'K': {str(k) for k in range(1,len(allowed)+1)}, 'structures': {r['id'] for r in allowed}}
    out = {}
    for name, rows in (('K',proposal.k_weights),('structures',proposal.structure_weights)):
        keys = [r.key for r in rows]
        if len(keys)!=len(set(keys)) or not set(keys)<=permitted[name]:
            raise ValueError('Invalid or duplicate sampling weight key')
        out[name] = {r.key:r.value for r in rows}
    return out


def to_item(point, context, candidate_id, rationale):
    if context.get('theory_scope') == 'three_spin_contact':
        from .three_spin_policy import materialize_point
        return materialize_point(point, context, candidate_id, rationale)
    # Reuse the production construction/bounds checks, without modifying the
    # historical 20-round Proposal schema. Round 1 here is only a compiler envelope.
    p = dict(round=1, memory_hash=context['memory_hash'], rationale=rationale,
             **point.model_dump(exclude={'label'}, mode='json'))
    p['selected'] = sorted(p['selected'], key=lambda s:s['tensor_id'])
    c = dict(round=1, memory_hash=context['memory_hash'], policy=dict(
        arm='expanded', round=1, allowed=context['policy']['allowed'],
        branch=context['policy']['branch'], forced_support=context['policy']['forced_support']))
    import json
    item, _ = materialize(json.dumps(p), c)
    return item.model_copy(update={'id':candidate_id})


def validate_proposal(raw, context, cfg, history_structures):
    if cfg.theory_scope == 'three_spin_contact':
        from .three_spin_policy import proposal_class
        p = proposal_class(cfg.pole_search).model_validate(raw)
    else: p = JointProposal.model_validate(raw)
    if p.round!=context['round'] or p.memory_hash!=context['memory_hash']:
        raise ValueError('Stale round or memory hash')
    flexible=context['policy'].get('novelty') is not None
    strict=context.get('explicit_agent_point_requirement')
    direct_c = cfg.structure_policy=='agent_structure_c_v1'
    if direct_c and strict != 750:
        raise ValueError('C agent structure requires the strict 750 point contract')
    if strict is not None and (type(strict) is not int or strict!=cfg.agent_points or cfg.arm!='C' or not (flexible or direct_c)):
        raise ValueError('Invalid explicit agent point requirement')
    if not (1<=len(p.points)<=cfg.agent_points if flexible and strict is None else len(p.points)==cfg.agent_points):
        raise ValueError(f'Exactly {cfg.agent_points} agent points are required')
    labels = [point.label for point in p.points]
    if len(labels)!=len(set(labels)) or any(l.startswith('explore_') for l in labels):
        raise ValueError('Duplicate or reserved point label')
    if any(signature(point)!=signature(p.points[0]) for point in p.points):
        raise ValueError('A batch uses one structure and degree pattern; vary its parameters')
    if len({digest(point.model_dump(exclude={'label'})) for point in p.points})!=len(p.points):
        raise ValueError('Duplicate agent parameter points in batch')
    sid = structure_id(context['policy']['branch'], p.points[0],context['policy'].get('family'))
    if flexible:
        from .novel_theory import validate_selection
        validate_selection(p,context)
        if not context['policy']['novelty']['global_exhausted'] and sid in history_structures:
            raise ValueError('Evaluated structure cannot be revisited while unseen theories remain')
    if p.mode=='revisit' and (p.revisit_structure!=sid or sid not in history_structures):
        raise ValueError('Revisit must identify a structure already evaluated in this arm')
    if p.mode!='revisit' and p.revisit_structure is not None:
        raise ValueError('Only revisit mode can name a parent structure')
    if p.mode=='weighted' and sorted(s.tensor_id for s in p.points[0].selected)!=sorted(context['policy']['suggested_support']):
        raise ValueError('Weighted mode must use the coordinator weighted support draw')
    if cfg.pole_search and p.mode=='weighted':
        from .three_spin_poles import interaction_class
        if interaction_class(p.points[0])!=context['policy']['suggested_interaction_class']:
            raise ValueError('Weighted mode must use the suggested C/P/CP class')
    weights = weight_update(p, context['policy']['allowed'])
    items = [to_item(point,context,f'joint_{cfg.arm}_{p.round}',p.rationale) for point in p.points]
    return p, items, weights


def joint_base_context(cfg, round_index, inventory, memory, out, contract):
    if cfg.theory_scope == 'three_spin_contact':
        from .three_spin_policy import base_context
        return base_context(cfg, round_index, inventory, memory, out, contract)
    base = make_context('expanded',1,inventory,[],out,contract,cfg.search_metric)
    base.update(version=VERSION, arm=cfg.arm, round=round_index, memory_hash=digest(memory),
        policy=policy(cfg,round_index,inventory,memory), memory_scope='This arm/run only; no historical winners',
        optimizer=dict(method='DE' if cfg.arm=='B' else 'agent_direct',
                       point_budget=cfg.point_budget, agent_batch=cfg.agent_points,
                       total_batch=cfg.batch_size, de_points=cfg.points_per_round if cfg.arm=='B' else 0),
        response_instructions='Return one joint JSON proposal. All points share one support/degree pattern; use signed numeric coefficients. '
            'A forced support is mandatory. Otherwise choose new, weighted or revisit mode. '
            'Each point label is unique. Relationships predict an ordering BEFORE measurement; '
            'use batch:<label> or history:<point_id> references. They are local hypotheses, not physical laws. '
            'Optional weights affect future suggestions only; forced exploration remains uniform. '
            'Missing responses and numerical failures are not evidence against physical structures. '
            'Single-term scores do not predict combination scores: interference and refitting can change rankings. '
            'For multi-term batches, include a base point, a point zeroing one block, and a point reversing that block sign when useful; keep mass, splitting and other blocks fixed. '
            'Retain the common declared support even for zero blocks. These probes consume ordinary batch points; never request extra evaluations. '
            'Coefficients remain in the original box; overall signal strength and backgrounds remain profiled.')
    base['combination_probe_protocol']=dict(
        optional=True,minimum_points_for_three_point_probe=3,
        recipe=['base','zero all p/n coefficients of one block','reverse all p/n coefficients of the same block'],
        fixed=['mass_GeV','splitting_coordinate','all other block coefficients'],
        count='Within the existing agent batch, never additional calls or points',
        interpretation='Local profiled q differences, not an isolated interference measurement or significance; unavailable scores are inconclusive.')
    base['grammar']['instructions']='Follow response_instructions and the joint schema; no legacy single-point DE envelope.'
    return base

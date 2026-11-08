"""Finite paired contact search policy; no historical proposals or rankings.

The independent matching inventory admits construction coordinates, never a
blanket physical pass. Every DE point still runs the existing hard gates.
"""
import json
import math
from pathlib import Path
import numpy as np
from pydantic import Field

from .schemas import Strict, Halo, digest
from .agent_providers import strict_json
from .amplitude_agent import immutable
from .bootstrap_adapter import REGISTERED, from_native as old_bridge
from .contact_adapter import from_native as new_bridge
from .contact_onshell import regular_remainders
from .local_contact_space import tensor_id
from .f_matching import term
from .f_grammar import FCandidate, FBlock, Expression
from .splitting_domain import endothermic_limit_keV
from .unified_schema import UnifiedCandidate, UnifiedConfig, Coordinate
from .unified_agent import compact, failure_memory
from .fit_feedback import latest_feedback
from .search_objective import value as score_value, specification

VERSION='paired-claude-contact-1'
SEED=2026102319
DATA='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e'
BG='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d'
ARMS=('old9','expanded')
BRANCHES=('elastic','endo','exo')


def config(arm, *, mock=False):
    if arm not in ARMS:raise ValueError('Unknown comparison arm')
    return UnifiedConfig(analysis_id='contact_compare_'+arm,seed=SEED,max_rounds=20,
        de_population=5 if mock else 25,de_generations=1 if mock else 19,
        de_workers=1 if mock else 8,de_updating='deferred',
        max_de_calls=10000,max_physics_calls=10002,max_profile_calls=70003,
        max_total_reserved_evaluations=350015000,max_polynomial_degree=1,
        search_policy='off',family_reflection='off')


class Selection(Strict):
    tensor_id: str
    degree: int = Field(ge=0,le=1)
    proton0: float = Field(ge=-4,le=4,allow_inf_nan=False)
    proton1: float = Field(ge=-4,le=4,allow_inf_nan=False)
    neutron0: float = Field(ge=-4,le=4,allow_inf_nan=False)
    neutron1: float = Field(ge=-4,le=4,allow_inf_nan=False)


class Proposal(Strict):
    round: int = Field(ge=1,le=20)
    memory_hash: str = Field(pattern='^[0-9a-f]{64}$')
    rationale: str = Field(min_length=1,max_length=2500)
    mass_GeV: float = Field(ge=1,le=100000,allow_inf_nan=False)
    splitting_coordinate: float = Field(ge=0,le=1,allow_inf_nan=False)
    selected: tuple[Selection,...] = Field(min_length=0,max_length=48)


def response_schema():
    schema=Proposal.model_json_schema()
    def visit(x):
        if isinstance(x,dict):
            # Bounds enforced locally; not all JSON Schema keywords are
            # supported by the provider's constrained decoder.
            for k in ('default','minimum','maximum','minLength','maxLength','minItems','maxItems','pattern','title'):
                x.pop(k,None)
            if x.get('type')=='object':x['required']=list(x.get('properties',{}))
            for value in x.values():visit(value)
        elif isinstance(x,list):
            for value in x:visit(value)
    visit(schema);return schema


def load_inventory(path,source_hash):
    path=Path(path);summary=json.loads((path/'summary.json').read_text())
    if summary['status']!='passed' or summary['protocol']['source_hash']!=source_hash:
        raise ValueError('Matching certificate missing or for different source')
    rows=json.loads((path/'matching_inventory.json').read_text())
    catalog=dict(regular_remainders())
    if {r['id'] for r in rows}!=set(catalog):raise ValueError('Changed inventory tensor set')
    for r in rows:
        if r['tensor']!=catalog[r['id']].model_dump(mode='json'):raise ValueError('Changed inventory tensor')
        r['max_degree']=(2-len(catalog[r['id']].momenta))//2
    old={tensor_id(term(n)) for n in REGISTERED}
    if not all(old<={r['id'] for r in rows if b in r['pilot_branches']} for b in BRANCHES):
        raise ValueError('Old nine must remain available in every branch')
    return rows


def draw(arm,round_index,inventory):
    if arm not in ARMS or not 1<=round_index<=20:raise ValueError('Outside paired plan')
    branch=BRANCHES[(round_index-1)%3]
    rows=[r for r in inventory if branch in r['pilot_branches'] and (arm=='expanded' or r['old_name'] in REGISTERED)]
    # Exploration support is coordinator-drawn. No preference for familiar
    # names, no cap on support, no redrawing a null amplitude.
    uniform=(round_index-1)%4==0
    rng=np.random.default_rng(int(digest(dict(seed=SEED,arm=arm,round=round_index))[:16],16))
    forced=[r['id'] for r in rows if rng.random()<.5] if uniform else None
    return dict(arm=arm,round=round_index,branch=branch,uniform=uniform,
        forced_support=forced,allowed=[dict(id=r['id'],tensor=r['tensor'],old_name=r['old_name'],
            max_degree=r['max_degree']) for r in rows],
        active_count_cap=None,uniform_rule='independent Bernoulli(1/2); no null resampling',
        selected_support_does_not_certify_nuclear_validity=True)


def make_context(arm,round_index,inventory,memory,out,contract,metric='q'):
    policy=draw(arm,round_index,inventory)
    view=[]
    # All rounds remain visible; full cards for current best and latest scored.
    scored=[i for i,r in enumerate(memory) if score_value(r.get('best'),metric) is not None]
    keep=set(scored[-1:])
    if scored:keep.add(max(scored,key=lambda i:memory[i]['best'][metric]))
    for i,row in enumerate(memory):
        r={k:row[k] for k in ('round','candidate_id','family','selected','branch','evaluations','outcome_counts','validation_error','provider_failure') if k in row}
        if row.get('best'):
            r['best']=compact(row['best'])
            if i not in keep:
                card=r['best'].pop('card',None)
                r['best']['card_hash']=digest(card)
        r['failures']=failure_memory(row.get('failures',[]),limit=3)
        view.append(r)
    context=dict(version=VERSION,round=round_index,memory_hash=digest(memory),memory=view,
        memory_scope='Only this arm, this campaign; no historical winners. Full immutable rounds on disk.',
        policy=policy,contract=contract,search_objective=specification(metric),
        grammar=dict(formula='M_N=1e-8 GeV^-2 sum_alpha [c_alpha0^N+c_alpha1^N x] C_alpha, x=-t/(0.25 GeV)^2',
            covariants='C_alpha = fully contracted (ubar_chi Gamma_left u_chi)(ubar_N Gamma_right u_N) times momenta/ref^n; P=i gamma5, T=sigma; each q carries i; metric +---; k=p1+p3, l=p2+p4, q=p1-p3.',
            dimension='[C_alpha]=2, [M]=0; each explicit momentum divided by ref; n_mom+2 degree<=2 (d_op<=8).',
            scope='Real Dirac, minimal elastic or paired off-diagonal transition. No assumed P/CP; inverse-channel Hermiticity and finite-energy unitarity checked.',
            contact_only='This paired ablation isolates the local expansion. Previously validated pole/cut framework remains available elsewhere; not searched in either arm here.',
            redundancy='48 regular construction coordinates are NOT an independent basis or complete minimal SCT quotient.',
            coefficients='Every selected tensor gets independent proton/neutron c0; c1 only if degree=1. degree=0 requires both c1=0. Zero coefficients allowed, but identically zero signal gets no reward.',
            degrees='A tensor with explicit momenta permits degree=0 only. No arbitrary extra functions or poles.',
            mass='1..100000 GeV, DE in log10(m). Outgoing mass=m+delta*1e-6 GeV.',
            splitting='Elastic: splitting_coordinate=0. Endo: coordinate f in (0,1], delta=f times exact fixed-halo Xe endothermic ceiling (at most 1000 keV). Exo: coordinate f in (0,1], delta=-sinh(f*asinh(200000)) keV.',
            halo='rho=0.3 GeV/cm^3; Maxwellian v0=220, vesc=544, vEarth=232 km/s. Local incoming mass fraction=1 is conditional; no relic/lifetime prediction.',
            normalization='Overall positive signal normalization is profiled under the unchanged finite-domain unitarity ceiling. Native reference coefficient is not a measured coupling.',
            experiment='Full frozen LZ two-dimensional conditional approximate recast, including measured EC/neutron/atmospheric auxiliary constraints. The rare high-recoil event motivates the search but ALL fitted bins/background constraints enter.',
            kinematics='NR nuclear scattering: vmin(E)=abs(mA*E/mu+delta)/sqrt(2*mA*E). Endothermic thresholds select high halo speeds; exothermic splittings release internal mass energy. Large nuclear recoil does not imply relativistic incident DM.',
            objective=specification(metric)['instruction']+' Failures cannot score. Neither metric is a significance or proof of global optimum.',
            instructions='If forced_support is a list, use exactly that list. Otherwise choose any nonempty allowed subset. Initial parameters seed 500-point DE; DE also profiles background through evaluator. Learn from failures and full bin maps; do not weaken any gate.'),
        fit_diagnostics=latest_feedback(memory,out,metric) if memory else None,
        optimizer=dict(max_points=500,population=25,generations=19,polish=False,
                       note='Identical upper budgets; actual counts and early convergence recorded. Coordinates/dimensions differ between selected structures.'),
        global_pvalue=None)
    from .response_capability import capability_queue,FEEDBACK_RULE
    context['capability_gaps']=capability_queue(memory)
    context['capability_feedback_rule']=FEEDBACK_RULE
    # Compact using explicit omissions, never silently truncate bin maps.
    if len(json.dumps(context,separators=(',',':')).encode())>300000:
        for row in view:
            if row.get('best') and 'card' in row['best']:
                row['best']['card_hash']=digest(row['best'].pop('card'))
        context['memory_cards_omitted_for_byte_budget']=True
    if len(json.dumps(context,separators=(',',':')).encode())>300000:raise ValueError('Essential context exceeds provider budget')
    return context


def materialize(text,context):
    p=Proposal.model_validate(strict_json(text));policy=context['policy']
    if p.round!=context['round'] or p.memory_hash!=context['memory_hash']:raise ValueError('Stale round/memory')
    ids=[s.tensor_id for s in p.selected];available={r['id']:r for r in policy['allowed']}
    if len(ids)!=len(set(ids)) or not set(ids)<=set(available):raise ValueError('Duplicate or unregistered tensors')
    forced=policy['forced_support']
    if forced is not None and set(ids)!=set(forced):raise ValueError('Uniform exploration support may not be changed')
    if not ids and forced!=[]:raise ValueError('Choose at least one tensor')
    blocks=[];coords=[Coordinate(path='mass_GeV',lower=1,upper=100000,scale='log10')]
    for j,s in enumerate(p.selected):
        if s.degree>available[s.tensor_id]['max_degree']:raise ValueError('Derivative truncation exceeded')
        if not s.degree and (s.proton1 or s.neutron1):raise ValueError('Degree-zero tensor has nonzero slope')
        expressions={}
        for n in ('proton','neutron'):
            c0=Expression(op='constant',value=getattr(s,n+'0'))
            if s.degree:
                c1=Expression(op='constant',value=getattr(s,n+'1'))
                expressions[n]=Expression(op='add',args=(c0,Expression(op='multiply',args=(c1,Expression(op='x')))))
                suffixes=('args.0.value','args.1.args.0.value')
            else:expressions[n]=c0;suffixes=('value',)
            coords.extend(Coordinate(path=f'blocks.{j}.{n}.{suffix}',lower=-4,upper=4) for suffix in suffixes)
        blocks.append(FBlock(contact=available[s.tensor_id]['tensor'],**expressions))
    branch=policy['branch'];fraction=p.splitting_coordinate
    if branch=='elastic':
        if fraction!=0:raise ValueError('Elastic splitting coordinate must be zero')
        delta=0.
    else:
        if fraction==0:raise ValueError('Nonzero branch requires nonzero splitting')
        delta=fraction*endothermic_limit_keV(p.mass_GeV,Halo()) if branch=='endo' else (-200000. if fraction==1 else -math.sinh(fraction*math.asinh(200000.)))
        coords.append(Coordinate(path='delta_keV',lower=0 if branch=='endo' else -200000,
            upper=1000 if branch=='endo' else 0,scale='endo_fraction' if branch=='endo' else 'asinh'))
    if not ids:return None,p
    name=f'{policy["arm"]}_{p.round:02d}'
    card=FCandidate(name=name,mass_GeV=p.mass_GeV,delta_keV=delta,reference_GeV=.25,
        coefficient_GeV_minus2=1e-8,blocks=tuple(blocks),max_degree=1)
    (old_bridge if policy['arm']=='old9' else new_bridge)(card)
    return UnifiedCandidate(id=name,family='fermion',amplitude_json=card.model_dump_json(),
        coordinates=tuple(coords),rationale=p.rationale),p


def mock_response(context):
    """Deterministic test transport; no learned reasoning or live API."""
    pol=context['policy'];allowed=pol['allowed'];by_id={r['id']:r for r in allowed}
    ids=pol['forced_support']
    if ids is None:ids=[allowed[(pol['round']-1)%len(allowed)]['id']]
    rng=np.random.default_rng(SEED+pol['round'])
    selected=[]
    for key in ids:
        degree=by_id[key]['max_degree']
        selected.append(dict(tensor_id=key,degree=degree,proton0=float(rng.uniform(-4,4)),
            neutron0=float(rng.uniform(-4,4)),proton1=.2 if degree else 0.,neutron1=-.1 if degree else 0.))
    p=dict(round=context['round'],memory_hash=context['memory_hash'],rationale='Offline deterministic mock for transport and resume only',
        mass_GeV=1000.,splitting_coordinate=0. if pol['branch']=='elastic' else .6,selected=selected)
    return dict(text=json.dumps(p),transport_attempted=False,response_received=True,mock=True)


def save(path,value):
    # immutable compares JSON-normalized tuples/lists consistently on resume.
    immutable(Path(path),json.loads(json.dumps(value,allow_nan=False)))

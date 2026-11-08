"""Indexed F-vector sampling, with an explicit finite probability measure.

The coordinator draws the proposal. A provider cannot replace the draw by a
favorite named interaction. Selected-metric adaptation is statistical policy state,
not LLM training, a completeness proof, or experimental validation.
"""
from .search_objective import value as score_value
import json
import math
from collections import Counter
import numpy as np
from pydantic import Field
from .schemas import Strict, Halo, digest

VERSION = 'f16-uniform-adaptive-1'


class F16PolicyConfig(Strict):
    warmup_rounds: int = Field(default=32, ge=4, le=500)
    learning_scale: float = Field(default=32., gt=0)
    reward_temperature: float = Field(default=2., gt=0, description='Softmax temperature for search_metric; legacy field name retained')
    coefficient_bound: float = Field(default=4., gt=0, le=100.)
    reference_GeV: float = Field(default=.25, gt=0)


def _training_rows(memory,metric='q'):
    rows=[]
    for row in memory:
        audit=row.get('search_audit',{});best=row.get('best') or {}
        score=score_value(best,metric)
        if (audit.get('version')==VERSION and audit.get('admitted') and
                score is not None and best.get('card')):
            rows.append(row)
    return rows


def distribution(memory, config):
    """Full-history selected-metric weights; no unsupported/numerical sentinel scores."""
    rows=_training_rows(memory,config.search_metric);n=len(rows);options=config.f16_policy
    degree=config.max_polynomial_degree
    uniform=np.full(degree+1,1/(degree+1))
    if not rows:
        return dict(scored_training_rows=0,learning_fraction=0.,activation=[.5]*16,
                    degree=[[uniform.tolist(),uniform.tolist()] for _ in range(16)]),rows,np.array([])
    rewards=np.array([r['best'][config.search_metric] for r in rows])
    weights=np.exp((rewards-rewards.max())/options.reward_temperature);weights/=weights.sum()
    alpha=n/(n+options.learning_scale)
    masks=np.array([r['search_audit']['mask'] for r in rows],float)
    activation=((1-alpha)*.5+alpha*(weights@masks)).tolist()
    probabilities=[]
    for a in range(16):
        pair=[]
        for ni in range(2):
            hist=np.zeros(degree+1)
            for r,w in zip(rows,weights):
                d=r['search_audit']['degrees'][a][ni]
                if d is not None:hist[d]+=w
            p=(1-alpha)*uniform+alpha*hist/hist.sum() if hist.sum() else uniform
            pair.append(p.tolist())
        probabilities.append(pair)
    return dict(scored_training_rows=n,learning_fraction=alpha,activation=activation,degree=probabilities),rows,weights


def _mask(rng, probabilities):
    # Do not condition on nonempty, cap support, or resample failed structures.
    return (rng.random(16)<np.asarray(probabilities)).tolist()


def select_context(memory, round_index, config):
    from .splitting_domain import endothermic_limit_keV, DELTA_MIN_KEV
    state,rows,weights=distribution(memory,config)
    o=config.f16_policy;degree=config.max_polynomial_degree
    warmup=round_index<=o.warmup_rounds
    quota=not warmup and (round_index-o.warmup_rounds-1)%4==0
    uniform=warmup or quota or not rows
    phase='warmup_uniform' if warmup else 'quota_uniform' if quota else 'fallback_uniform' if not rows else config.search_metric+'_adaptive'
    seed=int(digest(dict(version=VERSION,seed=config.seed,round=round_index))[:16],16)
    rng=np.random.default_rng(seed)
    p=[.5]*16 if uniform else state['activation']
    mask=_mask(rng,p);functions=[];degrees=[]
    for a,active in enumerate(mask):
        f={};ds=[]
        for ni,nucleon in enumerate(('proton','neutron')):
            if not active:f[nucleon]=[];ds.append(None);continue
            probs=np.full(degree+1,1/(degree+1)) if uniform else np.array(state['degree'][a][ni])
            d=int(rng.choice(degree+1,p=probs));ds.append(d)
            coeff=rng.uniform(-o.coefficient_bound,o.coefficient_bound,d+1)
            # Optional fitted-shape inheritance has a finite, nonzero width.
            # Only adaptive slots use it; uniform slots are completely reset.
            if not uniform and rng.random()<state['learning_fraction']:
                donors=[];ws=[]
                for row,w in zip(rows,weights):
                    if row['search_audit']['degrees'][a][ni]!=d:continue
                    blocks=row['best']['card']['blocks']
                    b=next((b for b in blocks if b.get('direction')==a),None)
                    if b is not None:donors.append(b[nucleon]);ws.append(w)
                if donors and sum(ws)>0:
                    from .f_grammar import Expression
                    donor=donors[int(rng.choice(len(donors),p=np.array(ws)/sum(ws)))]
                    poly=Expression.model_validate(donor).polynomial()
                    for j in range(d+1):
                        # Bounded rejection, with uniform fallback rather than
                        # clipping and creating endpoint probability atoms.
                        for _ in range(64):
                            v=rng.normal(poly.get((j,0),0.),.2*o.coefficient_bound)
                            if abs(v)<=o.coefficient_bound:coeff[j]=v;break
            f[nucleon]=coeff.tolist()
        functions.append(f);degrees.append(ds)
    mass=10**rng.uniform(0,5);branch=('elastic','endo','exo')[int(rng.integers(3))]
    delta=0.
    if branch=='endo':delta=float(rng.uniform(np.finfo(float).eps,1)*endothermic_limit_keV(mass,Halo()))
    elif branch=='exo':delta=-float(math.sinh(rng.uniform(np.finfo(float).eps,math.asinh(-DELTA_MIN_KEV))))
    draw=dict(mask=mask,degrees=degrees,functions=functions,mass_GeV=mass,delta_keV=delta,
              branch=branch,reference_GeV=o.reference_GeV,coefficient_bound=o.coefficient_bound,
              max_degree=degree,round=round_index)
    return dict(version=VERSION,search_metric=config.search_metric,mode='explore' if uniform else 'exploit',phase=phase,uniform=uniform,
        seed=seed,draw=draw,draw_hash=digest(draw),learning=state,
        actual_activation_probability=p,
        instructions=[
            'Return use_policy_candidate=true, candidates=[], family_candidates=[]; copy round and memory_hash. Explain feedback in strategy. The coordinator compiles the recorded draw, so no large AST must be copied.',
            'Do not replace indexed directions by named contacts, change the mask, freeze coefficients, or substitute a favorite structure. This policy has no K limit.',
            'Uniform means independent Bernoulli(1/2) directions, independent uniform polynomial degrees 0..run max and real coefficients in the recorded box; not a uniform measure on all functions.',
            'Objective-metric adaptation uses this run only. Unsupported/numerical failures are diagnostic, not negative physics rewards. All-zero masks are explicit null proposals.',
            'This finite policy samples real t-polynomial generic-chart coefficients, not all local contacts/poles/cuts. General nuclear scoring and UV completion are not implied.',
            'Agent interpretation remains in strategy/memory; empirical proposal adaptation is not model-weight training.'])


def materialize(policy):
    from .f_grammar import Expression, FBlock, FCandidate
    from .unified_schema import UnifiedCandidate, Coordinate
    d=policy['draw']
    if policy['version']!=VERSION or digest(d)!=policy['draw_hash']:raise ValueError('Corrupted F16 draw')
    coords=[];blocks=[]
    def polynomial(coeff,path):
        # Horner form is an exact finite polynomial AST, not a fit. All leaves
        # stay free even if a sampled/fitted coefficient happens to be zero.
        e=Expression(op='constant',value=coeff[-1])
        for v in reversed(coeff[:-1]):
            e=Expression(op='add',args=(Expression(op='constant',value=v),
                 Expression(op='multiply',args=(Expression(op='x'),e))))
        def leaves(expr,loc):
            if expr.op=='constant':coords.append(Coordinate(path=loc+'.value',lower=-d['coefficient_bound'],upper=d['coefficient_bound']))
            for i,child in enumerate(expr.args):leaves(child,loc+'.args.'+str(i))
        leaves(e,path);return e
    for a,on in enumerate(d['mask']):
        if not on:continue
        index=len(blocks);f=d['functions'][a]
        blocks.append(FBlock(direction=a,**{n:polynomial(f[n],f'blocks.{index}.{n}') for n in ('proton','neutron')}))
    if not blocks:
        zero=Expression(op='constant',value=0.)
        blocks=[FBlock(direction=0,proton=zero,neutron=zero)]
    else:
        coords.insert(0,Coordinate(path='mass_GeV',lower=1.,upper=100000.,scale='log10'))
        if d['branch']!='elastic':
            coords.insert(1,Coordinate(path='delta_keV',lower=0. if d['branch']=='endo' else -200000.,
                upper=1000. if d['branch']=='endo' else 0.,scale='endo_fraction' if d['branch']=='endo' else 'asinh'))
    card=FCandidate(name=f'f16_r{d["round"]}',mass_GeV=d['mass_GeV'],delta_keV=d['delta_keV'],
                    reference_GeV=d['reference_GeV'],max_degree=d['max_degree'],blocks=tuple(blocks))
    return UnifiedCandidate(id=card.name,family='fermion',amplitude_json=card.model_dump_json(exclude_defaults=True),
        rationale='Coordinator F16 draw '+policy['draw_hash']+'; '+policy['phase']+'; all active real coefficients optimized.',
        coordinates=tuple(coords))


def check_candidate(item, policy, memory=None):
    expected=materialize(policy)
    if item.identity!=expected.identity or item.id!=expected.id:
        raise ValueError('F16 proposal must preserve the coordinator draw and every DE coordinate')
    d=policy['draw']
    return dict(version=VERSION,mode=policy['mode'],phase=policy['phase'],uniform=policy['uniform'],
        admitted=True,mask=d['mask'],degrees=d['degrees'],draw_hash=policy['draw_hash'],
        learning_fraction=policy['learning']['learning_fraction'],
        active_direction_count=sum(d['mask']),free_parameter_count=len(item.coordinates),
        all_zero=not any(d['mask']))


def null_result(item, config):
    from .optimization_feedback import summarize
    solver=dict(success=False,generations=0,evaluations=0,message='Exact all-zero F mask: null control; no signal optimization')
    feedback=summarize(item,[],None,config,solver)
    feedback['optimizer_status']='not_run_null_control'
    return dict(candidate_id=item.id,proposal=item.model_dump(mode='json'),evaluations=0,scored=0,
        best=None,best_coordinates=None,DE_converged=False,global_optimum_certified=False,
        optimization_feedback=feedback,outcome_counts={'null_proposal':1},failures=[],point_hashes=[],
        visited_parameter_cells=[],null_control=True)


def report(memory):
    rows=[r['search_audit'] for r in memory if r.get('search_audit',{}).get('version')==VERSION]
    admitted=[r for r in rows if r.get('admitted')]
    counts=[sum(r['mask'][a] for r in admitted) for a in range(16)]
    return dict(version=VERSION,attempts=len(rows),admitted=len(admitted),
        uniform_attempts=sum(r['uniform'] for r in rows),phases=dict(Counter(r['phase'] for r in rows)),
        active_direction_counts=counts,all_zero_proposals=sum(r['all_zero'] for r in admitted),
        scored_training_rows=len(_training_rows(memory)),
        definition='Quota counts recorded proposal attempts, not successful fits. No resampling on failures; labels refer to coordinate directions, not physical evidence.')

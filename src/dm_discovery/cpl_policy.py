"""Finite three-spin C/P/L proposal measure, not an exhaustive theory space.

All random choices precede construction. Unsupported draws are retained rather
than redrawn. Registered scalar-pair loops include their tree pole. Indexed
contact masks have no K cap; exchange residues are sewn, never independently
invented. The coordinator is empirical adaptation, not an LLM-trained policy.
"""
from .search_objective import value as score_value
import json
import math
from collections import Counter
import numpy as np
from pydantic import Field, model_validator
from .schemas import Strict, Halo, digest
from .f16_policy import null_result

VERSION = 'three-spin-cpl-1'
FAMILIES = ('scalar', 'fermion', 'vector')
COUNTS = {'scalar':4, 'fermion':16, 'vector':36}
SECTORS = ('C', 'P', 'L', 'CP', 'CL', 'PL', 'CPL')
# Exact support of currently registered scalar three-point products, in the
# declared chart, including the constant Hermitian change for the vector.
EXCHANGE_DIRECTIONS = {'scalar':(0,1), 'fermion':(0,1,4,5), 'vector':(16,17)}


class CPLPolicyConfig(Strict):
    warmup_rounds: int = Field(default=32,ge=4,le=500)
    learning_scale: float = Field(default=32.,gt=0)
    reward_temperature: float = Field(default=2.,gt=0, description='Softmax temperature for search_metric; legacy field name retained')
    coefficient_bound: float = Field(default=4.,gt=0,le=100.)
    reference_GeV: float = Field(default=.25,gt=0)
    max_monomials: int = Field(default=6,ge=1,le=12)
    max_exchanges: int = Field(default=4,ge=1,le=8)
    mediator_min_GeV: float = Field(default=.01,gt=0)
    mediator_max_GeV: float = Field(default=1000.,gt=0)
    loop_mass_min_GeV: float = Field(default=.01,gt=0)
    loop_mass_max_GeV: float = Field(default=1000.,gt=0)
    fermion_vertex_bound: float = Field(default=.001,gt=0,le=1.)
    kappa_max_GeV: float = Field(default=10.,gt=0)
    @model_validator(mode='after')
    def intervals(self):
        if self.mediator_min_GeV>=self.mediator_max_GeV or self.loop_mass_min_GeV>=self.loop_mass_max_GeV:
            raise ValueError('Nonempty positive mass intervals required')
        return self


class UnsupportedConstruction(ValueError):
    def __init__(self,code,reason):
        self.code=code;self.status='unsupported_physics'
        super().__init__(reason)


def _training_rows(memory,metric='q'):
    return [r for r in memory if r.get('search_audit',{}).get('version')==VERSION
            and r['search_audit'].get('admitted') and r.get('best')
            and score_value(r['best'],metric) is not None]


def _probabilities(rows,weights,key,choices,alpha):
    hist=np.zeros(len(choices))
    for r,w in zip(rows,weights):
        value=r['search_audit'].get(key)
        if value in choices:hist[choices.index(value)]+=w
    base=np.full(len(choices),1/len(choices))
    return ((1-alpha)*base+alpha*hist/hist.sum()).tolist() if hist.sum() else base.tolist()


def distribution(memory,config):
    rows=_training_rows(memory,config.search_metric);o=config.cpl_policy
    rewards=np.array([r['best'][config.search_metric] for r in rows])
    w=np.exp((rewards-rewards.max())/o.reward_temperature) if len(rows) else np.array([])
    if len(w):w/=sum(w)
    alpha=len(rows)/(len(rows)+o.learning_scale)
    activation={}
    for f,n in COUNTS.items():
        select=[(r,z) for r,z in zip(rows,w) if r['search_audit']['family']==f]
        total=sum(z for _,z in select)
        mean=sum((z*np.array(r['search_audit']['mask'],float) for r,z in select),np.zeros(n))
        activation[f]=((1-alpha)*.5+alpha*mean/total).tolist() if total else [.5]*n
    return dict(scored_training_rows=len(rows),learning_fraction=alpha,activation=activation,
        family=_probabilities(rows,w,'family',FAMILIES,alpha),
        sectors=_probabilities(rows,w,'sectors',SECTORS,alpha),
        variables=_probabilities(rows,w,'variables',('t','st'),alpha),
        branch=_probabilities(rows,w,'branch',('elastic','endo','exo'),alpha))


def _mask(rng,p):
    return (rng.random(len(p))<np.array(p)).tolist()


def _degree_limit(f,a,config):
    if f=='fermion':return config.max_polynomial_degree
    if f=='scalar':base=(5,5,6,6)[a]
    else:
        from .vector_chart import dimension
        base=dimension(a)
    return min(config.max_polynomial_degree,(12-base)//2)


def select_context(memory,round_index,config):
    from .splitting_domain import endothermic_limit_keV,DELTA_MIN_KEV
    state=distribution(memory,config);o=config.cpl_policy
    warm=round_index<=o.warmup_rounds
    quota=not warm and (round_index-o.warmup_rounds-1)%4==0
    uniform=warm or quota or not state['scored_training_rows']
    phase='warmup_uniform' if warm else 'quota_uniform' if quota else 'fallback_uniform' if uniform else config.search_metric+'_adaptive'
    seed=int(digest(dict(version=VERSION,seed=config.seed,round=round_index))[:16],16)
    rng=np.random.default_rng(seed)
    def choice(values,key):return str(rng.choice(values,p=None if uniform else state[key]))
    family=choice(FAMILIES,'family');sector=choice(SECTORS,'sectors')
    variables=choice(('t','st'),'variables');branch=choice(('elastic','endo','exo'),'branch')
    probabilities=[.5]*COUNTS[family] if uniform else state['activation'][family]
    mask=_mask(rng,probabilities)
    functions=[]
    for a,on in enumerate(mask):
        pair={}
        for N in ('proton','neutron'):
            if not on:pair[N]=[];continue
            degree=int(rng.integers(_degree_limit(family,a,config)+1))
            powers=[(i,j) for i in range(degree+1) for j in range(degree+1-i) if variables=='st' or j==0]
            count=int(rng.integers(1,min(o.max_monomials,len(powers))+1))
            indices=sorted(rng.choice(len(powers),count,replace=False).tolist())
            pair[N]=[[*powers[j],float(rng.uniform(-o.coefficient_bound,o.coefficient_bound))] for j in indices]
        functions.append(pair)
    mass=10**rng.uniform(0,5);delta=0.
    if branch=='endo':delta=float(rng.uniform(np.finfo(float).eps,1)*endothermic_limit_keV(mass,Halo()))
    if branch=='exo':delta=-float(math.sinh(rng.uniform(np.finfo(float).eps,math.asinh(-DELTA_MIN_KEV))))
    eligible=[a for a in EXCHANGE_DIRECTIONS[family] if mask[a]]
    selected=[]
    if eligible and ('P' in sector or 'L' in sector):
        # Without contacts every active direction must be furnished by exchange.
        count=len(eligible) if 'C' not in sector else int(rng.integers(1,min(len(eligible),o.max_exchanges)+1))
        selected=sorted(rng.choice(eligible,count,replace=False).tolist())
    exchanges=[]
    for a in selected:
        b=o.fermion_vertex_bound if family=='fermion' else o.coefficient_bound
        e=dict(direction=a,mass_GeV=float(10**rng.uniform(np.log10(o.mediator_min_GeV),np.log10(o.mediator_max_GeV))),
               dark=float(rng.uniform(-b,b)),proton=float(rng.uniform(-b,b)),neutron=float(rng.uniform(-b,b)))
        if 'L' in sector:
            e.update(intermediate_GeV=[float(10**rng.uniform(np.log10(o.loop_mass_min_GeV),np.log10(o.loop_mass_max_GeV))) for _ in range(2)],
                     kappa_GeV=float(rng.uniform(0,o.kappa_max_GeV)))
        exchanges.append(e)
    draw=dict(family=family,mask=mask,sectors=sector,variables=variables,branch=branch,
        functions=functions,exchanges=exchanges,mass_GeV=mass,delta_keV=delta,round=round_index,
        max_degree=config.max_polynomial_degree,options=o.model_dump(mode='json'))
    return dict(version=VERSION,search_metric=config.search_metric,mode='explore' if uniform else 'exploit',phase=phase,uniform=uniform,
        seed=seed,draw=draw,draw_hash=digest(draw),learning=state,actual_activation_probability=probabilities,
        instructions=[
            'Return use_policy_candidate=true with empty candidates/family_candidates and the given round/memory_hash. The coordinator compiles this immutable finite draw.',
            'No named interaction preference or three-direction cap. 4/16/36 independent half-probability switches in uniform rounds; vector uses the declared Hermitian dyad coordinates, not the old raw dyad IDs.',
            'C/P/L are distinct requested sectors. Registered loops include P; L-only and CL currently unsupported. Do not silently supply the missing pole or redraw.',
            'P/L coverage is currently scalar t exchange with S/P endpoint currents, and Q polarization tensor for vector DM. Other generic directions remain possible in C, not falsely factorized into a mediator.',
            'All nonzero sampled polynomial leaves, pole masses/couplings, loop masses/kappa, DM mass and nonzero splitting are DE coordinates. Inverse relations remain constructed.',
            'Unsupported matching, especially general s dependence and higher nuclear currents, is not a physical exclusion or a bad reward. No score means no training target.',
            'Learning is current-run empirical categorical/activation adaptation, not model training. DE explores coefficient values; a live provider currently supplies reasoning but cannot replace the recorded draw.'])


def audit_draw(policy,admitted=False):
    d=policy['draw']
    return dict(version=VERSION,mode=policy['mode'],phase=policy['phase'],uniform=policy['uniform'],
        draw_hash=policy['draw_hash'],family=d['family'],mask=d['mask'],sectors=d['sectors'],
        variables=d['variables'],branch=d['branch'],admitted=admitted,all_zero=not any(d['mask']),
        active_direction_count=sum(d['mask']),learning_fraction=policy['learning']['learning_fraction'],
        chart='vector-hermitian-dyads-1' if d['family']=='vector' else 'native-generic',
        closure='loop includes its tree pole' if 'L' in d['sectors'] else 'tree',
        requested_sector_measure='uniform seven nonempty subsets before constraints')


def materialize(policy):
    from .unified_schema import UnifiedCandidate,Coordinate
    from .f_grammar import Expression,FBlock,FCandidate,Exchange
    from .scalar_space import ScalarSpace,ScalarTerm,ScalarExchange
    from .spin_one import VectorSpace,VectorTerm,VectorExchange
    d=policy['draw'];o=CPLPolicyConfig.model_validate(d['options'])
    if policy['version']!=VERSION or digest(d)!=policy['draw_hash']:raise ValueError('Corrupted CPL draw')
    f=d['family'];sector=d['sectors'];mask=d['mask'];active={a for a,on in enumerate(mask) if on}
    if len(mask)!=COUNTS[f] or len(d['functions'])!=COUNTS[f]:raise ValueError('Wrong spin mask dimension')
    if active:
        if 'L' in sector and 'P' not in sector:
            raise UnsupportedConstruction('loop_requires_tree_closure','Registered self-energy loop includes its tree pole; a standalone L or CL realization is not registered. Draw retained.')
        if 'P' in sector:
            directions={e['direction'] for e in d['exchanges']}
            if not directions or not directions<=active.intersection(EXCHANGE_DIRECTIONS[f]):
                raise UnsupportedConstruction('no_compatible_factorized_exchange','Sampled mask has no selected exact registered scalar-pole support; no mediator invented.')
            if 'C' not in sector and directions!=active:
                raise UnsupportedConstruction('exchange_support_incomplete','Requested P/PL mask includes directions without an exact registered factorized realization. No truncation or redraw.')
            if len(d['exchanges'])>o.max_exchanges:
                raise UnsupportedConstruction('exchange_budget','Requested exact support exceeds declared exchange count budget.')
    coords=[];terms=[];exchanges=[]
    def coordinate(path,lo,hi,scale='linear'):coords.append(Coordinate(path=path,lower=lo,upper=hi,scale=scale))
    def polynomial(rows,path):
        if not rows:return Expression(op='constant',value=0.)
        monomials=[]
        for i,j,value in rows:
            if type(i)!=int or type(j)!=int or min(i,j)<0 or i+j>d['max_degree']:raise ValueError('Invalid monomial')
            factors=[Expression(op='constant',value=value)]
            for var,power in (('x',i),('y',j)):
                if power:factors.append(Expression(op='power',power=power,args=(Expression(op=var),)))
            monomials.append(factors[0] if len(factors)==1 else Expression(op='multiply',args=tuple(factors)))
        expr=monomials[0] if len(monomials)==1 else Expression(op='add',args=tuple(monomials))
        def leaves(e,p):
            if e.op=='constant':coordinate(p+'.value',-o.coefficient_bound,o.coefficient_bound)
            for i,child in enumerate(e.args):leaves(child,p+'.args.'+str(i))
        leaves(expr,path);return expr
    if active and 'C' in sector:
        for a in sorted(active):
            path=('blocks' if f=='fermion' else 'terms')+'.'+str(len(terms))
            pair={n:polynomial(d['functions'][a][n],path+'.'+n) for n in ('proton','neutron')}
            if f=='fermion':terms.append(FBlock(direction=a,**pair))
            elif f=='scalar':terms.append(ScalarTerm(direction='SPVA'[a],**pair))
            else:terms.append(VectorTerm(chart_direction=a,**pair))
    if active and 'P' in sector:
        for i,e in enumerate(d['exchanges']):
            path=f'exchanges.{i}';loop='L' in sector
            coordinate(path+'.mass_GeV',o.mediator_min_GeV,o.mediator_max_GeV,'log10')
            a=e['direction'];b=o.fermion_vertex_bound if f=='fermion' else o.coefficient_bound
            if f=='fermion':
                ci,ni=divmod(a,4);chi=[0.,0.];chi[ci]=e['dark']
                pn={n:tuple(e[n] if j==ni else 0. for j in range(2)) for n in ('proton','neutron')}
                kw=dict(kind='scalar_pair_self_energy' if loop else 'scalar',mass_GeV=e['mass_GeV'],chi=tuple(chi),**pn)
                coordinate(path+f'.chi.{ci}',-b,b)
                for n in pn:coordinate(path+f'.{n}.{ni}',-b,b)
                if loop:kw.update(intermediate_GeV=e['intermediate_GeV'][0],second_intermediate_GeV=e['intermediate_GeV'][1],kappa_GeV=e['kappa_GeV'])
                exchanges.append(Exchange(**kw))
            else:
                ni=a if f=='scalar' else a-16
                pn={n:tuple(e[n] if j==ni else 0. for j in range(2)) for n in ('proton','neutron')}
                kw=dict(kind='scalar_pair_loop_t' if loop else 'scalar_t',mass_GeV=e['mass_GeV'],dark=e['dark'],**pn)
                coordinate(path+'.dark',-b,b)
                for n in pn:coordinate(path+f'.{n}.{ni}',-b,b)
                if loop:kw.update(intermediate_GeV=tuple(e['intermediate_GeV']),kappa_GeV=e['kappa_GeV'])
                exchanges.append(ScalarExchange(**kw) if f=='scalar' else VectorExchange(tensor='Q',**kw))
            if loop:
                paths=('intermediate_GeV','second_intermediate_GeV') if f=='fermion' else ('intermediate_GeV.0','intermediate_GeV.1')
                for p in paths:coordinate(path+'.'+p,o.loop_mass_min_GeV,o.loop_mass_max_GeV,'log10')
                coordinate(path+'.kappa_GeV',0.,o.kappa_max_GeV)
    if not active:
        zero=Expression(op='constant',value=0.)
        terms=[FBlock(direction=0,proton=zero,neutron=zero)] if f=='fermion' else [ScalarTerm(direction='S',proton=zero,neutron=zero)] if f=='scalar' else [VectorTerm(chart_direction=0,proton=zero,neutron=zero)]
    else:
        coords.insert(0,Coordinate(path='mass_GeV',lower=1.,upper=100000.,scale='log10'))
        if d['branch']!='elastic':coords.insert(1,Coordinate(path='delta_keV',lower=0. if d['branch']=='endo' else -200000.,upper=1000. if d['branch']=='endo' else 0.,scale='endo_fraction' if d['branch']=='endo' else 'asinh'))
    common=dict(name=f'cpl_{f}_r{d["round"]}',mass_GeV=d['mass_GeV'],delta_keV=d['delta_keV'],reference_GeV=o.reference_GeV,
                coefficient_GeV_minus2=1e-8,exchanges=tuple(exchanges))
    if f=='fermion':card=FCandidate(**common,blocks=tuple(terms),max_degree=d['max_degree'])
    else:
        cls=ScalarSpace if f=='scalar' else VectorSpace
        card=cls(**common,terms=tuple(terms),max_dimension=12,species='complex_elastic' if d['branch']=='elastic' else 'complex_transition')
    return UnifiedCandidate(id=card.name,family=f,amplitude_json=card.model_dump_json(exclude_defaults=True),coordinates=tuple(coords),
        rationale='Recorded three-spin CPL draw '+policy['draw_hash']+'; independent continuous leaves use DE; exact registered support, no hidden reselection.')


def check_candidate(item,policy,memory=None):
    expected=materialize(policy)
    if item.identity!=expected.identity or item.id!=expected.id:raise ValueError('CPL candidate must preserve recorded draw and every independent DE coordinate')
    return dict(audit_draw(policy,True),free_parameter_count=len(item.coordinates))


def report(memory):
    rows=[r for r in memory if r.get('search_audit',{}).get('version')==VERSION]
    audits=[r['search_audit'] for r in rows]
    return dict(version=VERSION,attempts=len(rows),admitted=sum(r.get('admitted',False) for r in audits),
        uniform_attempts=sum(r['uniform'] for r in audits),phases=dict(Counter(r['phase'] for r in audits)),
        families=dict(Counter(r['family'] for r in audits)),sectors=dict(Counter(r['sectors'] for r in audits)),
        active_direction_counts={f:[sum(r['mask'][i] for r in audits if r['family']==f) for i in range(n)] for f,n in COUNTS.items()},
        all_zero_proposals=sum(r['all_zero'] for r in audits),scored_training_rows=len(_training_rows(memory)),
        construction_failures=dict(Counter(r.get('construction_failure',{}).get('code') for r in rows if r.get('construction_failure'))),
        definition='Attempt quota before all gates. Finite registered coverage only; failed masks retained. Accepted/scored distributions are not uniform or physical spin probabilities.')

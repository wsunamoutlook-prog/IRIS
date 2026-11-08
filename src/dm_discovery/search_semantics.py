"""Search bookkeeping, not new physics or a quotient by all on-shell identities."""
from .search_objective import value as score_value
from collections import Counter, defaultdict
from fractions import Fraction
import json

from .polynomial_numerics import exact_polynomial
from .schemas import digest

REWARD_VERSION = 'evaluated-structural-cost-2'
SPIN = {'scalar':'0', 'fermion':'1/2', 'fermion_local':'1/2', 'vector':'1'}
SECTORS = tuple(f'{s}/{b}' for b in ('elastic','endo','exo') for s in ('0','1/2','1'))
COMPONENTS = ('proton','neutron','proton_imag','neutron_imag')


def tensor_key(block):
    return json.dumps(block.model_dump(mode='json', exclude=set(COMPONENTS)), sort_keys=True)


def canonical_blocks(card):
    """Combine identical covariants and polynomial ASTs with exact coefficients.

    Only identical native covariants are combined; no claim of invariance under
    a general basis change, Ward/Fierz identities, or reference-scale changes.
    """
    grouped = defaultdict(lambda: defaultdict(Fraction))
    for block in getattr(card,'terms',getattr(card,'blocks',())):
        for name in COMPONENTS:
            if hasattr(block,name):
                for power,value in exact_polynomial(getattr(block,name)):
                    grouped[(tensor_key(block),name)][power] += value
    return {k:{p:v for p,v in poly.items() if v} for k,poly in grouped.items()
            if any(poly.values())}


def structural_cost(item, card=None):
    """Charge the evaluated native structure, including fixed/data-chosen slots.

    Freezing mass or a fitted coefficient cannot erase its cost. A zero seed
    does not affect a nonzero trial's cost. Macros expand to the same native card.
    This is a regularizer, NOT an inferred number of statistical parameters.
    """
    card = item.card() if card is None else card
    grouped = canonical_blocks(card)
    components = dict(covariants=len({k[0] for k in grouped}),
        polynomial_slots=sum(len(p) for p in grouped.values()),
        exchange_blocks=len(card.exchanges),
        mass_scale=1, normalization_scale=1, transition_splitting=int(card.delta_keV != 0))
    score=(components['covariants']+.5*components['polynomial_slots']+
           4*components['exchange_blocks']+components['mass_scale']+
           components['normalization_scale']+components['transition_splitting'])
    return dict(version=REWARD_VERSION,score=score,components=components,
        coordinate_dependent=True,optimizer_subset_dependent=False,seed_dependent=False,
        definition='evaluated nonzero native covariants + 0.5 real polynomial slots + 4 exchanges + mass + normalization + nonzero splitting; fixed and optimized slots charged alike; not AIC/BIC',
        equivalence_scope='exact polynomial algebra and identical-covariant grouping; not a general on-shell/basis quotient')


def describe(family, card):
    if isinstance(card,dict):
        from .unified_schema import FAMILIES
        card=FAMILIES[family].model_validate(card)
    branch='elastic' if card.delta_keV==0 else ('endo' if card.delta_keV>0 else 'exo')
    # Mechanisms deliberately ignore polynomial powers, values and p/n ratios.
    tensors=sorted({k[0] for k in canonical_blocks(card)})
    exchanges=sorted({e.kind for e in card.exchanges})
    sector=f'{SPIN[family]}/{branch}'
    mechanism=dict(sector=sector,species=card.species,tensors=tensors,exchanges=exchanges)
    return dict(sector=sector,spin=SPIN[family],branch=branch,species=card.species,
        mechanism_id=digest(mechanism),covariants=[json.loads(t) for t in tensors],
        exchange_kinds=exchanges,meaning='native covariant content, not a proof of independent nuclear responses')


def row_description(row):
    if row.get('best',{}):
        try:return describe(row['family'],row['best']['card'])
        except (ValueError,KeyError,TypeError):pass
    return row.get('search_audit',{}).get('physics_coverage')


def coverage(memory):
    cells={s:dict(attempted=0,scored=0,unsupported=0,numerical=0,mechanisms=set()) for s in SECTORS}
    mechanisms={}
    for row in memory:
        d=row_description(row)
        if not d or d['sector'] not in cells:continue
        c=cells[d['sector']];c['attempted']+=1
        b=row.get('best');ok=bool(b and b.get('status','scored')=='scored')
        c['scored']+=ok
        c['unsupported']+=bool(row.get('outcome_counts',{}).get('unsupported_physics'))
        c['numerical']+=bool(row.get('outcome_counts',{}).get('numerical_unresolved'))
        if ok:c['mechanisms'].add(d['mechanism_id'])
        key=d['mechanism_id']
        if key not in mechanisms:
            mechanisms[key]=dict(sector=d['sector'],species=d['species'],covariants=d['covariants'],
                exchange_kinds=d['exchange_kinds'],attempted=0,scored=0,best_q=None,last_round=0)
        m=mechanisms[key];m['attempted']+=1;m['scored']+=ok;m['last_round']=row['round']
        q=b.get('q') if b else None
        if q is not None:m['best_q']=q if m['best_q'] is None else max(q,m['best_q'])
    return dict(version='spin-branch-covariant-1',sectors={s:dict(c,mechanisms=sorted(c['mechanisms'])) for s,c in cells.items()},
        mechanisms=mechanisms,missing_scored_sectors=[s for s,c in cells.items() if not c['scored']],
        meaning='attempts and scored points are separate; a failed sector is not physically excluded; coverage does not certify completeness')


def representative_indices(memory,metric='q'):
    """Best per native mechanism, then best per sector, then recent unscored."""
    best={};unscored={}
    for i,row in enumerate(memory):
        d=row_description(row)
        if not d:continue
        key=d['mechanism_id'];b=row.get('best')
        if score_value(b,metric) is not None:
            if key not in best or b[metric]>memory[best[key]]['best'][metric]:best[key]=i
        else:unscored[key]=i
    ranked=sorted(best.values(),key=lambda i:(-memory[i]['best'][metric],i))
    sectors={}
    for i in ranked:sectors.setdefault(row_description(memory[i])['sector'],i)
    return list(dict.fromkeys(list(sectors.values())+ranked+list(unscored.values())))


def coverage_view(memory,limit=32,metric='q'):
    c=coverage(memory)
    all_mechanisms=c['mechanisms']
    selected=list(dict.fromkeys(row_description(memory[i])['mechanism_id'] for i in representative_indices(memory,metric)))[:limit]
    c['mechanisms']={k:all_mechanisms[k] for k in selected}
    for s,v in c['sectors'].items():
        v['scored_mechanism_count']=len(v.pop('mechanisms'))
    c['mechanism_selection']=dict(total=len(all_mechanisms),shown=len(selected),
        rule='sector champions then mechanism champions and unscored representatives; full history validates coverage')
    return c

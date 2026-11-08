"""Unseen construction-family selection; not enumeration of inequivalent physics.

Masses and coefficients are deliberately absent from the key. The finite universe
is the supported registry with degree choices and zero/one/two scalar t poles.
Frontiers are proposals from that universe, never an exhaustion certificate.
"""
import copy
import math
import random
from .schemas import digest

VERSION = 'novel-theory-first-1'
FRONTIER_SIZE = 12


def descriptor(family, branch, selected, pole_count):
    support = sorted((s['tensor_id'], int(s['degree'])) for s in selected)
    poles = [('scalar_t:phi'+str(i), 0) for i in range(pole_count)]
    sid = digest(dict(branch=branch, family=family, support=support+poles))
    return dict(structure_id=sid, family=family, branch=branch,
        support=[dict(tensor_id=k, degree=d) for k,d in support], pole_count=pole_count,
        interaction_class=('C' if support else '')+('P' if pole_count else ''))


def witnessed(inventory, family, branch):
    return sorted([r for r in inventory if r['family']==family and branch in r['pilot_branches']
        and (r.get('finite_controls') is None or any(p['branch']==branch and
             p['status']=='passed_finite_matching' for p in r['finite_controls']))], key=lambda r:r['id'])


def universe_size(allowed, pole_search):
    # One digit: absent, degree zero, ..., max_degree. Registry/envelope <=64.
    if len(allowed)>64: raise ValueError('Novelty universe exceeds the 64-coordinate envelope')
    return math.prod(r['max_degree']+2 for r in allowed)*(3 if pole_search else 1)-1


def decode_index(index, allowed, family, branch, pole_search):
    size=universe_size(allowed,pole_search)
    if not 1<=index<=size: raise ValueError('Structure index outside finite universe')
    code,poles=divmod(index,3) if pole_search else (index,0)
    selected=[]
    for row in allowed:
        code,degree=divmod(code,row['max_degree']+2)
        if degree: selected.append(dict(tensor_id=row['id'],degree=degree-1))
    return descriptor(family,branch,selected,poles)


def encode_index(d,allowed,pole_search):
    terms={s['tensor_id']:s['degree'] for s in d['support']};factor=1;code=0
    for row in allowed:
        code+=factor*(terms[row['id']]+1 if row['id'] in terms else 0)
        factor*=row['max_degree']+2
    return code*3+d['pole_count'] if pole_search else code


def evaluated(history, allowed, family, branch, pole_search):
    valid={r['id']:r['max_degree'] for r in allowed};result={}
    for row in history:
        if row.get('family')!=family or row.get('branch')!=branch or not row.get('points_ref'):continue
        selected=row.get('selected',[])
        if any(s['tensor_id'] not in valid or s['degree']>valid[s['tensor_id']] for s in selected):continue
        poles=len(row.get('poles',[]))
        if poles and not pole_search:continue
        if not selected and not poles:continue
        d=descriptor(family,branch,selected,poles)
        # Reconstructing old metadata must agree with the recorded graph identity.
        if pole_search and row.get('structure_id') not in (None,d['structure_id']):
            raise ValueError('Historical structure key disagrees with saved support/poles')
        result[d['structure_id']]=d
    return result


def frontier(allowed, family, branch, pole_search, seen, rng, history, explore=False):
    size=universe_size(allowed,pole_search);remaining=size-len(seen)
    if remaining<=0:return []
    chosen={};target=1 if explore else min(FRONTIER_SIZE,remaining)
    def add(d):
        if d['structure_id'] not in seen:chosen.setdefault(d['structure_id'],d)
    if explore:
        # Sample a rank in the exact complement: no rejection cap or q-biased fallback.
        index=rng.randint(1,remaining)
        for forbidden in sorted(encode_index(d,allowed,pole_search) for d in seen.values()):
            if forbidden<=index:index+=1
            else:break
        add(decode_index(index,allowed,family,branch,pole_search))
    else:
        # Half of the displayed frontier can be one-edit neighbours of scored
        # within-run structures. The agent, not this heuristic, chooses among them.
        parents=[r for r in history if r.get('family')==family and r.get('branch')==branch
                 and r.get('points_ref') and (r.get('best_q') or {}).get('status')=='scored']
        parents.sort(key=lambda r:r['best_q']['q'],reverse=True)
        for parent in parents[:4]:
            if len(chosen)>=target//2:break
            base={s['tensor_id']:s['degree'] for s in parent.get('selected',[])}
            edits=list(allowed);rng.shuffle(edits)
            for row in edits:
                terms=dict(base);key=row['id']
                options=[None]+list(range(row['max_degree']+1))
                options.remove(terms.get(key));value=rng.choice(options)
                if value is None:terms.pop(key,None)
                else:terms[key]=value
                poles=len(parent.get('poles',[]))
                if terms or poles:add(descriptor(family,branch,[dict(tensor_id=k,degree=v) for k,v in terms.items()],poles))
                if len(chosen)>=target//2:break
        # Fill with score-independent, cardinality-stratified constructions.
        from .joint_policy import cardinality_strata
        strata=cardinality_strata(len(allowed)) if allowed else []
        for _ in range(1000):
            if len(chosen)>=target:break
            poles=rng.randrange(3) if pole_search else 0
            k=0 if poles and (not allowed or rng.randrange(3)==0) else rng.choice(rng.choice(strata)[1])
            entries=rng.sample(allowed,k)
            add(descriptor(family,branch,[dict(tensor_id=v['id'],degree=rng.randrange(v['max_degree']+1)) for v in entries],poles))
    # Exact bounded fallback near exhaustion: at most seen+target distinct indices
    # can contain seen+target unseen/seen entries. Never infer exhaustion from luck.
    if len(chosen)<target:
        for index in range(1,min(size,len(seen)+len(chosen)+target)+1):
            add(decode_index(index,allowed,family,branch,pole_search))
            if len(chosen)>=target:break
    if not chosen:raise RuntimeError('Unseen universe exists but no frontier was constructed')
    return list(chosen.values())[:target]


def policy(cfg,r,inventory,history,base):
    from .three_spin_policy import FAMILIES
    from .contact_search import BRANCHES
    rng=random.Random(int(digest([cfg.seed,r,VERSION]),16))
    explore=(r-1)%4==0
    cells=[(base['family'],base['branch'])]+[(f,b) for f in FAMILIES for b in BRANCHES
                                                if (f,b)!=(base['family'],base['branch'])]
    total=0;visited=0;available=[]
    for family,branch in cells:
        allowed=witnessed(inventory,family,branch)
        if not allowed and not cfg.pole_search:continue
        seen=evaluated(history,allowed,family,branch,cfg.pole_search)
        size=universe_size(allowed,cfg.pole_search);total+=size;visited+=len(seen)
        if size>len(seen):available.append((family,branch,allowed,seen))
    revisit=not available
    if available:
        family,branch,allowed,seen=available[0]
        choices=frontier(allowed,family,branch,cfg.pole_search,seen,rng,history,explore)
    else:
        family,branch=cells[0];allowed=witnessed(inventory,family,branch)
        seen=evaluated(history,allowed,family,branch,cfg.pole_search)
        choices=list(seen.values())[:FRONTIER_SIZE]
        if not choices:raise ValueError('No declared evaluable universe')
    first=choices[0];support=[s['tensor_id'] for s in first['support']]
    result=copy.deepcopy(base)
    result.update(family=family,spin={'scalar':0.,'fermion':.5,'vector':1.}[family],branch=branch,
        phase='parameter_revisit' if revisit else 'unseen_theory',policy_version=VERSION,
        allowed=allowed,exploration=explore,forced_support=support if explore else None,
        suggested_support=support,forced_degrees={s['tensor_id']:s['degree'] for s in first['support']} if explore else None,
        forced_pole_ids=['phi'+str(i) for i in range(first['pole_count'])] if explore else None,
        forced_interaction_class=first['interaction_class'] if explore else None,
        suggested_interaction_class=first['interaction_class'],suggested_pole_count=first['pole_count'],
        K=len(support),stratum='novelty_frontier',minimum_exploration_fraction=.25,
        novelty=dict(version=VERSION,frontier=choices,universe_structures=str(total),evaluated_structures=visited,
            unvisited_structures=str(total-visited),universe_count_encoding='exact decimal strings (may exceed 64 bits)',
            global_exhausted=revisit,frontier_is_exhaustive=False,
            exploration_measure='Uniform over unseen encoded structures in the scheduled spin/branch; score-independent',
            exploitation_measure='Choose an unseen frontier entry using arm-local physical and combination feedback',
            identity_scope='Declared coordinate families; not a quotient by all on-shell identities. Zero coefficients do not prove new physics.'),
        sampling_measure='Novel structures first; every fourth proposal forces uniform unseen-structure exploration. No early revisit.')
    return result


def validate_selection(proposal,context):
    pol=context['policy'];spec=pol['novelty'];p=proposal.points[0]
    chosen=descriptor(pol['family'],pol['branch'],[s.model_dump() for s in p.selected],len(getattr(p,'poles',())))
    if chosen['structure_id'] not in {s['structure_id'] for s in spec['frontier']}:
        raise ValueError('Choose one displayed unseen theory; coefficients/masses alone do not make a new structure')
    if spec['global_exhausted']:
        if proposal.mode!='revisit':raise ValueError('Exhausted universe requires explicit revisit mode')
    elif proposal.mode=='revisit':raise ValueError('Unseen theories remain; parameter revisits are deferred')
    return chosen


def mock_proposal(context):
    """Protocol fixture using a displayed family, not a learning-performance test."""
    from .three_spin_poles import mock_proposal as old_mock
    ctx=copy.deepcopy(context);pol=ctx['policy'];entry=pol['novelty']['frontier'][0]
    pol.update(forced_support=[s['tensor_id'] for s in entry['support']],
               suggested_interaction_class=entry['interaction_class'],suggested_pole_count=entry['pole_count'])
    raw=old_mock(ctx);degrees={s['tensor_id']:s['degree'] for s in entry['support']}
    for point in raw['points']:
        for s in point['selected']:
            s['degree']=degrees[s['tensor_id']]
            s['proton1']=.2 if s['degree'] else 0.;s['neutron1']=-.1 if s['degree'] else 0.
    if pol['novelty']['global_exhausted']:
        raw.update(mode='revisit',revisit_structure=entry['structure_id'])
    raw['rationale']='Novelty protocol mock selecting a displayed structure; not a measured AI-learning claim'
    if len(raw['points'])<2:raw['relationships']=[]
    return raw

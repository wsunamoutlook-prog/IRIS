"""Precommitted structural controls for an A/C parameter-search comparison."""
from collections import Counter
import numpy as np
from dm_discovery.schemas import digest
from dm_discovery.three_spin_policy import FAMILIES,exploration_stratum
from dm_discovery.joint_policy import cardinality_strata
from dm_discovery.contact_search import BRANCHES

VERSION='AC-shared-three-spin-100-v1'


def make_schedule(inventory,rounds=100,seed=2026102802):
    slots=[]
    for r in range(1,rounds+1):
        family=FAMILIES[(r-1)%3];slot=(r-1)//3;branch=BRANCHES[slot%3]
        allowed=[v for v in inventory if v['family']==family and branch in v['pilot_branches'] and
            (v.get('finite_controls') is None or any(p['branch']==branch and p['status']=='passed_finite_matching' for p in v['finite_controls']))]
        ids=[p['id'] for p in allowed];rng=np.random.default_rng(seed+r)
        stratum,ks=exploration_stratum(slot,cardinality_strata(len(ids)),'interleaved_v1')
        count=int(rng.choice(ks));support=sorted(rng.choice(ids,count,replace=False).tolist())
        kind=('C','P','CP')[(slot//3)%3]
        if kind=='P':support=[]
        degrees={key:int(rng.integers(next(v['max_degree'] for v in allowed if v['id']==key)+1)) for key in support}
        slots.append(dict(round=r,family=family,branch=branch,support=support,degrees=degrees,
            interaction_class=kind,pole_ids=['phi'+str(i) for i in range(0 if kind=='C' else 1+(slot//9)%2)],
            planned_contact_stratum=stratum,structural_exploration_slot=(r-1)%4==0))
    return dict(version=VERSION,seed=seed,slots=slots,inventory_hash=digest(inventory),
        coverage=dict(spins=dict(Counter(p['family'] for p in slots)),classes=dict(Counter(p['interaction_class'] for p in slots))),
        interpretation='Same precommitted score-independent structures; isolates arm-local parameter search. Not adaptive structure learning.',
        historical_parameters_imported=False,global_pvalue=None)


def override_policy(plan,r,base,inventory):
    if digest(inventory)!=plan['inventory_hash']:raise ValueError('Shared schedule inventory changed')
    slot=plan['slots'][r-1]
    if slot['round']!=r:raise ValueError('Shared schedule round mismatch')
    family,branch=slot['family'],slot['branch']
    allowed=[v for v in inventory if v['family']==family and branch in v['pilot_branches'] and
        (v.get('finite_controls') is None or any(p['branch']==branch and p['status']=='passed_finite_matching' for p in v['finite_controls']))]
    ids={v['id'] for v in allowed}
    if not set(slot['support'])<=ids or set(slot['degrees'])!=set(slot['support']):raise ValueError('Invalid fixed support')
    for key,degree in slot['degrees'].items():
        if type(degree)!=int or not 0<=degree<=next(v['max_degree'] for v in allowed if v['id']==key):raise ValueError('Invalid fixed degree')
    result=dict(base,family=family,spin={'scalar':0.,'fermion':.5,'vector':1.}[family],branch=branch,
        phase='matched_structural_control',allowed=allowed,forced_support=slot['support'],suggested_support=slot['support'],
        forced_degrees=slot['degrees'],K=len(slot['support']),stratum='pole_only' if slot['interaction_class']=='P' else slot['planned_contact_stratum'],
        forced_interaction_class=slot['interaction_class'],suggested_interaction_class=slot['interaction_class'],
        suggested_pole_count=len(slot['pole_ids']),forced_pole_ids=slot['pole_ids'],
        exploration=slot['structural_exploration_slot'],paired_schedule_hash=digest(plan),
        applied_weights=dict(K={},structures={}),spin_weights={f:1 for f in FAMILIES},
        sampling_measure='Fixed matched schedule for both arms; no adaptive structure allocation. C reserves 25% broad parameter points.',
        minimum_long_run_spin_fraction=1/3)
    return result

"""Regression of the production three-spin path, including pole-class aliasing."""
from collections import defaultdict
import pytest
from dm_discovery.three_spin_policy import policy,catalog,FAMILIES
from dm_discovery.joint_policy import JointConfig


def cfg(arm='C',**kw):
    return JointConfig(arm=arm,theory_scope='three_spin_contact',point_budget=10000,**kw)


@pytest.mark.parametrize('arm',['B','C'])
def test_each_spin_single_then_multi_by_second_visit(arm):
    c=cfg(arm);rows=[policy(c,r,catalog(),[]) for r in range(1,10)]
    for f in FAMILIES:
        own=[p for p in rows if p['family']==f]
        assert own[0]['K']==1 and own[1]['K']>=2 and own[2]['K']>=4
    assert all(p['exploration'] for p in rows)


def test_explicit_legacy_replay_and_A_D_support_unchanged():
    c=cfg(structure_policy='legacy_sequential')
    assert all(policy(c,r,catalog(),[])['K']==1 for r in range(1,10))
    for arm in ('A','D'):
        for r in range(1,100):
            a=policy(cfg(arm),r,catalog(),[])
            b=policy(cfg(arm,structure_policy='legacy_sequential'),r,catalog(),[])
            for key in ('K','stratum','suggested_support','forced_support','exploration','branch','family'):
                assert a[key]==b[key]


def test_forced_clock_covers_K_within_each_branch_and_interaction_class():
    c=cfg(pole_search=True);cells=defaultdict(set)
    # 144 forced slots after startup = 48 spin-local visits. Adaptive weights
    # and scored/failed memory cannot change these slots or their coverage.
    memory=[dict(family='scalar',accepted_allocation_update=dict(weights={'scalar':1e6,'fermion':1e-6,'vector':1e-6}))]
    late=[policy(c,r,catalog(),memory) for r in range(73,649)]
    for i in range(0,len(late),4):assert sum(p['exploration'] for p in late[i:i+4])==1
    for p in late:
        if p['exploration']:
            cells[p['family'],p['branch'],p['suggested_interaction_class']].add(p['planned_contact_stratum'])
            if p['suggested_interaction_class']=='P':assert p['K']==0 and p['forced_support']==[]
    for f in FAMILIES:
        expected={'single','small','medium'}|({'large'} if f!='scalar' else set())
        for b in ('elastic','endo','exo'):
            for kind in ('C','P','CP'):assert cells[f,b,kind]==expected

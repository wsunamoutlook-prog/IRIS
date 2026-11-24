"""Offline feedback regressions. Synthetic q values are not physical evidence."""
import copy
import json
from pathlib import Path
import random

import pytest

from cluster import ac_sm200_feedback_v2 as f
from cluster.context_presentation import unpack
from dm_discovery import joint_context as jc, joint_memory as jm, joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest

ROOT = Path(__file__).resolve().parents[1]


def point(i, *, family='fermion', branch='elastic', bg='reference', contacts=(1.,), poles=0, q=1., label=None):
    return dict(id=f'r0001_p{i:04d}', round=1, label=label or f'a{i}', structure_id='s', family=family,
        branch=branch, background_scenario=bg, origin='agent', delta_keV=0., status='scored', q=q, reward=q-.3,
        result=dict(status='scored', q=q, reward=q-.3),
        parameters=dict(mass_GeV=30., splitting_coordinate=0., label=label or f'a{i}',
            selected=[dict(tensor_id=f'c{j}', degree=0, proton0=v, neutron0=0., proton1=0., neutron1=0.) for j,v in enumerate(contacts)],
            poles=[dict(id=f'phi{j}', mass_GeV=.1+j, dark_s=1., dark_p=0., proton_s=1., proton_p=0., neutron_s=0., neutron_p=0.) for j in range(poles)]))


@pytest.mark.parametrize('poles,expected,controlled', [(0,'global_sign_flip',False),(1,'contact_pole_relative_sign_flip',True),(2,'contact_pole_relative_sign_flip',True)])
def test_global_and_relative_contact_signs(poles, expected, controlled):
    a, b = point(0,poles=poles,q=1), point(1,contacts=(-1.,),poles=poles,q=2)
    before = digest([a,b])
    r = f.combination_comparison(b,a)
    assert r['kind'] == expected and r['controlled'] is controlled
    assert r['delta_q'] == 1 and r['evidence_hashes'] == [digest(b),digest(a)]
    assert digest([a,b]) == before


@pytest.mark.parametrize('zero_end', ['dark_s','proton_s'])
def test_zero_exchange_does_not_make_contact_flip_relative(zero_end):
    a,b=point(0,poles=1),point(1,poles=1,contacts=(-1.,))
    for p in (a,b):p['parameters']['poles'][0][zero_end]=0.
    assert f.combination_comparison(a,b)['kind']=='global_sign_flip'


def test_exact_cancellation_of_equal_mass_poles_is_not_relative_evidence():
    a,b=point(0,poles=2),point(1,poles=2,contacts=(-1.,))
    for p in (a,b):
        p['parameters']['poles'][1].update(mass_GeV=.1,dark_s=-1.)
    assert f.combination_comparison(a,b)['kind']=='global_sign_flip'


def test_explicit_relationship_gets_the_same_corrected_sign_diagnostic():
    from dm_discovery.joint_policy import Relationship
    a,b=point(0,poles=1),point(1,poles=1,contacts=(-1.,),q=3)
    claim=Relationship(left='batch:a1',right='batch:a0',metric='q',expected='greater',hypothesis='Synthetic local test')
    result=f.compare_relationships([claim],[a,b],[])
    assert result[0]['status']=='supported_ordering'
    assert result[0]['combination_diagnostic']['kind']=='contact_pole_relative_sign_flip'


def test_different_background_never_yields_measured_delta():
    r=f.combination_comparison(point(0,poles=1),point(1,poles=1,contacts=(-1.,),bg='other',q=500))
    assert r['kind']=='background_scenario_change' and not r['controlled'] and r['delta_q'] is None


def test_cp_and_two_poles_use_multicomponent_lanes():
    p=[point(0,contacts=(1.,),poles=1),point(1,contacts=(),poles=2),point(2,contacts=(),poles=1)]
    lanes={k:rows for k,rows,_ in f.layered_candidates(p)}
    assert {x['id'] for x in lanes['multicomponent_good']}=={p[0]['id'],p[1]['id']}
    assert [x['id'] for x in lanes['single_component']]==[p[2]['id']]


def test_comparison_selection_not_first_twelve_and_stable_to_shuffle():
    seeds=[point(0,contacts=(1.,1.),poles=1,q=5)]
    seeds += [point(i,contacts=(1.+i/100.,1.),poles=1,q=5) for i in range(1,25)]
    seeds += [point(25,contacts=(-1.,1.),poles=1,q=6), point(26,contacts=(1.,-1.),poles=1,q=3),
              point(27,contacts=(0.,1.),poles=1,q=4),point(28,contacts=(-1.,-1.),poles=1,q=8)]
    selected=f.combination_feedback(seeds,[])
    random.Random(4).shuffle(seeds)
    assert selected==f.combination_feedback(seeds,[])
    kinds={r['kind'] for r in selected}
    assert {'contact_pole_relative_sign_flip','relative_block_sign_flip','block_ablation'} <= kinds
    assert any(r['delta_q']<0 for r in selected) and any(r['status']=='inconclusive' for r in selected)
    assert len(selected)<=12
    exposed={r['kind'] for offset in range(15) for r in f.diverse_comparisons(selected,3,offset)}
    assert exposed==kinds


def base(tmp_path):
    cfg=JointConfig(arm='C',rounds=4,population=8,generations=1,point_budget=100,api_budget=40)
    ctx=js.joint_base_context(cfg,1,js.mock_inventory(),[],tmp_path,{'inference_tier':'synthetic_test'})
    ctx.update(feedback_version=f.VERSION,theory_scope='three_spin_contact',
        agent_structure=dict(exploration=False,eligible_cells=[]))
    ctx['policy'].update(family='scalar',branch='elastic',suggested_support=[],allocation={})
    return cfg,ctx


def test_free_choice_placeholder_invariance_and_exploration_focus(tmp_path):
    cfg,ctx=base(tmp_path)
    points=[point(i,family=family,branch=branch,q=i+1) for i,(family,branch) in enumerate(
        [(s,b) for s in ('scalar','fermion','vector') for b in ('elastic','endo','exo')])]
    a=f.bounded_context(ctx,[],points,None,cfg)
    other=copy.deepcopy(ctx);other['policy'].update(family='vector',branch='exo')
    b=f.bounded_context(other,[],points,None,cfg)
    assert [p['id'] for p in a['parameter_memory']]==[p['id'] for p in b['parameter_memory']]
    assert {p['family'] for p in a['parameter_memory']}=={'scalar','fermion','vector'}
    other['agent_structure'].update(exploration=True,eligible_cells=[dict(family='vector',branch='exo')])
    c=f.bounded_context(other,[],points,None,cfg)
    assert all(p['family']=='vector' and p['branch']=='exo' for p in c['parameter_memory'])


def test_background_offset_invariance_in_retrieval_and_scoreboard():
    p=[point(i,bg='b' if i%2 else 'a',q=float(i)) for i in range(40)]
    before=[x['id'] for x in f.retrieve(p,[],24)]
    history=[dict(round=i+1,sm_choice={'scenario':x['background_scenario']},family=x['family'],branch=x['branch'],
        best_q={'q':x['q'],'reward':x['reward']},selected=[]) for i,x in enumerate(p)]
    ctx={'agent_structure':{}}
    sb=[r['round'] for r in f.bound_scoreboard(ctx,history,max_rows=6)['agent_structure']['scoreboard']]
    for x,h in zip(p,history):
        if x['background_scenario']=='a':
            x['q']+=1e5;h['best_q']['q']+=1e5
    assert before==[x['id'] for x in f.retrieve(p,[],24)]
    assert sb==[r['round'] for r in f.bound_scoreboard(ctx,history,max_rows=6)['agent_structure']['scoreboard']]


def test_a_complete_bins_zero_control_and_budget_failure():
    fixture=json.loads((ROOT/'cluster/fixtures/context_budget_C47.json').read_text())
    cfg=JointConfig(arm='A')
    ctx={'arm':'A','memory':[],'agent_structure':{'scoreboard':[]}}
    original=digest(fixture['diagnostics'])
    result=f.a_feedback(ctx,[],fixture['diagnostics'],cfg)
    assert digest(jc.unpack_diagnostics(result['fit_diagnostics']))==original
    assert sum(len(s['expected']) for s in jc.unpack_diagnostics(result['fit_diagnostics'])['samples'])==2869
    assert digest(fixture['diagnostics'])==original
    with pytest.raises(ValueError,match='no bins truncated'):
        f.a_feedback(ctx,[],fixture['diagnostics'],cfg.model_copy(update={'context_bytes':10000}))


def test_derived_history_preserves_original_rows_and_evidence(tmp_path):
    p=[point(0,poles=1),point(1,contacts=(-1.,),poles=1,q=2)]
    old=[dict(round=1,points_ref={'path':'points/0001.json','hash':digest(p)},combination_feedback=jm.combination_feedback(p,[]))]
    before=digest(old);deriver=f.DerivedHistory();new=deriver.build(old,p)
    assert not old[0]['combination_feedback']
    assert new[0]['combination_feedback'][0]['kind']=='contact_pole_relative_sign_flip'
    assert digest(old)==before and new==deriver.build(old,p)


def test_default_context_and_hooks_unchanged_after_session(tmp_path):
    cfg,ctx=base(tmp_path);ctx.pop('feedback_version')
    original_context,original_combo=jc.bounded_context,js.combination_feedback
    expected=original_context(ctx,[],[],None,cfg)
    with pytest.raises(RuntimeError,match='fixture exit'):
        with f.feedback_session():
            assert jc.bounded_context(ctx,[],[],None,cfg)==expected
            with pytest.raises(RuntimeError,match='already active'):
                with f.feedback_session():pass
            raise RuntimeError('fixture exit')
    assert jc.bounded_context is original_context and js.combination_feedback is original_combo


def test_actual_c47_full_maps_fit_after_feedback_revision():
    fixture=json.loads((ROOT/'cluster/fixtures/context_budget_C47.json').read_text())
    cfg=JointConfig.model_validate(fixture['config'])
    from cluster.context_presentation import pack
    ctx=pack(fixture['base']);ctx['feedback_version']=f.VERSION
    got=f.bounded_context(ctx,fixture['history'],[],fixture['diagnostics'],cfg)
    assert digest(jc.unpack_diagnostics(got['fit_diagnostics']))==digest(fixture['diagnostics'])
    assert len(jc.encoded(got))<cfg.context_bytes-jc.TRANSPORT_RESERVE

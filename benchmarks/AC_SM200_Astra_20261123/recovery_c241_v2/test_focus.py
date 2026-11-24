import copy
import pytest

from cluster.context_presentation import pack, unpack
from dm_discovery.schemas import digest
from focused_history import conditional_leaders, focus_context, MAX_HISTORY_ROWS


def point(scenario, null, q, reward):
    return dict(q=q,reward=reward,background_scenario=scenario,paired_null_hash=null)


def source(n, scenario='reference', null='matched', q=1.0):
    return dict(round=n,family='fermion',branch='endo',sm_choice=dict(kind='dm_plus_background',scenario=scenario,focus='neutron'),
                best_q=point(scenario,null,q,q-0.3),best_reward=point(scenario,null,q-0.05,q-0.1))


def base(history):
    rows = [dict(round=r['round'],kind=r['sm_choice']['kind'],scenario=r['sm_choice']['scenario'],
                 focus=r['sm_choice']['focus'],q=(r.get('best_q') or {}).get('q'),
                 reward=(r.get('best_q') or {}).get('reward'),status=None,record_hash=digest(r))
            for r in history if r.get('sm_choice')]
    return dict(sm_competition=dict(history=rows,latest_background_fits={'reference':'sentinel'},
                registry_hash='registry',recent_process_fits=[{'round':3,'detail':[0,9]}]),policy={'allowed':[]},
                agent_structure={'eligible_cells':[{'family':'vector','branch':'endo'}]},memory_hash='original')


def test_reduce_repetition_keep_leaders_negative_evidence_and_exact_context_elsewhere():
    history=[source(i,q=22.0 if i==2 else 1.0) for i in range(1,75)]
    history[0]=source(1,'joint_SM','joint',7.0)
    history[3]=source(4,q=21.98)
    history[3]['best_reward']=point('reference','matched',21.97,21.96)
    history[1]['best_reward']=point('reference','matched',21.95,21.80)
    history[5]=dict(round=6,provider_failure={'http_status':503,'outcome_unknown':True})
    history[6]=dict(round=7,validation_error='proposal_transport: missing fields')
    original=base(history)
    view=unpack(focus_context(pack(original),history))
    summary=view.pop('sm_history_selection')
    rows=view['sm_competition']['history']
    assert len(rows)==MAX_HISTORY_ROWS and len(rows)+summary['omitted_rows']==summary['original_rows']==72
    assert {1,2,4,71,72,73,74} <= {r['round'] for r in rows}
    assert summary['archive_hash']==digest(history) and summary['selected_rows_hash']==digest(rows)
    assert {(r['round'],r['category']) for r in summary['recent_distinct_errors']}=={(6,'provider_unknown'),(7,'invalid_proposal')}
    assert [(g['scenario'],g['q']['round'],g['reward']['round']) for g in summary['conditional_leaders']]==[
        ('joint_SM',1,1),('reference',2,4)]
    winners=summary['conditional_leaders'][1]
    assert (winners['q']['q'],winners['q']['reward'])==(22.0,21.7)
    assert (winners['reward']['q'],winners['reward']['reward'])==(21.97,21.96)
    view['sm_competition']['history']=original['sm_competition']['history']
    assert view==original


def test_same_scenario_with_two_nulls_keeps_separate_leaders():
    h=[source(1,null='x',q=10),source(2,null='y',q=17)]
    assert [(v['paired_null_hash'],v['q']['round']) for v in conditional_leaders(h)]==[('x',1),('y',2)]


@pytest.mark.parametrize('change',['row_hash','changed_score','missing','reorder','different_null','wrong_scenario'])
def test_rejects_changed_or_unmatched_evidence(change):
    h=[source(i) for i in range(1,4)]
    view=base(h)
    if change=='row_hash':view['sm_competition']['history'][0]['record_hash']='changed'
    if change=='changed_score':view['sm_competition']['history'][0]['q']=100
    if change=='missing':view['sm_competition']['history'].pop()
    if change=='reorder':view['sm_competition']['history'].reverse()
    if change in ('different_null','wrong_scenario'):
        h[0]['best_q']['paired_null_hash' if change=='different_null' else 'background_scenario']=None
        view=base(h)
    with pytest.raises(ValueError):focus_context(view,h)


def test_deterministic_and_complete_for_small_history_without_changing_checkpoint():
    h=[source(i) for i in range(1,6)]
    obj=base(h)
    frozen=copy.deepcopy((obj,h))
    v=focus_context(obj,h)
    assert v==focus_context(obj,h) and frozen==(obj,h)
    assert unpack(v)['sm_history_selection']['omitted_rows']==0


def test_empty_hypotheses_preserve_unscored_error_without_fake_scores():
    h=[dict(round=1,validation_error='proposal_transport: sample')]
    selection=unpack(focus_context(base(h),h))['sm_history_selection']
    assert selection['archived_rounds']==1 and selection['selected_rows']==0 and not selection['conditional_leaders']
    assert len(selection['recent_distinct_errors'])==1 and 'q' not in selection['recent_distinct_errors'][0]

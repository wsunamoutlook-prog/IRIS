"""Synthetic, offline tests of C structure choice and exact charged accounting."""
import copy
import json
from pathlib import Path

import pytest

from dm_discovery.agent_structure import cells,build_context,mock_proposal,resolve,coverage
from dm_discovery.joint_policy import JointConfig,validate_proposal
from dm_discovery.novel_theory import descriptor
from dm_discovery.three_spin_policy import catalog
from dm_discovery.schemas import digest
from cluster.c_agent_structure import config,context_factory,run
from cluster.c_novelty_20261029 import BoundaryPause

ROOT=Path(__file__).resolve().parents[1]


def context(tmp_path,r=1,history=None):
    return context_factory()(config(100,1),r,catalog(),history or [],tmp_path,{})


def covered_history():
    """Metadata fixture only, not 54000 evaluated points or a claimed search."""
    inv=catalog();rows=[]
    for i,c in enumerate(cells('54'),1):
        allowed=[r for r in inv if r['family']==c['family']]
        k=0 if c['interaction_class']=='P' else 2 if c['contact_cardinality']=='multi' else 1
        selected=[dict(tensor_id=r['id'],degree=0,proton0=.5,neutron0=.5,proton1=0.,neutron1=0.) for r in allowed[:k]]
        n=c['pole_count'] or (0 if c['interaction_class']=='C' else 1)
        rows.append(dict(round=i,family=c['family'],branch=c['branch'],selected=selected,
            poles=[{'id':'phi'+str(j)} for j in range(n)],
            structure_id=descriptor(c['family'],c['branch'],selected,n)['structure_id'],
            points_ref={'path':f'points/{i:04d}.json','hash':'0'*64},
            evaluations=1000,outcome_counts={'scored':1000},best_q=None,
            policy={'agent_structure_cell':c['id']}))
    return rows


def accept(raw,ctx):
    seen={s for r in ctx['agent_structure']['coverage'].values() for s in r['structure_ids']}
    native,bound=resolve(raw,ctx,config(100,1),seen)
    p,items,_=validate_proposal(native,bound,config(100,1),seen)
    return p,items,bound


def test_c_coverage_is_shared_but_point_budget_is_1000(tmp_path):
    history=covered_history()
    assert len(history)==54
    for r in range(55,71):
        c=context(tmp_path,r,history);spec=c['agent_structure']
        assert not spec['startup'] and spec['completed_cells']==54
        assert spec['exploration']==((r-1)%4==0)
        assert len(spec['eligible_cells'])==(1 if spec['exploration'] else 54)
        assert c['policy']['forced_support'] is None and c['policy']['forced_degrees'] is None
        assert 'novelty' not in c['policy'] and 'de_allocation' not in c
    partial=copy.deepcopy(history);partial[0]['evaluations']=999
    assert context(tmp_path,55,partial)['agent_structure']['completed_cells']==53
    failed=copy.deepcopy(history);failed[0].update(points_ref=None,validation_error='synthetic')
    assert context(tmp_path,55,failed)['agent_structure']['completed_cells']==53
    failed[0].update(points_ref=history[0]['points_ref'],outcome_counts={'numerical_unresolved':1000})
    count=coverage(failed,cells('54'),1000)[cells('54')[0]['id']]
    assert count['completed_batches']==1 and count['scored_points']==0


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('branch',['elastic','endo','exo'])
def test_agent_changes_spin_branch_and_support_outside_former_frontier(tmp_path,family,branch):
    c=context(tmp_path,56,covered_history())
    # A synthetic legal degree-1 direction, never imported winner parameters.
    selected=next(r for r in c['agent_structure']['registry'] if r['family']==family and branch in r['pilot_branches'] and r['max_degree']==1)
    raw=mock_proposal(c);raw.update(family=family,branch=branch)
    for p in raw['points']:
        p['splitting_coordinate']=0. if branch=='elastic' else .2
        p['selected']=[dict(tensor_id=selected['id'],degree=1,proton0=.4,neutron0=.2,proton1=.3,neutron1=-.1)]
    p,items,bound=accept(raw,c)
    assert len(items)==750 and all(x.family==family for x in items)
    assert bound['policy']['branch']==branch
    assert bound['agent_selection']['request_context_hash']==digest(c)
    assert c['policy']['family']=='scalar' and c['policy']['branch']=='elastic'
    delta=items[0].card().delta_keV
    assert delta==0 if branch=='elastic' else delta>0 if branch=='endo' else delta<0


def test_c_revisits_after_coverage_without_global_exhaustion(tmp_path):
    c=context(tmp_path,56,covered_history());raw=mock_proposal(c)
    sid=c['agent_structure']['coverage'][cells('54')[0]['id']]['structure_ids'][0]
    raw.update(mode='revisit',revisit_structure=sid)
    accept(raw,c)
    exploration=context(tmp_path,57,covered_history())
    raw.update(round=57,memory_hash=exploration['memory_hash'])
    with pytest.raises(ValueError,match='unseen'):accept(raw,exploration)


@pytest.mark.parametrize('change',['short','duplicate','mixed','stale','weight','allocation','degree','missing_strict'])
def test_c_native_guard_rejects_bad_batches(tmp_path,change):
    c=context(tmp_path);raw=mock_proposal(c)
    if change=='short':raw['points'].pop()
    elif change=='duplicate':raw['points'][1]=dict(raw['points'][0],label='a1')
    elif change=='mixed':raw['points'][-1]['selected'][0]['degree']=1
    elif change=='stale':raw['round']=2
    elif change=='weight':raw['mode']='weighted'
    elif change=='allocation':raw['k_weights']=[dict(key='1',value=1.)]
    elif change=='degree':raw['points'][-1]['selected'][0]['proton1']=.1
    else:c.pop('explicit_agent_point_requirement')
    with pytest.raises(ValueError):accept(raw,c)


def test_c_graph_exact_budget_origins_and_no_retroactive_resume(tmp_path):
    out=tmp_path/'C'
    first=run(ROOT,out,rounds=2,workers=1,pause_after_round=True)
    assert first['status']=='paused' and first['point_evaluations']==1000
    saved=(out/'work.jsonl').read_bytes()
    result=run(ROOT,out,rounds=2,workers=1,resume=True)
    assert result['status']=='completed' and result['point_evaluations']==2000
    assert result['mock_calls']==2 and result['api_calls_reserved']==0
    assert result['inference_tier']=='synthetic_test' and result['global_pvalue'] is None
    assert result['main_search_arm']=='C'
    assert (out/'work.jsonl').read_bytes().startswith(saved)
    for r in (1,2):
        row=json.loads((out/f'rounds/{r:04d}.json').read_text())
        request=json.loads((out/f'contexts/{r:04d}.json').read_text())
        initial=json.loads((out/f'initial_points/{r:04d}.json').read_text())
        assert initial['agent_points']==750 and initial['broad_points']==250
        assert len({tuple(x) for x in initial['population']})==1000
        assert row['evaluations']==1000 and row['agent_selection']['selected_by']=='agent'
        assert row['agent_selection']['request_context_hash']==digest(request)
        assert row['proposal_diagnostic']['added_broad_points']==0
    saved=(out/'work.jsonl').read_bytes()
    assert run(ROOT,out,rounds=2,workers=1,resume=True)['reserved_work']==result['reserved_work']
    assert (out/'work.jsonl').read_bytes()==saved
    with pytest.raises((ValueError,RuntimeError),match='[Ii]mmutable'):
        run(ROOT,out,rounds=2,coverage_detail='27',workers=1,resume=True)


def test_c_invalid_reply_charged_once_and_resume_still_pauses(tmp_path):
    from dm_discovery.joint_search import MockProvider
    class Invalid(MockProvider):
        def __init__(self):self.calls=0
        def propose(self,c,s):
            self.calls+=1
            return dict(text='{}',mock=True,transport_attempted=False,response_received=False)
    provider=Invalid();out=tmp_path/'bad'
    with pytest.raises(BoundaryPause,match='charged_no_retry'):
        run(ROOT,out,rounds=3,workers=1,provider=provider)
    assert provider.calls==1
    first=json.loads((out/'rounds/0001.json').read_text())
    assert first['validation_error'] and first['points_ref'] is None
    ledger=(out/'work.jsonl').read_bytes()
    with pytest.raises(BoundaryPause,match='charged_no_retry'):
        run(ROOT,out,rounds=3,workers=1,provider=provider,resume=True)
    assert provider.calls==1 and (out/'work.jsonl').read_bytes()==ledger
    assert not list((out/'points').glob('*.json')) if (out/'points').exists() else True


def test_c_protocol_and_original_configuration_remain_separate(tmp_path):
    from dm_discovery import joint_search as js
    from cluster.c_novelty_20261029 import config as legacy
    assert legacy(100).structure_policy=='novelty_first_v1'
    cfg=config(100)
    assert cfg.agent_points==750 and cfg.points_per_round==1000 and cfg.point_budget==100000
    with pytest.raises(ValueError,match='explicit immutable'):
        js.run(ROOT,cfg,tmp_path/'missing')
    for changes in ({'arm':'A'},{'pole_search':False},{'batch_size':100}):
        with pytest.raises(ValueError):JointConfig.model_validate(dict(cfg.model_dump(),**changes))

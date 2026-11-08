"""Offline protocol tests. All scores/coverage records here are synthetic."""
import copy
import json
from pathlib import Path

import pytest

from dm_discovery.agent_structure import (VERSION,build_context,cells,contains,coverage,
    category_size,mock_proposal,resolve,response_schema)
from dm_discovery.joint_policy import JointConfig,validate_proposal,structure_id
from dm_discovery.three_spin_policy import catalog
from dm_discovery.schemas import digest
from cluster.a_agent_structure import config,context_factory,run

ROOT=Path(__file__).resolve().parents[1]


def ctx(tmp_path,r=1,history=None,detail='54'):
    return build_context(config(100,1),r,catalog(),history or [],tmp_path,{},detail=detail)


def accept(raw,context):
    history={s for r in context['agent_structure']['coverage'].values() for s in r['structure_ids']}
    native,resolved=resolve(raw,context,config(100,1),history)
    p,items,_=validate_proposal(native,resolved,config(100,1),history)
    return p,items,resolved


def row(raw,context,outcome='scored'):
    p,items,resolved=accept(raw,context)
    pt=p.points[0]
    return dict(round=context['round'],family=raw['family'],branch=raw['branch'],
        selected=[s.model_dump(mode='json') for s in pt.selected],
        poles=[p.model_dump(mode='json') for p in pt.poles],
        structure_id=structure_id(raw['branch'],pt,raw['family']),policy=resolved['policy'],
        points_ref={'path':f'points/{context["round"]:04d}.json','hash':'0'*64},
        evaluations=400,outcome_counts={outcome:400},
        best_q=dict(status='scored',q=1.,reward=.5) if outcome=='scored' else None)


def covered(tmp_path,detail='54'):
    history=[]
    for r in range(1,int(detail)+1):
        context=ctx(tmp_path,r,history,detail)
        raw=mock_proposal(context)
        history.append(row(raw,context))
    return history


@pytest.mark.parametrize('detail',['27','54'])
def test_full_coverage_then_preferences_and_nonstarvable_quarter(tmp_path,detail):
    history=covered(tmp_path,detail)
    counts=coverage(history,cells(detail),400)
    assert all(v['completed_batches']==1 for v in counts.values())
    for r in range(int(detail)+1,int(detail)+17):
        context=ctx(tmp_path,r,history,detail)
        spec=context['agent_structure']
        assert not spec['startup']
        assert spec['exploration']==((r-1)%4==0)
        assert len(spec['eligible_cells'])==(1 if spec['exploration'] else int(detail))
        assert context['policy']['forced_support'] is None
        assert context['policy']['forced_degrees'] is None
    late=[ctx(tmp_path,r,history,detail)['agent_structure']['exploration']
          for r in range(int(detail)+1,int(detail)+17)]
    assert all(sum(late[i:i+4])==1 for i in range(0,16,4))


def test_coverage_failures_do_not_complete_cells_or_freeze_every_family(tmp_path):
    a=ctx(tmp_path)
    failed=dict(round=1,family='scalar',branch='elastic',policy=a['policy'],
                validation_error='synthetic malformed proposal',points_ref=None)
    b=ctx(tmp_path,2,[failed])
    assert b['agent_structure']['completed_cells']==0
    assert b['agent_structure']['eligible_cells'][0]['family']=='fermion'
    attempted=row(mock_proposal(a),a,'numerical_unresolved')
    c=ctx(tmp_path,2,[attempted])
    count=c['agent_structure']['coverage'][a['agent_structure']['eligible_cells'][0]['id']]
    assert count['completed_batches']==1 and count['scored_points']==0 and count['best'] is None
    incomplete=dict(attempted,evaluations=399)
    assert ctx(tmp_path,2,[incomplete])['agent_structure']['completed_cells']==0
    with pytest.raises(ValueError,match='accounting'):
        ctx(tmp_path,2,[dict(attempted,outcome_counts={'scored':399})])
    with pytest.raises(ValueError,match='identity'):
        ctx(tmp_path,2,[dict(attempted,structure_id='forged')])


def test_agent_chooses_support_and_degree_and_old_champion_structure_is_legal(tmp_path):
    context=ctx(tmp_path)
    a=mock_proposal(context)
    b=copy.deepcopy(a)
    b['points'][0]['selected']=[dict(tensor_id='s0_S',degree=1,proton0=.4,
        neutron0=.2,proton1=.3,neutron1=-.1)]
    _,items_a,_=accept(a,context)
    _,items_b,_=accept(b,context)
    assert items_a[0].card().identity!=items_b[0].card().identity
    # Reach the scalar endothermic multiple-contact category without importing
    # any historical fitted parameter or q value.
    history=[]
    for r in range(1,14):
        context=ctx(tmp_path,r,history)
        proposal=mock_proposal(context)
        if r<13:history.append(row(proposal,context))
    proposal['points'][0]['selected']=[dict(tensor_id='s0_'+name,degree=1,
        proton0=.4,neutron0=.2,proton1=.3,neutron1=-.1) for name in ('S','P','DV')]
    p,items,_=accept(proposal,context)
    assert proposal['family']=='scalar' and proposal['branch']=='endo'
    assert len(items[0].coordinates)==14
    assert {t.direction for t in items[0].card().terms}=={'S','P','DV'}
    assert all(s.degree==1 for s in p.points[0].selected)


def test_exploitation_changes_family_branch_class_and_records_choice(tmp_path):
    history=covered(tmp_path)
    context=ctx(tmp_path,54+2,history)
    assert not context['agent_structure']['exploration']
    # The coordinator's example is scalar/elastic. The model chooses vector/endo.
    raw=mock_proposal(context)
    raw.update(family='vector',branch='endo')
    raw['points'][0].update(splitting_coordinate=.2,selected=[dict(
        tensor_id='s1_I_S',degree=1,proton0=.4,neutron0=.2,proton1=.3,neutron1=-.1)])
    p,items,resolved=accept(raw,context)
    assert items[0].family=='vector' and items[0].card().delta_keV>0
    assert resolved['policy']['branch']=='endo'
    assert resolved['agent_selection']['request_context_hash']==digest(context)
    assert context['policy']['family']=='scalar'  # original request never overwritten
    assert context['policy']['branch']=='elastic'


@pytest.mark.parametrize('change',[
    {'family':'vector'}, {'branch':'exo'}, {'round':2}, {'memory_hash':'f'*64}])
def test_startup_scope_and_stale_metadata_rejected(tmp_path,change):
    context=ctx(tmp_path)
    raw=mock_proposal(context);raw.update(change)
    with pytest.raises(ValueError):accept(raw,context)


def test_native_bounds_undeclared_terms_and_degrees_still_enforced(tmp_path):
    context=ctx(tmp_path)
    for key,value in [('tensor_id','made_up'),('degree',2),('proton0',100.)]:
        raw=mock_proposal(context);raw['points'][0]['selected'][0][key]=value
        with pytest.raises(ValueError):accept(raw,context)
    raw=mock_proposal(context);raw['points'][0]['selected']*=2
    with pytest.raises(ValueError):accept(raw,context)


def test_exploration_rejects_revisit_until_local_category_exhausted(tmp_path):
    history=covered(tmp_path)
    context=ctx(tmp_path,57,history)
    raw=mock_proposal(context)
    sid=history[0]['structure_id']
    raw.update(mode='revisit',revisit_structure=sid)
    with pytest.raises(ValueError,match='unseen'):
        accept(raw,context)
    # A pure-one-pole category has one declared structural signature, although
    # its parameter space remains continuous and is not physically exhausted.
    spec=context['agent_structure']
    pole_cell=next(c for c in cells('54') if c['family']=='scalar' and c['branch']=='elastic'
                   and c['interaction_class']=='P' and c['pole_count']==1)
    context=copy.deepcopy(context);context['agent_structure']['eligible_cells']=[pole_cell]
    context['agent_structure']['category_universe_sizes']={pole_cell['id']:'1'}
    raw=mock_proposal(context)
    raw.update(mode='revisit',revisit_structure=spec['coverage'][pole_cell['id']]['structure_ids'][0])
    accept(raw,context)


def test_no_retroactive_fixed_schedule_resume_and_exact_mock_accounting(tmp_path):
    from dm_discovery import joint_search as js
    out=tmp_path/'adaptive'
    first=run(ROOT,out,rounds=3,coverage_detail='54',workers=1,pause_after_round=True)
    assert first['status']=='paused' and first['point_evaluations']==400
    assert first['mock_calls']==1 and first['api_calls_reserved']==0
    journal=(out/'work.jsonl').read_bytes()
    result=run(ROOT,out,rounds=3,coverage_detail='54',workers=1,resume=True)
    assert result['status']=='completed' and result['point_evaluations']==1200
    assert result['inference_tier']=='synthetic_test' and result['global_pvalue'] is None
    assert result['main_search_arm']=='A'
    assert result['mock_calls']==3 and result['api_calls_reserved']==0
    assert (out/'work.jsonl').read_bytes().startswith(journal)
    for r in range(1,4):
        saved=json.loads((out/f'rounds/{r:04d}.json').read_text())
        request=json.loads((out/f'contexts/{r:04d}.json').read_text())
        assert saved['evaluations']==400 and saved['agent_selection']['selected_by']=='agent'
        assert saved['agent_selection']['request_context_hash']==digest(request)
    journal=(out/'work.jsonl').read_bytes()
    again=run(ROOT,out,rounds=3,coverage_detail='54',workers=1,resume=True)
    assert again['reserved_work']==result['reserved_work']
    assert (out/'work.jsonl').read_bytes()==journal
    with pytest.raises((ValueError,RuntimeError),match='[Ii]mmutable'):
        run(ROOT,out,rounds=3,coverage_detail='27',workers=1,resume=True)
    with pytest.raises(ValueError,match='explicit immutable'):
        js.run(ROOT,config(3,1),tmp_path/'missing_protocol')


def test_sonnet_outbound_permissions_and_schema(tmp_path):
    from cluster.joint_sonnet import SonnetProvider,MODEL
    context=ctx(tmp_path)
    raw=mock_proposal(context)
    sent=[]
    def transport(endpoint,key,payload=None):
        if endpoint.startswith('models/'):return {'id':MODEL}
        sent.append(payload)
        return dict(model=MODEL,id='synthetic_response',content=[dict(type='text',text=json.dumps(raw))],stop_reason='end_turn',usage={})
    provider=SonnetProvider('offline-placeholder',arm='A',transport=transport)
    result=provider.propose(context,response_schema())
    assert 'family' in sent[0]['output_config']['format']['schema']['required']
    assert 'branch' in sent[0]['output_config']['format']['schema']['required']
    assert 'You select the amplitude structure' in sent[0]['system']
    assert 'Obey fixed support, degrees, pole IDs' not in sent[0]['system']
    body=json.loads(sent[0]['messages'][0]['content'])
    assert 'no shared fixed schedule applies' in body['output_contract']['concise']
    assert json.loads(result['text'])==raw


def test_configuration_is_opt_in_and_budget_is_not_renewed():
    assert config(100).points_per_round==400 and config(100).point_budget==40000
    for arm in ('B','C','D'):
        with pytest.raises(ValueError,match='Agent structural'):
            JointConfig(arm=arm,theory_scope='three_spin_contact',pole_search=True,structure_policy='agent_structure_v1')
    with pytest.raises(ValueError,match='explicitly'):
        cells('arbitrary')


def test_real_graph_postcoverage_choice_and_rejected_call_accounting(tmp_path):
    from dm_discovery import joint_search as js
    class Provider(js.MockProvider):
        def propose(self,context,schema):
            if context['round']==1:
                return dict(text='{}',mock=True,transport_attempted=False,response_received=False)
            raw=mock_proposal(context)
            if not context['agent_structure']['startup']:
                raw.update(family='vector',branch='endo')
                raw['points'][0].update(splitting_coordinate=.2,selected=[dict(
                    tensor_id='s1_I_S',degree=1,proton0=.4,neutron0=.2,proton1=.3,neutron1=-.1)],poles=[])
            return dict(text=json.dumps(raw),mock=True,transport_attempted=False,response_received=False)
    # Smaller synthetic allocations exercise the full state machine; production
    # A's runner still always configures exactly 400 points per batch.
    cfg=config(56,1).model_copy(update=dict(population=5,generations=0,point_budget=280))
    result=js.run(ROOT,cfg,tmp_path/'graph',provider=Provider(),
        context_factory=context_factory('54'),protocol=dict(version=VERSION,test='synthetic_coverage'))
    assert result['status']=='completed' and result['mock_calls']==56
    assert result['api_calls_reserved']==0 and result['point_evaluations']==55*5
    first=json.loads((tmp_path/'graph/rounds/0001.json').read_text())
    assert first['validation_error'] and first['points_ref'] is None
    last=json.loads((tmp_path/'graph/rounds/0056.json').read_text())
    request=json.loads((tmp_path/'graph/contexts/0056.json').read_text())
    assert not request['agent_structure']['startup']
    assert request['agent_structure']['completed_cells']==54
    assert request['policy']['family']=='scalar'
    assert last['family']=='vector' and last['branch']=='endo'
    assert last['agent_selection']['request_context_hash']==digest(request)
    assert last['best']['card']['terms'][0]['direction']=='S'

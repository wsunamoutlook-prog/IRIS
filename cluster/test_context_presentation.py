"""Exact advisory transport and real C47 capacity regression; no paid calls."""
import copy
import json
from pathlib import Path

import pytest

from cluster.context_presentation import META, pack, unpack, wire
from dm_discovery.joint_context import bounded_context, encoded, unpack_diagnostics
from dm_discovery.joint_policy import JointConfig

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=Path(__file__).with_name('fixtures')/'context_budget_C47.json'


def sample():
    rows=[dict(round=i, tensor_id='operator_'+'a'*64,
               parameters=dict(proton0=-0.0,neutron0=1.0,proton1=1,neutron1=None),
               status='synthetic transport fixture',score=float(i),flag=False) for i in range(40)]
    return dict(memory=rows, agent_structure=dict(scoreboard=copy.deepcopy(rows),
                registry=[dict(id='operator',tensor={'h':1.0})],eligible_cells=['unchanged'],
                coverage={'unchanged':{'structure_ids':['preserve_this_id']}}),
                policy=dict(allowed=[dict(id='a',tensor={'h':1.0},max_degree=1,
                    finite_controls=copy.deepcopy(rows),scope='long description '*10)]),
                fit_diagnostics={'expected':[1.0,0.0], 'observed':[0,1]},
                contract={'dataset_hash':'unchanged'})


def test_exact_typed_roundtrip_and_binding_fields_untouched():
    original=sample();before=wire(original);packed=pack(original)
    assert META in packed and len(wire(packed))<len(before)*.6
    assert wire(unpack(json.loads(wire(packed))))==before==wire(original)
    for key in ('registry','eligible_cells','coverage'):
        assert packed['agent_structure'][key]==original['agent_structure'][key]
    for key in ('id','tensor','max_degree'):
        assert packed['policy']['allowed'][0][key]==original['policy']['allowed'][0][key]
    assert packed['fit_diagnostics']==original['fit_diagnostics']
    assert packed['contract']==original['contract']
    # Provider wire instructions are outside the explicitly hashed field scope.
    packed['response_json_schema']={'new':'wire-only field'}
    assert unpack(packed)['memory']==original['memory']


@pytest.mark.parametrize('bad',['hash','version','extra','paths','column','duplicate_column',
                               'unused_column','unused_value','cycle','reference','bool_reference','row_width'])
def test_corruption_is_rejected_before_transport(bad):
    value=pack(sample());meta=value[META]
    if bad=='hash':meta['original_hash']='bad'
    elif bad=='version':meta['version']='unknown'
    elif bad=='extra':meta['unknown']=True
    elif bad=='paths':meta['paths'].append(['contract'])
    elif bad=='column':meta['columns'][0][0]=False
    elif bad=='duplicate_column':meta['columns'][0].append(meta['columns'][0][0])
    elif bad=='unused_column':meta['columns'].append(['unused'])
    elif bad=='unused_value':meta['values'].append('unused')
    elif bad=='cycle':meta['values'][0]={'$v':0};value['memory']={'$v':0}
    elif bad=='reference':value['memory']={'$v':10**30}
    elif bad=='bool_reference':value['memory']={'$v':True}
    elif bad=='row_width':value['memory']={'$r':[0,[]]}
    with pytest.raises(ValueError):unpack(value)


@pytest.mark.parametrize('bad',[{'$v':0}, {'$r':[0,[]]}, {'$t':[0,[]]}, float('nan')])
def test_original_reserved_markers_and_nonfinite_data_are_not_repaired(bad):
    value=sample();value['memory'].append(bad)
    with pytest.raises(ValueError):pack(value)


def test_small_context_is_not_expanded_or_reencoded():
    value={'memory':[], 'agent_structure':{'scoreboard':[]}}
    assert pack(value) is value
    with pytest.raises(ValueError):pack(pack(sample()))


def test_actual_C47_maps_fit_without_losing_bins_or_physics_contract():
    fixture=json.loads(FIXTURE.read_text());cfg=JointConfig.model_validate(fixture['config'])
    base,history,diagnostics=(fixture[k] for k in ('base','history','diagnostics'))
    before=encoded(fixture)
    with pytest.raises(ValueError,match='Fixed contract plus complete diagnostics'):
        bounded_context(base,history,[],diagnostics,cfg)
    compact=pack(base)
    assert encoded(unpack(compact))==encoded(base)
    ctx=bounded_context(compact,history,[],diagnostics,cfg)
    assert ctx['memory_selection']['mandatory_bytes']<260000
    assert encoded(unpack_diagnostics(ctx['fit_diagnostics']))==encoded(diagnostics)
    assert sum(len(s['expected']) for s in diagnostics['samples'])==2869
    assert encoded(fixture)==before


def test_current_native_750_point_response_and_outbound_diagnostics_unchanged():
    from cluster.joint_sonnet import SonnetProvider,MODEL,named_base_from_vector
    from cluster.sm_sonnet_transport import encode
    from cluster.c_agent_transport import wire_schema
    from dm_discovery.agent_structure import mock_proposal,response_schema
    from dm_discovery.sm_competition import wrap,envelope_schema,unwrap
    from dm_discovery.joint_transport import encode_proposal
    fixture=json.loads(FIXTURE.read_text());cfg=JointConfig.model_validate(fixture['config'])
    ctx=bounded_context(pack(fixture['base']),fixture['history'],[],fixture['diagnostics'],cfg)
    native=mock_proposal(ctx);raw=wrap(ctx,named_base_from_vector(encode_proposal(native)))
    schema=envelope_schema(wire_schema(ctx));sent=[]
    def transport(path,key,payload):
        sent.append(payload);wire_ctx=json.loads(payload['messages'][0]['content'])
        unpack(wire_ctx)
        assert encoded(unpack_diagnostics(wire_ctx['fit_diagnostics']))==encoded(fixture['diagnostics'])
        assert len(payload['messages'][0]['content'].encode())<=300000
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(encode(raw,schema)))])
    reply=SonnetProvider('offline-placeholder',arm='C',transport=transport,
                         sm_wire=True,sm_json_prompt=True).propose(ctx,envelope_schema(response_schema()))
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    _,decoded=unwrap(json.loads(reply['text']),ctx)
    assert decoded==native and len(decoded['points'])==750 and len(sent)==1


def test_only_verified_local_capacity_failures_are_isolated(tmp_path):
    from cluster import ac_sm200_20261103 as driver
    fixture=json.loads(FIXTURE.read_text());cfg=JointConfig.model_validate(fixture['config'])
    try:bounded_context(fixture['base'],fixture['history'],[],fixture['diagnostics'],cfg)
    except ValueError as exc:assert driver.local_context_capacity_error(exc)
    else:pytest.fail('The original C47 overflow was not reproduced')
    # Matching prose from an unrelated site must never reclassify an unknown fault.
    try:raise ValueError('Fixed contract plus complete diagnostics need 400000 bytes')
    except ValueError as exc:assert not driver.local_context_capacity_error(exc)
    driver.mark_fault(tmp_path,'C',{'kind':'local_context_capacity_failure'},local_context=True)
    assert (tmp_path/'STOP_CONTEXT_C.json').exists() and not (tmp_path/'STOP_AC.json').exists()
    driver.mark_fault(tmp_path,'A',{'kind':'unknown_integrity_failure'})
    assert (tmp_path/'STOP_AC.json').exists()


@pytest.mark.parametrize('arm',['A','C'])
def test_round_200_dense_synthetic_history_keeps_complete_evidence(tmp_path,monkeypatch,arm):
    """Stress fixture, never an experimental result or imported search history."""
    import runpy
    from cluster import ac_sm200_20261103 as driver
    from dm_discovery.agent_structure import mock_proposal
    # Synthetic scoreboard entries have no on-disk experiment results.
    # Real ledger/point validation is exercised by the continuation tests.
    monkeypatch.setattr(driver,'fault',lambda *args:None)
    helpers=runpy.run_path(str(ROOT/'tests/test_agent_structure.py'))
    first=helpers['covered'](tmp_path)
    context=helpers['ctx'](tmp_path,56,first)
    raw=mock_proposal(context);raw.update(family='fermion',branch='endo')
    raw['points'][0].update(splitting_coordinate=.25,selected=[
        dict(tensor_id=r['id'],degree=r['max_degree'],proton0=.4,neutron0=.2,
             proton1=.3 if r['max_degree'] else 0.,neutron1=-.1 if r['max_degree'] else 0.)
        for r in context['agent_structure']['registry'] if r['family']=='fermion'])
    dense=helpers['row'](raw,context)
    _,items,_=helpers['accept'](raw,context)
    dense['best_q']['card']=items[0].card().model_dump(mode='json')
    history=[]
    for i in range(199):
        if i<54:
            row=copy.deepcopy(first[i])
        else:
            varied=copy.deepcopy(raw);bit=0
            for entry in varied['points'][0]['selected']:
                if entry['degree']:
                    entry['degree']=((i-54)>>bit)&1;bit+=1
                    if not entry['degree']:entry.update(proton1=0.,neutron1=0.)
            row=helpers['row'](varied,context)
            _,items,_=helpers['accept'](varied,context)
            row['best_q']['card']=items[0].card().model_dump(mode='json')
        row['round']=i+1;row['evaluations']=400 if arm=='A' else 1000
        row['outcome_counts']={'scored':row['evaluations']}
        row['sm_choice']=dict(kind='dm_plus_background',scenario='reference',focus='neutron',
            rationale=f'Synthetic capacity stress row {i+1}; no measured inference.',
            companion_prediction='Synthetic fixture only.',required_inputs=[],process=None)
        if i>=54:
            row['best_q']['q']=1.+i/1000;row['best_q']['reward']=.5+i/1000
            row['best_q']['card']['mass_GeV']=300.+i
        history.append(row)
    fixture=json.loads(FIXTURE.read_text());cfg=driver.config(arm,workers=1)
    ctx=driver.guarded_context(ROOT,tmp_path,arm)(cfg,200,fixture['inventory'],history,
        tmp_path,fixture['base']['contract'])
    restored=unpack(ctx)
    if arm=='A':
        from cluster.a_agent_structure import context_factory
        original=context_factory('54',encode_history=False)(cfg,200,fixture['inventory'],
            history,tmp_path,fixture['base']['contract'])
        assert encoded(restored['memory'])==encoded(original['memory'])
    else:
        ctx=bounded_context(ctx,history,[],fixture['diagnostics'],cfg)
        assert encoded(unpack_diagnostics(ctx['fit_diagnostics']))==encoded(fixture['diagnostics'])
        assert ctx['memory_selection']['mandatory_bytes']<260000
    from cluster.context_presentation import SCOREBOARD_POLICY
    from dm_discovery.schemas import digest
    selected=restored['agent_structure']['scoreboard']
    proof=restored['agent_structure']['scoreboard_selection']
    assert proof['original_rows']==199 and proof['retained_rows']==len(selected)<=64
    assert proof['retained_hash']==digest(selected) and proof['encoded_view_bytes']<=SCOREBOARD_POLICY['max_bytes']
    assert proof['omitted_rows']==199-len(selected)
    assert len({row['structure_id'] for row in history[54:]})==145
    seen={s for cell in restored['agent_structure']['coverage'].values() for s in cell['structure_ids']}
    assert seen=={row['structure_id'] for row in history}
    assert len(encoded(ctx))<292000
    assert len(mock_proposal(ctx)['points'])==(1 if arm=='A' else 750)


def test_bounded_scoreboard_is_explicit_deterministic_and_retains_recent_and_best():
    from cluster.context_presentation import bound_scoreboard,SCOREBOARD_POLICY
    from dm_discovery.schemas import digest
    rows=[dict(round=i+1,family='scalar',branch='elastic',background_scenario='reference',
        support=[[f'operator_{j:064d}',i%2] for j in range(20)],poles=0,
        q=1000. if i==0 else i/100, reward=900. if i==0 else i/100-.2,
        structure_id=f'{i:064d}',record_hash=f'{i+1000:064d}') for i in range(199)]
    original=dict(agent_structure=dict(scoreboard=rows,coverage={'all_ids':[r['structure_id'] for r in rows]},
        registry=['unchanged'],eligible_cells=['unchanged']),fit_diagnostics={'all_bins':'unchanged'})
    before=wire(original);selected=bound_scoreboard(original)
    assert wire(selected)==wire(bound_scoreboard(original)) and wire(original)==before
    spec=selected['agent_structure'];proof=spec['scoreboard_selection']
    assert proof['original_hash']==digest(rows) and proof['original_rows']==199
    assert {1,198,199}.issubset(proof['retained_rounds'])
    assert proof['retained_rows']<=64 and proof['encoded_view_bytes']<=SCOREBOARD_POLICY['max_bytes']
    assert spec['scoreboard']==[r for r in rows if r['round'] in proof['retained_rounds']]
    for key in ('coverage','registry','eligible_cells'):assert spec[key]==original['agent_structure'][key]
    assert selected['fit_diagnostics']==original['fit_diagnostics']

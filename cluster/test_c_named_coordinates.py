"""No paid calls; lossless coordinate transport, unchanged rejection and budgets."""
import copy
import json
from pathlib import Path
import pytest
from cluster import joint_sonnet as tr
from dm_discovery.joint_policy import JointConfig
from dm_discovery.three_spin_policy import base_context,catalog
from dm_discovery.novel_theory import descriptor,mock_proposal
from dm_discovery.joint_transport import encode_proposal


def fixture(tmp_path,family='fermion',contacts=True,poles=1,large=False):
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        structure_policy='novelty_first_v1',rounds=2,api_budget=2,
        batch_size=1000,point_budget=2000)
    inv=catalog();ctx=base_context(cfg,2,inv,[],tmp_path,{})
    allowed=[r for r in inv if r['family']==family]
    selected=[dict(tensor_id=r['id'],degree=r['max_degree'] if i%2 else 0)
              for i,r in enumerate(allowed if large else allowed[:2])] if contacts else []
    entry=descriptor(family,'exo',selected,poles)
    pol=ctx['policy'];pol.update(family=family,spin={'scalar':0,'fermion':.5,'vector':1}[family],
        branch='exo',allowed=allowed,forced_support=None,forced_degrees=None)
    pol['novelty']['frontier']=[entry]
    raw=mock_proposal(ctx);wire=tr.group_rows(encode_proposal(raw))
    return ctx,wire


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('contacts,poles',[(True,0),(False,1),(True,2)])
def test_named_base_is_lossless_for_every_spin_and_class(tmp_path,family,contacts,poles):
    ctx,wire=fixture(tmp_path,family,contacts,poles)
    named=tr.named_base_from_vector(wire);before=copy.deepcopy(named)
    assert tr.expand_named_base(named)==wire
    expected,a=tr.normalize_C_wire(wire,ctx);got,b=tr.normalize_C_wire(named,ctx)
    assert got==expected and a==b and named==before
    assert b['uses_physics_scores'] is False
    assert b['fabricated_agent_points']==0


def test_large_mixed_degree_indices_and_all_frontier_guides(tmp_path):
    ctx,wire=fixture(tmp_path,large=True,poles=2)
    assert len(wire['base_row'])>97
    entry=ctx['policy']['novelty']['frontier'][0]
    ctx['policy']['novelty']['frontier'].append(descriptor('fermion','exo',[],1))
    guides=tr.novelty_coordinate_guides(ctx)
    assert len(guides['frontier'])==2
    guide=guides['frontier'][0]
    assert guide['flattened_width']==len(wire['base_row'])
    flat_indices=[0,1]
    for s,c in zip(entry['support'],guide['contacts']):
        assert c['tensor_id']==s['tensor_id']
        flat_indices.extend(c['indices'].values())
        assert (c['indices']['proton1'] in guide['fixed_zero_indices'])==(s['degree']==0)
        assert (c['indices']['neutron1'] in guide['fixed_zero_indices'])==(s['degree']==0)
    for p in guide['poles']:flat_indices.extend(p['indices'].values())
    assert flat_indices==list(range(guide['flattened_width']))
    assert guides['bounds']['point']['mass_GeV']==[1,100000]
    assert guides['bounds']['contacts']['neutron0']==[-4,4]
    assert guides['bounds']['poles']['mass_GeV']==[.01,1000]
    assert tr.expand_named_base(tr.named_base_from_vector(wire))==wire


@pytest.mark.parametrize('bad',['missing_field','missing_contact','derivative','base_mass','row_mass','row_coefficient','nonfinite'])
def test_no_silent_repair_or_relaxation(tmp_path,bad):
    ctx,wire=fixture(tmp_path);named=tr.named_base_from_vector(wire)
    if bad=='missing_field':del named['base_row']['contacts'][0]['neutron0']
    if bad=='missing_contact':named['base_row']['contacts'].pop()
    if bad=='derivative':
        i=next(i for i,s in enumerate(wire['support']) if s['degree']==0)
        named['base_row']['contacts'][i]['proton1']=1
    if bad=='base_mass':named['base_row']['mass_GeV']=500000
    if bad=='row_mass':named['rows']['r4']['r5'][-1]=[0,500000]
    if bad=='row_coefficient':named['rows']['r4']['r5'][-1]=[2,5]
    if bad=='nonfinite':named['base_row']['mass_GeV']=float('nan')
    before=copy.deepcopy(named)
    with pytest.raises(ValueError):tr.normalize_C_wire(named,ctx)
    assert repr(named)==repr(before)


def test_actual_provider_request_named_base_and_exact_mock_response(tmp_path):
    ctx,wire=fixture(tmp_path,'vector',large=True,poles=2)
    ctx['proposal_coordinate_contract']=tr.novelty_coordinate_guides(ctx)
    named=tr.named_base_from_vector(tr.ungroup_rows(wire,ctx))
    def respond(path,key,payload=None):
        if payload is None:return {'id':tr.MODEL}
        request=json.loads(payload['messages'][0]['content'])
        fmt=request['wire_format']
        assert 'proposal_coordinate_contract' not in request
        assert fmt['version']==tr.FLAT_NOVEL_VERSION
        assert 'coordinate_guide' not in fmt  # old contacts-only guide removed
        assert fmt['coordinate_contract']['frontier'][0]['flattened_width']==len(wire['base_row'])
        schema=payload['output_config']['format']['schema']['properties']['base_row']
        assert schema['type']=='object'
        assert schema['properties']['poles']['items']['properties']['dark_p']['const']==0
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=json.dumps(named))])
    provider=tr.SonnetProvider('test-credential',arm='C',transport=respond,audit_dir=tmp_path/'audit')
    result=provider.propose(ctx,{})
    assert 'provider_failure' not in result and 'format_error' not in result
    expected,_=tr.normalize_C_wire(wire,ctx)
    assert json.loads(result['text'])==expected
    receipt=json.loads((tmp_path/'audit/0002.receipt.json').read_text())
    assert receipt['row_transport_version']==tr.FLAT_NOVEL_VERSION


def test_production_context_counts_guides_before_memory_selection(tmp_path):
    from cluster.c_novelty_20261029 import config,context_factory
    from dm_discovery.joint_context import bounded_context
    cfg=config(rounds=2)
    ctx=context_factory()(cfg,2,catalog(),[],tmp_path,{})
    expected=tr.pack_coordinate_guides(tr.novelty_coordinate_guides(ctx),ctx)
    assert ctx['proposal_coordinate_contract']==expected
    packed=bounded_context(ctx,[],[],{},cfg,dict(provider_used=0,provider_limit=2,points_used=0,points_limit=2000))
    assert packed['proposal_coordinate_contract']==expected


@pytest.mark.parametrize('migration_tag',['named_coordinates_20261029','mandatory_feedback_20261029'])
def test_named_recontinuation_keeps_prior_novelty_history(tmp_path,migration_tag):
    from dm_discovery import joint_search as js
    from cluster.c_novelty_resume import clone
    from cluster.c_novelty_20261029 import context_factory,protocol
    root=Path(__file__).resolve().parents[1]
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        structure_policy='novelty_first_v1',rounds=2,api_budget=2,batch_size=1000,point_budget=2000)
    old=tmp_path/'old';new=tmp_path/'new'
    js.run(root,cfg,old,pause_after_round=True)
    (old/'contract.before_novelty.json').write_text('{"old_evidence":true}')
    (old/'novelty_continuation.json').write_text('{"old_evidence":true}')
    (old/'summary.before_novelty.json').write_text('{"old_evidence":true}')
    journal=(old/'work.jsonl').read_bytes()
    receipt=clone(root,old,new,migration_tag=migration_tag)
    assert receipt['inherited_provider_reservations']==1 and receipt['remaining_provider_slots']==1
    assert receipt['inherited_point_attempts']==1000
    for name in ('contract.before_novelty.json','novelty_continuation.json','summary.before_novelty.json'):
        assert (new/name).read_bytes()==(old/name).read_bytes()
    done=js.run(root,cfg,new,resume=True,context_factory=context_factory(),protocol=protocol(root))
    assert done['point_evaluations']==2000 and done['mock_calls']==2
    assert (new/'work.jsonl').read_bytes().startswith(journal)
    assert (old/'work.jsonl').read_bytes()==journal

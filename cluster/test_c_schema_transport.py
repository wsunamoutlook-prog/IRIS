"""Offline grammar and closed-failure recovery tests; no network or paid calls."""
import copy
import io
import json
from pathlib import Path
from urllib.error import HTTPError
import pytest
from cluster import joint_sonnet as tr
from cluster.test_c_named_coordinates import fixture
from cluster.c_novelty_resume import clone,SCHEMA_REJECTION
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig

ROOT=Path(__file__).resolve().parents[1]


def expanded_nodes(schema):
    def count(node):
        if isinstance(node,list):return sum(map(count,node))
        if not isinstance(node,dict):return 0
        if '$ref' in node:return count(schema['$defs'][node['$ref'].split('/')[-1]])
        return 1+sum(count(v) for k,v in node.items() if k!='$defs')
    return count(schema)


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
def test_flat_schema_and_all_coordinates_round_trip(tmp_path,family):
    ctx,grouped=fixture(tmp_path,family,large=True,poles=2)
    flat=tr.named_base_from_vector(tr.ungroup_rows(grouped,ctx))
    old=tr.fixed_row_schema(ctx);new=tr.novel_flat_schema(ctx)
    assert expanded_nodes(new)<expanded_nodes(old)/2
    assert new['properties']['rows']==dict(type='array',items=dict(type='array',items=dict(type='number')))
    assert not any(k.startswith('RowsLevel') for k in new.get('$defs',{}))
    other=copy.deepcopy(ctx);other['round']+=1;other['memory_hash']='f'*64
    assert tr.novel_flat_schema(other)==new  # stable compiled grammar across rounds
    expected,a=tr.normalize_C_wire(grouped,ctx);got,b=tr.normalize_C_wire(flat,ctx)
    assert got==expected and b==a and len(got['points'])==750
    def respond(path,key,payload):
        assert payload['output_config']['format']['schema']==new
        sent=json.loads(payload['messages'][0]['content'])
        assert sent['wire_format']['version']==tr.FLAT_NOVEL_VERSION
        assert sent['wire_format']['rows_layout']['format']=='single_flat_array'
        assert 'all 30 blocks' not in json.dumps(sent).lower()
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=json.dumps(flat))])
    reply=tr.SonnetProvider('offline',arm='C',transport=respond).propose(ctx,{})
    assert not reply.get('format_error') and not reply.get('provider_failure')
    assert json.loads(reply['text'])==expected


@pytest.mark.parametrize('bad',['round','memory','missing','bounds','zero','index','empty','overflow'])
def test_flat_wire_keeps_all_existing_rejections(tmp_path,bad):
    ctx,grouped=fixture(tmp_path)
    flat=tr.named_base_from_vector(tr.ungroup_rows(grouped,ctx))
    if bad=='round':flat['round']+=1
    if bad=='memory':flat['memory_hash']='f'*64
    if bad=='missing':del flat['base_row']['contacts'][0]['neutron0']
    if bad=='bounds':flat['rows'][-1]=[0,1e9]
    if bad=='zero':flat['base_row']['contacts'][0]['proton1']=.1
    if bad=='index':flat['rows'][0]=[0.0,100.]
    if bad=='empty':flat['rows']=[]
    if bad=='overflow':flat['rows']=flat['rows']*3
    before=copy.deepcopy(flat)
    with pytest.raises(ValueError):tr.normalize_C_wire(flat,ctx)
    assert flat==before  # never clip/fill physical coordinates


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
def test_all_frontier_coordinate_tables_are_lossless(tmp_path,family):
    from dm_discovery.novel_theory import descriptor
    ctx,_=fixture(tmp_path,family,large=True,poles=2)
    entry=ctx['policy']['novelty']['frontier'][0]
    ctx['policy']['novelty']['frontier']=[descriptor(family,'exo',
        [dict(s,degree=(s['degree'] if j%2 else 0)) for s in entry['support'][:i]],j)
        for i in range(1,len(entry['support'])+1) for j in range(3)]
    full=tr.novelty_coordinate_guides(ctx);before=copy.deepcopy(full)
    packed=tr.pack_coordinate_guides(full,ctx)
    assert tr.unpack_coordinate_guides(packed,ctx)==full==before
    assert tr.pack_coordinate_guides(packed,ctx)==packed
    assert len(json.dumps(packed))<len(json.dumps(full))
    for guide in packed['frontier']:
        indices=[0,1]
        for row in packed['contact_index_tables'][:guide['contact_count']]:indices.extend(row.values())
        if guide['pole_count']:
            for row in packed['pole_index_tables'][str(guide['contact_count'])][:guide['pole_count']]:indices.extend(row.values())
        assert indices==list(range(guide['flattened_width']))


def failing_campaign(tmp_path,*,unknown=False,message=SCHEMA_REJECTION):
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        structure_policy='novelty_first_v1',rounds=2,api_budget=2,
        batch_size=1000,point_budget=2000)
    def rejected(*args):
        if unknown:raise TimeoutError('outcome unknown')
        raise HTTPError(tr.API+'messages',400,'bad',{},io.BytesIO(json.dumps(
            dict(error=dict(type='invalid_request_error',message=message))).encode()))
    out=tmp_path/'old'
    result=js.run(ROOT,cfg,out,provider=tr.SonnetProvider('offline',arm='C',transport=rejected))
    assert result['status']=='blocked' and result['point_evaluations']==0
    return out,cfg


def test_only_investigated_rejection_advances_without_refund_or_replay(tmp_path):
    from cluster.c_novelty_20261029 import context_factory,protocol
    old,cfg=failing_campaign(tmp_path);new=tmp_path/'new'
    journal=(old/'work.jsonl').read_bytes();first=(old/'rounds/0001.json').read_bytes()
    with pytest.raises(ValueError,match='separate investigation'):
        clone(ROOT,old,tmp_path/'wrong_tag')
    receipt=clone(ROOT,old,new,migration_tag='schema_transport_20261029')
    assert receipt['next_round']==2 and receipt['inherited_provider_reservations']==1
    assert receipt['remaining_provider_slots']==1 and receipt['inherited_point_attempts']==0
    assert receipt['known_rejection_recovery']['action']=='advance_next_round_no_refund_no_retry'
    calls=[]
    def respond(path,key,payload):
        context=json.loads(payload['messages'][0]['content']);calls.append(context['round'])
        raw=json.loads(js.MockProvider().propose(context,{})['text'])
        from dm_discovery.joint_transport import encode_proposal
        wire=tr.named_base_from_vector(encode_proposal(raw))
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=json.dumps(wire))])
    done=js.run(ROOT,cfg,new,resume=True,provider=tr.SonnetProvider('offline',arm='C',transport=respond),
                context_factory=context_factory(),protocol=protocol(ROOT))
    assert calls==[2] and done['point_evaluations']==1000
    assert done['reserved_work']['provider']==2 and done['reserved_work']['point']==1000
    assert (old/'work.jsonl').read_bytes()==journal
    assert (new/'work.jsonl').read_bytes().startswith(journal)
    assert (new/'rounds/0001.json').read_bytes()==first
    assert json.loads(first)['provider_failure']['http_status']==400


@pytest.mark.parametrize('unknown,message',[(True,SCHEMA_REJECTION),(False,'unrelated bad request')])
def test_unknown_or_uninvestigated_failure_stays_blocked(tmp_path,unknown,message):
    old,_=failing_campaign(tmp_path,unknown=unknown,message=message)
    with pytest.raises(ValueError,match='investigated closed schema rejection'):
        clone(ROOT,old,tmp_path/'new',migration_tag='schema_transport_20261029')
    assert not (tmp_path/'new').exists()

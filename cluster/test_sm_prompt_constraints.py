"""Native SM prose constraints are visible before generation, never filled in."""
import copy
import json
import pytest
from cluster.test_sm_sonnet_transport import fixture
from cluster.joint_sonnet import SonnetProvider, MODEL
from cluster.sm_sonnet_transport import encode,wire_schema
from cluster.sm_prompt_json import prompt_schema,validate,check_schema
from dm_discovery.agent_structure import response_schema
from dm_discovery.sm_competition import Choice,envelope_schema

@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('field',['rationale','companion_prediction'])
@pytest.mark.parametrize('length',[0,1,1200,1201])
def test_visible_native_lengths_and_exact_response_gate(tmp_path,arm,field,length):
    ctx,amp,raw,native=fixture(tmp_path,arm)
    raw['explanation'][field]='x'*length
    wire=encode(raw,native);before=copy.deepcopy(wire);calls=[]
    def transport(path,key,payload):
        calls.append(payload);prompt=json.loads(payload['messages'][0]['content'])
        spec=prompt['response_json_schema']['properties']['explanation']['properties'][field]
        native_spec=Choice.model_json_schema()['properties'][field]
        assert spec['minLength']==native_spec['minLength']==1
        assert spec['maxLength']==native_spec['maxLength']==1200
        assert payload['output_config']=={'effort':'high'}
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    reply=SonnetProvider('offline-placeholder',arm=arm,transport=transport,sm_wire=True,sm_json_prompt=True).propose(ctx,envelope_schema(response_schema()))
    assert bool(reply.get('format_error'))==(length not in (1,1200))
    assert len(calls)==1 and wire==before
    if length in (1,1200):
        actual=json.loads(reply['text']);assert actual['explanation'][field]=='x'*length
        assert actual['amplitude']==amp


def test_prompt_schema_retains_other_fields_and_native_input_cardinality(tmp_path):
    _,_,raw,native=fixture(tmp_path,'A','research_only');before=wire_schema(native)
    schema=prompt_schema(before);wire=encode(raw,native)
    assert before==wire_schema(native)
    assert schema['properties']['amplitude']==before['properties']['amplitude']
    validate(wire,schema)
    wire['explanation']['required_inputs']=['missing']*9
    with pytest.raises(ValueError,match='length'):validate(wire,schema)

@pytest.mark.parametrize('key,value',[('minLength',True),('maxLength',-1),('maxItems',1.5)])
def test_invalid_new_schema_bounds_fail_closed(key,value):
    with pytest.raises(ValueError,match='bound'):
        check_schema({'type':'string' if key!='maxItems' else 'array','items':{'type':'string'},key:value})

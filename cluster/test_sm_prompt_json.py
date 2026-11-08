"""Prompt JSON keeps native physics constraints and charged continuation."""
import copy
import json
from pathlib import Path

import pytest
from cluster import joint_sonnet as tr
from cluster.sm_sonnet_transport import encode,wire_schema
from cluster.sm_prompt_json import validate,check_schema,prompt_schema,parse_response
from cluster.test_sm_sonnet_transport import fixture,paused_pair,ControlledProvider,ROOT
from cluster.ac_sm200_schema_repair import clone_arm as first_clone,EXPECTED_FAILURE
from cluster.ac_sm200_prompt_repair import clone_arm,acknowledged_rejection
from cluster.ac_sm200_20261103 import run
from dm_discovery.agent_structure import response_schema
from dm_discovery.sm_competition import envelope_schema,unwrap


@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('kind',['dm_plus_background','background_only','research_only','sm_process'])
@pytest.mark.parametrize('fenced',[False,True],ids=['bare','json-fence'])
def test_plain_json_full_payload_roundtrip(tmp_path,arm,kind,fenced):
    ctx,amp,raw,native=fixture(tmp_path,arm,kind);calls=[]
    def transport(path,key,payload):
        calls.append(payload)
        assert payload['output_config']=={'effort':'high'}
        assert 'tools' not in payload and payload['model']==tr.MODEL
        prompt=json.loads(payload['messages'][0]['content'])
        assert prompt['response_json_schema']==prompt_schema(wire_schema(native))
        text=json.dumps(encode(raw,native))
        if fenced:
            text='```json\r\n'+text+'\r\n```'
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=text)])
    reply=tr.SonnetProvider('offline-placeholder',arm=arm,sm_wire=True,sm_json_prompt=True,transport=transport).propose(ctx,envelope_schema(response_schema()))
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    choice,got=unwrap(json.loads(reply['text']),ctx)
    assert choice.kind==kind and got==amp and len(calls)==1
    assert len(calls[0]['messages'][0]['content'].encode())<300000
    if arm=='C' and amp:assert len(got['points'])==750 and reply['point_selection']['fabricated_agent_points']==0


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('kind',['C','P','CP'])
def test_plain_json_three_spin_contact_pole_batches(tmp_path,family,kind):
    from cluster.test_c_agent_transport import fixture as c_fixture
    from cluster.c_agent_transport import wire_schema as c_schema
    from dm_discovery.sm_competition import add_context,wrap
    ctx,expected,amplitude=c_fixture(tmp_path,family=family,kind=kind,large=True)
    ctx=add_context(ctx,[]);native=envelope_schema(c_schema(ctx));wire=encode(wrap(ctx,amplitude),native)
    def transport(path,key,payload):
        assert payload['output_config']=={'effort':'high'}
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    reply=tr.SonnetProvider('offline-placeholder',arm='C',sm_wire=True,sm_json_prompt=True,transport=transport).propose(ctx,envelope_schema(response_schema()))
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    _,actual=unwrap(json.loads(reply['text']),ctx)
    assert actual==expected and len(actual['points'])==750


@pytest.mark.parametrize('bad',['unclosed_fence','multiple_objects','duplicate_key','bool_round','float_round','string_number',
    'missing_field','extra_field','invalid_enum','stale','C_underflow','C_out_of_bounds'])
@pytest.mark.parametrize('fenced',[False,True],ids=['bare','json-fence'])
def test_plain_json_never_coerces_repairs_or_retries(tmp_path,bad,fenced):
    arm='C' if bad.startswith('C_') else 'A';ctx,_,raw,native=fixture(tmp_path,arm)
    wire=encode(raw,native)
    if bad=='bool_round':wire['round']=True
    elif bad=='float_round':wire['round']=1.0
    elif bad=='string_number':wire['amplitude'][0]['points'][0]['mass_GeV']='1000'
    elif bad=='missing_field':del wire['explanation']['process']
    elif bad=='extra_field':wire['unexpected']='x'
    elif bad=='invalid_enum':wire['explanation']['kind']='invented'
    elif bad=='stale':wire['round']=900
    elif bad=='C_underflow':wire['amplitude'][0]['rows']=wire['amplitude'][0]['rows'][:16]
    elif bad=='C_out_of_bounds':wire['amplitude'][0]['rows'][-1]=[0,1e9]
    text=json.dumps(wire)
    if bad=='unclosed_fence':text='```json\n'+text
    elif bad=='multiple_objects':text='First {} then: '+text
    elif bad=='duplicate_key':text='{"round":1,'+text[1:]
    if fenced:text='```json\n'+text+'\n```'
    calls=[]
    def transport(path,key,payload):
        calls.append(payload)
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=text)])
    reply=tr.SonnetProvider('offline-placeholder',arm=arm,sm_wire=True,sm_json_prompt=True,transport=transport).propose(ctx,envelope_schema(response_schema()))
    assert reply.get('format_error') and len(calls)==1,reply


@pytest.mark.parametrize('text', [
    '{}\n```json\n1\n```', '```json\n1\n```\n[]',
    '```json\n1\n```\n```json\n2\n```', '```\n1\n```',
    '```python\n1\n```', '```json\n1 2\n```', '```json\n1 // comment\n```',
    '```json\nNaN\n```', '```json\nInfinity\n```', '```json\n1e309\n```',
])
def test_single_fence_does_not_extract_or_repair_json(text):
    with pytest.raises(ValueError):
        parse_response(text, {'type':'number'}, max_bytes=200)


@pytest.mark.parametrize('before,after',[
    ('Here is the proposal.\n','\nDone.'),
    ('\n<invoke name="none">\n</invoke>\n',''),
    ('\n<invoke name="note">\n</invoke>\n\n<invoke name="note">\n</invoke>\n',''),
])
@pytest.mark.parametrize('fenced',[False,True])
def test_incidental_wrappers_preserve_the_exact_json_value(before,after,fenced):
    schema={'type':'object','properties':{'mass':{'type':'number'}},
            'required':['mass'],'additionalProperties':False}
    payload='{"mass":12.5}'
    if fenced:payload='```json\n'+payload+'\n```'
    assert parse_response(before+payload+after,schema,max_bytes=300)=={'mass':12.5}


@pytest.mark.parametrize('payload',[
    '{"mass":12.5,"mass":13}', '{"mass":NaN}', '{"mass":Infinity}',
    '{"mass":1e309}', '{"mass":"12.5"}', '{"mass":12.5',
    '{"mass":12.5} {"mass":13}', '[] {"mass":12.5}', '{"mass":12.5} []',
    '```json\n{"mass":12.5}', '{"mass":12.5} // {}',
])
def test_bare_wrappers_do_not_repair_or_choose_between_payloads(payload):
    schema={'type':'object','properties':{'mass':{'type':'number'}},
            'required':['mass'],'additionalProperties':False}
    with pytest.raises(ValueError):
        parse_response('<invoke name="note"></invoke>\n'+payload,schema,max_bytes=1000)


def test_bare_wrapper_preserves_quoted_braces_and_fences():
    value={'note':'literal {} [] ```json and an escaped "quote"'}
    schema={'type':'object','properties':{'note':{'type':'string'}},
            'required':['note'],'additionalProperties':False}
    text='Example follows:\n'+json.dumps(value)+'\nEnd.'
    assert parse_response(text,schema,max_bytes=len(text.encode()))==value
    with pytest.raises(ValueError,match='bounded'):
        parse_response(text,schema,max_bytes=len(text.encode())-1)


@pytest.mark.parametrize('texts',[[],['{}','{}']])
def test_completed_empty_or_multiple_texts_are_charged_format_failures(tmp_path,texts):
    ctx,_,_,_=fixture(tmp_path,'C')
    def transport(*args):
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=t) for t in texts])
    reply=tr.SonnetProvider('offline-placeholder',arm='C',sm_wire=True,sm_json_prompt=True,
        audit_dir=tmp_path/'audit',transport=transport).propose(ctx,envelope_schema(response_schema()))
    assert reply['response_received'] and reply['transport_attempted']
    assert reply['format_error'] and not reply.get('provider_failure')
    assert json.loads((tmp_path/'audit/0001.wire.json').read_text())['texts']==texts


def test_fence_counts_full_utf8_bytes_and_preserves_string_content():
    value='α ```json\nquoted example\n``` β'
    frame=' \t```json\r\n'+json.dumps(value, ensure_ascii=False)+'\r\n```\n'
    size=len(frame.encode('utf-8'))
    assert parse_response(frame, {'type':'string'}, max_bytes=size)==value
    with pytest.raises(ValueError,match='bounded'):
        parse_response(frame, {'type':'string'}, max_bytes=size-1)


def test_schema_gate_fails_closed_and_preserves_data(tmp_path):
    _,_,raw,native=fixture(tmp_path,'A');schema=wire_schema(native);wire=encode(raw,native);before=copy.deepcopy(wire)
    validate(wire,schema);assert wire==before
    unknown=copy.deepcopy(schema);unknown['anyOf']=[]
    with pytest.raises(ValueError,match='keyword'):check_schema(unknown)
    with pytest.raises(ValueError,match='exact SM'):tr.SonnetProvider('offline',arm='A',transport=lambda *a:None,sm_json_prompt=True)


def second_rejected_pair(tmp_path,cfailure=EXPECTED_FAILURE):
    initial=paused_pair(tmp_path);parent=tmp_path/'schema_parent'
    for arm in ('A','C'):
        first_clone(ROOT,initial/f'run_{arm}',parent/f'run_{arm}',arm)
        p=ControlledProvider(cfailure if arm=='C' else EXPECTED_FAILURE)
        s=run(ROOT,parent,arm,provider=p,workers=8,resume=True)
        assert s['status']=='blocked' and p.calls==[2 if arm=='A' else 1]
    return parent


def test_exact_second_rejections_preserved_and_next_slots_used(tmp_path):
    parent=second_rejected_pair(tmp_path);target=tmp_path/'prompt'
    for arm,used in [('A',2),('C',1)]:
        src=parent/f'run_{arm}';out=target/f'run_{arm}';prior=(src/'work.jsonl').read_bytes()
        r=clone_arm(ROOT,src,out,arm)
        assert r['next_round']==used+1 and r['remaining_provider_slots']==200-used
        assert (out/'work.jsonl').read_bytes()==prior and (src/'work.jsonl').read_bytes()==prior
        for p in (src/'rounds').glob('*.json'):assert (out/'rounds'/p.name).read_bytes()==p.read_bytes()
        row=json.loads((out/'rounds'/f'{used:04d}.json').read_text());assert acknowledged_rejection(out,row)
        provider=ControlledProvider(failure=None)
        s=run(ROOT,target,arm,provider=provider,workers=8,resume=True,pause_after_round=True)
        assert provider.calls==[used+1] and s['reserved_work']['provider']==used+1
        assert s['point_evaluations']==1
        with pytest.raises(ValueError,match='exists'):clone_arm(ROOT,src,out,arm)


@pytest.mark.parametrize('change',['unknown','status','message'])
def test_other_failure_does_not_advance(tmp_path,change):
    failure=copy.deepcopy(EXPECTED_FAILURE)
    if change=='unknown':failure['outcome_unknown']=True
    elif change=='status':failure['http_status']=401
    else:failure['message']='different error'
    parent=second_rejected_pair(tmp_path,failure)
    with pytest.raises(ValueError,match='investigated'):clone_arm(ROOT,parent/'run_C',tmp_path/'new','C')
    assert not (tmp_path/'new').exists()

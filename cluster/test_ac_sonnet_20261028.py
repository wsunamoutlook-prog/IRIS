import copy,json
from pathlib import Path
import pytest
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig
from dm_discovery.three_spin_policy import catalog,response_schema
from dm_discovery.joint_transport import encode_proposal
from cluster.ac_sonnet_runner_20261028 import config,context_factory,run
from cluster.ac_shared_schedule import make_schedule
from cluster.joint_sonnet import SonnetProvider,MODEL,group_rows,ungroup_rows,fixed_row_schema
from cluster.test_ac100_sol61 import FixedMock

ROOT=Path(__file__).resolve().parents[1]


def test_stream_accumulates_text_cumulative_usage_and_drops_thinking():
    import io
    from cluster.joint_sonnet import read_stream
    events=[dict(type='message_start',message=dict(id='test',model=MODEL,usage=dict(input_tokens=9,output_tokens=1))),
        dict(type='content_block_start',index=0,content_block=dict(type='thinking')),
        dict(type='content_block_delta',index=0,delta=dict(type='thinking_delta',thinking='private reasoning must not be retained')),
        dict(type='content_block_stop',index=0),dict(type='ping'),
        dict(type='content_block_start',index=1,content_block=dict(type='text',text='')),
        dict(type='content_block_delta',index=1,delta=dict(type='text_delta',text='{"ok":')),
        dict(type='content_block_delta',index=1,delta=dict(type='text_delta',text='true}')),
        dict(type='content_block_stop',index=1),
        dict(type='message_delta',delta=dict(stop_reason='end_turn'),usage=dict(output_tokens=8)),dict(type='message_stop')]
    raw=b''.join(b'data: '+json.dumps(e).encode()+b'\n\n' for e in events)
    result=read_stream(io.BytesIO(raw))
    assert result['content']==[dict(type='text',text='{"ok":true}')]
    assert result['usage']==dict(input_tokens=9,output_tokens=8)
    assert 'private reasoning' not in json.dumps(result)
    with pytest.raises(RuntimeError,match='message_stop'):read_stream(io.BytesIO(raw.rsplit(b'data:',1)[0]))
    with pytest.raises(RuntimeError,match='stream error'):read_stream(io.BytesIO(b'data: {"type":"error"}\n\n'))


def test_http_uses_official_url_streaming_no_redirect_or_retries(monkeypatch):
    import io
    import cluster.joint_sonnet as module
    requests=[]
    class Opener:
        def open(self,request,timeout):
            requests.append((request,timeout))
            if request.get_method()=='GET':return io.BytesIO(json.dumps(dict(id=MODEL)).encode())
            events=[dict(type='message_start',message=dict(id='test',model=MODEL,usage={})),
                dict(type='message_delta',delta=dict(stop_reason='end_turn')),dict(type='message_stop')]
            return io.BytesIO(b''.join(b'data: '+json.dumps(e).encode()+b'\n\n' for e in events))
    def opener(handler):
        assert isinstance(handler,module.NoRedirect)
        return Opener()
    monkeypatch.setattr(module,'build_opener',opener)
    assert module.http('models/'+MODEL,'dummy')['id']==MODEL
    module.http('messages','dummy',dict(model=MODEL,max_tokens=65536))
    assert len(requests)==2 and requests[1][1]==900
    req=requests[1][0];assert req.full_url=='https://api.anthropic.com/v1/messages'
    assert json.loads(req.data)['stream'] is True
    with pytest.raises(ValueError):module.http('https://elsewhere.invalid/','dummy')


def test_limits_and_unchanged_old_config():
    a,c=config('A'),config('C')
    assert (a.points_per_round,c.points_per_round)==(100,1000)
    assert c.agent_points==750 and c.point_budget==100000 and c.api_budget==100
    assert JointConfig(arm='C').batch_size==8
    with pytest.raises(ValueError):config('C').model_validate(dict(c.model_dump(),batch_size=1001))
    with pytest.raises(ValueError):JointConfig(arm='A',batch_size=1000)
    with pytest.raises(ValueError):JointConfig(arm='C',batch_size=1000)


def test_exact_sonnet_model_large_wire_and_failure_semantics(tmp_path):
    inv=catalog();cfg=config('C',rounds=1,workers=1);plan=make_schedule(inv,1,cfg.seed)
    rows=[v for v in inv if v['family']=='vector']
    plan['slots'][0].update(family='vector',support=[r['id'] for r in rows],degrees={r['id']:0 for r in rows})
    ctx=context_factory(plan)(cfg,1,inv,[],tmp_path,{})
    raw=json.loads(FixedMock().propose(ctx,{})['text']);wire=group_rows(encode_proposal(raw))
    assert len(raw['points'])==750 and len(json.dumps(raw))>1048576
    calls=[]
    def transport(path,key,payload=None):
        calls.append((path,payload))
        if payload is None:return dict(id=MODEL)
        assert payload['model']==MODEL and payload['max_tokens']==65536
        assert 'tools' not in payload and 'test-only-secret' not in json.dumps(payload)
        return dict(id='test_response',model=MODEL,stop_reason='end_turn',usage=dict(input_tokens=1,output_tokens=1),content=[dict(type='text',text=json.dumps(wire))])
    p=SonnetProvider('test-only-secret',arm='C',transport=transport,audit_dir=tmp_path/'audit')
    p.preflight();p.preflight();assert len(calls)==1
    got=p.propose(ctx,response_schema(True));assert json.loads(got['text'])==raw
    cut=SonnetProvider('test-only-secret',arm='C',transport=lambda *_:dict(model=MODEL,stop_reason='max_tokens',usage={}))
    assert cut.propose(ctx,{})['known_output_failure']=='max_tokens'
    def unknown(*_):raise RuntimeError('secret-test-string')
    failed=SonnetProvider('test-only-secret',arm='C',transport=unknown).propose(ctx,{})
    assert failed['provider_failure']['outcome_unknown'] and 'secret-test-string' not in json.dumps(failed)
    wrong=SonnetProvider('test-only-secret',arm='C',transport=lambda *_:dict(model='claude-opus-5-5'))
    assert wrong.propose(ctx,{})['provider_failure']['code']=='unexpected_model'
    import io
    from urllib.error import HTTPError
    def rejected(*_):
        raise HTTPError('https://api.anthropic.com/v1/messages',400,'bad',{},
            io.BytesIO(json.dumps(dict(error=dict(type='invalid_request_error',message='bad schema test-only-secret sk-ant-test-secret'))).encode()))
    got=SonnetProvider('test-only-secret',arm='C',transport=rejected).propose(ctx,{})
    assert got['provider_failure']['http_status']==400
    assert 'test-only-secret' not in json.dumps(got) and 'sk-ant-test-secret' not in json.dumps(got)


def test_real_graph_large_batch_budget_origins_and_resume(tmp_path):
    inv=catalog();cfg=config('C',rounds=1,workers=2);plan=make_schedule(inv,1,cfg.seed)
    rows=[v for v in inv if v['family']=='vector']
    plan['slots'][0].update(family='vector',support=[r['id'] for r in rows],degrees={r['id']:0 for r in rows})
    kw=dict(provider=FixedMock(),context_factory=context_factory(plan),protocol={'fixture':'750_full_vector_points'})
    out=tmp_path/'C';s=js.run(ROOT,cfg,out,**kw)
    assert s['status']=='completed' and s['point_evaluations']==1000 and s['mock_calls']==1
    initial=json.loads((out/'initial_points/0001.json').read_text())
    assert initial['agent_points']==750 and len(initial['population'])==1000
    rows=json.loads((out/'points/0001.json').read_text());assert len(rows)==1000
    dispatch=[json.loads(line) for line in (out/'parallel_execution.jsonl').read_text().splitlines()]
    assert len(dispatch)==10 and all(d['points']==100 for d in dispatch)
    assert [d['start_index'] for d in dispatch]==list(range(0,1000,100))
    journal=(out/'work.jsonl').read_bytes()
    again=js.run(ROOT,cfg,out,resume=True,**kw)
    assert again['reserved_work']==s['reserved_work'] and (out/'work.jsonl').read_bytes()==journal


def test_runner_unequal_budget_explicit_and_fixed_shared_plan(tmp_path):
    inv=catalog();plan=make_schedule(inv,1,config('C').seed);p=tmp_path/'plan.json';p.write_text(json.dumps(plan))
    for arm,n in [('A',100),('C',1000)]:
        s=run(ROOT,tmp_path/arm,arm,None,None,p,physical=False,provider=FixedMock(),rounds=1,workers=2)
        assert s['point_evaluations']==n and s['contract']['protocol']['model']==MODEL
        assert s['contract']['protocol']['equal_physical_budget'] is False


def test_bad_wire_retains_diagnostic_single_failure_continues_streak_pauses(tmp_path):
    cfg=config('C',rounds=1,workers=1);inv=catalog();plan=make_schedule(inv,1,cfg.seed)
    ctx=context_factory(plan)(cfg,1,inv,[],tmp_path,{})
    raw=json.loads(FixedMock().propose(ctx,{})['text']);wire=encode_proposal(raw)
    wire['rows']=(wire['rows']*2)[:900]
    paused=[]
    def transport(*args):
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    p=SonnetProvider('test-key',arm='C',transport=transport,audit_dir=tmp_path/'audit',on_format_failure=lambda:paused.append(True))
    reply=p.propose(ctx,{})
    assert paused==[] and '750' in reply['format_error']
    assert json.loads((tmp_path/'audit/0001.wire.json').read_text())['texts']==[json.dumps(wire)]
    assert SonnetProvider('test-key',arm='A',transport=transport).max_output_tokens==32768
    p.audit_dir=None
    assert 'format_error' in p.propose(ctx,{}) and paused==[]
    assert 'format_error' in p.propose(ctx,{}) and paused==[True]
    wire=group_rows(encode_proposal(raw))
    assert 'format_error' not in p.propose(ctx,{}) and p.consecutive_format_failures==0
    wire['rows']['r0']['r0'].pop()
    assert 'format_error' in p.propose(ctx,{}) and p.consecutive_format_failures==1 and paused==[True]


def test_grouped_rows_exact_count_identity_and_strict_rejection(tmp_path):
    from dm_discovery.joint_transport import decode_wire
    from dm_discovery.agent_providers import strict_json
    cfg=config('C',rounds=1,workers=1);inv=catalog();plan=make_schedule(inv,1,cfg.seed)
    ctx=context_factory(plan)(cfg,1,inv,[],tmp_path,{})
    raw=json.loads(FixedMock().propose(ctx,{})['text']);wire=encode_proposal(raw)
    grouped=group_rows(wire);schema=fixed_row_schema(ctx)
    assert schema['properties']['rows']=={'$ref':'#/$defs/RowsLevel0'}
    for depth,n in enumerate((5,6)):
        block=schema['$defs'][f'RowsLevel{depth}']
        assert len(block['required'])==n and block['additionalProperties'] is False
    assert schema['properties']['round']['const']==ctx['round']
    assert schema['properties']['memory_hash']['const']==ctx['memory_hash']
    assert ungroup_rows(grouped,ctx)==wire and decode_wire(ungroup_rows(grouped,ctx),ctx)==raw
    # Object serialization order cannot permute physical point labels.
    reordered=copy.deepcopy(grouped)
    def reverse(node):
        return {k:reverse(v) for k,v in reversed(list(node.items()))} if isinstance(node,dict) else node
    reordered['rows']=reverse(grouped['rows'])
    assert ungroup_rows(reordered,ctx)==wire
    for mode in ('block_missing','block_extra','slot_missing','legacy_900'):
        bad=copy.deepcopy(grouped)
        if mode=='block_missing':bad['rows'].pop('r4')
        elif mode=='block_extra':bad['rows']['r5']=bad['rows']['r0']
        elif mode=='slot_missing':bad['rows']['r0']['r0'].pop()
        else:bad['rows']=(wire['rows']*2)[:900]
        with pytest.raises(ValueError,match='750'):ungroup_rows(bad,ctx)
    with pytest.raises(ValueError):strict_json('{"rows":{"b00":{"r00":[],"r00":[]}}}')
    bad=copy.deepcopy(grouped);bad['rows']['r0']['r0'][0]=[0.0,100]
    with pytest.raises(ValueError,match='integers'):decode_wire(ungroup_rows(bad,ctx),ctx)
    bad=copy.deepcopy(grouped);bad['memory_hash']='0'*64
    with pytest.raises(ValueError,match='Stale'):decode_wire(ungroup_rows(bad,ctx),ctx)


def test_single_bad_transport_round_records_feedback_and_next_round_scores(tmp_path):
    inv=catalog();cfg=config('C',rounds=2,workers=1);plan=make_schedule(inv,2,cfg.seed)
    calls=[];paused=[]
    def transport(path,key,payload=None):
        if payload is None:return dict(id=MODEL)
        ctx=json.loads(payload['messages'][0]['content']);calls.append(ctx)
        raw=json.loads(FixedMock().propose(ctx,{})['text']);wire=group_rows(encode_proposal(raw))
        if ctx['round']==1:wire['rows']['r0']['r0'].pop()
        return dict(model=MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    provider=SonnetProvider('fixture-secret',arm='C',transport=transport,on_format_failure=lambda:paused.append(True))
    s=js.run(ROOT,cfg,tmp_path/'run',provider=provider,context_factory=context_factory(plan),protocol={'fixture':'bad-then-valid'})
    assert s['status']=='completed' and s['rounds_completed']==2 and s['mock_calls']==2
    assert s['point_evaluations']==1000 and paused==[]
    assert calls[1]['memory_hash']!=calls[0]['memory_hash']
    assert 'Invalid proposal' in json.dumps(calls[1])


def test_transport_fork_preserves_work_memory_and_resumes(tmp_path):
    from cluster.ac_sonnet_transport_resume import clone
    cfg=config('A',rounds=2,workers=1);inv=catalog();plan=make_schedule(inv,2,cfg.seed)
    protocol=dict(driver_hashes={'joint_sonnet.py':'prior-transport','ac_sonnet_runner_20261028.py':'prior-driver'})
    old=tmp_path/'old';new=tmp_path/'new'
    kw=dict(provider=FixedMock(),context_factory=context_factory(plan))
    first=js.run(ROOT,cfg,old,pause_after_round=True,protocol=protocol,**kw)
    assert first['status']=='paused' and first['point_evaluations']==100
    (old/'boundary_pause.json').write_text(json.dumps(dict(status='paused_at_round_boundary')))
    # A boundary continuation may inherit an obsolete blocked summary; the
    # actual checkpoint, not this report, determines whether recovery is safe.
    (old/'summary.json').write_text(json.dumps(dict(status='blocked',error={'stale':True})))
    prior_contract=(old/'contract.json').read_bytes();prior_journal=(old/'work.jsonl').read_bytes()
    record=clone(ROOT,old,new)
    assert record['provider_reservations_preserved']==1 and record['parameter_attempts_preserved']==100
    assert (old/'contract.json').read_bytes()==prior_contract and (old/'work.jsonl').read_bytes()==prior_journal
    current=json.loads((new/'contract.json').read_text())['protocol']
    again=js.run(ROOT,cfg,new,resume=True,protocol=current,**kw)
    assert again['status']=='completed' and again['point_evaluations']==200 and again['mock_calls']==2
    assert (new/'work.jsonl').read_bytes().startswith(prior_journal)
    with pytest.raises(ValueError,match='already exists'):clone(ROOT,old,new)
    # A second transport fork must retain both prior migration records unchanged.
    third=tmp_path/'third'
    fork=clone(ROOT,new,third,revision='transport3')
    assert fork['provider_reservations_preserved']==2 and fork['parameter_attempts_preserved']==200
    assert (third/'contract.before_transport2.json').read_bytes()==(new/'contract.before_transport2.json').read_bytes()
    assert (third/'transport_continuation.json').read_bytes()==(new/'transport_continuation.json').read_bytes()
    assert (third/'transport3_continuation.json').exists()


def test_known_schema_rejection_continues_next_slot_without_replay(tmp_path):
    from cluster.ac_sonnet_transport_resume import clone
    cfg=config('C',rounds=3,workers=1);inv=catalog();plan=make_schedule(inv,3,cfg.seed)
    protocol=dict(driver_hashes={'joint_sonnet.py':'old-driver'})
    error=dict(code='http_error',http_status=400,outcome_unknown=False,error_type='invalid_request_error',message='The compiled grammar is too large')
    class FailureOnce(FixedMock):
        def propose(self,context,schema):
            if context['round']==2:return dict(provider_failure=error,transport_attempted=False)
            return super().propose(context,schema)
    old=tmp_path/'old';new=tmp_path/'new';kw=dict(context_factory=context_factory(plan))
    first=js.run(ROOT,cfg,old,provider=FailureOnce(),protocol=protocol,**kw)
    assert first['status']=='blocked' and first['mock_calls']==2 and first['point_evaluations']==1000
    journal=(old/'work.jsonl').read_bytes();rounds={p.name:p.read_bytes() for p in (old/'rounds').glob('*.json')}
    record=clone(ROOT,old,new,'transport4',known_schema_failure=True)
    assert record['next_round']==3 and record['provider_reservations_preserved']==2
    protocol=json.loads((new/'contract.json').read_text())['protocol']
    again=js.run(ROOT,cfg,new,provider=FailureOnce(),protocol=protocol,resume=True,**kw)
    assert again['status']=='completed' and again['mock_calls']==3 and again['point_evaluations']==2000
    assert (old/'work.jsonl').read_bytes()==journal and (new/'work.jsonl').read_bytes().startswith(journal)
    assert all((new/'rounds'/name).read_bytes()==raw for name,raw in rounds.items())
    # An unknown outcome may never be reopened through this recovery path.
    summary=json.loads((old/'summary.json').read_text());summary['error']['outcome_unknown']=True
    (old/'summary.json').write_text(json.dumps(summary))
    with pytest.raises(ValueError,match='Only the diagnosed'):clone(ROOT,old,tmp_path/'bad','transport4',known_schema_failure=True)

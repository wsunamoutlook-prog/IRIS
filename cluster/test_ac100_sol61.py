import copy,json
from pathlib import Path
import pytest
from cluster.ac100_runner_20261028 import config,context_factory,run
from cluster.ac_shared_schedule import make_schedule
from cluster.joint_openai import JointOpenAIProvider,load_key,MODEL
from dm_discovery import joint_search as js
from dm_discovery.three_spin_policy import catalog,response_schema
from dm_discovery.joint_transport import encode_proposal
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]


def test_exact_model_compact_wire_and_private_loader(tmp_path):
    cfg=config('C',rounds=1,workers=1);inv=catalog();plan=make_schedule(inv,1,cfg.seed)
    ctx=context_factory(plan)(cfg,1,inv,[],tmp_path,{})
    raw=json.loads(js.MockProvider().propose(ctx,{})['text'])
    for p in raw['points']:
        for term in p['selected']:term['degree']=ctx['policy']['forced_degrees'][term['tensor_id']]
    wire=encode_proposal(raw);seen=[]
    def transport(payload,key,timeout):
        seen.append(payload)
        return dict(id='test_response',model=MODEL,status='completed',usage=dict(input_tokens=1,output_tokens=1,total_tokens=2),output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(wire))])])
    provider=JointOpenAIProvider('dummy-test-only',transport=transport,lookup=lambda _:dict(id=MODEL))
    assert provider.preflight()['generation_requests']==0
    reply=provider.propose(ctx,response_schema(True));assert json.loads(reply['text'])==raw
    assert seen[0]['model']==MODEL and seen[0]['store'] is False and seen[0]['max_output_tokens']==32768
    assert 'tools' not in seen[0] and 'dummy-test-only' not in json.dumps(seen)
    p=tmp_path/'private';p.write_text("export OPENAI_API_KEY='dummy-new-test-key'\n");p.chmod(0o600)
    assert load_key(p)=='dummy-new-test-key'
    p.chmod(0o644)
    with pytest.raises(ValueError):load_key(p)


def test_known_truncation_advances_unknown_transport_stops(tmp_path):
    cfg=config('C',rounds=1,workers=1);inv=catalog();ctx=context_factory(make_schedule(inv,1,cfg.seed))(cfg,1,inv,[],tmp_path,{})
    cut=JointOpenAIProvider('dummy',transport=lambda *_:dict(model=MODEL,status='incomplete',incomplete_details=dict(reason='max_output_tokens'),output=[],usage={}))
    r=cut.propose(ctx,{});assert 'provider_failure' not in r and r['known_output_failure']=='max_output_tokens'
    def lost(*_):raise RuntimeError('Do not leak secret-like exception text')
    bad=JointOpenAIProvider('dummy',transport=lost).propose(ctx,{})
    assert bad['provider_failure']['outcome_unknown'] is True and 'secret-like' not in json.dumps(bad)


def test_shared_schedule_interleaves_and_locks_degrees(tmp_path):
    inv=catalog();c=config('C');plan=make_schedule(inv,100,c.seed)
    assert plan['coverage']['spins']==dict(scalar=34,fermion=33,vector=33)
    assert all(len(s['support'])==1 for s in plan['slots'][:3])
    assert all(len(s['support'])>=2 for s in plan['slots'][3:6])
    assert sum(s['structural_exploration_slot'] for s in plan['slots'])==25
    for r in range(1,101):
        contexts=[context_factory(plan)(config(a),r,inv,[],tmp_path,{}) for a in ('A','C')]
        for key in ('family','branch','forced_support','forced_degrees','forced_interaction_class','forced_pole_ids'):
            assert contexts[0]['policy'][key]==contexts[1]['policy'][key]


def test_changed_degree_or_pole_identity_rejected_before_evaluation(tmp_path):
    from dm_discovery.three_spin_policy import materialize_point
    from dm_discovery.three_spin_poles import PolePoint
    cfg=config('C');inv=catalog();plan=make_schedule(inv,100,cfg.seed)
    ctx=context_factory(plan)(cfg,1,inv,[],tmp_path,{})
    raw=json.loads(FixedMock().propose(ctx,{})['text'])
    p=PolePoint.model_validate(raw['points'][0]);s=p.selected[0]
    bad=p.model_copy(update={'selected':(s.model_copy(update={'degree':1-s.degree}),)})
    with pytest.raises(ValueError,match='fixed polynomial'):materialize_point(bad,ctx,'bad','test')
    ctx=context_factory(plan)(cfg,10,inv,[],tmp_path,{})
    p=PolePoint.model_validate(json.loads(FixedMock().propose(ctx,{})['text'])['points'][0])
    bad=p.model_copy(update={'poles':(p.poles[0].model_copy(update={'id':'phi1'}),)})
    with pytest.raises(ValueError,match='pole IDs'):materialize_point(bad,ctx,'bad','test')


def test_large_expanded_C_batch_runs_through_real_graph_parser(tmp_path):
    inv=catalog();cfg=config('C',rounds=1,workers=2);plan=make_schedule(inv,1,cfg.seed)
    vector=[r for r in inv if r['family']=='vector']
    plan['slots'][0].update(family='vector',support=[r['id'] for r in vector],degrees={r['id']:0 for r in vector})
    factory=context_factory(plan);ctx=factory(cfg,1,inv,[],tmp_path,{})
    raw=FixedMock().propose(ctx,{})['text'];assert len(raw.encode())>65536
    s=js.run(ROOT,cfg,tmp_path/'large',provider=FixedMock(),context_factory=factory,protocol={'fixture':'large_C'})
    assert s['status']=='completed' and s['point_evaluations']==100


class FixedMock(js.MockProvider):
    def propose(self,ctx,schema):
        raw=json.loads(super().propose(ctx,schema)['text'])
        for p in raw['points']:
            for term in p['selected']:term['degree']=ctx['policy']['forced_degrees'][term['tensor_id']]
        return dict(text=json.dumps(raw),mock=True,transport_attempted=False,response_received=False)


def test_matched_graph_budget_resume_and_new_model_metadata(tmp_path):
    inv=catalog();plan=make_schedule(inv,6,config('C').seed);path=tmp_path/'schedule.json';path.write_text(json.dumps(plan))
    for arm in ('A','C'):
        s=run(ROOT,tmp_path/arm,arm,None,None,path,physical=False,provider=FixedMock(),rounds=6,workers=2)
        assert s['status']=='completed' and s['point_evaluations']==600 and s['rounds_completed']==6
        again=run(ROOT,tmp_path/arm,arm,None,None,path,physical=False,provider=FixedMock(),rounds=6,workers=2,resume=True)
        assert again['reserved_work']==s['reserved_work']
        assert s['contract']['protocol']['schedule_hash']==digest(plan)
        assert s['contract']['protocol']['model']==MODEL

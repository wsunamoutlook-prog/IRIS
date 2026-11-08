import copy
import json
import random
from pathlib import Path
import pytest
from dm_discovery import joint_search as js
from dm_discovery.joint_policy import JointConfig, validate_proposal, structure_id
from dm_discovery.three_spin_policy import catalog, base_context, proposal_class
from dm_discovery.novel_theory import (descriptor,decode_index,encode_index,universe_size,
    frontier,evaluated,mock_proposal)
from cluster import joint_sonnet as transport

ROOT=Path(__file__).resolve().parents[1]


def config(rounds=20,batch=4):
    return JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        structure_policy='novelty_first_v1',rounds=rounds,api_budget=rounds,
        batch_size=batch,point_budget=rounds*batch,workers=1)


def test_key_is_structural_not_parameters_or_order():
    a=[dict(tensor_id='s0_S',degree=0),dict(tensor_id='s0_P',degree=1)]
    key=descriptor('scalar','endo',a,1)['structure_id']
    assert key==descriptor('scalar','endo',list(reversed(a)),1)['structure_id']
    for f,b,s,n in [('vector','endo',a,1),('scalar','exo',a,1),('scalar','endo',a,2),
                    ('scalar','endo',[dict(tensor_id='s0_S',degree=1),a[1]],1)]:
        assert descriptor(f,b,s,n)['structure_id']!=key


@pytest.mark.parametrize('poles',[False,True])
def test_exact_finite_universe_and_no_false_frontier_exhaustion(poles):
    allowed=[dict(id='a',max_degree=1),dict(id='b',max_degree=0)]
    size=universe_size(allowed,poles);assert size==(17 if poles else 5)
    entries=[decode_index(i,allowed,'scalar','elastic',poles) for i in range(1,size+1)]
    assert len({d['structure_id'] for d in entries})==size
    assert [encode_index(d,allowed,poles) for d in entries]==list(range(1,size+1))
    seen={e['structure_id']:e for e in entries[:-1]}
    for explore in (False,True):
        assert frontier(allowed,'scalar','elastic',poles,seen,random.Random(3),[],explore)==entries[-1:]
        all_seen={e['structure_id']:e for e in entries}
        assert frontier(allowed,'scalar','elastic',poles,all_seen,random.Random(3),[],explore)==[]


def test_failed_transport_is_not_seen_and_unscored_physics_is_not_excluded():
    entry=descriptor('scalar','endo',[dict(tensor_id='s0_S',degree=0)],0)
    row=dict(entry,selected=entry['support'],poles=[],points_ref=None,best_q=None)
    allowed=[dict(id='s0_S',max_degree=1)]
    assert not evaluated([row],allowed,'scalar','endo',True)
    row['points_ref']={'hash':'recorded-attempt'}
    assert set(evaluated([row],allowed,'scalar','endo',True))=={entry['structure_id']}


def test_agent_may_choose_other_unseen_frontier_but_not_revisit(tmp_path):
    cfg=config();ctx=base_context(cfg,2,catalog(),[],tmp_path,{})
    assert not ctx['policy']['exploration'] and len(ctx['policy']['novelty']['frontier'])>1
    other=copy.deepcopy(ctx);other['policy']['novelty']['frontier'].reverse()
    raw=mock_proposal(other)
    p,items,_=validate_proposal(raw,ctx,cfg,set())
    sid=structure_id(ctx['policy']['branch'],p.points[0],ctx['policy']['family'])
    assert sid==other['policy']['novelty']['frontier'][0]['structure_id'] and items
    with pytest.raises(ValueError,match='cannot be revisited'):
        validate_proposal(raw,ctx,cfg,{sid})
    raw['mode']='revisit';raw['revisit_structure']=sid
    with pytest.raises(ValueError,match='deferred'):validate_proposal(raw,ctx,cfg,{sid})


def test_twenty_round_mock_no_repeat_spins_exploration_and_resume(tmp_path):
    cfg=config();out=tmp_path/'run'
    first=js.run(ROOT,cfg,out,pause_after_round=True)
    journal=(out/'work.jsonl').read_bytes()
    assert first['status']=='paused'
    done=js.run(ROOT,cfg,out,resume=True)
    assert done['status']=='completed' and done['point_evaluations']==80
    assert done['mock_calls']==20 and done['api_transport_attempts']==0
    rows=[json.loads(p.read_text()) for p in sorted((out/'rounds').glob('*.json'))]
    assert len({r['structure_id'] for r in rows})==20
    assert {r['family'] for r in rows}=={'scalar','fermion','vector'}
    assert sum(r['policy']['exploration'] for r in rows)==5
    assert all(r['policy']['phase']=='unseen_theory' for r in rows)
    assert (out/'work.jsonl').read_bytes().startswith(journal)
    before=(out/'work.jsonl').read_bytes();again=js.run(ROOT,cfg,out,resume=True)
    assert again['point_evaluations']==80 and (out/'work.jsonl').read_bytes()==before


def grouped_fixture(tmp_path):
    from dm_discovery.joint_transport import encode_proposal
    cfg=config(rounds=1,batch=1000);ctx=base_context(cfg,1,catalog(),[],tmp_path,{})
    wire=transport.group_rows(encode_proposal(mock_proposal(ctx)))
    # Same parameter point, different sparse syntax, reproducing the real bug.
    wire['rows']['r0']['r0'][1]=[0,wire['base_row'][0]]
    wire['relationships']=[dict(hypothesis='Aliased endpoints are not independent evidence',
        left='batch:a1',right='batch:a0',metric='q',expected='greater')]
    return cfg,ctx,wire


def test_duplicate_rows_alias_relationships_without_discarding_batch(tmp_path):
    cfg,ctx,w=grouped_fixture(tmp_path);before=copy.deepcopy(w)
    raw,audit=transport.normalize_C_wire(w,ctx)
    assert w==before and len(raw['points'])==749
    assert audit['duplicate_rows']==1 and audit['uniform_refill_points']==1
    assert audit['raw_to_evaluated_label']['a1']==audit['raw_to_evaluated_label']['a0']
    assert raw['relationships'][0]['left']==raw['relationships'][0]['right']
    validate_proposal(raw,ctx,cfg,set())
    broken=copy.deepcopy(w);broken['rows']['r4']['r5'][-1]=[0,100001]
    with pytest.raises(ValueError):transport.normalize_C_wire(broken,ctx)


def test_real_graph_1000_points_after_duplicate_with_provenance(tmp_path):
    cfg,ctx,wire=grouped_fixture(tmp_path)
    def response(path,key,payload=None):
        if payload is None:return {'id':transport.MODEL}
        context=json.loads(payload['messages'][0]['content'])
        assert 'unseen' in context['wire_format']['exact']
        assert '1..1500' in context['wire_format']['rows_layout']['local_validation']
        assert 'previously untested structural family' in payload['system']
        w=copy.deepcopy(wire);w['memory_hash']=context['memory_hash']
        return dict(model=transport.MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=json.dumps(w))])
    provider=transport.SonnetProvider('mock-key',arm='C',transport=response,audit_dir=tmp_path/'audit')
    out=tmp_path/'run';done=js.run(ROOT,cfg,out,provider=provider)
    assert done['point_evaluations']==1000 and done['status']=='completed'
    points=json.loads((out/'points/0001.json').read_text())
    assert sum(p['origin']=='agent' for p in points)==749
    assert sum(p['origin']=='broad' for p in points)==251
    assert len({json.dumps(p['parameters'],sort_keys=True) for p in points})==1000
    row=json.loads((out/'rounds/0001.json').read_text())
    assert row['proposal_diagnostic']['added_broad_points']==1
    assert row['relationships'][0]['status']=='inconclusive'


def test_transport_failure_detail_reaches_next_context(tmp_path):
    class BadThenGood(js.MockProvider):
        def propose(self,ctx,schema):
            if ctx['round']==1:return dict(text=json.dumps('truncated generic wrapper'),format_error='Illegal coordinate 77 at row 12; parameter remains unscored')
            assert 'Illegal coordinate 77' in json.dumps(ctx['structure_memory'])
            return super().propose(ctx,schema)
    result=js.run(ROOT,config(rounds=2),tmp_path/'run',provider=BadThenGood())
    assert result['status']=='completed' and result['point_evaluations']==4


def test_exploration_ignores_score_and_exploitation_retains_choices(tmp_path):
    cfg=config();inv=catalog();ctx=base_context(cfg,1,inv,[],tmp_path,{})
    raw=mock_proposal(ctx);p=proposal_class(True).model_validate(raw)
    row=dict(round=1,family=ctx['policy']['family'],branch=ctx['policy']['branch'],
        selected=[s.model_dump() for s in p.points[0].selected],poles=[v.model_dump() for v in p.points[0].poles],
        points_ref={'hash':'fixture'},structure_id=structure_id(ctx['policy']['branch'],p.points[0],ctx['policy']['family']),
        best_q=dict(status='scored',q=2),policy=ctx['policy'])
    a=base_context(cfg,13,inv,[row],tmp_path,{})['policy']['novelty']['frontier']
    row['best_q']['q']=1e9
    b=base_context(cfg,13,inv,[row],tmp_path,{})['policy']['novelty']['frontier']
    assert a==b and all(d['structure_id']!=row['structure_id'] for d in a)


def test_migration_preserves_history_and_original_budgets(tmp_path):
    from cluster.c_novelty_resume import clone
    from cluster.ac_sonnet_runner_20261028 import config as old_config,context_factory
    from cluster.ac_shared_schedule import make_schedule
    from cluster.test_ac100_sol61 import FixedMock
    old=tmp_path/'old';new=tmp_path/'new';cfg=old_config('C',rounds=2,workers=1)
    plan=make_schedule(catalog(),2,cfg.seed)
    first=js.run(ROOT,cfg,old,provider=FixedMock(),context_factory=context_factory(plan),
                 protocol={'fixture':'old_matched'},pause_after_round=True)
    assert first['point_evaluations']==1000
    prior=(old/'work.jsonl').read_bytes();round_bytes=(old/'rounds/0001.json').read_bytes()
    receipt=clone(ROOT,old,new)
    assert receipt['remaining_provider_slots']==1 and receipt['total_point_cap']==2000
    assert receipt['historical_memory_preserved'] and receipt['experiment_unchanged']
    newcfg=cfg.model_copy(update={'structure_policy':'novelty_first_v1'})
    from cluster.c_novelty_20261029 import saved_config,context_factory as novel_context,protocol
    assert saved_config(new,'mock')==newcfg
    with pytest.raises(ValueError,match='mode differs'):saved_config(new,'sonnet')
    provider=FixedMock()
    provider.propose=lambda ctx,schema:js.MockProvider().propose(ctx,schema)
    result=js.run(ROOT,newcfg,new,provider=provider,resume=True,
                  context_factory=novel_context(),protocol=protocol(ROOT))
    assert result['point_evaluations']==2000 and result['mock_calls']==2
    assert (new/'work.jsonl').read_bytes().startswith(prior) and (old/'work.jsonl').read_bytes()==prior
    assert (new/'rounds/0001.json').read_bytes()==round_bytes
    assert json.loads((new/'contexts/0002.json').read_text())['policy']['phase']=='unseen_theory'


def test_scheduler_pause_before_next_call(tmp_path):
    from cluster.c_novelty_20261029 import BoundaryPause,context_factory,protocol
    cfg=config(rounds=2);out=tmp_path/'boundary';stop=[False]
    class StopAfterOne(js.MockProvider):
        def propose(self,ctx,schema):
            stop[0]=True
            return super().propose(ctx,schema)
    with pytest.raises(BoundaryPause):
        js.run(ROOT,cfg,out,provider=StopAfterOne(),context_factory=context_factory(stop),protocol=protocol(ROOT))
    ledger=js.JointLedger(out,js.runtime_config(cfg,False))
    assert ledger._counts['provider']==1 and ledger._counts['point']==4
    assert (out/'rounds/0001.json').exists() and not (out/'rounds/0002.json').exists()
    stop[0]=False;provider=StopAfterOne();provider.propose=lambda ctx,schema:js.MockProvider().propose(ctx,schema)
    done=js.run(ROOT,cfg,out,provider=provider,context_factory=context_factory(stop),protocol=protocol(ROOT),resume=True)
    assert done['status']=='completed' and done['point_evaluations']==8 and done['mock_calls']==2

"""Transport/budget tests, with no external API or changed physics."""
import copy,json
from pathlib import Path
import pytest
from cluster import joint_sonnet as transport
from cluster.ac_sonnet_runner_20261028 import config,context_factory
from cluster.ac_shared_schedule import make_schedule
from cluster.test_ac100_sol61 import FixedMock
from dm_discovery import joint_search as js
from dm_discovery.joint_transport import encode_proposal
from dm_discovery.three_spin_policy import catalog

ROOT=Path(__file__).resolve().parents[1]


def fixture(tmp_path,n=750,ctx=None):
    if ctx is None:
        cfg=config('C',rounds=1,workers=1);inv=catalog()
        ctx=context_factory(make_schedule(inv,1,cfg.seed))(cfg,1,inv,[],tmp_path,{})
    wire=encode_proposal(json.loads(FixedMock().propose(ctx,{})['text']))
    rows=[]
    for i in range(n):
        patch=wire['rows'][i%750];d=dict(zip(patch[::2],patch[1::2]));d[0]=100+i*.1
        rows.append([z for k,v in sorted(d.items()) for z in (k,v)])
    wire['rows']={f'r{i}':{f'r{j}':[] for j in range(6)} for i in range(5)}
    # 25/26/27/30 row blocks, including a final short block if needed.
    sizes=[n//30+(i<n%30) for i in range(30)];start=0
    for i,size in enumerate(sizes):
        wire['rows'][f'r{i//6}'][f'r{i%6}']=rows[start:start+size];start+=size
    return ctx,wire


def test_unequal_lengths_total750_is_lossless(tmp_path):
    ctx,w=fixture(tmp_path)
    a=w['rows']['r0']['r0'];b=w['rows']['r0']['r1'];b.insert(0,a.pop())
    got,audit=transport.normalize_C_wire(w,ctx)
    assert len(got['points'])==750 and audit['method']=='identity'
    assert audit['block_counts']['r0/r0']==24 and audit['block_counts']['r0/r1']==26
    assert [p['mass_GeV'] for p in got['points']]==[100+i*.1 for i in range(750)]
    assert audit['unselected_raw_indices']==[] and audit['fabricated_points']==0


@pytest.mark.parametrize('n',[759,810,900,1500])
def test_extras_seeded_before_scoring_and_comparison_endpoints_retained(tmp_path,n):
    ctx,w=fixture(tmp_path,n)
    w['relationships']=[dict(hypothesis='Mass effect at fixed support',left='batch:a0',right=f'batch:a{n-1}',metric='q',expected='greater'),
                        dict(hypothesis='Compare to history',left=f'batch:a{n-2}',right='history:fixture_id',metric='reward',expected='less')]
    before=copy.deepcopy(w);got,audit=transport.normalize_C_wire(w,ctx)
    again,other=transport.normalize_C_wire(w,ctx)
    assert w==before and got==again and audit==other
    assert len(got['points'])==750 and len(set(audit['selected_raw_indices']))==750
    assert {0,n-2,n-1}<=set(audit['selected_raw_indices'])
    assert audit['selected_raw_indices']!=list(range(750))
    assert got['relationships'][0]['right']=='batch:'+audit['raw_to_evaluated_label'][f'a{n-1}']
    assert got['relationships'][1]['right']=='history:fixture_id'
    assert [p['mass_GeV'] for p in got['points']]==[100+i*.1 for i in audit['selected_raw_indices']]
    changed=copy.deepcopy(ctx);changed['memory_hash']='a'*64;changed['fake_q_feedback']=999
    w2=copy.deepcopy(w);w2['memory_hash']=changed['memory_hash']
    _,audit2=transport.normalize_C_wire(w2,changed)
    assert audit2['selected_raw_indices']==audit['selected_raw_indices']
    assert audit['uses_physics_scores'] is False


@pytest.mark.parametrize('n',[749,1501])
def test_total_budget_limits_are_explicit_not_synthesized(tmp_path,n):
    ctx,w=fixture(tmp_path,n)
    with pytest.raises(ValueError,match='Total explicit rows'):transport.normalize_C_wire(w,ctx)


@pytest.mark.parametrize('bad',['bad_index','mass','duplicate','nonfinite','relationship'])
def test_extra_rows_are_validated_even_when_not_selected(tmp_path,bad):
    ctx,w=fixture(tmp_path,900);_,audit=transport.normalize_C_wire(w,ctx)
    i=audit['unselected_raw_indices'][0]
    block=w['rows'][f'r{(i//30)//6}'][f'r{(i//30)%6}'];k=i%30
    if bad=='bad_index':block[k]=[0.0,100]
    elif bad=='mass':block[k]=[0,100001]
    elif bad=='duplicate':block[k]=copy.deepcopy(w['rows']['r0']['r0'][0])
    elif bad=='nonfinite':block[k]=[0,float('nan')]
    else:w['relationships']=[dict(hypothesis='bad ref',left='batch:a900',right='batch:a0',metric='q',expected='greater')]
    with pytest.raises(ValueError):transport.normalize_C_wire(w,ctx)


def test_actual_round8_count_is_allowed_but_illegal_derivatives_remain_rejected():
    evidence=ROOT/'benchmarks/AC_sonnet55_20261028/transport6_evidence'
    ctx=json.loads((evidence/'0008.request.json').read_text())['context']
    wire=json.loads(json.loads((evidence/'0008.wire.json').read_text())['texts'][0])
    assert len(transport.ungroup_rows(wire,ctx)['rows'])==759
    with pytest.raises(ValueError,match='Degree-zero base derivatives'):transport.normalize_C_wire(wire,ctx)


def test_oversupply_real_graph_exact1000_budget_and_resume(tmp_path):
    inv=catalog();cfg=config('C',rounds=1,workers=2);plan=make_schedule(inv,1,cfg.seed)
    def response(path,key,payload=None):
        if payload is None:return {'id':transport.MODEL}
        ctx=json.loads(payload['messages'][0]['content']);_,wire=fixture(tmp_path,900,ctx)
        guide=ctx['wire_format']['coordinate_guide']
        assert guide['for_support_order']==ctx['policy']['forced_support']
        return dict(model=transport.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    provider=transport.SonnetProvider('mock-key',arm='C',transport=response,audit_dir=tmp_path/'audit')
    kw=dict(provider=provider,context_factory=context_factory(plan),protocol={'fixture':'oversupply900'})
    out=tmp_path/'run';s=js.run(ROOT,cfg,out,**kw)
    assert s['status']=='completed' and s['point_evaluations']==1000 and s['mock_calls']==1
    initial=json.loads((out/'initial_points/0001.json').read_text())
    assert initial['agent_points']==750 and len(initial['population'])==1000
    points=json.loads((out/'points/0001.json').read_text())
    assert sum(p['origin']=='agent' for p in points)==750
    receipt=json.loads((tmp_path/'audit/0001.receipt.json').read_text())
    assert receipt['point_selection']['received_rows']==900 and receipt['point_selection']['retained_rows']==750
    journal=(out/'work.jsonl').read_bytes()
    again=js.run(ROOT,cfg,out,resume=True,**kw)
    assert again['reserved_work']==s['reserved_work'] and (out/'work.jsonl').read_bytes()==journal


def test_signal_style_context_boundary_overrides_stale_summary(tmp_path):
    from cluster.ac100_runner_20261028 import BoundaryPause
    from cluster.ac_sonnet_transport_resume import clone
    cfg=config('A',rounds=2,workers=1);inv=catalog();plan=make_schedule(inv,2,cfg.seed)
    base=context_factory(plan);old=tmp_path/'old';new=tmp_path/'new'
    def stop_at_two(*args):
        if args[1]==2:raise BoundaryPause('fixture boundary before next paid call')
        return base(*args)
    protocol=dict(driver_hashes={'joint_sonnet.py':'prior'})
    with pytest.raises(BoundaryPause):
        js.run(ROOT,cfg,old,provider=FixedMock(),context_factory=stop_at_two,protocol=protocol)
    (old/'boundary_pause.json').write_text(json.dumps(dict(status='paused_at_round_boundary')))
    (old/'summary.json').write_text(json.dumps(dict(status='blocked',error={'obsolete':True})))
    prior=(old/'work.jsonl').read_bytes()
    migrated=clone(ROOT,old,new,'transport6')
    assert migrated['provider_reservations_preserved']==1 and migrated['parameter_attempts_preserved']==100
    current=json.loads((new/'contract.json').read_text())['protocol']
    result=js.run(ROOT,cfg,new,provider=FixedMock(),context_factory=base,protocol=current,resume=True)
    assert result['status']=='completed' and result['mock_calls']==2 and result['point_evaluations']==200
    assert (old/'work.jsonl').read_bytes()==prior and (new/'work.jsonl').read_bytes().startswith(prior)

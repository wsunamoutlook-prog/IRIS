"""Search protocol tests; synthetic q never establishes a physics preference."""
import copy
import json
from pathlib import Path
from collections import Counter
import numpy as np
import pytest
from dm_discovery.schemas import digest
from dm_discovery.joint_policy import JointConfig,ParameterPoint,validate_proposal
from dm_discovery.joint_search import run,MockProvider
from dm_discovery.three_spin_policy import (catalog,policy,base_context,materialize_point,
    FAMILIES,STARTUP,ThreeSpinProposal,allocation_update,random_proposal)
from dm_discovery.joint_transport import decode_wire,encode_proposal,wire_schema,CompactCProvider
from dm_discovery.joint_memory import parameters,combination_comparison
ROOT=Path(__file__).resolve().parents[1]


def config(arm='C',**kw):
    d=dict(arm=arm,theory_scope='three_spin_contact',rounds=100,api_budget=100,
        point_budget=800,batch_size=8,population=8,generations=0,complete_allocation=True)
    d.update(kw);return JointConfig(**d)


def test_startup_equal_and_late_extreme_weights_cannot_remove_any_spin():
    c=config();m=[];rows=[]
    for i in range(1,193):
        p=policy(c,i,catalog(),m);rows.append(p)
        m.append(dict(family=p['family'],branch=p['branch'],policy=p,evaluations=8,
            accepted_allocation_update=dict(weights={'scalar':1e6,'fermion':1e-6,'vector':1e-6}) if i==72 else None))
    assert Counter(p['family'] for p in rows[:72])=={f:24 for f in FAMILIES}
    for f in FAMILIES:
        expected={(b,k):2 for b in ('elastic','endo','exo') for k in ('single','small','medium','large')}
        counts=Counter((p['branch'],p['stratum']) for p in rows[:72] if p['family']==f)
        if f=='scalar':
            assert set(counts)=={(b,k) for b in ('elastic','endo','exo') for k in ('single','small','medium')}
            assert min(counts.values())==2 and max(counts.values())==3
        else:assert counts==expected
        own=[p for p in rows[:72] if p['family']==f]
        assert Counter(p['branch'] for p in own)=={'elastic':8,'endo':8,'exo':8}
    late=rows[72:]
    assert all(sum(p['exploration'] for p in late[i:i+4])==1 for i in range(0,120,4))
    assert Counter(p['family'] for p in late if p['exploration'])=={f:10 for f in FAMILIES}
    assert all(p['family']=='scalar' for p in late if not p['exploration'])
    for i in range(3,73):
        counts=Counter(p['family'] for p in rows[:i])
        assert max(counts.values())-min(counts.values())<=1


@pytest.mark.parametrize('family',FAMILIES)
@pytest.mark.parametrize('branch',('elastic','endo','exo'))
def test_all_construction_roundtrips(family,branch):
    rows=[r for r in catalog() if r['family']==family]
    for row in rows:
        p=ParameterPoint(label='a0',mass_GeV=1000,splitting_coordinate=0 if branch=='elastic' else .3,
          selected=[dict(tensor_id=row['id'],degree=row['max_degree'],proton0=.75,neutron0=-.2,
                        proton1=.1 if row['max_degree'] else 0,neutron1=-.1 if row['max_degree'] else 0)])
        ctx=dict(theory_scope='three_spin_contact',policy=dict(family=family,branch=branch,allowed=rows,forced_support=None))
        item=materialize_point(p,ctx,'test','test');x,_=item.optimizer_coordinates();card=item.at(x)
        got=parameters(card,p.model_dump(mode='json')['selected'],'a0')
        assert np.isclose(got['splitting_coordinate'],p.splitting_coordinate,rtol=1e-12,atol=1e-14)
        assert got['selected']==p.model_dump(mode='json')['selected']
        assert item.family==family and card.identity==item.card().identity


def test_full_vector_compact_transport_and_out_of_scope_rejection(tmp_path):
    cfg=config();ctx=base_context(cfg,3,catalog(),[],tmp_path,{})
    ctx['policy']['forced_support']=[r['id'] for r in ctx['policy']['allowed']]
    raw=json.loads(MockProvider().propose(ctx,{})['text'])
    assert len(raw['points'][0]['selected'])==52
    decoded=decode_wire(encode_proposal(raw),ctx)
    assert ThreeSpinProposal.model_validate(raw)==ThreeSpinProposal.model_validate(decoded)
    validate_proposal(decoded,ctx,cfg,set())
    bad=copy.deepcopy(decoded);bad['points'][0]['selected'][0]['tensor_id']='not_a_tensor'
    with pytest.raises(ValueError):validate_proposal(bad,ctx,cfg,set())


def test_D_ignores_memory_and_never_calls_provider(tmp_path):
    c=config('D',rounds=3)
    a=base_context(c,79,catalog(),[],tmp_path,{})
    b=base_context(c,79,catalog(),[dict(family='scalar',accepted_allocation_update=dict(weights={'scalar':1e6,'fermion':1,'vector':1}))],tmp_path,{})
    assert random_proposal(a,c)==random_proposal(b,c)
    assert b['memory']==[]
    s=run(ROOT,c,tmp_path/'D')
    assert s['status']=='completed' and s['mock_calls']==s['api_calls_reserved']==0
    assert s['memory_enabled'] is False
    with pytest.raises(ValueError,match='forbids'):run(ROOT,c,tmp_path/'bad',provider=MockProvider())


def test_allocation_must_reference_scored_spins(tmp_path):
    c=config();ctx=base_context(c,73,catalog(),[],tmp_path,{})
    raw=json.loads(MockProvider().propose(ctx,{})['text'])
    raw['allocation_update']=dict(weights=[dict(key=f,value=2 if f=='scalar' else 1) for f in FAMILIES],
        rationale='Comparison of measured points',evidence=['history:a','history:b'])
    p=ThreeSpinProposal.model_validate(raw)
    hist=[dict(id='a',family='scalar',status='scored',q=4),dict(id='b',family='vector',status='scored',q=3)]
    assert allocation_update(p,ctx,hist,'C')['weights']['scalar']==2
    hist[1]['status']='unsupported_physics'
    with pytest.raises(ValueError,match='already-scored'):allocation_update(p,ctx,hist,'C')
    with pytest.raises(ValueError,match='Startup'):allocation_update(p,dict(ctx,round=72),hist,'C')


@pytest.mark.parametrize('arm',['A','B','C','D'])
def test_shared_graph_resume_three_spins(tmp_path,arm):
    c=config(arm,rounds=6)
    first=run(ROOT,c,tmp_path/arm,pause_after_round=True)
    final=run(ROOT,c,tmp_path/arm,resume=True)
    again=run(ROOT,c,tmp_path/arm,resume=True)
    assert first['status']=='paused' and final['status']=='completed'
    assert final['point_evaluations']==again['point_evaluations']
    assert final['reserved_work']==again['reserved_work']
    assert {f:v['proposals'] for f,v in final['spin_allocation'].items()}=={f:2 for f in FAMILIES}
    if arm!='D':assert final['mock_calls']==6
    assert final['global_pvalue'] is None and final['inference_tier']=='synthetic_test'


def test_cross_spin_is_not_an_interference_probe():
    p=dict(id='a',family='scalar',branch='elastic',delta_keV=0,status='scored',q=2,reward=1,
        parameters=dict(mass_GeV=1000,splitting_coordinate=0,selected=[dict(tensor_id='x',degree=0,proton0=1,neutron0=1,proton1=0,neutron1=0)]))
    b=copy.deepcopy(p);b.update(id='b',family='vector')
    b['parameters']['selected'][0]['proton0']=-1
    assert combination_comparison(p,b)['controlled'] is False


def test_incompatible_response_and_objective_fail_closed():
    with pytest.raises(ValueError,match='response adapter'):
        JointConfig(arm='C',detector_response='eft2024_moments')
    with pytest.raises(ValueError,match='common q'):
        config(search_metric='reward')


def test_capability_mask_preserves_unavailable_witness_without_physics_penalty():
    rows=copy.deepcopy(catalog());target=next(r for r in rows if r['family']=='scalar')
    target['finite_controls']=[dict(branch='elastic',status='unsupported_physics',reason='missing higher current')]
    p=policy(config(),1,rows,[])
    assert target['id'] not in {r['id'] for r in p['allowed']}
    assert p['unavailable_constructions'][0]['physical_exclusion'] is False
    assert target in rows


@pytest.mark.parametrize('arm',['B','C'])
def test_three_spin_provider_full_vector_batch_uses_exact_compact_transport(tmp_path,arm):
    from dm_discovery.contact_claude import MODEL
    cfg=config(arm,batch_size=24 if arm=='B' else 100,population=25,generations=3,point_budget=10000)
    ctx=base_context(cfg,3,catalog(),[],tmp_path,{})
    ctx['policy']['forced_support']=[r['id'] for r in ctx['policy']['allowed']]
    raw=json.loads(MockProvider().propose(ctx,{})['text']);wire=encode_proposal(raw)
    def transport(path,key,payload=None):
        assert payload is not None and 'base_row' in json.dumps(payload)
        return dict(id='offline-fixture',model=MODEL,stop_reason='end_turn',usage=dict(input_tokens=0,output_tokens=0),
                    content=[dict(type='text',text=json.dumps(wire))])
    provider=CompactCProvider(key='fixture-not-a-key',transport=transport,allow_live=True)
    reply=provider.propose(ctx,{})
    assert not reply.get('provider_failure')
    assert json.loads(reply['text'])==raw
    validate_proposal(raw,ctx,cfg,set())
    assert len(json.dumps(wire).encode())<16000


def test_eight_workers_same_direct_points_and_resume(tmp_path):
    serial=run(ROOT,config(rounds=3),tmp_path/'serial')
    parallel=run(ROOT,config(rounds=3,workers=8),tmp_path/'parallel')
    assert serial['best_q']==parallel['best_q']
    for r in range(1,4):
        a=json.loads((tmp_path/f'serial/points/{r:04d}.json').read_text())
        b=json.loads((tmp_path/f'parallel/points/{r:04d}.json').read_text())
        assert [(p['parameters'],p['status'],p['q']) for p in a]==[(p['parameters'],p['status'],p['q']) for p in b]
    journal=(tmp_path/'parallel/work.jsonl').read_bytes()
    run(ROOT,config(rounds=3,workers=8),tmp_path/'parallel',resume=True)
    assert journal==(tmp_path/'parallel/work.jsonl').read_bytes()
    with pytest.raises(RuntimeError,match='Immutable artifact mismatch'):
        run(ROOT,config(rounds=3,workers=8,seed=10),tmp_path/'parallel',resume=True)

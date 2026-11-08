"""Search-control evidence only: synthetic objectives, no live provider calls."""
import copy
import json
from collections import Counter
from pathlib import Path

import pytest

from dm_discovery.joint_policy import JointConfig, policy, joint_base_context, validate_proposal
from dm_discovery.joint_memory import combination_comparison, combination_feedback
from dm_discovery.joint_context import bounded_context, encoded
from dm_discovery.joint_search import run, MockProvider, mock_inventory
from dm_discovery.joint_transport import decode_wire, encode_proposal, wire_context, wire_schema, CompactCProvider
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]


def inventory():
    return [dict(id=f'c{i}',tensor={},old_name=None,max_degree=0,
                 pilot_branches=['elastic','endo','exo'] if i<39 else ['elastic']) for i in range(45)]


def test_full_startup_interleaves_all_branches_and_scales_without_success_dependency():
    inv=inventory();cfg=JointConfig(arm='C',rounds=100,api_budget=100)
    rows=[policy(cfg,r,inv,[]) for r in range(1,101)]
    counts=Counter((p['branch'],p['stratum']) for p in rows[:24])
    assert len(counts)==12 and set(counts.values())=={2}
    assert all(p['exploration'] for p in rows[:24])
    assert all(sum(p['exploration'] for p in rows[i:i+4])==1 for i in range(24,100,4))
    assert len({tuple(p['forced_support']) for p in rows[:24]})>10
    # No completed-point history: invalid calls do not hold the phase at singles.
    assert rows[24]['phase']=='adaptive'


def test_B_C_schedule_and_exploration_ignore_extreme_learned_weights():
    inv=inventory();hist=[]
    for branch in ('elastic','endo','exo'):
        hist.append(dict(branch=branch,weights=dict(K={'1':1e6,'2':1e-6},structures={'c0':1e6,'c1':1e-6})))
    c=JointConfig(arm='C',rounds=100,api_budget=100)
    b=c.model_copy(update={'arm':'B'})
    for r in range(1,101):
        x=policy(c,r,inv,hist);y=policy(b,r,inv,hist)
        assert x==y
        if x['exploration']:
            z=policy(c,r,inv,[])
            assert (x['K'],x['forced_support'])==(z['K'],z['forced_support'])
    assert policy(c,26,inv,[])['forced_support'] is None


def point(name, coeffs, q=1., branch='elastic', mass=1000., delta=0., status='scored', round_index=1):
    return dict(id=name,label=name,round=round_index,origin='agent',structure_id='s'+name,
        branch=branch,delta_keV=delta,status=status,q=q,reward=-q if q is not None else None,
        parameters=dict(mass_GeV=mass,splitting_coordinate=0.,selected=[dict(
            tensor_id=k,degree=0,proton0=v,neutron0=.5*v,proton1=0.,neutron1=0.) for k,v in coeffs.items()]),
        result=dict(status=status,failure=None))


@pytest.mark.parametrize('coeffs,kind', [({'a':0.,'b':2.},'block_ablation'),
    ({'a':-1.,'b':2.},'relative_block_sign_flip'),({'a':1.5,'b':2.},'block_coefficient_change'),
    ({'a':-1.,'b':-2.},'global_sign_flip'),({'a':1.,'b':2.,'c':3.},'block_addition')])
def test_matched_combinations_and_relative_sign_are_not_single_term_rankings(coeffs,kind):
    a=point('new',coeffs,q=3.);b=point('base',{'a':1.,'b':2.})
    result=combination_comparison(a,b)
    assert result['kind']==kind and result['delta_q']==2.
    assert result['evidence_hashes']==[digest(a),digest(b)]
    assert result['controlled']==(kind!='global_sign_flip')


def test_zero_padded_support_and_mismatched_kinematics_and_failures():
    a=point('a',{'a':1.,'b':0.});b=point('b',{'a':1.})
    assert combination_comparison(a,b)['kind']=='identical_amplitude_coordinates'
    a=point('a',{'a':1.,'b':2.},mass=1100.)
    assert not combination_comparison(a,b)['controlled']
    a=point('a',{'a':1.,'b':2.},q=None,status='unsupported_physics')
    r=combination_comparison(a,b)
    assert r['controlled'] and r['status']=='inconclusive' and r['delta_q'] is None
    assert r['reason']=='unscored_endpoint'
    b['branch']='endo'
    assert not combination_comparison(a,b)['same_kinematics']


def context_fixture(tmp_path):
    cfg=JointConfig(arm='C')
    ctx=joint_base_context(cfg,4,mock_inventory(),[],tmp_path,dict(inference_tier='synthetic_test'))
    return cfg,ctx


def test_layered_context_keeps_multiterm_evidence_despite_many_high_single_winners(tmp_path):
    cfg,ctx=context_fixture(tmp_path)
    single=[point(f's{i}',{'a':1.},q=10+i,round_index=i+1) for i in range(50)]
    multi=[point('m1',{'a':1.,'b':2.},q=2.),point('m2',{'a':-1.,'b':2.},q=3.)]
    rel=combination_feedback(multi,[])
    history=[dict(round=1,branch='elastic',combination_feedback=rel)]
    maps={'complete_bin_map':[{'observed':0,'expected':.1}]*50}
    out=bounded_context(ctx,history,single+multi,maps,cfg)
    ids={p['id'] for p in out['parameter_memory']}
    assert {'s49','m1','m2'}<=ids
    assert out['fit_diagnostics']==maps
    assert out['combination_memory'] and out['memory_selection']['returned_combinations']==1
    for relation in out['combination_memory']:
        assert set(relation['evidence'])<=ids
    assert len(encoded(wire_context(out)))+len(encoded(wire_schema()))+4096<=cfg.context_bytes
    assert out['memory_selection']['layers']['multiterm_good']['selected']>0


def test_empty_layers_report_untested_and_no_orphan_relationships(tmp_path):
    cfg,ctx=context_fixture(tmp_path)
    pts=[point('single',{'a':1.})]
    out=bounded_context(ctx,[],pts,None,cfg)
    assert 'multiterm_good' in out['memory_selection']['missing_evidence']
    assert out['combination_memory']==[]
    too_large={'bins':['x'*300000]}
    with pytest.raises(ValueError,match='No bins were discarded'):
        bounded_context(ctx,[],pts,too_large,cfg)


@pytest.mark.parametrize('arm',['B','C'])
def test_dense_real_shape_feedback_preserves_all_bins_and_pair_hashes(tmp_path,arm):
    # Existing saved diagnostic fixture is read only; scores below are invented
    # mathematical context-load fixtures, not fits to these observations.
    old=json.loads((ROOT/'benchmarks/BC_feedback_recovery_20261024/fixtures/C_last_context.json').read_text())
    cfg=JointConfig(arm=arm)
    ctx=joint_base_context(cfg,30,mock_inventory(),[],tmp_path,old['contract'])
    points=[];history=[]
    for r in range(1,81):
        coeffs={'c_'+f'{j:064x}':1. for j in range(48)}
        a=point(f'a{r}',coeffs,q=float(r),round_index=r)
        coeffs[next(iter(coeffs))]=-1.
        b=point(f'b{r}',coeffs,q=float(r)+.1,round_index=r)
        points.extend([a,b])
        history.append(dict(round=r,branch='elastic',combination_feedback=combination_feedback([a,b],[])))
    before=digest([points,history,old['fit_diagnostics']])
    out=bounded_context(ctx,history,points,old['fit_diagnostics'],cfg)
    assert digest([points,history,old['fit_diagnostics']])==before
    assert out['fit_diagnostics']==old['fit_diagnostics']
    assert out['combination_memory']
    assert out['memory_selection']['omitted_points']>0
    assert out['memory_selection']['layers']['multiterm_good']['selected']>0
    ids={p['id']:p for p in out['parameter_memory']}
    for row in out['combination_memory']:
        assert [ids[i]['provenance']['point_hash'] for i in row['evidence']]==row['evidence_hashes']
    assert len(encoded(out))<cfg.context_bytes


def test_tampered_combination_evidence_rejected(tmp_path):
    cfg,ctx=context_fixture(tmp_path)
    pts=[point('a',{'a':1.,'b':2.}),point('b',{'a':-1.,'b':2.})]
    rel=combination_feedback(pts,[]);rel[0]['evidence_hashes'][0]='bad'
    with pytest.raises(ValueError,match='Changed relationship evidence'):
        bounded_context(ctx,[dict(round=1,branch='elastic',combination_feedback=rel)],pts,None,cfg)


def compact(proposal):
    return encode_proposal(proposal)


def test_C_transport_decodes_zero_and_sign_probes_losslessly(tmp_path):
    cfg,ctx=context_fixture(tmp_path)
    raw=json.loads(MockProvider().propose(ctx,{})['text'])
    decoded=decode_wire(compact(copy.deepcopy(raw)),ctx)
    assert decoded==raw
    validate_proposal(decoded,ctx,cfg,set())


@pytest.mark.parametrize('patch',[[0,True],[0.0,100.],[999,1.],[0,100.,0,200.],[0],[0,float('inf')]])
def test_compact_overrides_are_data_not_code_or_ambiguous_indices(tmp_path,patch):
    _,ctx=context_fixture(tmp_path)
    raw=compact(json.loads(MockProvider().propose(ctx,{})['text']))
    raw['rows'][1]=patch
    with pytest.raises(ValueError):decode_wire(raw,ctx)


def test_dense_75_point_lossless_transport_and_actual_provider_adapter(tmp_path):
    from dm_discovery.contact_claude import MODEL
    # Use the same real mock tensors repeatedly only in this wire-size test;
    # fake extra ids are never sent to the physics compiler.
    cfg=JointConfig(arm='C',batch_size=100,point_budget=100)
    ctx=joint_base_context(cfg,1,mock_inventory(),[],tmp_path,{})
    raw=json.loads(MockProvider().propose(ctx,{})['text'])
    for i,p in enumerate(raw['points']):
        p['selected']=[dict(tensor_id='c_'+f'{j:064x}',degree=1,proton0=.12345,
            neutron0=-.23456,proton1=.03456,neutron1=-.04567) for j in range(48)]
        p['selected'][i%48]['proton0']+=i/1000
    wire=encode_proposal(raw)
    assert decode_wire(wire,ctx)==raw
    assert len(encoded(wire))<.15*len(encoded(raw))
    calls=[]
    def transport(path,key,payload=None):
        calls.append(payload)
        return dict(id='offline',model=MODEL,stop_reason='end_turn',usage={},
                    content=[dict(type='text',text=json.dumps(wire))])
    provider=CompactCProvider(key='test-not-a-key',transport=transport,allow_live=True)
    reply=provider.propose(ctx,{})
    assert json.loads(reply['text'])==raw and len(calls)==1
    assert 'base_row' in calls[0]['output_config']['format']['schema']['properties']


def test_compact_truncation_becomes_unscored_validation_error_not_reissued(tmp_path):
    from dm_discovery.contact_claude import MODEL
    calls=[]
    def transport(path,key,payload=None):
        calls.append(path)
        return dict(model=MODEL,stop_reason='max_tokens',usage={'output_tokens':16384},content=[])
    cfg,ctx=context_fixture(tmp_path)
    provider=CompactCProvider(key='test-not-a-key',transport=transport,allow_live=True)
    result=provider.propose(ctx,{})
    assert result['known_output_failure']=='max_tokens'
    assert not result.get('provider_failure') and len(calls)==1
    with pytest.raises(ValueError):validate_proposal(json.loads(result['text']),ctx,cfg,set())


@pytest.mark.parametrize('arm',['B','C'])
def test_full_graph_interleaved_adaptive_feedback_resume_and_budget(tmp_path,arm):
    cfg=JointConfig(arm=arm,rounds=32,population=8,generations=0,batch_size=8,
                    point_budget=256,api_budget=32,complete_allocation=True)
    out=tmp_path/arm
    first=run(ROOT,cfg,out,pause_after_round=True)
    assert first['status']=='paused'
    prefix=(out/'work.jsonl').read_bytes()
    done=run(ROOT,cfg,out,resume=True)
    assert done['rounds_completed']==32 and done['point_evaluations']==256
    assert done['best_score']==done['best_q'] and done['api_calls_reserved']==0
    assert (out/'work.jsonl').read_bytes().startswith(prefix)
    assert done['coverage']['phases']=={'interleaved_startup':24,'adaptive':8}
    assert done['combination_counts']['block_ablation']>0
    assert done['combination_counts']['relative_block_sign_flip']>0
    contexts=[json.loads(p.read_text()) for p in sorted((out/'contexts').glob('*.json'))]
    assert any(c['combination_memory'] for c in contexts)
    for c in contexts:
        ids={p['id'] for p in c['parameter_memory']}
        for r in c['combination_memory']+c['relationship_memory']:assert set(r['evidence'])<=ids
    journal=(out/'work.jsonl').read_bytes()
    run(ROOT,cfg,out,resume=True)
    assert (out/'work.jsonl').read_bytes()==journal
    with pytest.raises((RuntimeError,ValueError)):
        run(ROOT,cfg.model_copy(update={'structure_policy':'legacy_sequential'}),out,resume=True)

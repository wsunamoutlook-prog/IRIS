"""Actual outbound envelopes with fake provider replies; zero network/fit calls."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('c_agent_fixtures',ROOT/'tests/test_c_agent_structure.py')
f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
from cluster import joint_sonnet as tr
from cluster.c_agent_transport import coordinate_contract,normalize,prepare,wire_schema
from cluster.c_agent_structure import config,context_factory,run
from cluster.c_novelty_20261029 import BoundaryPause
from cluster.a_history_transport import META,unpack
from dm_discovery.agent_structure import mock_proposal,build_context
from dm_discovery.joint_transport import encode_proposal
from dm_discovery.joint_context import bounded_context,encoded,unpack_diagnostics
from dm_discovery.three_spin_policy import catalog
from dm_discovery.novel_theory import descriptor
from dm_discovery.schemas import digest


def fixture(tmp_path,family='fermion',branch='endo',kind='CP',large=False):
    history=f.covered_history();ctx=f.context(tmp_path,56,history)
    raw=mock_proposal(ctx);raw.update(family=family,branch=branch)
    allowed=[r for r in ctx['agent_structure']['registry'] if r['family']==family and branch in r['pilot_branches']]
    contacts=([dict(tensor_id=r['id'],degree=r['max_degree'],proton0=.4,neutron0=.2,
        proton1=.3 if r['max_degree'] else 0.,neutron1=-.1 if r['max_degree'] else 0.) for r in (allowed if large else allowed[:1])]
        if 'C' in kind else [])
    poles=([dict(id='phi'+str(j),mass_GeV=2.+j,dark_s=.7,dark_p=.2 if family=='fermion' else 0.,
        proton_s=.6,proton_p=.1,neutron_s=-.2,neutron_p=.3) for j in range(2)] if 'P' in kind else [])
    for p in raw['points']:
        p.update(splitting_coordinate=0. if branch=='elastic' else .3,selected=copy.deepcopy(contacts),poles=copy.deepcopy(poles))
    sid=descriptor(family,branch,contacts,len(poles))['structure_id']
    if any(row['structure_id']==sid for row in history):raw.update(mode='revisit',revisit_structure=sid)
    raw['relationships']=[dict(hypothesis='Synthetic proposed comparison, not a measured result',left='batch:a749',right='batch:a0',metric='q',expected='greater')]
    return ctx,raw,tr.named_base_from_vector(encode_proposal(raw))


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('kind',['C','P','CP'])
def test_all_families_contact_pole_mixed_exact_and_bounded(tmp_path,family,kind):
    ctx,raw,w=fixture(tmp_path,family=family,kind=kind,large=True)
    before=copy.deepcopy(w);got,audit=normalize(w,ctx)
    assert got==raw and w==before
    assert audit['all_supplied_rows_native_validated'] is True
    assert audit['uniform_refill_points']==0 and audit['baseline_exploration_points']==250
    assert audit['uses_physics_scores'] is False and audit['selected_raw_indices']==list(range(750))
    f.accept(got,ctx)
    schema=wire_schema(ctx)
    assert 'const' not in schema['properties']['base_row']['properties']['poles']['items']['properties']['dark_p']
    assert len(encoded(schema))<4000
    assert len(encoded(w))<2*1048576


@pytest.mark.parametrize('change',['underflow','duplicate','bounds','branch','dark_p','unknown','stale','guide','unnamed'])
def test_rejection_including_unretained_extras(tmp_path,change):
    ctx,raw,w=fixture(tmp_path,family='scalar',branch='elastic')
    if change=='underflow':w['rows']=w['rows'][:16]
    elif change=='duplicate':w['rows'][-1]=copy.deepcopy(w['rows'][0])
    elif change=='bounds':w['rows'].append([0,100001])
    elif change=='branch':w['rows'].append([1,.2])
    elif change=='dark_p':w['rows'].append([2+4*len(w['support'])+2,.3])
    elif change=='unknown':w['support'][0]['tensor_id']='undeclared'
    elif change=='stale':w['memory_hash']='0'*64
    elif change=='guide':
        ctx['proposal_coordinate_contract']['contact_index_tables'][0][0]=99
        with pytest.raises(ValueError,match='coordinate'):prepare(ctx)
        return
    else:w=tr.expand_named_base(w)
    before=copy.deepcopy(w)
    with pytest.raises(ValueError):normalize(w,ctx)
    assert w==before


def test_extra_rows_select_before_scoring_and_protect_relationships(tmp_path):
    ctx,raw,w=fixture(tmp_path)
    w['rows']=[[0,100.+i*.1] for i in range(811)]
    w['relationships'][0]['left']='batch:a810'
    got,a=normalize(w,ctx)
    assert len(got['points'])==750 and a['uniform_refill_points']==0
    assert {0,810}<=set(a['selected_raw_indices'])
    assert [p['mass_GeV'] for p in got['points']]==[100.+i*.1 for i in a['selected_raw_indices']]
    assert got['relationships'][0]['left']=='batch:'+a['raw_to_evaluated_label']['a810']
    assert normalize(w,ctx)==(got,a)


def test_actual_outbound_permissions_and_complete_750_reply(tmp_path):
    ctx,raw,w=fixture(tmp_path);sent=[]
    def response(path,key,payload):
        sent.append(payload)
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(w))])
    reply=tr.SonnetProvider('offline-placeholder',arm='C',transport=response).propose(ctx,{})
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    assert json.loads(reply['text'])==raw
    p=sent[0];body=json.loads(p['messages'][0]['content']);schema=p['output_config']['format']['schema']
    assert {'family','branch'}<=set(schema['required'])
    assert schema['properties']['rows']['type']=='array'
    assert 'no generated' not in p['system'].lower() or 'theory menu' in p['system']
    assert 'You select the amplitude structure AND 750' in p['system']
    assert 'DE performs' not in p['system'] and 'Choose a previously untested structural family from the supplied frontier' not in p['system']
    assert 'novelty' not in body['policy'] and body['policy']['forced_support'] is None
    assert 'Use exact tensor objects in policy.allowed.' not in body['grammar']['covariants']
    assert 'Choose exact IDs/tensors from agent_structure.registry' in body['grammar']['covariants']
    assert 'No DE' in body['output_contract']['explanation']
    assert body['wire_format']['rows_layout']['required_unique']==750
    assert 'no refill' in body['wire_format']['exact']
    assert len(p['messages'][0]['content'].encode())<300000


@pytest.mark.parametrize('bad',['underflow','truncated','weights'])
def test_provider_failure_no_paid_retry_on_resume(tmp_path,bad):
    calls=[];out=tmp_path/'invalid'
    def response(path,key,payload):
        ctx=json.loads(payload['messages'][0]['content']);calls.append(ctx['round'])
        raw=mock_proposal(ctx);w=tr.named_base_from_vector(encode_proposal(raw))
        if bad=='weights':w['k_weights']=[dict(key='1',value=1)]
        else:w['rows']=w['rows'][:16]
        return dict(model=tr.MODEL,stop_reason='max_tokens' if bad=='truncated' else 'end_turn',usage={},content=[dict(type='text',text=json.dumps(w))])
    provider=tr.SonnetProvider('offline-placeholder',arm='C',transport=response)
    for resume in (False,True):
        with pytest.raises(BoundaryPause,match='charged_no_retry'):
            run(ROOT,out,rounds=2,workers=1,provider=provider,resume=resume)
        assert calls==[1]
    ledger=[json.loads(s) for s in (out/'work.jsonl').read_text().splitlines()]
    assert [(e['kind'],e['event']) for e in ledger]==[('provider','reserved'),('provider','completed')]
    assert json.loads((out/'rounds/0001.json').read_text())['validation_error']


def test_long_history_full_real_bin_maps_exact_and_under_cap(tmp_path):
    history=f.covered_history()
    ctx,raw,w=fixture(tmp_path,family='vector',large=True)
    selected=raw['points'][0]['selected'];poles=raw['points'][0]['poles']
    for r in range(55,100):
        history.append(dict(round=r,family='vector',branch='endo',selected=copy.deepcopy(selected),poles=copy.deepcopy(poles),
            structure_id=descriptor('vector','endo',selected,len(poles))['structure_id'],
            evaluations=1000,outcome_counts={'scored':1000},points_ref={'path':f'points/{r:04d}.json','hash':'0'*64},
            policy={'agent_structure_cell':'vector:endo:CP:multi:any'},best_q=None))
    # Three synthetic archived proposal errors still appear in mandatory context.
    for r in (90,92,94):history[r-1]['validation_error']='fixture error '+str(r)
    cfg=config(100,1)
    original=build_context(cfg,100,catalog(),history,tmp_path,{},detail='54')
    base=context_factory()(cfg,100,catalog(),history,tmp_path,{})
    restored=unpack(dict(memory=[],agent_structure={'scoreboard':base['agent_structure']['scoreboard']},**{META:base[META]}))
    assert restored['agent_structure']['scoreboard']==original['agent_structure']['scoreboard']
    diag=json.loads((ROOT/'benchmarks/novel_theory_20261029/round47_context_fixture.json').read_text())['diagnostics']
    bounded=bounded_context(base,history,[],diag,cfg)
    assert encoded(unpack_diagnostics(bounded['fit_diagnostics']))==encoded(diag)
    assert [e['source_round'] for e in bounded['mandatory_proposal_repair_feedback']['examples']]==[94,92,90]
    outgoing,schema=prepare(bounded)
    assert len(encoded(outgoing))+len(encoded(schema))+4096<300000
    guide=coordinate_contract(bounded)
    assert len(guide['contact_index_tables'])>=52
    assert guide['contact_index_tables'][51]==[206,207,208,209]
    assert guide['pole_index_tables']['52'][1]==list(range(217,224))
    assert bounded['agent_structure']['completed_cells']==54


def test_context_overflow_stops_before_provider_reservation(tmp_path,monkeypatch):
    import cluster.c_agent_structure as runner
    original=runner.build_context
    def oversized(*a,**k):
        c=original(*a,**k);c['essential_test_fixture']='x'*300001
        return c
    monkeypatch.setattr(runner,'build_context',oversized)
    out=tmp_path/'overflow'
    with pytest.raises(ValueError,match='No bins were discarded'):
        run(ROOT,out,rounds=1,workers=1)
    assert not (out/'work.jsonl').exists() or not (out/'work.jsonl').read_text().strip()

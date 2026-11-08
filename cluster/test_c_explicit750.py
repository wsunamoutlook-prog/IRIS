"""No network/physics: explicit LLM point provenance and preserved continuation."""
import copy,json
from pathlib import Path
import pytest
from cluster import joint_sonnet as tr
from cluster.test_c_named_coordinates import fixture
from cluster.c_novelty_20261029 import config,context_factory,protocol,BoundaryPause
from dm_discovery.joint_policy import validate_proposal
from dm_discovery.joint_transport import encode_proposal
from dm_discovery import joint_search as js

ROOT=Path(__file__).resolve().parents[1]

def strict_fixture(tmp_path,family='scalar',contacts=True,poles=1):
    ctx,w=fixture(tmp_path,family,contacts,poles)
    ctx['explicit_agent_point_requirement']=750
    return ctx,tr.named_base_from_vector(tr.ungroup_rows(w,ctx))

@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('contacts,poles',[(True,0),(False,1),(True,2)])
def test_exact_explicit_points_preserve_every_value(tmp_path,family,contacts,poles):
    ctx,w=strict_fixture(tmp_path,family,contacts,poles);old=copy.deepcopy(ctx);old.pop('explicit_agent_point_requirement')
    expected,_=tr.normalize_C_wire(w,old);before=copy.deepcopy(w)
    got,a=tr.normalize_C_wire(w,ctx)
    assert got==expected and w==before and len(got['points'])==750
    assert a['uniform_refill_points']==0 and a['refill_source'] is None
    assert a['baseline_exploration_points']==250 and a['fabricated_agent_points']==0
    assert a['selected_raw_indices']==list(range(750))

@pytest.mark.parametrize('n',[1,16,749])
def test_underflow_cannot_be_filled(tmp_path,n):
    ctx,w=strict_fixture(tmp_path);w['rows']=w['rows'][:n];w['relationships']=[];before=copy.deepcopy(w)
    with pytest.raises(ValueError,match='need 750 distinct valid LLM points'):tr.normalize_C_wire(w,ctx)
    assert w==before
    old=copy.deepcopy(ctx);old.pop('explicit_agent_point_requirement')
    _,a=tr.normalize_C_wire(w,old);assert a['uniform_refill_points']==750-n

@pytest.mark.parametrize('bad',['duplicate','bounds','derivative'])
def test_no_padding_or_physical_repair(tmp_path,bad):
    ctx,w=strict_fixture(tmp_path)
    if bad=='duplicate':w['rows'][-1]=copy.deepcopy(w['rows'][0])
    if bad=='bounds':w['rows'][-1]=[0,100001]
    if bad=='derivative':
        i=next(i for i,term in enumerate(w['support']) if term['degree']==0)
        w['rows'][-1]=[4+4*i,1]
    before=copy.deepcopy(w)
    with pytest.raises(ValueError):tr.normalize_C_wire(w,ctx)
    assert w==before


def test_extra_explicit_rows_are_selected_without_synthesis(tmp_path):
    ctx,w=strict_fixture(tmp_path)
    w['rows']=[[0,100+i*.1] for i in range(810)]
    got,a=tr.normalize_C_wire(w,ctx)
    assert len(got['points'])==750 and a['uniform_refill_points']==0
    assert [p['mass_GeV'] for p in got['points']]==[100+i*.1 for i in a['selected_raw_indices']]
    assert a['uses_physics_scores'] is False


def test_graph_cannot_bypass_transport_requirement(tmp_path):
    ctx,w=strict_fixture(tmp_path);raw,_=tr.normalize_C_wire(w,ctx)
    cfg=config(rounds=2);raw['points']=raw['points'][:16]
    with pytest.raises(ValueError,match='Exactly 750'):validate_proposal(raw,ctx,cfg,set())


def test_outbound_has_no_refill_permission_and_keeps_flat_schema(tmp_path):
    ctx,w=strict_fixture(tmp_path);old=copy.deepcopy(ctx);old.pop('explicit_agent_point_requirement')
    assert tr.novel_flat_schema(ctx)==tr.novel_flat_schema(old)
    seen=[]
    def respond(path,key,payload):
        sent=json.loads(payload['messages'][0]['content']);seen.append(sent)
        assert payload['max_tokens']==65536
        assert '750 distinct' in payload['system']
        assert '1..1500' not in json.dumps(sent['wire_format'])
        assert 'aim for' not in json.dumps(sent['wire_format'])
        assert 'NEVER filled' in sent['wire_format']['selection']
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(w))])
    got=tr.SonnetProvider('offline',arm='C',transport=respond).propose(ctx,{})
    assert len(seen)==1 and not got.get('format_error') and len(json.loads(got['text'])['points'])==750

@pytest.mark.parametrize('bad',['underflow','truncated','weights'])
def test_invalid_response_charged_once_then_boundary_pause(tmp_path,bad):
    cfg=config(rounds=2);stop=[False];calls=[];out=tmp_path/'run'
    def respond(path,key,payload):
        ctx=json.loads(payload['messages'][0]['content']);calls.append(ctx['round'])
        raw=json.loads(js.MockProvider().propose(ctx,{})['text'])
        wire=tr.named_base_from_vector(encode_proposal(raw))
        if bad!='weights':wire['rows']=wire['rows'][:16]
        else:wire['k_weights']=[dict(key='invalid',value=1)]
        return dict(model=tr.MODEL,stop_reason='max_tokens' if bad=='truncated' else 'end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    provider=tr.SonnetProvider('offline',arm='C',transport=respond,on_format_failure=lambda:stop.__setitem__(0,True))
    with pytest.raises(BoundaryPause):
        js.run(ROOT,cfg,out,provider=provider,context_factory=context_factory(stop,True),protocol=protocol(ROOT,True))
    assert calls==[1]
    entries=[json.loads(s) for s in (out/'work.jsonl').read_text().splitlines()]
    assert [(e['kind'],e['event']) for e in entries]==[('provider','reserved'),('provider','completed')]
    assert json.loads((out/'rounds/0001.json').read_text())['validation_error']
    assert not list((out/'points').glob('*.json'))


def test_strict_graph_750_agent_plus250_broad_and_budgeted_migration(tmp_path):
    from cluster.c_novelty_resume import clone
    cfg=config(rounds=2);old=tmp_path/'old';new=tmp_path/'new'
    seen=[]
    def respond(path,key,payload):
        ctx=json.loads(payload['messages'][0]['content']);seen.append(ctx['round'])
        raw=json.loads(js.MockProvider().propose(ctx,{})['text'])
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(tr.named_base_from_vector(encode_proposal(raw))))])
    provider=tr.SonnetProvider('offline',arm='C',transport=respond)
    js.run(ROOT,cfg,old,provider=provider,pause_after_round=True)
    seen.clear()
    before=(old/'work.jsonl').read_bytes()
    receipt=clone(ROOT,old,new,migration_tag='explicit_points_20261031')
    assert receipt['inherited_provider_reservations']==1 and receipt['inherited_point_attempts']==1000
    done=js.run(ROOT,cfg,new,resume=True,provider=provider,context_factory=context_factory(explicit_points=True),protocol=protocol(ROOT,True))
    assert seen==[2] and done['point_evaluations']==2000 and done['reserved_work']['provider']==2
    rows=json.loads((new/'points/0002.json').read_text())
    assert sum(r['origin']=='agent' for r in rows)==750 and sum(r['origin']=='broad' for r in rows)==250
    assert (old/'work.jsonl').read_bytes()==before and (new/'work.jsonl').read_bytes().startswith(before)
    ctx=json.loads((new/'contexts/0002.json').read_text());assert ctx['explicit_agent_point_requirement']==750
    assert done['global_pvalue'] is None


@pytest.mark.parametrize('changed',[None,'job','output','project','source_hash','command'])
def test_parent_identity_must_match_known_receipt(tmp_path,changed):
    from cluster.c_explicit750_deploy import verify_parent,OLD_SOURCE
    parent=tmp_path/'run_C_context1';prior=tmp_path/'project_context1'
    details='JobId=8118704\n   Command='+str(prior/'cluster/c_novelty_run_20261029.sbatch')+'\n'
    receipt=dict(search_job='8118704',output=str(parent),project=str(prior),source_hash=OLD_SOURCE)
    if changed=='command':details=details.replace('project_context1','unrelated')
    elif changed=='job':receipt['search_job']='wrong'
    elif changed is not None:receipt[changed]='wrong'
    if changed is None:verify_parent(details,parent,'8118704',receipt,dict(source_hash=OLD_SOURCE))
    else:
        with pytest.raises(ValueError,match='mismatch'):verify_parent(details,parent,'8118704',receipt,dict(source_hash=OLD_SOURCE))


def test_policy_certificate_rejects_other_campaign():
    from cluster.c_explicit750_deploy import certificate
    with pytest.raises(ValueError,match='verified context1'):
        certificate(ROOT,ROOT,dict(source_hash='wrong',evaluator_version='deterministic-evaluator-0.28.2'))


def test_validation_before_pause_before_clone():
    s=(ROOT/'cluster/c_explicit750_prepare.sbatch').read_text()
    assert s.index('-m dm_discovery validate')<s.index('-m benchmarks.ac_cluster_fixed_20261028')<s.index('cluster/c_explicit750_deploy.py')<s.index('record=clone(')


def test_exhausted_budget_cannot_start_new_campaign(tmp_path):
    from cluster.c_novelty_resume import clone
    cfg=config(rounds=1);out=tmp_path/'old'
    js.run(ROOT,cfg,out)
    before=(out/'work.jsonl').read_bytes()
    with pytest.raises(ValueError,match='No authorized proposal slots'):
        clone(ROOT,out,tmp_path/'new',migration_tag='explicit_points_20261031')
    assert before==(out/'work.jsonl').read_bytes() and not (tmp_path/'new').exists()

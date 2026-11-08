"""Real-size transport and closed-boundary recovery; no provider network calls."""
import copy,json
from pathlib import Path
import pytest
from cluster import joint_sonnet as tr
from cluster.test_c_named_coordinates import fixture
from dm_discovery.joint_context import ARRAY_ENCODING,encoded,unpack_diagnostics,bounded_context
from dm_discovery.joint_policy import JointConfig,validate_proposal
from dm_discovery.joint_transport import encode_proposal
from dm_discovery import joint_search as js

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/'benchmarks/novel_theory_20261029/round47_context_fixture.json'


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('contacts,poles',[(True,0),(False,1),(True,2)])
def test_complete_real_maps_and_large_frontiers_through_provider(tmp_path,family,contacts,poles):
    base,_=fixture(tmp_path,family,contacts,poles,large=True)
    diag=json.loads(FIXTURE.read_text())['diagnostics']
    base['diagnostic_array_encoding']=ARRAY_ENCODING
    base['proposal_coordinate_contract']=tr.pack_coordinate_guides(tr.novelty_coordinate_guides(base),base)
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,structure_policy='novelty_first_v1',
        rounds=2,api_budget=2,batch_size=1000,point_budget=2000)
    ctx=bounded_context(base,[],[],diag,cfg)
    raw=js.MockProvider().propose(ctx,{})
    wire=tr.named_base_from_vector(encode_proposal(json.loads(raw['text'])))
    calls=[]
    def respond(path,key,payload=None):
        assert payload is not None
        sent=json.loads(payload['messages'][0]['content']);calls.append(sent)
        assert encoded(unpack_diagnostics(sent['fit_diagnostics']))==encoded(diag)
        assert len(payload['messages'][0]['content'].encode())<cfg.context_bytes
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    reply=tr.SonnetProvider('offline-test',arm='C',transport=respond).propose(ctx,{})
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    _,items,_=validate_proposal(json.loads(reply['text']),ctx,cfg,set())
    assert len(calls)==1 and len(items)==750


def test_context_failure_resume_preserves_paid_mock_attempts(tmp_path):
    from cluster.c_novelty_resume import clone
    from cluster.c_novelty_20261029 import context_factory,protocol
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,structure_policy='novelty_first_v1',
        rounds=2,api_budget=2,batch_size=1000,point_budget=2000)
    old,new=tmp_path/'old',tmp_path/'new';factory=context_factory()
    def fail_on_second(cfg,r,*args):
        if r==2:raise ValueError('investigated context size failure before provider reservation')
        return factory(cfg,r,*args)
    with pytest.raises(ValueError,match='context size failure'):
        js.run(ROOT,cfg,old,context_factory=fail_on_second,protocol=protocol(ROOT))
    journal=(old/'work.jsonl').read_bytes();first=(old/'rounds/0001.json').read_bytes()
    rec=clone(ROOT,old,new,migration_tag='lossless_context_20261030')
    assert rec['next_round']==2 and rec['inherited_point_attempts']==1000
    assert rec['inherited_provider_reservations']==1 and rec['remaining_provider_slots']==1
    done=js.run(ROOT,cfg,new,resume=True,context_factory=context_factory(),protocol=protocol(ROOT))
    assert done['point_evaluations']==2000 and done['mock_calls']==2
    assert (old/'work.jsonl').read_bytes()==journal
    assert (new/'work.jsonl').read_bytes().startswith(journal)
    assert (new/'rounds/0001.json').read_bytes()==first
    ctx=json.loads((new/'contexts/0002.json').read_text())
    assert ctx['diagnostic_array_encoding']==ARRAY_ENCODING


def test_migration_refuses_different_source():
    from cluster.c_lossless_context_20261030 import certificate
    with pytest.raises(ValueError,match='investigated transition2'):
        certificate(ROOT,ROOT,dict(source_hash='wrong'))


@pytest.mark.parametrize('change',[None,'round','next','failure','provider','points','unfinished','immutable'])
def test_real_boundary_guard(tmp_path,change):
    from types import SimpleNamespace
    from collections import Counter
    from cluster.c_lossless_context_20261030 import verify_closed_boundary
    row=dict(round=46,points_ref='points/0046.json');(tmp_path/'rounds').mkdir()
    (tmp_path/'rounds/0046.json').write_text(json.dumps(row))
    state=SimpleNamespace(next=('context',),values=dict(round=47,memory=[row],provider_failure={}))
    ledger=SimpleNamespace(_counts=Counter(provider=46,point=22000),reserved={1},completed={1})
    if change=='round':state.values['round']=46
    if change=='next':state.next=('provider',)
    if change=='failure':state.values['provider_failure']={'unknown':True}
    if change=='provider':ledger._counts['provider']=47
    if change=='points':ledger._counts['point']=21999
    if change=='unfinished':ledger.completed=set()
    if change=='immutable':(tmp_path/'rounds/0046.json').write_text('{"round":46}')
    if change is None:verify_closed_boundary(tmp_path,state,ledger)
    else:
        with pytest.raises(ValueError):verify_closed_boundary(tmp_path,state,ledger)

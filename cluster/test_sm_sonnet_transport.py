"""Lossless transport and charged-boundary recovery; no network or physics fit."""
import copy
import json
from pathlib import Path

import pytest
from cluster import joint_sonnet as tr
from cluster.ac_sm200_20261103 import config,guarded_context,run,mark_fault,GuardPause
from cluster.ac_sm200_schema_repair import clone_arm,acknowledged_rejection,EXPECTED_FAILURE,RECEIPT
from cluster.sm_sonnet_transport import wire_schema,encode,decode
from dm_discovery.agent_structure import response_schema,mock_proposal
from dm_discovery.joint_context import bounded_context
from dm_discovery.joint_transport import encode_proposal
from dm_discovery.sm_competition import wrap,envelope_schema,unwrap
from dm_discovery.three_spin_policy import catalog

ROOT=Path(__file__).resolve().parents[1]


def fixture(tmp_path,arm,kind='dm_plus_background'):
    cfg=config(arm)
    ctx=guarded_context(ROOT,tmp_path,arm)(cfg,1,catalog(),[],tmp_path,{})
    if arm=='C':
        ctx=bounded_context(ctx,[],[],None,cfg,dict(provider_used=0,provider_limit=200,points_used=0,points_limit=200000))
    amp=mock_proposal(ctx) if kind=='dm_plus_background' else None
    native_amp=tr.named_base_from_vector(encode_proposal(amp)) if arm=='C' and amp else amp
    raw=wrap(ctx,native_amp,kind=kind)
    if kind=='sm_process':
        raw['explanation']['process']=dict(channel='neutron_xe_elastic',energies_MeV=[8.,14.],weights=[.3,.7])
    from cluster.c_agent_transport import wire_schema as c_schema
    schema=envelope_schema(c_schema(ctx) if arm=='C' else response_schema())
    return ctx,amp,raw,schema


def assert_no_branches(node):
    if isinstance(node,dict):
        assert not {'anyOf','oneOf','default'} & set(node)
        if node.get('type')=='object':assert set(node['required'])==set(node['properties'])
        for value in node.values():assert_no_branches(value)
    elif isinstance(node,list):
        for value in node:assert_no_branches(value)


@pytest.mark.parametrize('arm',['A','C'])
@pytest.mark.parametrize('kind',['dm_plus_background','background_only','research_only','sm_process'])
def test_actual_provider_wire_native_round_trip(tmp_path,arm,kind):
    ctx,amp,raw,schema=fixture(tmp_path,arm,kind)
    original=copy.deepcopy(raw);wire=encode(raw,schema);sent=[]
    def transport(path,key,payload):
        sent.append(payload)
        assert payload['output_config']['format']['schema']==wire_schema(schema)
        assert_no_branches(payload['output_config']['format']['schema'])
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    reply=tr.SonnetProvider('offline-placeholder',arm=arm,transport=transport,sm_wire=True).propose(ctx,envelope_schema(response_schema()))
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    choice,got=unwrap(json.loads(reply['text']),ctx)
    assert choice.kind==kind and got==amp and raw==original and len(sent)==1
    assert len(sent[0]['messages'][0]['content'].encode())<300000
    if amp and arm=='C':
        assert len(got['points'])==750 and reply['point_selection']['uniform_refill_points']==0


@pytest.mark.parametrize('channel',['neutron_xe_elastic','neutrino_xe_vector','gamma_e_compton','neutrino_e_elastic'])
def test_process_channels_still_have_exact_native_cards(tmp_path,channel):
    ctx,_,raw,schema=fixture(tmp_path,'A','sm_process')
    raw['explanation']['process']=dict(channel=channel,energies_MeV=[8.] if channel=='neutron_xe_elastic' else [],weights=[1.] if channel=='neutron_xe_elastic' else [])
    raw['explanation']['focus']='neutron' if channel.startswith('neutron') else 'ordinary_ER' if channel.startswith('gamma') else 'neutrino'
    choice,amp=unwrap(decode(encode(raw,schema),schema),ctx)
    assert amp is None and choice.process.channel==channel


@pytest.mark.parametrize('family',['scalar','fermion','vector'])
@pytest.mark.parametrize('kind',['C','P','CP'])
def test_C_all_spins_contacts_and_poles_keep_750_explicit_points(tmp_path,family,kind):
    from cluster.test_c_agent_transport import fixture as c_fixture
    from cluster.c_agent_transport import wire_schema as c_schema
    from dm_discovery.sm_competition import add_context
    ctx,expected,amplitude=c_fixture(tmp_path,family=family,kind=kind,large=True)
    ctx=add_context(ctx,[])
    schema=envelope_schema(c_schema(ctx))
    wire=encode(wrap(ctx,amplitude),schema)
    def transport(path,key,payload):
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    reply=tr.SonnetProvider('offline-placeholder',arm='C',transport=transport,sm_wire=True).propose(ctx,envelope_schema(response_schema()))
    assert not reply.get('format_error') and not reply.get('provider_failure'),reply
    _,got=unwrap(json.loads(reply['text']),ctx)
    assert got==expected and len(got['points'])==750
    assert reply['point_selection']['fabricated_agent_points']==0


@pytest.mark.parametrize('bad',['two_amplitudes','native_null','missing_process','missing_energy','stale','C_underflow','C_bad_value'])
def test_wire_does_not_repair_bad_output(tmp_path,bad):
    arm='C' if bad.startswith('C_') else 'A'
    ctx,_,raw,schema=fixture(tmp_path,arm,'sm_process' if bad=='missing_energy' else 'dm_plus_background')
    wire=encode(raw,schema)
    if bad=='two_amplitudes':wire['amplitude']*=2
    elif bad=='native_null':wire['explanation']['process']=None
    elif bad=='missing_process':del wire['explanation']['process']
    elif bad=='missing_energy':del wire['explanation']['process'][0]['energies_MeV']
    elif bad=='stale':wire['round']=2
    elif bad=='C_underflow':wire['amplitude'][0]['rows']=wire['amplitude'][0]['rows'][:16]
    else:wire['amplitude'][0]['rows'][-1]=[0,1e9]
    before=copy.deepcopy(wire);calls=[]
    def transport(path,key,payload):
        calls.append(path)
        return dict(model=tr.MODEL,stop_reason='end_turn',usage={},content=[dict(type='text',text=json.dumps(wire))])
    reply=tr.SonnetProvider('offline-placeholder',arm=arm,transport=transport,sm_wire=True).propose(ctx,envelope_schema(response_schema()))
    assert reply.get('format_error') and wire==before and calls==['messages']


class ControlledProvider:
    offline=True
    def __init__(self,failure=EXPECTED_FAILURE):self.failure=failure;self.calls=[]
    def propose(self,ctx,schema):
        self.calls.append(ctx['round'])
        if self.failure:return dict(provider_failure=self.failure,response_received=True,transport_attempted=True)
        raw=wrap(ctx,None,kind='sm_process')
        raw['explanation']['process']=dict(channel='neutron_xe_elastic',energies_MeV=[8.],weights=[1.])
        return dict(text=json.dumps(raw))


def paused_pair(tmp_path,failure=EXPECTED_FAILURE):
    parent=tmp_path/'parent';p=ControlledProvider(failure)
    summary=run(ROOT,parent,'A',provider=p,workers=8)
    assert summary['status']=='blocked'
    mark_fault(parent,'A',dict(kind='provider_failure',detail=failure),1)
    with pytest.raises(GuardPause):run(ROOT,parent,'C',provider=ControlledProvider(),workers=8)
    return parent


def test_known_failure_migration_preserves_budget_and_no_replay(tmp_path):
    parent=paused_pair(tmp_path);target=tmp_path/'new'
    before=(parent/'run_A/work.jsonl').read_bytes()
    old_round=(parent/'run_A/rounds/0001.json').read_bytes()
    for arm in ('A','C'):
        r=clone_arm(ROOT,parent/f'run_{arm}',target/f'run_{arm}',arm)
        expected=1 if arm=='A' else 0
        assert r['inherited_provider_reservations']==expected and r['total_provider_cap']==200
        assert r['next_round']==expected+1 and r['remaining_provider_slots']==200-expected
        p=ControlledProvider(failure=None)
        done=run(ROOT,target,arm,provider=p,workers=8,resume=True,pause_after_round=True)
        assert p.calls==[expected+1] and done['reserved_work']['provider']==expected+1
        assert done['point_evaluations']==1
    assert (parent/'run_A/work.jsonl').read_bytes()==before
    assert (target/'run_A/work.jsonl').read_bytes().startswith(before)
    assert (target/'run_A/rounds/0001.json').read_bytes()==old_round
    with pytest.raises(ValueError,match='exists'):clone_arm(ROOT,parent/'run_A',target/'run_A','A')
    row=json.loads(old_round);row['provider_failure']['message']='different'
    assert not acknowledged_rejection(target/'run_A',row)


@pytest.mark.parametrize('change',['unknown','other_http','other_message'])
def test_other_provider_failures_never_advanced(tmp_path,change):
    bad=copy.deepcopy(EXPECTED_FAILURE)
    if change=='unknown':bad['outcome_unknown']=True
    elif change=='other_http':bad['http_status']=401
    else:bad['message']='some other error'
    parent=paused_pair(tmp_path,bad)
    with pytest.raises(ValueError,match='investigated'):clone_arm(ROOT,parent/'run_A',tmp_path/'new','A')
    assert not (tmp_path/'new').exists()


def test_continuation_submission_explicit_parent_and_resume(tmp_path):
    from cluster.stage_ac_sm200_20261103 import submit_jobs
    from types import SimpleNamespace
    calls=[]
    def execute(command,**kwargs):
        calls.append(command);return SimpleNamespace(stdout=str(700+len(calls)))
    parent=tmp_path/'old'
    submit_jobs(ROOT,tmp_path,{'fixture':True},execute,continuation_parent=parent)
    assert calls[0][-1]==str(parent)
    assert calls[1][-2:]==['A','--resume'] and calls[2][-2:]==['C','--resume']
    assert all('--dependency=afterok:701' in command for command in calls[1:])

"""Offline transport equivalence, rejection, and metered-checkpoint regression."""
import copy
import json
from pathlib import Path

import pytest

from benchmarks import abc_c_output_recovery_20261024 as fix
from dm_discovery.contact_claude import ClaudeContactProvider, MODEL
from dm_discovery.joint_policy import JointConfig, joint_base_context, validate_proposal
from dm_discovery.joint_search import MockProvider, run, mock_inventory

ROOT = Path(__file__).resolve().parents[1]


def config(**changes):
    values = dict(arm='C', rounds=5, batch_size=100, point_budget=500, api_budget=5)
    values.update(changes)
    return JointConfig(**values)


def context(tmp_path):
    return joint_base_context(config(), 1, mock_inventory(), [], tmp_path,
                              dict(inference_tier='synthetic_test'))


def encode(full):
    shared = [{k:s[k] for k in ('tensor_id', 'degree')} for s in full['points'][0]['selected']]
    rows = []
    for point in full['points']:
        row = [point['mass_GeV'], point['splitting_coordinate']]
        for s in point['selected']:
            row.extend(s[k] for k in ('proton0', 'neutron0', 'proton1', 'neutron1'))
        rows.append(row)
    return dict({k:v for k,v in full.items() if k!='points'}, support=shared, rows=rows)


def response(text, stop='end_turn', model=MODEL, tokens=100):
    return dict(id='msg_fixture', model=model, stop_reason=stop,
        content=[dict(type='text', text=text)], usage=dict(input_tokens=100, output_tokens=tokens))


def test_lossless_full75_parameters_and_feedback(tmp_path):
    ctx = context(tmp_path)
    ctx['fit_diagnostics'] = dict(samples=[dict(nll=[1.125, 2.5], included=[True, False])])
    full = json.loads(MockProvider().propose(ctx, {})['text'])
    wire = encode(full)
    decoded = fix.decode_wire(wire, ctx)
    old, old_items, _ = validate_proposal(full, ctx, config(), set())
    new, new_items, _ = validate_proposal(decoded, ctx, config(), set())
    assert old == new and old_items == new_items
    encoded = fix.wire_context(ctx)
    for k in ctx: assert encoded[k] == ctx[k]
    assert len(json.dumps(wire)) < .45 * len(json.dumps(full))
    assert ctx['optimizer']['agent_batch'] == 75


def test_compact_accounting_is_lossless_and_scoped_to_C_invocation():
    import dm_discovery.joint_search as core
    old=core.json; original_dumps=json.dumps
    payload=dict(values=[1.25,-3.5,True,None],text='原值',nested={'q':8.5})
    with fix.compact_context_accounting():
        compact=core.json.dumps(payload,allow_nan=False)
        assert compact==json.dumps(payload,allow_nan=False,separators=(',',':'))
        assert json.loads(compact)==payload
        assert json.dumps is original_dumps
        ctx=dict(payload,arm='C',optimizer={},memory_hash='0'*64)
        counted=core.json.dumps(ctx)
        assert json.loads(counted)==ctx
        assert len(counted)==len(json.dumps(ctx,separators=(',',':')))+fix.CONTEXT_RECEIPT_RESERVE
    assert core.json is old and json.dumps is original_dumps


@pytest.mark.parametrize('change', ['count','width','nan','bool','string','duplicate_support',
                                    'degree_zero','extra_key','stale','bounds'])
def test_malformed_wire_never_silently_padded_or_clipped(tmp_path, change):
    ctx=context(tmp_path); raw=encode(json.loads(MockProvider().propose(ctx, {})['text']))
    if change=='count': raw['rows'].pop()
    elif change=='width': raw['rows'][0].append(1.)
    elif change=='nan': raw['rows'][0][0]=float('nan')
    elif change=='bool': raw['rows'][0][0]=True
    elif change=='string': raw['rows'][0][0]='1000'
    elif change=='duplicate_support': raw['support'].append(raw['support'][0])
    elif change=='degree_zero': raw['rows'][0][4]=.1
    elif change=='extra_key': raw['data_override']=True
    elif change=='stale': raw['round']=2
    elif change=='bounds': raw['rows'][0][2]=4.01
    with pytest.raises(ValueError): fix.decode_wire(raw,ctx)


def test_mixed_degree_multiterm_encoding_has_no_physics_restriction(tmp_path):
    ctx=context(tmp_path);ctx['policy']['forced_support']=None
    raw=json.loads(MockProvider().propose(ctx,{})['text'])
    other=mock_inventory()[1]['id']
    for point in raw['points']:
        point['selected'].append(dict(tensor_id=other,degree=1,proton0=-1.3,neutron0=2.1,proton1=.21,neutron1=-.74))
    decoded=fix.decode_wire(encode(raw),ctx)
    assert decoded['points']==raw['points']


@pytest.mark.parametrize('kind', ['cut','unknown','wrong_model','malformed'])
def test_provider_outcomes_are_separate_and_no_transport_retry(tmp_path, kind):
    ctx=context(tmp_path); calls=[]
    def transport(path,key,payload):
        calls.append(payload)
        if kind=='unknown': raise TimeoutError('fixture unknown')
        if kind=='wrong_model': return response('{}',model='wrong-model')
        if kind=='cut': return response('{',stop='max_tokens',tokens=16384)
        return response('{}')
    p=fix.CompactCProvider(key='fixture-secret',transport=transport,audit_dir=tmp_path/'audit')
    reply=p.propose(ctx,{})
    assert len(calls)==1 and calls[0]['max_tokens']==16384
    assert 'fixture-secret' not in json.dumps(calls)
    if kind in ('unknown','wrong_model'):
        assert reply['provider_failure'] and 'text' not in reply
    else:
        assert not reply.get('provider_failure')
        assert 'rejected' in json.loads(reply['text'])
        with pytest.raises(ValueError):
            validate_proposal(json.loads(reply['text']),ctx,config(),set())


def test_compact_provider_dispatches_once_and_original_validator_still_applies(tmp_path):
    ctx=context(tmp_path); full=json.loads(MockProvider().propose(ctx,{})['text'])
    calls=[]
    def transport(path,key,payload):
        calls.append(payload)
        return response(json.dumps(encode(full)))
    p=fix.CompactCProvider(key='fixture-secret',transport=transport)
    reply=p.propose(ctx,{})
    assert len(calls)==1
    validate_proposal(json.loads(reply['text']),ctx,config(),set())
    assert reply['wire_receipt']['expanded_proposal_hash']


class FixtureProvider(fix.CompactCProvider):
    def __init__(self):
        self.fixed=False; self.calls=[]
        def transport(path,key,payload):
            ctx=json.loads(payload['messages'][0]['content']);r=ctx['round'];self.calls.append(r)
            if not self.fixed and r==3:return response('{',stop='max_tokens',tokens=16384)
            full=json.loads(MockProvider().propose(ctx,{})['text'])
            if not self.fixed and r==1: full['points']=full['points'][:14]
            return response(json.dumps(encode(full) if self.fixed else full))
        super().__init__(key='fixture-secret',transport=transport)

    def propose(self,ctx,schema):
        if self.fixed:return super().propose(ctx,schema)
        return ClaudeContactProvider.propose(self,ctx,schema)


def test_resume_three_billed_calls_and_100_points_without_replay(tmp_path):
    cfg=config();p=FixtureProvider();out=tmp_path/'C'
    before=run(ROOT,cfg,out,provider=p)
    assert before['status']=='blocked' and p.calls==[1,2,3]
    assert before['point_evaluations']==100 and before['mock_calls']==3
    old_files={str(f.relative_to(out)):f.read_bytes() for folder in ('rounds','points','work','contexts')
               for f in (out/folder).rglob('*.json')}
    journal=(out/'work.jsonl').read_bytes()
    proof=fix.reopen_checkpoint(ROOT,out)
    assert proof['next_round']==4 and proof['remaining_proposal_calls']==2
    assert (out/'work.jsonl').read_bytes()==journal and p.calls==[1,2,3]
    assert fix.reopen_checkpoint(ROOT,out)==proof
    p.fixed=True
    after=run(ROOT,cfg,out,provider=p,resume=True)
    assert after['status']=='completed' and after['rounds_completed']==5
    assert after['point_evaluations']==300 and after['de_point_evaluations']==0
    assert after['mock_calls']==5 and p.calls==[1,2,3,4,5]
    assert after['unresolved_work']==0
    for path,data in old_files.items():assert (out/path).read_bytes()==data
    again=run(ROOT,cfg,out,provider=p,resume=True)
    assert again['point_evaluations']==300 and p.calls==[1,2,3,4,5]


def test_future_known_cut_advances_once_but_unknown_stops(tmp_path):
    for unknown in (False,True):
        calls=[]
        def transport(path,key,payload):
            ctx=json.loads(payload['messages'][0]['content']);r=ctx['round'];calls.append(r)
            if r==1:
                if unknown:raise TimeoutError()
                return response('{',stop='max_tokens',tokens=16384)
            return response(json.dumps(encode(json.loads(MockProvider().propose(ctx,{})['text']))))
        p=fix.CompactCProvider(key='fixture-secret',transport=transport)
        out=tmp_path/str(unknown);s=run(ROOT,config(rounds=3,api_budget=3),out,provider=p)
        assert calls==([1] if unknown else [1,2,3])
        assert s['status']==('blocked' if unknown else 'completed')
        assert s['point_evaluations']==(0 if unknown else 200)
        if unknown:
            with pytest.raises(ValueError,match='known received'):
                fix.reopen_checkpoint(ROOT,out)


def test_changed_source_and_wrong_arm_cannot_be_migrated(tmp_path,monkeypatch):
    out=tmp_path/'C';run(ROOT,config(),out,provider=FixtureProvider())
    monkeypatch.setattr(fix,'source_fingerprint',lambda _: 'changed')
    with pytest.raises(ValueError,match='source changed'):fix.reopen_checkpoint(ROOT,out)
    contract=json.loads((out/'contract.json').read_text());contract['config']['arm']='B'
    (out/'contract.json').write_text(json.dumps(contract))
    with pytest.raises(ValueError,match='restricted to C'):fix.reopen_checkpoint(ROOT,out)

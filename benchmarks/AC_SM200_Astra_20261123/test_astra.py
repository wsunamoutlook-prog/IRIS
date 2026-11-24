"""Astra adapter, charged boundary and warm SQLite checks with synthetic replies."""
import io
import json
import gc
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

from astra_provider import AstraProvider, MODEL, ModelAccessError
from warm_start import advance_checkpoint, continuation_config, copy_history
from cluster import ac_sm200_20261103 as original, ac_sm200_memory_migration as migration
from cluster.sm_sonnet_transport import encode
from cluster.test_sm_sonnet_transport import fixture
from dm_discovery import agent_structure, joint_search as js, sm_competition
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest


KEY = 'synthetic-credential-never-used-for-auth'
ROOT = Path(original.__file__).resolve().parents[1]
SCHEMA = sm_competition.envelope_schema(agent_structure.response_schema())


def completion(wire):
    return dict(id='resp_test', model=MODEL, status='completed',
                usage=dict(input_tokens=50, output_tokens=100, total_tokens=150),
                output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(wire))])])


def adapter(reply, tmp_path, sent, **kw):
    def transport(payload,key,timeout):
        sent.append(payload)
        if isinstance(reply,Exception):
            raise reply
        return reply
    return AstraProvider(KEY,transport=transport,lookup=lambda k:dict(id=MODEL),audit_dir=tmp_path/'audit',**kw)


@pytest.mark.parametrize('kind',['dm_plus_background','research_only','background_only','sm_process'])
def test_native_response_and_full_memory(tmp_path,kind):
    ctx, amp, raw, schema = fixture(tmp_path,'C',kind)
    sent = []
    result = adapter(completion(encode(raw,schema)),tmp_path,sent).propose(ctx,SCHEMA)
    assert not result.get('provider_failure') and not result.get('format_error')
    choice, recovered = sm_competition.unwrap(json.loads(result['text']),ctx)
    assert recovered == amp and choice.kind == kind and len(sent) == 1
    if amp:
        assert len(recovered['points'])==750 and result['point_selection']['fabricated_agent_points']==0
    wire = json.loads(sent[0]['input'])
    assert sent[0]['model']==MODEL and sent[0]['store'] is False and 'tools' not in sent[0]
    assert wire['memory_hash']==ctx['memory_hash']
    assert {'explanation','amplitude'} <= set(wire['response_json_schema']['required'])
    assert migration.load(tmp_path/'audit/0001.request.json')['context_hash']==digest(ctx)


@pytest.mark.parametrize('bad',['short_rows','stale_round','no_explanation','token_limit'])
def test_returned_invalid_charge_without_scoring_or_retry(tmp_path,bad):
    ctx,_,raw,schema = fixture(tmp_path,'C')
    wire = encode(raw,schema)
    if bad=='short_rows':
        wire['amplitude'][0]['rows'] = wire['amplitude'][0]['rows'][:18]
    if bad=='stale_round':
        wire['round'] += 1
    if bad=='no_explanation':
        del wire['explanation']
    reply = completion(wire)
    if bad=='token_limit':
        reply.update(status='incomplete',incomplete_details={'reason':'max_output_tokens'})
    sent = []
    out = adapter(reply,tmp_path,sent).propose(ctx,SCHEMA)
    assert len(sent)==1 and out['format_error'] and out['response_received'] and out['usage']==reply['usage']
    assert 'provider_failure' not in out and 'point_selection' not in out


@pytest.mark.parametrize('failure',[TimeoutError(),HTTPError('https://api.openai.com',503,'',{},None),
                                    dict(model='different',status='completed')])
def test_unknown_never_reissued(tmp_path,failure):
    ctx,_,_,_ = fixture(tmp_path,'C','background_only')
    sent=[]
    provider=adapter(failure,tmp_path,sent)
    result=provider.propose(ctx,SCHEMA)
    assert result['provider_failure']['outcome_unknown'] is True and len(sent)==1
    with pytest.raises(FileExistsError):
        provider.propose(ctx,SCHEMA)
    assert len(sent)==1 and migration.load(tmp_path/'audit/0001.receipt.json')['round']==1


def test_first_live_context_gate_precedes_dispatch(tmp_path):
    ctx,_,_,_=fixture(tmp_path,'C','background_only')
    ctx['round']=232
    sent=[]
    provider=adapter({},tmp_path,sent,first_context_hash='changed')
    with pytest.raises(ValueError,match='C232 context'):
        provider.propose(ctx,SCHEMA)
    assert not sent and not (tmp_path/'audit').exists()


@pytest.mark.parametrize('kind',['401','404','network','wrong_id'])
def test_exact_model_lookup_no_generation(tmp_path,kind):
    def lookup(_):
        if kind=='network':
            raise URLError('private diagnostic')
        if kind=='wrong_id':
            return {'id':'other'}
        raise HTTPError('https://api.openai.com',int(kind),'',{},io.BytesIO(b'{"error":{"code":"model_not_found","message":"private diagnostic"}}'))
    p=AstraProvider(KEY,transport=lambda *_:pytest.fail('lookup generated'),lookup=lookup)
    with pytest.raises((ValueError,ModelAccessError)) as error:
        p.preflight()
    if kind in ('401','404'):
        assert error.value.diagnostic['http_status']==int(kind)
    assert 'private diagnostic' not in str(error.value)


def test_both_authorization_caps(tmp_path):
    auth=migration.load(Path(__file__).with_name('authorization.json'))
    old=original.config('C').model_copy(update=dict(rounds=250,api_budget=250)).model_dump(mode='json')
    cfg=continuation_config({'config':old},auth)
    assert (cfg.rounds,cfg.api_budget,cfg.point_budget,cfg.agent_points)==(261,261,230000,750)
    assert js.runtime_config(cfg,True).max_de_calls==230000
    for key,bad in [('new_proposals',31),('new_point_ceiling',100001),('inherit_memory',False),('model','other')]:
        with pytest.raises(ValueError):
            continuation_config({'config':old},dict(auth,**{key:bad}))


def test_closed_sqlite_and_points_carry_forward(tmp_path):
    parent,child=tmp_path/'original/run_C',tmp_path/'child/run_C'
    cfg=JointConfig(arm='C',rounds=1,api_budget=1,point_budget=8)
    initial=js.run(ROOT,cfg,parent,provider=js.MockProvider())
    assert initial['status']=='completed' and initial['point_evaluations']==8
    # Simulate the exited parent Slurm process before recording its closed database.
    gc.collect()
    with closing(sqlite3.connect(parent/'checkpoints.sqlite')) as conn:
        assert conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0] == 0
    history=migration.rows_in(parent)
    original_db=migration.sha(parent/'checkpoints.sqlite')
    child.mkdir(parents=True)
    meta,count=copy_history(parent,child)
    assert count>len(meta)>0 and migration.rows_in(child)==history
    cfg=cfg.model_copy(update=dict(rounds=2,api_budget=2,point_budget=16))
    ledger=js.JointLedger(child,js.runtime_config(cfg,False))
    advance_checkpoint(child,ROOT,cfg,ledger,history)
    state=migration.checkpoint(child,cfg,ledger,ROOT)
    assert state.next==('context',) and state.values['round']==2 and state.values['memory']==history
    assert ledger._counts['point']==8 and ledger._counts['provider']==1
    assert js.read_points(history,child,{})==js.read_points(history,parent,{})
    assert migration.sha(parent/'checkpoints.sqlite')==original_db and migration.rows_in(parent)==history

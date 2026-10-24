import json
from pathlib import Path
import numpy as np
import pytest
from dm_discovery.contact_search import (config,draw,make_context,materialize,mock_response,response_schema,ARMS)
from dm_discovery.contact_onshell import regular_remainders
from dm_discovery.bootstrap_adapter import REGISTERED
from dm_discovery.f_matching import term
from dm_discovery.contact_adapter import roundtrip_audit
from dm_discovery.schemas import digest
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.contact_claude import ProposalJournal
from benchmarks.contact_claude_comparison_20261023 import execute_round,run_config


def inventory():
    # Unit-test inventory validates grammar only, never claims nuclear coverage.
    return [dict(id=k,tensor=t.model_dump(mode='json'),old_name=next((n for n in REGISTERED if term(n)==t),None),
        max_degree=(2-len(t.momenta))//2,pilot_branches=['elastic','endo','exo']) for k,t in regular_remainders()]


def test_quota_bounds_and_all_old_in_expanded(tmp_path):
    inv=inventory()
    for arm in ARMS:
        assert sum(draw(arm,r,inv)['uniform'] for r in range(1,21))==5
        for r in range(1,21):
            c=make_context(arm,r,inv,[],tmp_path,{'inference_tier':'synthetic_test'})
            reply=mock_response(c);item,p=materialize(reply['text'],c)
            if item is None:continue
            x,bounds=item.optimizer_coordinates()
            assert roundtrip_audit(item.at(x))['status']=='passed_adapter_identity'
            assert len(item.coordinates)==1+(r%3!=1)+sum(2*(s.degree+1) for s in p.selected)
            assert item.card().mass_GeV==1000
    for r in range(1,21):
        assert {x['id'] for x in draw('old9',r,inv)['allowed']}<={x['id'] for x in draw('expanded',r,inv)['allowed']}
    cfg=config('old9');assert cfg.de_population*(cfg.de_generations+1)==500


def test_invalid_proposals_and_zero_slope_keeps_coordinate(tmp_path):
    c=make_context('old9',2,inventory(),[],tmp_path,{})
    p=json.loads(mock_response(c)['text']);p['selected'][0]['degree']=1
    p['selected'][0]['proton1']=p['selected'][0]['neutron1']=0.
    item,_=materialize(json.dumps(p),c)
    assert len(item.coordinates)==6
    bad=dict(p,memory_hash='0'*64)
    with pytest.raises(ValueError,match='Stale'):materialize(json.dumps(bad),c)
    bad=json.loads(json.dumps(p));bad['selected'][0]['proton0']=5.
    with pytest.raises(ValueError):materialize(json.dumps(bad),c)
    c=make_context('expanded',1,inventory(),[],tmp_path,{})
    p=json.loads(mock_response(c)['text']);p['selected']=[]
    with pytest.raises(ValueError,match='support'):materialize(json.dumps(p),c)
    assert 'minimum' not in json.dumps(response_schema())


class Fixture:
    """Synthetic optimizer fixture, not a substitute for real forward checks."""
    def __init__(self,ledger):self.ledger=ledger
    def evaluate(self,item,card):
        def physics():
            if card.mass_GeV<10:return dict(status='numerical_unresolved',q=None,reward=None,reason='synthetic failure')
            q=5-(np.log10(card.mass_GeV)-2.7)**2
            return dict(status='scored',q=q,reward=q-.1,card=card.model_dump(mode='json'),inference_tier='synthetic_test')
        return self.ledger.perform('physics',dict(card=card.identity),physics)['value']


def test_four_mock_rounds_learning_identity_and_resume(tmp_path):
    cfg=run_config(mock=True);ledger=WorkLedger(tmp_path,cfg);ev=Fixture(ledger)
    journal=ProposalJournal(tmp_path/'mock_requests');calls=[];memory={a:[] for a in ARMS}
    for r in range(1,3):
        for j,arm in enumerate(ARMS):
            c=make_context(arm,r,inventory(),memory[arm],tmp_path,{'inference_tier':'synthetic_test'})
            ident=dict(arm=arm,round=r,context=digest(c))
            def transport():calls.append(1);return mock_response(c)
            reply=journal.request(ident,transport)
            row=execute_round(c,reply,cfg,ledger,ev,None,2*(r-1)+j+1)
            before=ledger.counters()
            repeated=execute_round(c,journal.request(ident,transport),cfg,ledger,ev,None,2*(r-1)+j+1)
            assert ledger.counters()==before and repeated['best_q']==row['best_q']
            assert row['evaluations']<=10 and row['best_q']['inference_tier']=='synthetic_test'
            memory[arm].append(row)
    assert len(calls)==4 and journal.counters()['reserved_api_calls']==4
    assert ledger.counters()['real_api_calls']==0 and ledger.counters()['unresolved']==0
    assert WorkLedger(tmp_path,cfg).counters()==ledger.counters()

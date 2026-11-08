"""Coordinator-only regression; synthetic fixtures, no new physics validation."""
import json
from pathlib import Path
import numpy as np
import pytest
from benchmarks import contact_two_stage_20261023 as driver
from dm_discovery.amplitude_agent import BudgetExceeded
from dm_discovery.contact_claude import ProposalJournal, MODEL
from dm_discovery.contact_search import mock_response, make_context, materialize, save
from dm_discovery.contact_onshell import regular_remainders
from dm_discovery.bootstrap_adapter import REGISTERED
from dm_discovery.f_matching import term
from dm_discovery.schemas import digest
from dm_discovery.unified_ledger import WorkLedger


def inventory():
    return [dict(id=k, tensor=t.model_dump(mode='json'),
        old_name=next((n for n in REGISTERED if term(n) == t), None),
        max_degree=(2-len(t.momenta))//2, pilot_branches=['elastic','endo','exo'])
        for k,t in regular_remainders()]


class Fixture:
    def __init__(self, root, cfg, ledger):
        self.ledger=ledger
        self.contract=dict(dataset_hash=driver.DATA, background_hash=driver.BG)
    def evaluate(self, item, card):
        def fn():
            q=5-(np.log10(card.mass_GeV)-2.7)**2
            return dict(status='scored', q=q, reward=q-.1, card=card.model_dump(mode='json'),
                inference_tier='synthetic_test', global_pvalue=None)
        return self.ledger.perform('physics',dict(card=card.identity),fn)['value']


class NoPool:
    def __init__(self,*args):pass
    def __enter__(self):return None
    def __exit__(self,*args):pass


def test_real_budgets_and_updated_agent_context(tmp_path):
    a=driver.config();b=driver.config(refinement=True)
    assert a.de_population*(a.de_generations+1)==100
    assert b.de_population*(b.de_generations+1)==500
    assert a.max_de_calls==9000 and driver.config(legacy_extra=400).max_de_calls==9400
    assert a.unitarity==b.unitarity and a.complexity_weight==b.complexity_weight
    c=driver.context_for_screen('old9',2,inventory(),[],tmp_path,{},a)
    assert c['optimizer']['max_points']==100 and c['refinement_policy']['top_per_arm']==5
    assert '100-point' in c['grammar']['instructions']


def test_prefix_does_not_leak_legacy_winner(tmp_path):
    ledger=WorkLedger(tmp_path,driver.config())
    for i in range(125):
        ident=dict(round=1,candidate='a',index=i,x=[i])
        value=dict(status='scored',q=float(i),reward=float(i))
        ledger.reserve('de',ident)
        ledger.complete('de',ident,dict(status='returned',value=value))
    assert driver.point_bests(ledger,1,100)['best_q']['q']==99
    assert driver.point_bests(ledger,1,125)['best_q']['q']==124


def test_top_five_per_arm_and_missing_scores():
    memory={a:[dict(candidate_id=f'{a}_{i:02d}',best_q=dict(q=float(i))) for i in range(7)]
            for a in driver.ARMS}
    memory['old9'].append(dict(candidate_id='failed',best_q=None))
    selected=driver.top_five(memory)
    assert all([r['best_q']['q'] for r in selected[a]]==[6,5,4,3,2] for a in driver.ARMS)
    assert len(driver.top_five(dict(old9=memory['old9'][:2],expanded=[]))['old9'])==2


def test_complete_mock_refinement_and_resume_without_new_work(tmp_path,monkeypatch):
    root=tmp_path/'root';(root/'logs').mkdir(parents=True)
    save(root/'logs/validation_summary.json',dict(status='passed',source_hash='fixture'))
    monkeypatch.setattr(driver,'ROOT',root)
    monkeypatch.setattr(driver,'source_fingerprint',lambda _: 'fixture')
    monkeypatch.setattr(driver,'load_inventory',lambda *args:inventory())
    monkeypatch.setattr(driver,'PairedContactEvaluator',Fixture)
    monkeypatch.setattr(driver,'ParallelDEPool',NoPool)
    monkeypatch.setattr(driver,'STOP',False)
    out=tmp_path/'run'
    a=driver.run(out,root,through_round=2)
    assert a['completed_by_arm']==dict(old9=2,expanded=2)
    b=driver.run(out,root,resume=True)
    assert b['status']=='completed' and b['refined_by_arm']==dict(old9=5,expanded=5)
    assert b['proposal_counters']['mock_calls']==40 and b['proposal_counters']['reserved_api_calls']==0
    rounds=[json.loads(f.read_text()) for f in (out/'rounds').glob('*.json')]
    assert all(r['evaluations']<=10 for r in rounds)
    refinements=[json.loads(f.read_text()) for f in (out/'refinements').glob('*.json')]
    assert all(r['evaluations']<=20 and r['additional_api_calls']==0 for r in refinements)
    c=driver.run(out,root,resume=True)
    assert c['proposal_counters']==b['proposal_counters']
    assert c['physics_counters']==b['physics_counters']
    row=next(r for r in rounds if r.get('best_q'))
    item=driver.refinement_item(row,1)
    original=driver.UnifiedCandidate.model_validate(row['proposal'])
    assert item.coordinates==original.coordinates and item.card().model_dump(mode='json')==row['best_q']['card']


def test_legacy_import_replays_prefix_and_preserves_global_api_cap(tmp_path):
    parent=tmp_path/'parent';parent.mkdir()
    out=tmp_path/'next';out.mkdir()
    cfg=driver.prior.run_config().model_copy(update={'de_workers':1})
    ledger=WorkLedger(parent,cfg);ev=Fixture(parent,cfg,ledger)
    context=make_context('old9',1,inventory(),[],parent,ev.contract)
    protocol=dict(source_hash='fixture',dataset_hash=driver.DATA,background_hash=driver.BG,model=MODEL)
    save(parent/'protocol.json',protocol)
    save(parent/'contexts/old9_01.json',context)
    ident=dict(label='old9_01',context_hash=digest(context),protocol_hash=digest(protocol))
    journal=ProposalJournal(parent/'claude_requests')
    reply=journal.request(ident,lambda:mock_response(context))
    row=driver.prior.execute_round(context,reply,cfg,ledger,ev,None,1)
    assert row['evaluations']==500
    save(parent/'rounds/old9_01.json',row)
    save(parent/'receipts/old9_01.json',dict(round_hash=digest(row),request=digest(ident)))
    save(parent/'progress.json',dict(status='paused_at_boundary'))
    prior_bytes=(parent/'work.jsonl').read_bytes()
    manifest=driver.migrate(parent,out,'fixture')
    assert manifest['legacy_extra_points']==400
    new_cfg=driver.config(legacy_extra=400).model_copy(update={'de_workers':1})
    new_ledger=WorkLedger(out,new_cfg);before=new_ledger.counters()
    screened=driver.screen(context,reply,new_cfg,new_ledger,Fixture(out,new_cfg,new_ledger),None,1)
    assert screened['evaluations']==100 and new_ledger.counters()==before
    assert (parent/'work.jsonl').read_bytes()==prior_bytes
    new_journal=ProposalJournal(out/'claude_requests')
    for i in range(39):new_journal.request(dict(label=f'new_{i}'),lambda:dict(text='{}',response_received=True))
    with pytest.raises(BudgetExceeded):new_journal.request({'label':'one-too-many'},lambda:None)
    assert new_journal.counters()['reserved_api_calls']==40


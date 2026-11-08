"""Offline integration tests; fixtures are not experimental validation."""
import json
from pathlib import Path
import pytest
from dm_discovery.schemas import digest
from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate,Coordinate,parse_proposal,transport_schema
from dm_discovery.unified_provider import UnifiedMockProvider,UnifiedResponsesProvider
from dm_discovery.unified_agent import run
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.agent_providers import ProviderConfig,AssistantFileProvider
from dm_discovery.amplitude_agent import IncompleteWork,BudgetExceeded,immutable


def context(n=1,memory=None):
    memory=memory or []
    return dict(round=n,memory=memory,memory_hash=digest(memory))

def proposal(n=1):return json.loads(UnifiedMockProvider().propose(context(n))['text'])

def card(n=1):return UnifiedCandidate.model_validate(proposal(n)['candidates'][0])

class FixtureEvaluator:
    def __init__(self,root,config,ledger):
        self.ledger=ledger;self.contract=dict(inference_tier='synthetic_test',dataset_hash='fixture-only')
    def evaluate(self,item,card):
        def physics():
            q=10-(card.mass_GeV-1850)**2/10000
            return dict(status='scored',q=q,reward=q-.1,card=card.model_dump(mode='json'),family=item.family,spin={'scalar':0,'fermion_local':.5,'fermion':.5,'vector':1}[item.family])
        return self.ledger.perform('physics',dict(card=card.identity),physics)['value']

@pytest.fixture
def root(tmp_path):
    p=tmp_path/'project';p.mkdir();(p/'src').mkdir();(p/'src'/'fixture.py').write_text('x=1\n');return p


def test_all_spin_and_population_transport():
    cfg=UnifiedConfig(analysis_id='fixture')
    families=[]
    for n in range(1,6):
        p=parse_proposal(json.dumps(proposal(n)),context(n),cfg);families.append(p.candidates[0].family)
        item=p.candidates[0];x,b=item.optimizer_coordinates();assert item.at(x).identity==item.card().identity
    assert families==['scalar','fermion_local','vector','fermion','fermion']
    assert card(5).normalization=='fixed_particle'
    assert len(card(1).card().terms)==2


def test_feedback_changes_F_and_mass_not_just_round():
    base=proposal(2)['candidates'][0]['amplitude_json']
    m=[dict(best=dict(q=3,reward=3,card=dict(mass_GeV=1200)))]
    other=json.loads(UnifiedMockProvider().propose(context(2,m))['text'])['candidates'][0]['amplitude_json']
    assert json.loads(other)['mass_GeV']==1250
    assert json.loads(base)['blocks'][0]['neutron']!=json.loads(other)['blocks'][0]['neutron']

@pytest.mark.parametrize('path',['halo.rho_GeV_cm3','population.age_seconds','coefficient_GeV_minus2','terms.0.direction','__class__.value'])
def test_forbidden_DE_coordinates(path):
    d=card().model_dump();d['coordinates']=[dict(path=path,lower=0,upper=5000)]
    with pytest.raises((ValueError,KeyError)):UnifiedCandidate.model_validate(d)


def test_cross_branch_and_fixed_higgsino_guard():
    d=card(4).model_dump();d['normalization']='profiled_amplitude'
    with pytest.raises(ValueError,match='fixed_particle'):UnifiedCandidate.model_validate(d)
    d=card(4).model_dump();d['coordinates']=[dict(path='delta_keV',lower=-390,upper=390)]
    with pytest.raises(ValueError,match='branch'):UnifiedCandidate.model_validate(d)
    d=card(4).model_dump();d['coordinates']=[dict(path='exchanges.0.dark',lower=-10,upper=10)]
    with pytest.raises(ValueError,match='fixed'):UnifiedCandidate.model_validate(d)


def test_stale_memory_nonfinite_extra_and_degree():
    cfg=UnifiedConfig(analysis_id='fixture')
    with pytest.raises(ValueError,match='Stale'):parse_proposal(json.dumps(proposal()),context(2),cfg)
    d=proposal();d['candidates'][0]['amplitude_json']='{"mass_GeV": NaN}'
    with pytest.raises(ValueError):parse_proposal(json.dumps(d),context(),cfg)
    d=proposal();d['detector']='invented'
    with pytest.raises(ValueError):parse_proposal(json.dumps(d),context(),cfg)
    with pytest.raises(ValueError,match='degree'):parse_proposal(json.dumps(proposal()),context(),cfg.model_copy(update={'max_polynomial_degree':0}))


def test_persistent_resume_matches_uninterrupted_and_no_replay(root,tmp_path):
    cfg=UnifiedConfig(analysis_id='test',max_rounds=3,de_generations=0)
    kwargs=dict(evaluator_factory=FixtureEvaluator)
    a=run(root,cfg,tmp_path/'a',pause_after_round=True,**kwargs)
    assert a['status']=='paused' and a['rounds_completed']==1
    assert a['counters']['mock_calls']==1
    b=run(root,cfg,tmp_path/'a',resume=True,**kwargs)
    assert b['status']=='completed' and b['rounds_completed']==3
    c=run(root,cfg,tmp_path/'b',**kwargs)
    assert b['memory']==c['memory'] and b['counters']==c['counters']
    d=run(root,cfg,tmp_path/'a',resume=True,**kwargs)
    assert d['counters']==b['counters']
    trace=[json.loads(x)['node'] for x in (tmp_path/'a'/'graph_trace.jsonl').read_text().splitlines()]
    assert trace.count('propose')==3 and trace.count('remember')==3
    (root/'src'/'fixture.py').write_text('x=2\n')
    with pytest.raises(ValueError,match='contract mismatch'):run(root,cfg,tmp_path/'a',resume=True,**kwargs)


def test_assistant_interrupt_resume(root,tmp_path):
    cfg=UnifiedConfig(analysis_id='assistant',max_rounds=1,de_generations=0,provider=ProviderConfig(kind='assistant_file'))
    out=tmp_path/'assistant';kw=dict(evaluator_factory=FixtureEvaluator)
    a=run(root,cfg,out,**kw);assert a['status']=='awaiting_assistant_proposal'
    assert a['counters']['reserved']['provider']==0
    ctx=json.loads((out/'contexts'/'round_1.json').read_text());file=tmp_path/'proposal.json'
    file.write_text(UnifiedMockProvider().propose(ctx)['text'])
    b=run(root,cfg,out,resume=True,proposal_path=file,**kw)
    assert b['status']=='completed' and b['counters']['assistant_calls']==1


def test_invalid_proposal_feedback_next_round(root,tmp_path):
    class Provider(UnifiedMockProvider):
        def propose(self,ctx):
            if ctx['round']==1:return dict(text='{"invented": 1}',source='mock',usage=None)
            assert ctx['memory'][0]['validation_error']
            return super().propose(ctx)
    cfg=UnifiedConfig(analysis_id='bad',max_rounds=2,de_generations=0)
    r=run(root,cfg,tmp_path/'bad',evaluator_factory=FixtureEvaluator,provider=Provider())
    assert r['rounds_completed']==2 and r['memory'][0]['best'] is None
    assert r['counters']['reserved']['de']==5


def test_ledger_saved_reply_recovered_and_unknown_not_retried(tmp_path):
    cfg=UnifiedConfig(analysis_id='ledger',max_rounds=2)
    ledger=WorkLedger(tmp_path,cfg);identity={'round':1};key=digest(identity)
    ledger.append(event='reserved',kind='provider',key=key,identity=identity,units=100)
    immutable(ledger.result_path('provider',key),dict(status='returned',value={'text':'ok'},duration_seconds=0))
    recovered=WorkLedger(tmp_path,cfg)
    assert recovered.perform('provider',identity,lambda:pytest.fail('replayed'))['value']['text']=='ok'
    def killed():raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):recovered.perform('provider',{'round':2},killed)
    with pytest.raises(IncompleteWork):WorkLedger(tmp_path,cfg).perform('provider',{'round':2},lambda:pytest.fail('retry'))
    with pytest.raises(BudgetExceeded):WorkLedger(tmp_path,cfg).perform('provider',{'round':3},lambda:None)


def test_budget_exhaustion_persists_across_resume(root,tmp_path):
    cfg=UnifiedConfig(analysis_id='cap',max_rounds=2,de_generations=0,max_de_calls=3)
    a=run(root,cfg,tmp_path/'cap',evaluator_factory=FixtureEvaluator)
    assert a['status']=='blocked' and a['counters']['reserved']['de']==3
    b=run(root,cfg,tmp_path/'cap',evaluator_factory=FixtureEvaluator,resume=True)
    assert b['status']=='blocked' and b['counters']==a['counters']


def test_offline_responses_payload_and_guards(monkeypatch):
    cfg=ProviderConfig(kind='openai_responses',model='explicit-test-model',max_api_calls=2)
    monkeypatch.setenv('OPENAI_API_KEY','offline-test-placeholder')
    captured=[]
    def transport(p,key,timeout):
        captured.append(p)
        return dict(status='completed',output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(proposal()))])],usage=dict(input_tokens=12,output_tokens=20,total_tokens=32))
    with pytest.raises(ValueError,match='Live API'):UnifiedResponsesProvider(cfg)
    adapter=UnifiedResponsesProvider(cfg,transport=transport);r=adapter.propose(context())
    assert r['source']=='offline_api_transport'
    assert captured[0]['store'] is False and 'tools' not in captured[0]
    assert captured[0]['text']['format']['schema']==transport_schema()
    def check(x):
        if isinstance(x,dict):
            if x.get('type')=='object':assert set(x['required'])==set(x['properties']) and x['additionalProperties'] is False
            assert 'prefixItems' not in x
            for v in x.values():check(v)
        elif isinstance(x,list):
            for v in x:check(v)
    check(transport_schema())
    monkeypatch.delenv('OPENAI_API_KEY')
    with pytest.raises(ValueError,match='credential'):adapter.propose(context())


def test_work_artifact_tamper_rejected(tmp_path):
    cfg=UnifiedConfig(analysis_id='tamper');ledger=WorkLedger(tmp_path,cfg)
    ledger.perform('de',{'a':1},lambda:dict(result=1))
    p=ledger.result_path('de',digest({'a':1}));p.write_text('{}')
    with pytest.raises(RuntimeError,match='Changed immutable'):WorkLedger(tmp_path,cfg)


def test_population_gate_precedes_normalization_and_expensive_physics():
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    e=object.__new__(UnifiedEvaluator)
    e.ensure_null=lambda:pytest.fail('depleted flux reached likelihood')
    result=e._evaluate(card(5),card(5).card())
    assert result['status']=='population_unavailable' and result['q'] is None
    assert result['population']['log_incoming_mass_fraction']< -1000
    assert result['population']['status']=='below_float_range'


def test_profiled_and_fixed_normalization_have_distinct_scores():
    # Isolate the orchestration of the existing physics from expensive folding.
    # Its analytic numerical checks live in the known-model/population suites.
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    from unittest.mock import patch
    import numpy as np
    class Engine:
        def __init__(self):
            self.upper=np.array([100.]);self.index={'signal_strength':0};self.likelihood_hash='test'
    class Exp:
        def make(self,*args):return Engine()
    e=object.__new__(UnifiedEvaluator);e.exp=Exp();e.config=UnifiedConfig(analysis_id='norm')
    e.ensure_null=lambda:dict(evaluation=dict(nll=10.,parameters={}))
    e.load_forward=lambda:None
    e.forwards={'scalar':lambda c:(None,dict(reference_selected_count=4.),None)}
    called=[]
    def profile(engine,fixed,warm,label):
        called.append(fixed)
        return dict(converged=True,evaluation=dict(nll=8. if fixed is None else 11.,parameters=dict(signal_strength=1. if fixed is None else fixed['signal_strength'])))
    e.profile=profile
    e.feedback=lambda *args: {}  # This fixture tests normalization, not bin diagnostics.
    item=card()
    with patch('dm_discovery.unified_evaluator.audits',return_value=({},dict(largest=.1))):
        a=e._evaluate(item,item.card())
        b=e._evaluate(item.model_copy(update={'normalization':'fixed_particle'}),item.card())
    assert called==[None,{'signal_strength':4.}]
    assert a['amplitude_scale']==.5 and b['amplitude_scale']==1.
    assert a['q']==4 and b['q']==-2


def test_registered_loop_cut_is_run_in_scalar_adapter():
    from dm_discovery.unified_evaluator import audits
    from dm_discovery.scalar_space import ScalarExchange,ScalarSpace
    from unittest.mock import patch
    c=ScalarSpace(name='loop',mass_GeV=1000,exchanges=(ScalarExchange(kind='scalar_pair_loop_t',mass_GeV=1.,intermediate_GeV=(.4,.7),kappa_GeV=.2),))
    with patch('dm_discovery.scalar_space.matching_check',return_value={}),patch('dm_discovery.scalar_space.unitarity_check',return_value={'largest':0}):
        _,w=audits('scalar',c)
    assert len(w['cut_checks'])==4
    assert w['cut_checks'][-1]['phase_space_cut']>0


@pytest.mark.parametrize('family',['scalar','fermion'])
def test_exchange_tuple_couplings_and_loop_parameters_are_DE_coordinates(family):
    from dm_discovery.scalar_space import ScalarSpace,ScalarExchange
    from dm_discovery.f_grammar import FCandidate,Exchange
    if family=='scalar':
        c=ScalarSpace(name='tuple_loop',mass_GeV=1000,exchanges=(ScalarExchange(kind='scalar_pair_loop_t',mass_GeV=10.,intermediate_GeV=(.4,.7),kappa_GeV=.2),))
        paths=['exchanges.0.proton.0','exchanges.0.neutron.1','exchanges.0.intermediate_GeV.0','exchanges.0.intermediate_GeV.1','exchanges.0.kappa_GeV']
    else:
        c=FCandidate(name='tuple_loop',mass_GeV=1000,exchanges=(Exchange(kind='scalar_pair_self_energy',mass_GeV=10.,chi=(1.,0.),proton=(1.,0.),neutron=(1.,0.),intermediate_GeV=.4,second_intermediate_GeV=.7,kappa_GeV=.2),))
        paths=['exchanges.0.chi.0','exchanges.0.neutron.1','exchanges.0.intermediate_GeV','exchanges.0.second_intermediate_GeV','exchanges.0.kappa_GeV']
    coords=[Coordinate(path=p,lower=a,upper=b) for p,(a,b) in zip(paths,((.5,1.5),(-.5,.5),(.2,.6),(.6,.9),(.1,.4)))]
    item=UnifiedCandidate(id='loop_coords',family=family,amplitude_json=c.model_dump_json(),rationale='tuple parameter regression',coordinates=tuple(coords))
    new=item.at([1.2,.25,.5,.8,.3]);assert new.exchanges[0].neutron==(1.,.25)
    assert new.exchanges[0].kappa_GeV==.3
    assert new.identity!=c.identity

"""All-current integration, missing inputs and agent feedback; no provider calls."""
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
import pytest
from dm_discovery.search_nuclear import Bank,BANK_PATH,rate,isotope_response,compiler
from dm_discovery.complete_nuclear import response
from dm_discovery.irreducible_response import standard_coefficients
from dm_discovery.external_o1 import nuclei
from dm_discovery.f_grammar import FCandidate,FBlock,Expression
from dm_discovery.f_matching import term
from dm_discovery.response_capability import MissingNuclearResponse,capability_queue
from dm_discovery.physics import KEV_GEV

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture(scope='module')
def bank():return Bank(ROOT/BANK_PATH)

@pytest.mark.parametrize('ops',[(3,),(12,),(15,),(1,3),(11,12,15),(3,12,15)])
@pytest.mark.parametrize('A',[128,129,131,136])
def test_all_current_contraction_including_complex_interference(bank,ops,A):
    e=np.array([1.,32.125,248.125,499.375,700.]);iso=next(x for x in nuclei('Xe') if x['A']==A)
    q=np.sqrt(2*iso['nuclear_mass_GeV']*e*KEV_GEV);c=np.zeros((len(e),15,2),complex)
    for i,op in enumerate(ops):c[:,op-1]=[.3+i*.2+.7j,-.8+i*.1-.2j]
    got=isotope_response(None,iso,e,standard_coefficients(c),.5,bank)
    expected=response(c,q,bank.tables(A,e),{129:.5,131:1.5}.get(A,0))
    np.testing.assert_allclose(got,expected,rtol=1e-10,atol=1e-18)
    phased=isotope_response(None,iso,e,standard_coefficients(c*np.exp(.3j)),.5,bank)
    np.testing.assert_allclose(got,phased,rtol=1e-10,atol=1e-18)

@pytest.mark.parametrize('op',[3,12,15])
@pytest.mark.parametrize('delta',[0.,-100.,350.])
def test_missing_rare_isotopes_block_not_zero(monkeypatch,bank,op,delta):
    import dm_discovery.search_nuclear as mod
    def fn(t):
        c=np.zeros((len(t),15,2));c[:,op-1]=1
        return standard_coefficients(c)
    monkeypatch.setattr(mod,'compiler',lambda card:(fn,.5))
    card=FCandidate(name='nr_fixture',mass_GeV=1000,delta_keV=delta,blocks=(FBlock(contact=term('SS')),))
    with pytest.raises(MissingNuclearResponse) as err:rate(card,[100.,248.,500.],bank)
    assert err.value.feedback['category']=='capability_gap'
    assert err.value.feedback['witness']['isotopes']==([126] if delta==350 else [124])
    assert not err.value.feedback['physical_exclusion']
    # Both missing isotopes close; nonzero response of retained isotopes works.
    r,audit=rate(card.model_copy(update={'delta_keV':365.}),[100.,248.,500.],bank,True)
    assert np.any(r>0)
    assert all(s['closed'] for s in audit['isotopes'] if s['A'] in (124,126))

@pytest.mark.parametrize('delta',[0.,-100.,365.])
def test_existing_SS_not_lost_and_population_once(bank,delta):
    card=FCandidate(name='SS',delta_keV=delta,blocks=(FBlock(contact=term('SS')),))
    a=rate(card,[100.,248.,500.],bank)
    pop=card.population.model_copy(update={'incoming_mass_fraction':.2})
    b=rate(card.model_copy(update={'population':pop}),[100.,248.,500.],bank)
    np.testing.assert_allclose(b,.2*a,rtol=2e-13,atol=0)

def test_rare_M_with_no_Phi_keeps_original_isotope_weight(bank):
    from dm_discovery.f_nuclear import response_amplitudes
    from dm_discovery.physics import helm_squared
    iso=next(nuclei('Xe'));assert iso['A']==124
    e=np.array([20.,248.]);q=np.sqrt(2*iso['nuclear_mass_GeV']*e*KEV_GEV)
    c=np.zeros((2,15,2));c[:,0]=[1,-.7]
    W=np.zeros((2,8,2,2));tau=np.array([124,108-124])
    W[:,0]=helm_squared(q,124)[:,None,None]*np.outer(tau,tau)/(16*np.pi)
    np.testing.assert_allclose(isotope_response(None,iso,e,standard_coefficients(c),.5,bank),response_amplitudes(c,q,W,0),rtol=1e-12)

def test_missing_feedback_survives_memory_and_provider_context():
    from dm_discovery.unified_agent import failure_memory
    from dm_discovery.contact_search import make_context
    from dm_discovery.unified_context import bounded_context
    exc=MissingNuclearResponse('missing test',isotopes=[124],operators=[3])
    gap=dict(status='unsupported_physics',failure_class='missing_nuclear_response',failure=exc.feedback,q=None,reward=None)
    physical=dict(status='physical_rejection',failure={'code':'unitarity_bound'},q=None,reward=None)
    numeric=[dict(status='numerical_unresolved',failure={'code':str(i)},q=None,reward=None) for i in range(10)]
    kept=failure_memory([physical,*numeric,gap],limit=3)
    assert physical in kept and gap in kept
    memory=[dict(round=1,candidate_id='expanded_01',failures=kept,best=None)]
    q=capability_queue(memory);assert q[0]['preference_update']=='none'
    from test_contact_search import inventory as make_inventory
    inventory=make_inventory()  # grammar fixture; not a nuclear certificate
    ctx=make_context('expanded',2,inventory,memory,ROOT,{'inference_tier':'synthetic_test'})
    assert ctx['capability_gaps'][0]['code']=='missing_nuclear_response'
    assert 'no negative' in ctx['capability_feedback_rule']

def test_default_and_legacy_contracts_freeze_experiment():
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    from dm_discovery.unified_schema import UnifiedConfig
    a=UnifiedEvaluator(ROOT,UnifiedConfig(analysis_id='new'),None)
    b=UnifiedEvaluator(ROOT,UnifiedConfig(analysis_id='old',nuclear_response='legacy_hybrid'),None)
    for key in ('dataset_hash','background_hash','event_hash','kernel_hash','auxiliary_and_template_hash'):
        assert a.contract[key]==b.contract[key]
    assert a.contract['contact_nuclear_response']!=b.contract['contact_nuclear_response']

def test_typed_failure_in_real_evaluator(tmp_path):
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    from dm_discovery.unified_schema import UnifiedConfig,UnifiedCandidate
    from dm_discovery.unified_ledger import WorkLedger
    cfg=UnifiedConfig(analysis_id='typed');ledger=WorkLedger(tmp_path,cfg)
    ev=UnifiedEvaluator(ROOT,cfg,ledger)
    def missing(*args):raise MissingNuclearResponse('missing isotope',isotopes=[124])
    ev._evaluate=missing
    card=FCandidate(name='test',blocks=(FBlock(contact=term('SS')),))
    item=UnifiedCandidate(id='test',family='fermion',amplitude_json=card.model_dump_json(),rationale='fixture')
    got=ev.evaluate(item,card)
    assert got['failure_class']=='missing_nuclear_response' and got['q'] is None and got['reward'] is None

def test_unsquared_missing_current_cannot_underflow_into_zero(bank):
    iso=next(nuclei('Xe'));e=np.array([248.])
    c=np.zeros((1,15,2));c[:,11]=1e-200;c[:,0]=1.
    with pytest.raises(MissingNuclearResponse):
        isotope_response(None,iso,e,standard_coefficients(c),.5,bank)

def test_tiny_exchange_cannot_switch_nuclear_model(bank):
    from dm_discovery.search_nuclear import DispatchForward
    f=DispatchForward(SimpleNamespace(),bank)
    with pytest.raises(MissingNuclearResponse,match='Pole/loop'):
        f(SimpleNamespace(exchanges=[object()]))

class FeedbackFixture:
    """Runs actual failure classification and LangGraph, synthetic physics only."""
    def __init__(self,root,config,ledger):
        from dm_discovery.unified_evaluator import UnifiedEvaluator
        self.engine=object.__new__(UnifiedEvaluator)
        self.engine.config=config;self.engine.ledger=ledger;self.engine.contract={}
        self.contract={'inference_tier':'synthetic_test'}
        self.engine._evaluate=self.physics
    def physics(self,item,card):
        from dm_discovery.unitarity_gate import GateFailure
        if item.family=='scalar':raise MissingNuclearResponse('fixture density gap',isotopes=[124])
        if item.family=='fermion_local':raise GateFailure('physical_rejection','partial_wave_bound','fixture physical bound',measured_norm=.8,limit=.5)
        return dict(status='scored',q=1.,reward=None,card=card.model_dump(mode='json'))
    def evaluate(self,item,card):return self.engine.evaluate(item,card)

def test_real_graph_keeps_gap_separate_on_feedback_and_resume(tmp_path):
    from dm_discovery.unified_agent import run
    from dm_discovery.unified_schema import UnifiedConfig
    root=tmp_path/'project';(root/'src').mkdir(parents=True);(root/'src/test.py').write_text('x=1\n')
    cfg=UnifiedConfig(analysis_id='gap_feedback',max_rounds=3,de_generations=0)
    out=tmp_path/'run'
    first=run(root,cfg,out,pause_after_round=True,evaluator_factory=FeedbackFixture)
    assert first['status']=='paused'
    done=run(root,cfg,out,resume=True,evaluator_factory=FeedbackFixture)
    assert done['status']=='completed'
    ctx=json.loads((out/'contexts/round_3.json').read_text())
    assert ctx['capability_gaps'][0]['category']=='capability_gap'
    assert ctx['capability_gaps'][0]['preference_update']=='none'
    assert ctx['memory'][0]['best'] is None and ctx['memory'][1]['best'] is None
    assert ctx['memory'][0]['failures'][0]['failure_class']=='missing_nuclear_response'
    assert ctx['memory'][1]['failures'][0]['status']=='physical_rejection'
    assert done['memory'][2]['best']['q']==1.
    assert done['counters']['real_api_calls']==0 and done['counters']['mock_calls']==3


def test_worker_attach_uses_same_contact_weights_and_missing_input_gate(tmp_path):
    """Exercise the same read-only reconstruction used by DE workers."""
    from dm_discovery.parallel_forward import prepare
    from dm_discovery.search_nuclear import install,DispatchForward
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    from dm_discovery.unified_schema import UnifiedConfig
    ev=object.__new__(UnifiedEvaluator);ev.root=ROOT
    ev.config=UnifiedConfig(analysis_id='nuclear_worker_attach')
    ev.contract={'dataset_hash':'nuclear_worker_fixture'}
    grid=np.array([1.,100.,248.,500.,700.])
    state=dict(grid=grid,acceptance=np.ones(len(grid)),hash='synthetic-detector-arrays',
        logs=np.zeros(1),offset=np.zeros(1),scaled=np.zeros(1))
    ev.forwards={f:SimpleNamespace(**state) for f in ('scalar','fermion','fermion_local','vector')}
    install(ev)
    raw=json.loads((ROOT/'benchmarks/nuclear_closure_20261024/forward_cards.json').read_text())
    card=FCandidate.model_validate(raw['3'])
    direct=ev.forwards['fermion'].contact._weights(card)
    prepare(ev,tmp_path)
    assert all(isinstance(f,DispatchForward) for f in ev.forwards.values())
    attached=ev.forwards['fermion'].contact._weights(card)
    np.testing.assert_array_equal(direct[0],attached[0])
    assert direct[1]==attached[1]
    with pytest.raises(MissingNuclearResponse):
        ev.forwards['fermion'].contact._weights(card.model_copy(update={'delta_keV':0.}))

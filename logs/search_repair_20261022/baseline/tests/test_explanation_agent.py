"""Mechanism routing, truthful evidence, feedback and immutable execution."""
from pathlib import Path
import json
import numpy as np
import pytest
from pydantic import ValidationError
from dm_discovery.schemas import digest
from dm_discovery.agent_providers import ProviderConfig
from dm_discovery.f_grammar import FCandidate,FBlock
from dm_discovery.explanation_grammar import (Explanation,ResearchSpec,ExplanationProposal,
    ExplanationConfig,reward_terms,SCENARIOS)
from dm_discovery.explanation_agent import run,context_for,ExplanationMockProvider

ROOT=Path(__file__).resolve().parents[1]

def h(**kw):
    return Explanation(**(dict(name='H',mechanism='known_background',rationale='Reason',
        companion_prediction='Check controls',next_test='Measure a transfer')|kw))

def research():
    return ResearchSpec(external_states='nu A -> nu A',source_model='Measured solar flux',
        amplitude_or_process='SM plus a factorized pole; interference required',
        required_inputs=('matched nuclear response',))

@pytest.mark.parametrize('kw',[
    {'mechanism':'dm_nuclear'}, {'amplitude':FCandidate(name='fixture',blocks=(FBlock(direction=0),))},
    {'mechanism':'neutrino_scattering'},
    {'mechanism':'neutrino_scattering','research':research(),'amplitude':FCandidate(name='fixture',blocks=(FBlock(direction=0),))},
    {'mechanism':'neutrino_scattering','research':research(),'scenario':'split_selection'},
    {'scenario':'arbitrary_tail'},{'new_events':[1]},
])
def test_invalid_payload_and_unauthorized_edits(kw):
    with pytest.raises(ValidationError):h(**kw)

def test_full_f_identity_and_no_name_reward_hack():
    c=FCandidate(name='nonSS',blocks=(FBlock(direction=1),FBlock(direction=13)))
    x=h(mechanism='dm_nuclear',amplitude=c)
    assert x.identity==x.model_copy(update={'name':'renamed','rationale':'different prose'}).identity
    assert x.identity!=x.model_copy(update={'scenario':'split_selection'}).identity
    assert [b.direction for b in x.amplitude.blocks]==[1,13]

def test_reward_is_signed_and_complexity_controls_are_explicit():
    assert reward_terms(h(),11.,10.)['reward']==-2.
    r=reward_terms(h(scenario='control_contamination'),5.,10.)
    assert r['likelihood_improvement']==10 and r['parameter_penalty']==24
    assert r['reward']==pytest.approx(-14.15)
    d=h(mechanism='dm_nuclear',amplitude=FCandidate(name='fixture',blocks=(FBlock(direction=0),)))
    assert reward_terms(d,9.,10.)['extra_fitted_parameters']==1

def test_no_live_api():
    with pytest.raises(ValidationError):
        ExplanationConfig(analysis_id='bad',provider=ProviderConfig(kind='openai_responses',model='test',max_api_calls=1))

class ToyEvaluator:
    contract=dict(dataset_hash='toy',inference_tier='synthetic_test')
    def evaluate(self,hypothesis,out,config,ledger):
        if hypothesis.research:return dict(status='not_evaluable',reward=None,blockers=['missing response'])
        return dict(status='lz_conditional_scored',reward=2. if hypothesis.amplitude else 0.,
                    diagnostics={'parts':{'science':1.,'control':2.}})

def sandbox(tmp_path):
    root=tmp_path/'root';root.mkdir();(root/'src').mkdir();(root/'tests').mkdir()
    return root

def test_mock_feedback_and_idempotent_resume(tmp_path):
    root=sandbox(tmp_path);out=tmp_path/'out'
    cfg=ExplanationConfig(analysis_id='mock',provider=ProviderConfig(kind='mock'),candidates_per_round=1)
    result=run(root,cfg,out,evaluator=ToyEvaluator())
    rows=json.loads((out/'memory.json').read_text())['memory']['candidates']
    assert [r['hypothesis']['mechanism'] for r in rows]==['known_background','dm_nuclear','known_background']
    assert rows[2]['hypothesis']['scenario']=='split_selection'
    assert result['counters']['mock_calls']==3 and result['counters']['external_api_calls']==0
    before=(out/'journal.jsonl').read_bytes()
    assert run(root,cfg,out,resume=True,evaluator=ToyEvaluator())==result
    assert (out/'journal.jsonl').read_bytes()==before

def test_counterfactual_feedback_changes_proposal():
    m={'rounds':[],'candidates':[{'hypothesis':h().model_dump(mode='json'),'result':{'reward':3}},
        {'hypothesis':h(mechanism='dm_nuclear',amplitude=FCandidate(name='fixture',blocks=(FBlock(direction=0),))).model_dump(mode='json'),'result':{'reward':1}}]}
    cfg=ExplanationConfig(analysis_id='test');p=ExplanationMockProvider()
    a=json.loads(p.propose(context_for(cfg,m,2,{}))['text'])
    m['candidates'][1]['result']['reward']=4
    b=json.loads(p.propose(context_for(cfg,m,2,{}))['text'])
    assert a['candidates'][0]['mechanism']!=b['candidates'][0]['mechanism']

def test_budget_persists_on_resume(tmp_path):
    root=sandbox(tmp_path);out=tmp_path/'out'
    cfg=ExplanationConfig(analysis_id='budget',provider=ProviderConfig(kind='mock'),max_physics_calls=1)
    r=run(root,cfg,out,evaluator=ToyEvaluator())
    assert r['status']=='budget_exhausted' and r['counters']['physics_work_calls']==1
    assert run(root,cfg,out,resume=True,evaluator=ToyEvaluator())==r

def test_numerical_failure_not_physical_exclusion(tmp_path):
    class Failing(ToyEvaluator):
        def evaluate(self,*a,**k):raise ArithmeticError('integral not converged')
    root=sandbox(tmp_path)
    cfg=ExplanationConfig(analysis_id='fail',provider=ProviderConfig(kind='mock'),max_rounds=1)
    r=run(root,cfg,tmp_path/'out',evaluator=Failing())
    assert r['scored_candidates']==0 and r['ranked']==[]
    row=json.loads((tmp_path/'out/round_01/result_01.json').read_text())
    assert row['status']=='numerical_unresolved' and row['reward'] is None

def test_source_and_data_drift_rejected(tmp_path):
    root=sandbox(tmp_path);out=tmp_path/'out';cfg=ExplanationConfig(analysis_id='drift')
    run(root,cfg,out,evaluator=ToyEvaluator())
    class Changed(ToyEvaluator):contract=dict(dataset_hash='changed',inference_tier='synthetic_test')
    with pytest.raises(ValueError,match='Changed source/config/data'):
        run(root,cfg,out,resume=True,evaluator=Changed())
    (root/'src/new.py').write_text('x=1\n')
    with pytest.raises(ValueError,match='Changed source/config/data'):
        run(root,cfg,out,resume=True,evaluator=ToyEvaluator())

def test_missing_file_never_consumes_provider_reservation(tmp_path):
    root=sandbox(tmp_path);out=tmp_path/'out';cfg=ExplanationConfig(analysis_id='missing')
    with pytest.raises(FileNotFoundError):
        run(root,cfg,out,proposal_path=tmp_path/'absent.json',evaluator=ToyEvaluator())
    assert not out.exists()

def test_assistant_missing_routing_stale_rejection_and_tamper(tmp_path):
    root=sandbox(tmp_path);out=tmp_path/'out';cfg=ExplanationConfig(analysis_id='assistant',max_rounds=2)
    assert run(root,cfg,out,evaluator=ToyEvaluator())['status']=='awaiting_assistant_proposal'
    ctx=json.loads((out/'round_01/context.json').read_text());p=tmp_path/'p.json'
    p.write_text(ExplanationProposal(round=1,memory_hash=ctx['memory_hash'],strategy='Test missing source',
        candidates=(h(mechanism='neutrino_scattering',research=research()),h(name='baseline'))).model_dump_json())
    r=run(root,cfg,out,resume=True,proposal_path=p,evaluator=ToyEvaluator())
    assert r['not_evaluable']==1 and r['scored_candidates']==1
    ctx2=json.loads((out/'round_02/context.json').read_text())
    assert ctx2['memory']['candidates'][0]['result']['reward'] is None
    r=run(root,cfg,out,resume=True,proposal_path=p,evaluator=ToyEvaluator())
    assert r['status']=='invalid_proposal' and r['counters']['physics_work_calls']==2
    (out/'round_01/result_01.json').write_text('{}')
    with pytest.raises(RuntimeError,match='Changed evidence'):
        run(root,cfg,out,resume=True,evaluator=ToyEvaluator())

def test_real_data_contract_scenario_replacement_and_independent_nll(tmp_path):
    from dm_discovery.explanation_evaluator import ExplanationEvaluator
    evaluator=ExplanationEvaluator(ROOT,tmp_path)
    baseline=evaluator.engine('reference');counts=baseline.counts.copy()
    assert evaluator.contract['observation_counts']==dict(science=1710,prompt=66,delayed=55,AC_UDT=3,MSSI_disjoint=25)
    for scenario in SCENARIOS:
        engine=evaluator.engine(scenario)
        np.testing.assert_array_equal(engine.counts,counts)
        np.testing.assert_array_equal(engine.cov,baseline.cov)
        assert len(engine.names)-len(baseline.names)==SCENARIOS[scenario]['extra']
        p=dict(zip(engine.names,map(float,engine.initial)))
        assert abs(evaluator.diagnostics(engine,p)['independent_nll_error'])<1e-8
        old={c.name:c for c in baseline.spec.components};new={c.name:c for c in engine.spec.components}
        assert len(new)==len(engine.spec.components)
        if scenario=='transfer_double':
            np.testing.assert_allclose(new['MSSI_wall'].expected_counts['science'],
                2*np.asarray(old['MSSI_wall'].expected_counts['science']))
            assert new['MSSI_control_wall']==old['MSSI_control_wall']
        if scenario=='control_contamination':
            extras=[c for c in engine.spec.components if c.name.startswith('control_other_')]
            assert len(extras)==12
            assert all(sum(c.expected_counts['science'])==0 for c in extras)

def test_research_only_calls_no_physics(tmp_path):
    from dm_discovery.explanation_evaluator import ExplanationEvaluator
    e=object.__new__(ExplanationEvaluator)
    e.contract=dict(source_hash='source',dataset_hash='data')
    r=e.evaluate(h(mechanism='neutrino_scattering',research=research()),tmp_path/'h',
                 ExplanationConfig(analysis_id='test'),ledger=None)
    assert r['status']=='not_evaluable' and r['reward'] is None and r['joint_score'] is None

def test_zero_strength_is_same_background_for_different_amplitudes(tmp_path):
    from dm_discovery.explanation_evaluator import ExplanationEvaluator
    from dm_discovery.lz_ec_measured import LogTensor
    e=ExplanationEvaluator(ROOT,tmp_path)
    for scenario in ('reference','split_selection','control_contamination'):
        null=e.engine(scenario);x=null.initial.copy();x[null.index['signal_strength']]=0.
        base=null.prediction(x)[0]
        for name in ('candidate_01','candidate_02'):
            with np.load(ROOT/'benchmarks/f_de_metadata_verified_20261013'/name/'signal.npz') as z:
                tensor=LogTensor.from_coefficients(z['coefficients'],2)
            other=e.engine(scenario,dict(identity=name,tensor=tensor,result={'signal_upper_from_unitarity':10.}))
            np.testing.assert_array_equal(other.prediction(x)[0],base)
            assert other.evaluate(x)['nll']==null.evaluate(x)['nll']

def test_xenon_constant_spectrum_against_analytic_integral_and_missing_support(monkeypatch):
    import dm_discovery.explanation_xenon as x
    from dm_discovery.xenon_likelihood import Xenon1TLikelihood
    from dm_discovery.lz_recast import TONNE_YEAR_KG_DAY
    release=Xenon1TLikelihood(ROOT);card=FCandidate(name='fixture',blocks=(FBlock(direction=0),))
    monkeypatch.setattr(x,'recoil_endpoints',lambda *a:(1.,700.))
    monkeypatch.setattr(x,'recoil_rate',lambda c,e,b:np.full_like(e,1e-8))
    r=x.crosscheck(card,release,None,1.)
    widths=np.maximum(0,np.minimum(release.true_edges[1:],700)-np.maximum(release.true_edges[:-1],1))
    expected=release.fold(widths*1e-8*TONNE_YEAR_KG_DAY).sum()
    assert r['selected_counts']==pytest.approx(expected,rel=1e-12)
    monkeypatch.setattr(x,'recoil_endpoints',lambda *a:(0.,900.))
    r=x.crosscheck(card,release,None,1.)
    assert r['status']=='missing_nuclear_energy_coverage' and r['full_response_nll'] is None

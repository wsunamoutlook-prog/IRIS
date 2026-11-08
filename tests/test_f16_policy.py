"""Sampling/graph tests, not a new experimental or nuclear validation."""
import copy
import json
import math
import numpy as np
import pytest
from dm_discovery.schemas import digest
from dm_discovery.f16_policy import (VERSION, _mask, select_context, materialize,
    distribution, check_candidate, report, F16PolicyConfig)
from dm_discovery.unified_schema import UnifiedConfig, parse_proposal
from dm_discovery.unified_provider import UnifiedMockProvider
from dm_discovery.unified_agent import run
from test_unified_agent import FixtureEvaluator, root


def config(**kw):
    return UnifiedConfig(analysis_id='f16-fixture',search_policy='f16_uniform_adaptive',
        f16_policy=F16PolicyConfig(warmup_rounds=4),**kw)


def row(policy, reward=1., status='scored'):
    item=materialize(policy)
    return dict(round=policy['draw']['round'],family='fermion',
        search_audit=check_candidate(item,policy),
        best=dict(status=status,q=reward,reward=reward,card=item.card().model_dump(mode='json')))


def forced(policy, mask, degree=0):
    p=copy.deepcopy(policy);d=p['draw'];d['mask']=mask
    d['degrees']=[[degree,degree] if on else [None,None] for on in mask]
    d['functions']=[{n:[.3]*(degree+1) if on else [] for n in ('proton','neutron')} for on in mask]
    p['draw_hash']=digest(d)
    return p


def test_uniform_full_support_distribution_and_no_three_term_cap():
    rng=np.random.default_rng(92471)
    masks=np.array([_mask(rng,[.5]*16) for _ in range(20000)])
    assert np.max(abs(masks.mean(axis=0)-.5))<.015
    assert abs(masks.sum(axis=1).mean()-8)<.06
    assert (masks.sum(axis=1)>3).mean()>.985
    corr=np.corrcoef(masks.astype(float).T)-np.eye(16)
    assert np.max(abs(corr))<.035


def test_draw_distribution_replay_and_uniform_not_changed_by_history():
    cfg=config(max_polynomial_degree=4)
    history=[row(select_context([],1,cfg),reward=100)]
    assert select_context([],1,cfg)==select_context(history,1,cfg) or (
        select_context([],1,cfg)['draw']==select_context(history,1,cfg)['draw'])
    degrees=[];coeff=[];directions=np.zeros(16);branches=[]
    for n in range(1,1001):
        p=select_context([],n,cfg);d=p['draw']
        assert p==select_context([],n,cfg)
        directions+=d['mask'];branches.append(d['branch'])
        for a,on in enumerate(d['mask']):
            if on:
                degrees+=d['degrees'][a]
                for v in d['functions'][a].values():coeff+=v
    assert np.max(abs(directions/1000-.5))<.06
    assert np.max(abs(np.bincount(degrees,minlength=5)/len(degrees)-.2))<.02
    assert abs(np.mean(coeff))<.06
    assert abs(np.mean(np.array(coeff)**2)-16/3)<.15
    assert set(branches)=={'elastic','endo','exo'}


def test_all_16_full_coefficients_and_exact_polynomial_matrix():
    cfg=config(max_polynomial_degree=16)
    p=forced(select_context([],1,cfg),[True]*16,degree=16)
    p['draw']['branch']='elastic';p['draw']['delta_keV']=0.;p['draw_hash']=digest(p['draw'])
    item=materialize(p);card=item.card()
    assert [b.direction for b in card.blocks]==list(range(16))
    assert len(item.coordinates)==545  # 16*2*17 + mass; no coefficient freezing
    assert len(item.amplitude_json)<100000
    x,bounds=item.optimizer_coordinates();assert item.at(x).identity==card.identity
    from dm_discovery.amplitude_space import ElasticPoint,chart
    point=ElasticPoint(m_chi=card.mass_GeV,m_target=.938918,momentum=.04,cos_theta=.21)
    qx=-point.t/card.reference_GeV**2
    fv=np.full(16,card.coefficient_GeV_minus2*sum(.3*qx**r for r in range(17)))
    assert np.allclose(card.matrix(point),(chart(point)@fv).reshape(4,4),rtol=2e-13,atol=1e-25)
    for coord in item.coordinates[1:]:assert coord.lower==-4 and coord.upper==4


def test_learning_gradual_mask_permutation_symmetry_and_failure_exclusion():
    cfg=config(max_polynomial_degree=2)
    p=forced(select_context([],1,cfg),[True]*8+[False]*8,degree=1)
    history=[row(p,reward=9) for _ in range(32)]
    learned,_,_=distribution(history,cfg)
    assert learned['learning_fraction']==.5
    assert learned['activation']==[.75]*8+[.25]*8
    permuted=forced(p,[False]*8+[True]*8,degree=1)
    other,_,_=distribution([row(permuted,reward=9) for _ in range(32)],cfg)
    assert learned['activation'][::-1]==other['activation']
    bad=[row(p,reward=-1e100,status=s) for s in ('physical_rejection','numerical_unresolved','unsupported_physics')]
    old=copy.deepcopy(history[0]);old['search_audit']['version']='historical';old['best']['reward']=1e20
    assert distribution(history+bad+[old],cfg)[0]==learned
    phases=[select_context(history,n,cfg) for n in range(1,45)]
    assert all(p['uniform'] for p in phases[:4])
    for i in range(4,44,4):
        assert phases[i]['phase']=='quota_uniform'
        assert sum(p['uniform'] for p in phases[i:i+4])==1
        assert phases[i]['actual_activation_probability']==[.5]*16
        assert phases[i+1]['actual_activation_probability']==learned['activation']


def test_provider_compact_contract_rejects_replacement_and_coordinate_freezing():
    cfg=config();policy=select_context([],1,cfg)
    context=dict(round=1,memory=[],memory_hash=digest([]),search_policy=policy)
    response=UnifiedMockProvider().propose(context)
    parsed=parse_proposal(response['text'],context,cfg)
    item=parsed.candidates[0];assert check_candidate(item,policy)['admitted']
    with pytest.raises(ValueError,match='every DE coordinate'):
        check_candidate(item.model_copy(update={'coordinates':item.coordinates[:2]}),policy)
    malicious=json.loads(response['text']);malicious.update(use_policy_candidate=False,candidates=[item.model_dump(mode='json')])
    with pytest.raises(ValueError,match='cannot replace'):parse_proposal(json.dumps(malicious),context,cfg)
    with pytest.raises(ValueError,match='No F16'):parse_proposal(response['text'],context,UnifiedConfig(analysis_id='other'))


def test_graph_and_checkpoint_resume_exact_draws_and_de_parameters(root,tmp_path):
    cfg=config(max_rounds=8,max_polynomial_degree=2,de_generations=0)
    kw=dict(evaluator_factory=FixtureEvaluator)
    a=run(root,cfg,tmp_path/'a',pause_after_round=True,**kw);assert a['status']=='paused'
    resumed=run(root,cfg,tmp_path/'a',resume=True,**kw)
    uninterrupted=run(root,cfg,tmp_path/'b',**kw)
    assert resumed['status']=='completed' and resumed['rounds_completed']==8
    assert resumed['memory']==uninterrupted['memory']
    assert resumed['counters']==uninterrupted['counters']
    assert resumed['counters']['real_api_calls']==0
    assert resumed['search_allocation']['scored_training_rows']==8
    assert resumed['search_allocation']['uniform_attempts']==5
    assert resumed['proposal_validation_failures']==0
    assert all(r['optimization_feedback']['free_parameter_count']>3 for r in resumed['memory'])


def test_graph_all_zero_is_retained_without_physics_or_redraw(root,tmp_path,monkeypatch):
    import dm_discovery.f16_policy as policy
    monkeypatch.setattr(policy,'_mask',lambda rng,p:[False]*16)
    class MustNotEvaluate(FixtureEvaluator):
        def evaluate(self,item,card):pytest.fail('Null proposal should not call physics')
    r=run(root,config(max_rounds=2),tmp_path/'zero',evaluator_factory=MustNotEvaluate)
    assert r['status']=='completed'
    assert r['counters']['reserved']['de']==0 and r['counters']['reserved']['physics']==0
    assert r['search_allocation']['all_zero_proposals']==2
    assert r['search_allocation']['scored_training_rows']==0
    assert all(x['outcome_counts']=={'null_proposal':1} and x['best'] is None for x in r['memory'])


def test_mixed_failures_kept_distinct_and_not_learned_as_rewards(root,tmp_path):
    class Mixed(FixtureEvaluator):
        def evaluate(self,item,card):
            phase=int(card.name.rsplit('r',1)[1])%4
            if not phase:return super().evaluate(item,card)
            status={1:'physical_rejection',2:'numerical_unresolved',3:'unsupported_physics'}[phase]
            return dict(status=status,reward=None,q=None,reason='synthetic gate fixture')
    r=run(root,config(max_rounds=8,max_polynomial_degree=0,de_generations=0),tmp_path/'mixed',evaluator_factory=Mixed)
    assert r['status']=='completed' and r['rounds_completed']==8
    assert r['search_allocation']['scored_training_rows']==2
    for i,row_ in enumerate(r['memory'],1):
        if i%4:assert row_['best'] is None and len(row_['outcome_counts'])==1
        else:assert row_['best']['status']=='scored'


def test_invalid_provider_attempt_is_audited_and_search_continues(root,tmp_path):
    class InvalidFirst(UnifiedMockProvider):
        def propose(self,context):
            if context['round']==1:return dict(text='{}',source='mock',usage=None)
            return super().propose(context)
    r=run(root,config(max_rounds=2,max_polynomial_degree=0,de_generations=0),tmp_path/'bad',evaluator_factory=FixtureEvaluator,provider=InvalidFirst())
    assert r['status']=='completed' and r['proposal_validation_failures']==1
    assert r['search_allocation']['attempts']==2 and r['search_allocation']['admitted']==1
    assert r['search_allocation']['uniform_attempts']==2


def test_eight_workers_preserve_f16_draws_and_order(root,tmp_path):
    from test_parallel_de import ParallelFixture
    (root/'fixture.json').write_text('{"mode":"normal"}')
    cfg=config(max_rounds=4,max_polynomial_degree=1,de_generations=0,de_population=8,
               de_workers=8,de_updating='deferred')
    parallel=run(root,cfg,tmp_path/'parallel',evaluator_factory=ParallelFixture)
    serial=run(root,cfg.model_copy(update={'de_workers':1}),tmp_path/'serial',evaluator_factory=ParallelFixture)
    assert parallel['status']=='completed' and parallel['rounds_completed']==4
    assert parallel['memory']==serial['memory'] and parallel['counters']==serial['counters']


def test_offline_api_accepts_compact_draw_without_copying_AST(root,tmp_path,monkeypatch):
    from dm_discovery.agent_providers import ProviderConfig
    from dm_discovery.unified_provider import UnifiedResponsesProvider
    monkeypatch.setenv('F16_OFFLINE_TEST_KEY','offline-placeholder-not-a-key')
    cfg=config(max_rounds=2,max_polynomial_degree=1,de_generations=0,
        provider=ProviderConfig(kind='openai_responses',model='offline-fixture',key_env='F16_OFFLINE_TEST_KEY',
                                max_api_calls=2,max_output_tokens=1024,max_context_bytes=300000))
    seen=[]
    def transport(payload,key,timeout):
        ctx=json.loads(payload['input']);seen.append(ctx)
        reply=UnifiedMockProvider().propose(ctx)['text']
        assert len(reply)<1024 and 'amplitude_json' not in reply
        return dict(id='offline',status='completed',output=[dict(type='message',content=[dict(type='output_text',text=reply)])],
                    usage=dict(input_tokens=200,output_tokens=100,total_tokens=300))
    provider=UnifiedResponsesProvider(cfg.provider,transport=transport)
    r=run(root,cfg,tmp_path/'api',evaluator_factory=FixtureEvaluator,provider=provider)
    assert r['status']=='completed' and r['proposal_validation_failures']==0
    assert r['counters']['real_api_calls']==0 and r['counters']['offline_api_transport_calls']==2
    assert len(seen)==2 and seen[1]['memory'][0]['best'] is not None

"""Search-objective regressions using conflicting mathematical fixtures, not LZ fits."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from dm_discovery.search_objective import value, winner
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.unified_agent import optimize
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.joint_policy import JointConfig
from dm_discovery.joint_search import run as joint_run, MockEvaluator
from test_parallel_de import item

ROOT = Path(__file__).resolve().parents[1]


class ConflictingEvaluator:
    def __init__(self, root, config, ledger):
        self.ledger=ledger
        self.contract=dict(inference_tier='synthetic_test',dataset_hash='q-reward-conflict')

    def evaluate(self, candidate, card):
        def calc():
            q=math.log10(card.mass_GeV)
            # Make rejected points deceptively attractive to catch gate bypass.
            if q>4.9:
                return dict(status='physical_rejection',q=1e9,reward=1e9)
            return dict(status='scored',q=q,reward=-q,family=candidate.family,
                        card=card.model_dump(mode='json'))
        return self.ledger.perform('physics',dict(card=card.identity),calc)['value']


def test_defaults_finite_scores_and_hard_rejections():
    assert UnifiedConfig(analysis_id='test').search_metric=='q'
    assert JointConfig(arm='C').search_metric=='q'
    a=dict(status='scored',q=9.,reward=6.)
    b=dict(status='scored',q=8.,reward=7.)
    failures=[dict(status=s,q=1e9,reward=1e9) for s in
              ('physical_rejection','numerical_unresolved','unsupported_physics')]
    assert winner([a,b,*failures]) is a
    assert winner([a,b,*failures],'reward') is b
    assert winner(failures) is None
    for bad in (math.nan,math.inf,-math.inf,True,None):
        assert value(dict(status='scored',q=bad)) is None
    assert value(dict(status='scored',q=-2.))==-2.  # Never clip signed q.


@pytest.mark.parametrize('metric',['q','reward'])
def test_DE_uses_selected_metric_serial_parallel_and_keeps_both_winners(tmp_path,metric):
    results=[]
    for workers in (1,2):
        out=tmp_path/str(workers);out.mkdir()
        cfg=UnifiedConfig(analysis_id='conflict',search_metric=metric,de_population=5,
                          de_generations=0,de_workers=workers,de_updating='deferred')
        ledger=WorkLedger(out,cfg);evaluator=ConflictingEvaluator(tmp_path,cfg,ledger)
        population=np.array([[1.],[2.],[3.],[4.],[5.]])
        if workers==1:
            result=optimize(item(),cfg,ledger,evaluator,1,initial_population=population)
        else:
            with ParallelDEPool(tmp_path,cfg,ledger,evaluator) as pool:
                result=optimize(item(),cfg,ledger,evaluator,1,pool,initial_population=population)
        results.append(result)
        assert result['best']['q']==pytest.approx(4. if metric=='q' else 1.,abs=1e-14)
        assert result['best_q']['q']==pytest.approx(4.,abs=1e-14)
        assert result['best_reward']['reward']==pytest.approx(-1.,abs=1e-14)
        assert result['scored']==4 and result['outcome_counts']['physical_rejection']==1
        trace=result['optimization_feedback']['progress'][-1]
        assert trace['best_q_so_far']==pytest.approx(4.,abs=1e-14)
        assert trace['best_reward_so_far']==pytest.approx(-1.,abs=1e-14)
    assert results[0]==results[1]


def test_DE_receives_q_not_reward(tmp_path,monkeypatch):
    import dm_discovery.unified_agent as module
    from types import SimpleNamespace
    tested=[]
    def probe(objective,bounds,**kw):
        # Check the objective passed to SciPy, not just the final report sort.
        vals=[objective([x]) for x in (1.,4.,5.)]
        tested.append(vals)
        return SimpleNamespace(success=False,nit=0,nfev=3,message='test probe')
    monkeypatch.setattr(module,'differential_evolution',probe)
    for metric in ('q','reward'):
        out=tmp_path/metric;out.mkdir();cfg=UnifiedConfig(analysis_id='probe',search_metric=metric)
        ledger=WorkLedger(out,cfg)
        optimize(item(),cfg,ledger,ConflictingEvaluator(tmp_path,cfg,ledger),1)
    assert tested==[[-1.,-4.,1e100],[1.,4.,1e100]]


class JointConflicting(MockEvaluator):
    def evaluate(self,item,card):
        return ConflictingEvaluator.evaluate(self,item,card)


@pytest.mark.parametrize('arm',['A','B','C'])
def test_joint_q_winner_diagnostic_reward_and_resume_contract(tmp_path,arm):
    cfg=JointConfig(arm=arm,rounds=2,population=8,generations=0,point_budget=16,api_budget=2)
    out=tmp_path/arm
    first=joint_run(ROOT,cfg,out,evaluator_factory=JointConflicting,pause_after_round=True)
    assert first['status']=='paused'
    journal=(out/'work.jsonl').read_bytes()
    with pytest.raises((RuntimeError,ValueError),match='immutable|contract|different|overwrite'):
        joint_run(ROOT,cfg.model_copy(update={'search_metric':'reward'}),out,
                  evaluator_factory=JointConflicting,resume=True)
    assert (out/'work.jsonl').read_bytes()==journal
    done=joint_run(ROOT,cfg,out,evaluator_factory=JointConflicting,resume=True)
    assert done['rounds_completed']==2 and done['search_metric']=='q'
    assert done['best_score']==done['best_q']
    assert done['api_calls_reserved']==0 and done['point_evaluations']==16
    for path in (out/'rounds').glob('*.json'):
        row=json.loads(path.read_text())
        assert row['best']==row['best_q']
        assert row['best_q']['q']>row['best_reward']['q']
    ctx=json.loads((out/'contexts/0002.json').read_text())
    assert ctx['search_objective']['metric']=='q'
    assert 'diagnostics only' in ctx['grammar']['objective']


def test_adaptive_F_and_parent_weights_follow_q_without_losing_uniform_quota():
    from dm_discovery.f16_policy import distribution, select_context
    from test_f16_policy import config, forced, row
    from dm_discovery.exploration_policy import select_context as select_parent
    from test_exploration_policy import entry, item as make_item, cfg as parent_cfg
    cfg=config(max_polynomial_degree=0)
    p=select_context([],1,cfg)
    a=row(forced(p,[True]+[False]*15));a['best'].update(q=10.,reward=-10.)
    b=row(forced(p,[False,True]+[False]*14));b['best'].update(q=1.,reward=1.)
    q,_,_=distribution([a,b],cfg)
    r,_,_=distribution([a,b],cfg.model_copy(update={'search_metric':'reward'}))
    assert q['activation'][0]>q['activation'][1]
    assert r['activation'][0]<r['activation'][1]
    assert select_context([a,b],5,cfg)['uniform']
    assert select_context([a,b],6,cfg)['phase']=='q_adaptive'
    parents=[entry(make_item(1)),entry(make_item(2),2,'exploit')]
    parents[0]['best'].update(q=10.,reward=-10.)
    parents[1]['best'].update(q=1.,reward=1.)
    selected=select_parent(parents,3,parent_cfg())
    assert selected['parent_ranking'][0]['q']==10.
    assert selected['minimum_exploration_fraction']==.25


def test_compacted_memory_keeps_highest_q_even_with_lower_reward():
    from dm_discovery.unified_context import bounded_context
    from dm_discovery.schemas import digest
    memory=[dict(round=i,candidate_id=str(i),family='test',best=dict(status='scored',
                 q=float(i),reward=-float(i),card=dict(padding='x'*12000))) for i in range(1,5)]
    ctx=dict(round=5,memory=memory,memory_hash=digest(memory),search_objective=dict(metric='q'))
    result=bounded_context(ctx,6000)
    assert result['memory_selection']['compacted']
    assert result['history_summary']['best_by_family']['test']['round']==4


def test_residual_feedback_selects_q_champion_in_latest_round(tmp_path):
    from test_bin_feedback import fixture
    from dm_discovery.fit_feedback import build_feedback, latest_feedback
    from dm_discovery.amplitude_agent import immutable
    from dm_discovery.schemas import digest
    e,n,f,g=fixture();feedback=build_feedback(e,n,f,g)
    path='work/physics/'+'a'*64+'.json'
    immutable(tmp_path/path,dict(value=dict(fit_feedback=feedback)))
    ref=dict(path=path,hash=digest(feedback))
    memory=[dict(round=3,candidate_id=label,family='scalar',best=dict(status='scored',q=q,reward=r,fit_feedback_ref=ref))
            for label,q,r in [('q_winner',9.,6.),('reward_winner',8.,7.)]]
    assert latest_feedback(memory,tmp_path)['selection']['candidate_id']=='q_winner'
    assert latest_feedback(memory,tmp_path,'reward')['selection']['candidate_id']=='reward_winner'


def test_joint_provider_and_point_memory_use_q_over_conflicting_reward(tmp_path):
    from dm_discovery.joint_search import MockProvider, mock_inventory
    from dm_discovery.joint_policy import joint_base_context
    from dm_discovery.joint_memory import retrieve
    cfg=JointConfig(arm='C')
    ctx=joint_base_context(cfg,1,mock_inventory(),[],tmp_path,{})
    seed=json.loads(MockProvider().propose(ctx,{})['text'])['points'][0]
    points=[]
    for label,mass,q,r in [('q_winner',100.,9.,6.),('reward_winner',1000.,8.,7.)]:
        params=dict(seed,mass_GeV=mass)
        points.append(dict(id=label,status='scored',branch=ctx['policy']['branch'],parameters=params,q=q,reward=r))
    ctx['parameter_memory']=points
    result=MockProvider().propose(ctx,{})
    assert result['mock_parent_point']=='q_winner'
    assert json.loads(result['text'])['points'][0]['mass_GeV']==100.
    assert retrieve(points,[],4)[0]['id']=='q_winner'
    assert retrieve(points,[],4,'reward')[0]['id']=='reward_winner'


def test_unified_memory_and_summary_preserve_both_champions_on_resume(tmp_path):
    from dm_discovery.unified_agent import run
    from dm_discovery.schemas import digest
    root=tmp_path/'project';(root/'src').mkdir(parents=True)
    (root/'src/fixture.py').write_text('fixture=1\n')
    cfg=UnifiedConfig(analysis_id='both_champions',max_rounds=2,de_generations=0)
    out=tmp_path/'run'
    first=run(root,cfg,out,evaluator_factory=ConflictingEvaluator,pause_after_round=True)
    assert first['status']=='paused'
    done=run(root,cfg,out,evaluator_factory=ConflictingEvaluator,resume=True)
    assert done['status']=='completed' and done['best_score']==done['best_q']
    assert done['best_reward'] is not None and done['best_q'] is not None
    for row in done['memory']:
        assert row['search_objective']['metric']=='q'
        assert row['best']['q']==row['best_q']['q']>row['best_reward']['q']
        for metric in ('q','reward'):
            ref=row['best_'+metric]
            full=json.loads((out/ref['full_result_ref']).read_text())[ref['result_field']]
            assert full['q']==ref['q'] and full['reward']==ref['reward']
            assert digest(full['card'])==ref['card_hash']

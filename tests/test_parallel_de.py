"""Real spawned processes and mathematical fixtures, not experimental fits."""
import json
import math
import os
from pathlib import Path
import time
from types import SimpleNamespace

import numpy as np

import pytest

from dm_discovery.amplitude_agent import BudgetExceeded, IncompleteWork
from dm_discovery.parallel_de import ParallelDEPool, worker_environment
from dm_discovery.schemas import digest
from dm_discovery.unified_agent import optimize, run
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate, Coordinate
from dm_discovery.unified_provider import UnifiedMockProvider


class ParallelFixture:
    def __init__(self,root,config,ledger):
        self.root=Path(root);self.config=config;self.ledger=ledger;self.null=None
        self.mode=json.loads((self.root/'fixture.json').read_text()).get('mode','normal')
        self.contract=dict(inference_tier='synthetic_test',dataset_hash='parallel-mathematical-fixture')

    def ensure_null(self):
        if self.null is None:
            self.null=self.ledger.perform('profile',dict(label='shared_null'),
                lambda:dict(converged=True,optimizer_evaluations=2),units=50)['value']
        return self.null

    def evaluate(self,item,card):
        if self.mode=='exit':os._exit(17)
        if self.mode=='timeout':time.sleep(5)
        if self.mode=='credentials':
            assert not any(os.environ.get(k) for k in ('OPENAI_API_KEY','TEST_PARALLEL_API_KEY','DM_OPENAI_ENV_FILE'))
        def physics():
            self.ensure_null()
            # Different durations force out-of-order completion.
            time.sleep(.001*(int(card.mass_GeV)%5))
            if self.mode=='typed':
                status=['physical_rejection','numerical_unresolved','unsupported_physics'][round(card.mass_GeV)%3]
                return dict(status=status,reward=None,q=None,failure_class=status)
            if self.mode=='numerical_first' and item.family=='scalar':
                return dict(status='numerical_unresolved',reward=None,q=None,
                    failure_class='numerical_unresolved',reason='Profile KKT exceeds tolerance',
                    failure=dict(stage='profile',code='profile_kkt_not_converged',
                                 witness=dict(kkt=6e-5,tolerance=5e-5)))
            fit=self.ledger.perform('profile',dict(card=card.identity),
                lambda:dict(converged=True,optimizer_evaluations=3),units=50)
            assert fit['status']=='returned'
            q=10-(math.log10(card.mass_GeV)-2.713678)**2
            return dict(status='scored',q=q,reward=q-.1,card=card.model_dump(mode='json'),
                        family=item.family,spin={'scalar':0,'fermion_local':.5,'fermion':.5,'vector':1}[item.family])
        return self.ledger.perform('physics',dict(card=card.identity),physics)['value']


@pytest.fixture
def root(tmp_path):
    root=tmp_path/'project';root.mkdir();(root/'src').mkdir()
    (root/'src/fixture.py').write_text('x=1\n')
    (root/'fixture.json').write_text('{"mode":"normal"}')
    return root


def item(n=1):
    proposal=json.loads(UnifiedMockProvider().propose(dict(round=n,memory=[],memory_hash=digest([])))['text'])
    p=UnifiedCandidate.model_validate(proposal['candidates'][0])
    return p.model_copy(update={'coordinates':(Coordinate(path='mass_GeV',lower=1.,upper=100000.,scale='log10'),)})


def config(**kwargs):
    return UnifiedConfig(analysis_id='parallel-fixture',de_updating='deferred',**kwargs)


def setup(root,out,cfg):
    out.mkdir();ledger=WorkLedger(out,cfg)
    return ledger,ParallelFixture(root,cfg,ledger)


def test_config_requires_explicit_deferred_and_respects_allocation(root,tmp_path,monkeypatch):
    with pytest.raises(ValueError,match='deferred'):UnifiedConfig(analysis_id='bad',de_workers=8)
    cfg=config(de_workers=8);ledger,evaluator=setup(root,tmp_path/'alloc',cfg)
    monkeypatch.setenv('SLURM_CPUS_PER_TASK','2')
    with pytest.raises(ValueError,match='allocated'):ParallelDEPool(root,cfg,ledger,evaluator)


@pytest.mark.parametrize('n',[1,2,3])
def test_deferred_trajectory_exact_all_spins(root,tmp_path,n):
    results=[];counts=[]
    for workers in (1,2):
        cfg=config(de_workers=workers,de_population=6,de_generations=2)
        ledger,evaluator=setup(root,tmp_path/str(workers),cfg)
        results.append(optimize(item(n),cfg,ledger,evaluator,1));counts.append(ledger.counters())
        assert WorkLedger(ledger.out,cfg).counters()==ledger.counters()
    assert results[0]==results[1]
    assert counts[0]==counts[1]
    assert results[1]['evaluations']==18


def test_concurrent_duplicate_points_share_physics_and_profile(root,tmp_path):
    cfg=config(de_workers=3);ledger,evaluator=setup(root,tmp_path/'duplicates',cfg)
    with ParallelDEPool(root,cfg,ledger,evaluator) as pool:
        values=[[3.],[3.],[3.],[3.],[2.],[2.]]
        result=pool.evaluate(item(),values,1)
        assert all(r['status']=='returned' for r in result)
        assert result[0]['value']==result[3]['value']
        before=ledger.counters();again=pool.evaluate(item(),values,1)
        assert result==again and ledger.counters()==before
    assert before['reserved']==dict(provider=0,de=6,physics=2,profile=3)
    assert before['reserved_profile_evaluations']==150
    assert before['optimizer_evaluations']==8


def test_500_point_parallel_budget_and_saved_replay(root,tmp_path):
    cfg=config(de_workers=2,de_population=25,de_generations=19,
               max_de_calls=500,max_physics_calls=500,max_profile_calls=501)
    ledger,evaluator=setup(root,tmp_path/'de500',cfg)
    p=item();result=optimize(p,cfg,ledger,evaluator,1)
    assert result['evaluations']==500 and ledger.counters()['reserved']['de']==500
    before=ledger.counters()
    again=optimize(p,cfg,WorkLedger(ledger.out,cfg),ParallelFixture(root,cfg,None),1)
    assert again==result and WorkLedger(ledger.out,cfg).counters()==before


def test_all_unscorable_400_points_have_exact_serial_parallel_budget(root,tmp_path):
    (root/'fixture.json').write_text('{"mode":"numerical_first"}')
    results=[]
    for workers in (1,2):
        cfg=config(de_workers=workers,de_population=25,de_generations=15,
                   max_de_calls=400,max_physics_calls=400,max_profile_calls=401)
        ledger,evaluator=setup(root,tmp_path/f'invalid400_{workers}',cfg)
        result=optimize(item(1),cfg,ledger,evaluator,1)
        assert result['evaluations']==400 and result['scored']==0
        assert result['DE_converged'] is False and result['DE_solver_success'] is False
        assert result['optimizer_status']=='no_scored_point'
        assert ledger.counters()['reserved']['de']==400
        assert result['outcome_counts']=={'numerical_unresolved':400}
        results.append(result)
    assert results[0]==results[1]


def test_parallel_mixed_mock_feedback_and_pause_resume(root,tmp_path):
    cfg=config(de_workers=2,max_rounds=3,de_population=5,de_generations=0)
    kw=dict(evaluator_factory=ParallelFixture)
    first=run(root,cfg,tmp_path/'resume',pause_after_round=True,**kw)
    assert first['status']=='paused'
    end=run(root,cfg,tmp_path/'resume',resume=True,**kw)
    direct=run(root,cfg,tmp_path/'direct',**kw)
    assert end['status']=='completed' and end['rounds_completed']==3
    assert end['memory']==direct['memory'] and end['counters']==direct['counters']
    assert {r['family'] for r in end['memory']}=={'scalar','fermion_local','vector'}
    ctx=json.loads((tmp_path/'resume/contexts/round_3.json').read_text())
    assert ctx['memory'][-1]['optimization_feedback']['solver']['updating']=='deferred'
    replay=run(root,cfg,tmp_path/'resume',resume=True,**kw)
    assert replay['counters']==end['counters']


def test_typed_unscorable_results_are_not_infrastructure_failures(root,tmp_path):
    (root/'fixture.json').write_text('{"mode":"typed"}')
    cfg=config(de_workers=2);ledger,evaluator=setup(root,tmp_path/'typed',cfg)
    with ParallelDEPool(root,cfg,ledger,evaluator) as pool:
        result=pool.evaluate(item(),[[math.log10(m)] for m in (100.,101.,102.)],1)
    assert {r['value']['status'] for r in result}=={'physical_rejection','numerical_unresolved','unsupported_physics'}
    assert all(r['value']['reward'] is None for r in result)
    assert ledger.counters()['unresolved']==0


def test_candidate_profile_failure_reaches_memory_and_next_round_after_resume(root,tmp_path):
    from dm_discovery.unified_campaign import drive
    (root/'fixture.json').write_text('{"mode":"numerical_first"}')
    cfg=config(de_workers=2,max_rounds=3,de_population=5,de_generations=0)
    out=tmp_path/'numerical_campaign'
    def runner(*args,**kwargs):
        return run(*args,evaluator_factory=ParallelFixture,**kwargs)
    first=drive(root,cfg,out,rounds_this_job=1,runner=runner)
    assert first['exit_code']==75 and first['rounds_completed']==1
    before=json.loads((out/'summary.json').read_text())
    assert before['memory'][0]['best'] is None and before['counters']['unresolved']==0
    end=drive(root,cfg,out,rounds_this_job=3,runner=runner)
    summary=json.loads((out/'summary.json').read_text())
    assert end['exit_code']==0 and summary['rounds_completed']==3
    assert summary['scored_candidates']==2
    ctx=json.loads((out/'contexts/round_2.json').read_text())
    failures=ctx['memory'][0]['failures']
    assert failures and all(f['status']=='numerical_unresolved' and
                           f['q'] is None and f['reward'] is None for f in failures)
    assert failures[0]['failure']['code']=='profile_kkt_not_converged'
    assert summary['counters']['mock_calls']==3 and summary['counters']['real_api_calls']==0


@pytest.mark.parametrize('mode',['exit','timeout'])
def test_lost_or_timed_out_worker_retains_unknown_reservations(root,tmp_path,mode):
    (root/'fixture.json').write_text(json.dumps(dict(mode=mode)))
    cfg=config(de_workers=2,de_worker_timeout_seconds=2.)
    ledger,evaluator=setup(root,tmp_path/mode,cfg)
    with pytest.raises(IncompleteWork),ParallelDEPool(root,cfg,ledger,evaluator) as pool:
        pool.evaluate(item(),[[3.],[2.]],1)
    counts=ledger.counters()
    assert counts['unresolved']>0
    with pytest.raises(IncompleteWork),ParallelDEPool(root,cfg,ledger,evaluator) as pool:
        pool.evaluate(item(),[[3.],[2.]],1)
    assert ledger.counters()==counts


def test_profile_budget_is_shared_and_failure_stops(root,tmp_path):
    cfg=config(de_workers=2,max_profile_calls=2,max_total_reserved_evaluations=100)
    ledger,evaluator=setup(root,tmp_path/'budget',cfg)
    with pytest.raises((BudgetExceeded,IncompleteWork)),ParallelDEPool(root,cfg,ledger,evaluator) as pool:
        pool.evaluate(item(),[[2.],[3.],[4.]],1)
    counts=ledger.counters()
    assert counts['reserved']['profile']==2 and counts['reserved_profile_evaluations']==100
    assert counts['unresolved']>0


def test_generation_budget_preflight_does_not_dispatch_partial_batch(root,tmp_path):
    cfg=config(de_workers=2,max_de_calls=1)
    ledger,evaluator=setup(root,tmp_path/'generation-budget',cfg)
    with pytest.raises(BudgetExceeded),ParallelDEPool(root,cfg,ledger,evaluator) as pool:
        pool.evaluate(item(),[[2.],[3.]],1)
    assert ledger.counters()['reserved']==dict(provider=0,de=0,physics=0,profile=0)


def test_ledger_recovers_result_written_before_completion(root,tmp_path):
    cfg=config();ledger,_=setup(root,tmp_path/'completion',cfg)
    identity=dict(label='partial');ledger.reserve('profile',identity,units=50)
    value=dict(status='returned',value=dict(converged=True,optimizer_evaluations=7))
    p=ledger.result_path('profile',digest(identity));p.parent.mkdir(parents=True)
    p.write_text(json.dumps(value))
    restored=WorkLedger(ledger.out,cfg)
    assert restored.perform('profile',identity,lambda:pytest.fail('must not replay'))==value
    assert restored.counters()['optimizer_evaluations']==7
    assert restored.counters()==WorkLedger(ledger.out,cfg).counters()


def test_worker_environment_excludes_credentials_and_restores_parent(root,tmp_path,monkeypatch):
    for key in ('OPENAI_API_KEY','TEST_PARALLEL_API_KEY','DM_OPENAI_ENV_FILE'):
        monkeypatch.setenv(key,'fixture-not-a-real-secret')
    with worker_environment('TEST_PARALLEL_API_KEY'):
        assert os.environ.get('TEST_PARALLEL_API_KEY') is None
        assert os.environ['OPENBLAS_NUM_THREADS']=='1'
    assert os.environ['OPENAI_API_KEY']=='fixture-not-a-real-secret'
    (root/'fixture.json').write_text('{"mode":"credentials"}')
    cfg=config(de_workers=2)
    cfg=cfg.model_copy(update={'provider':cfg.provider.model_copy(update={'key_env':'TEST_PARALLEL_API_KEY'})})
    ledger,evaluator=setup(root,tmp_path/'credentials',cfg)
    with ParallelDEPool(root,cfg,ledger,evaluator) as pool:
        values=pool.evaluate(item(),[[3.],[2.]],1)
    assert all(v['value']['status']=='scored' for v in values)
    assert os.environ['OPENAI_API_KEY']=='fixture-not-a-real-secret'


def test_shared_forward_arrays_are_exact_readonly_and_hash_checked(tmp_path):
    from dm_discovery.parallel_forward import ARRAYS,prepare,attach
    from dm_discovery.unified_evaluator import UnifiedEvaluator
    evaluator=object.__new__(UnifiedEvaluator)
    evaluator.root=Path(__file__).resolve().parents[1]
    evaluator.contract=dict(dataset_hash='synthetic-shared-array-fixture')
    evaluator.config=UnifiedConfig(analysis_id='shared_arrays')
    arrays={name:np.arange(12,dtype=np.float64).reshape(3,4) for name in ARRAYS}
    evaluator.forwards={'scalar':SimpleNamespace(**arrays,hash='fixture-forward')}
    manifest=prepare(evaluator,tmp_path)
    for family in ('scalar','fermion','fermion_local','vector'):
        for name,array in arrays.items():
            view=getattr(evaluator.forwards[family],name)
            assert isinstance(view,np.memmap) and not view.flags.writeable
            np.testing.assert_array_equal(view,array)
    assert prepare(evaluator,tmp_path)==manifest
    evaluator.contract=dict(dataset_hash='changed')
    with pytest.raises(ValueError,match='different frozen'):attach(evaluator,manifest)
    evaluator.contract=dict(dataset_hash='synthetic-shared-array-fixture')
    path=Path(manifest['arrays']['logs']['path']);data=bytearray(path.read_bytes());data[-1]^=1;path.write_bytes(data)
    with pytest.raises(ValueError,match='Changed shared'):attach(evaluator,manifest)

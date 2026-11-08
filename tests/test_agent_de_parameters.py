"""Agent-selected boxes/parameters plus real DE on labeled synthetic objectives."""
import json
import math

import pytest

from dm_discovery.f_grammar import Expression
from dm_discovery.unified_agent import optimize, run
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_provider import UnifiedMockProvider
from dm_discovery.optimization_feedback import coordinate_report
from test_mass_domain_log import make
from test_splitting_domain import candidate as splitting_candidate


def item(family,mass,lo,hi,coupling=0.,free_coupling=False):
    data=make(family,mass).model_dump(mode='json')
    field='blocks' if family=='fermion_local' else 'terms'
    data[field][0]['neutron']=Expression(op='constant',value=coupling).model_dump(mode='json')
    coordinates=[dict(path='mass_GeV',lower=lo,upper=hi)]
    if free_coupling:coordinates.append(dict(path=field+'.0.neutron.value',lower=-1.,upper=1.))
    return UnifiedCandidate(id='parameter_control',family=family,amplitude_json=json.dumps(data),
        coordinates=coordinates,rationale='Synthetic parameter-policy control; no LZ inference')


class AdaptiveFixtureProvider(UnifiedMockProvider):
    def __init__(self,family):self.family=family
    def propose(self,ctx):
        n=ctx['round'];family=self.family
        if n==1:
            proposal=item(family,160.,100.,160.)
        else:
            previous=ctx['memory'][-1];feedback=previous['optimization_feedback'];best=previous['best']['card']
            if n==2:
                assert feedback['boundary_flags']==[dict(path='mass_GeV',side='upper',kind='proposal_box')]
                assert feedback['free_parameter_count']==1
                # Explicit deterministic mock rule, not an LLM or physics inference.
                proposal=item(family,best['mass_GeV']*6.25,100.,best['mass_GeV']*32,free_coupling=True)
            else:
                assert feedback['free_parameter_count']==2
                field='blocks' if family=='fermion_local' else 'terms'
                mass=best['mass_GeV'];coupling=best[field][0]['neutron']['value']
                if n==3:lo,hi=mass*.7,mass*1.3
                else:lo,hi=feedback['coordinates'][0]['declared_bounds']
                proposal=item(family,mass,lo,hi,coupling,True)
        return dict(source='deterministic_feedback_mock',usage=None,text=json.dumps(dict(
            round=n,memory_hash=ctx['memory_hash'],strategy=('explore','widen box and release coefficient','refine','restart')[n-1],
            candidates=[proposal.model_dump(mode='json')])))


class MultimodalFixture:
    def __init__(self,root,cfg,ledger):
        self.contract=dict(dataset_hash='no-experimental-data',inference_tier='synthetic_test',
                           global_pvalue=None,objective='two known log-mass peaks plus a quadratic coefficient')
    def evaluate(self,item,card):
        block=(card.blocks if item.family=='fermion_local' else card.terms)[0]
        coupling=block.neutron.value
        x=math.log10(card.mass_GeV)
        q=max(4-100*(x-math.log10(180.))**2,10-100*(x-3.)**2)-4*(coupling-.4)**2
        return dict(status='scored',q=q,reward=q,card=card.model_dump(mode='json'),family=item.family)


@pytest.mark.parametrize('family',['scalar','fermion_local','vector'])
def test_agent_changes_box_frees_coefficient_refines_and_restarts(family,tmp_path):
    root=tmp_path/'root';(root/'src').mkdir(parents=True);(root/'src/control.py').write_text('synthetic_fixture=1\n')
    cfg=UnifiedConfig(analysis_id='agent_de_control',max_rounds=4,de_population=6,de_generations=1)
    kwargs=dict(provider=AdaptiveFixtureProvider(family),evaluator_factory=MultimodalFixture)
    a=run(root,cfg,tmp_path/'resumed',pause_after_round=True,**kwargs)
    assert a['status']=='paused' and a['rounds_completed']==1
    b=run(root,cfg,tmp_path/'resumed',resume=True,**kwargs)
    full=run(root,cfg,tmp_path/'full',**kwargs)
    assert b['status']=='completed' and b['rounds_completed']==4
    assert b['memory']==full['memory'] and b['counters']==full['counters']
    assert b['counters']['mock_calls']==4
    assert b['memory'][1]['best']['reward']>b['memory'][0]['best']['reward']+4
    for row in b['memory']:
        feedback=row['optimization_feedback']
        assert feedback['global_optimum_certified'] is False
        assert feedback['parameter_uncertainties_estimated'] is False
        progress=feedback['progress']
        assert sum(g['evaluations'] for g in progress)==row['evaluations']==12
        assert [g['best_reward_so_far'] for g in progress]==sorted(g['best_reward_so_far'] for g in progress)
    rounds=[json.loads((tmp_path/f'resumed/rounds/{n}_parameter_control.json').read_text()) for n in (3,4)]
    assert rounds[0]['proposal']['coordinates']==rounds[1]['proposal']['coordinates']
    assert rounds[0]['point_hashes']!=rounds[1]['point_hashes']


def test_boundary_types_distinguish_halo_run_and_agent_box():
    c=splitting_candidate(delta=300.)
    row=coordinate_report(c,[.9999])[0]
    assert row['near_boundary']==[dict(side='upper',kind='halo_threshold')]
    c=splitting_candidate(delta=-1000.)
    x,b=c.optimizer_coordinates()
    assert coordinate_report(c,[b[0][0]])[0]['near_boundary']==[dict(side='lower',kind='run_domain')]
    assert coordinate_report(c,[-1e-8])[0]['near_boundary']==[dict(side='upper',kind='branch_zero')]
    c=item('scalar',1000.,1.,1e5)
    assert coordinate_report(c,[5.])[0]['near_boundary']==[dict(side='upper',kind='run_domain')]


def test_all_invalid_population_cannot_claim_optimization_success(tmp_path):
    class Invalid:
        def evaluate(self,*args):return dict(status='unsupported_physics',q=None,reward=None)
    cfg=UnifiedConfig(analysis_id='no_feasible',de_generations=1)
    result=optimize(item('scalar',160.,100.,200.),cfg,WorkLedger(tmp_path,cfg),Invalid(),1)
    feedback=result['optimization_feedback']
    assert result['best'] is None
    assert result['DE_converged'] is False and result['DE_solver_success'] is False
    assert result['optimizer_status']=='no_scored_point'
    assert feedback['optimizer_status']=='no_scored_point'
    assert all(g['best_reward_so_far'] is None for g in feedback['progress'])
    assert feedback['global_optimum_certified'] is False


@pytest.mark.parametrize('status',['unsupported_physics','numerical_unresolved','physical_rejection'])
def test_unscorable_population_uses_full_400_de_attempts_without_sentinel_leak(tmp_path,status):
    class Invalid:
        def evaluate(self,*args):return dict(status=status,q=None,reward=None)
    cfg=UnifiedConfig(analysis_id='invalid_de400',de_population=25,de_generations=15,max_de_calls=400)
    ledger=WorkLedger(tmp_path,cfg)
    result=optimize(item('scalar',160.,100.,200.),cfg,ledger,Invalid(),1)
    assert result['evaluations']==400 and result['scored']==0
    assert result['outcome_counts']=={status:400}
    assert result['optimization_feedback']['solver']['generations']==15
    assert result['DE_converged'] is False and result['DE_solver_success'] is False
    assert result['optimizer_status']=='no_scored_point'
    assert result['best_q'] is result['best_reward'] is None
    assert all(f['q'] is None and f['reward'] is None for f in result['failures'])
    json.dumps(result,allow_nan=False)
    journal=(tmp_path/'work.jsonl').read_bytes()
    class NoReevaluation:
        def evaluate(self,*args):pytest.fail('Completed attempt must not be replayed')
    assert optimize(item('scalar',160.,100.,200.),cfg,WorkLedger(tmp_path,cfg),NoReevaluation(),1)==result
    assert (tmp_path/'work.jsonl').read_bytes()==journal


def test_flat_scored_population_is_distinct_from_no_scored_point(tmp_path):
    class Flat:
        def evaluate(self,*args):return dict(status='scored',q=-2.,reward=-3.)
    cfg=UnifiedConfig(analysis_id='flat_scored',de_population=25,de_generations=15,max_de_calls=400)
    result=optimize(item('scalar',160.,100.,200.),cfg,WorkLedger(tmp_path,cfg),Flat(),1)
    assert result['evaluations']==50 and result['DE_converged'] is True
    assert result['DE_solver_success'] is True and result['optimizer_status']=='population_tolerance'
    assert result['best']['q']==-2. and result['best']['reward']==-3.
    assert result['global_optimum_certified'] is False


def test_mixed_validity_uses_q_and_never_promotes_invalid_points(tmp_path):
    class Mixed:
        def evaluate(self,proposal,card):
            if card.mass_GeV<150:
                return dict(status='numerical_unresolved',q=None,reward=None)
            q=-(card.mass_GeV-175.)**2
            return dict(status='scored',q=q,reward=-q-100000.)
    cfg=UnifiedConfig(analysis_id='mixed_de400',search_metric='q',de_population=25,
        de_generations=15,max_de_calls=400,de_updating='deferred')
    result=optimize(item('scalar',160.,100.,200.),cfg,WorkLedger(tmp_path,cfg),Mixed(),1)
    assert result['outcome_counts']['numerical_unresolved']>0 and result['scored']>0
    assert result['best']==result['best_q']
    assert result['best']['q']>-.1
    assert result['best_reward']['q']<result['best_q']['q']
    assert result['best']['reward']==-result['best']['q']-100000.
    json.dumps(result,allow_nan=False)

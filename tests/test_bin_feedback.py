"""Count/likelihood algebra and feedback plumbing, not detector validation."""
import copy
import json
from types import SimpleNamespace as NS
import numpy as np
import pytest
from scipy.stats import poisson
from dm_discovery.fit_feedback import (poisson_terms, grid_metadata, build_feedback,
    provider_view, latest_feedback, residual_hint)
from dm_discovery.schemas import digest
from dm_discovery.unified_context import bounded_context,encode_context
from dm_discovery.unified_provider import UnifiedMockProvider,grammar
from dm_discovery.amplitude_agent import immutable
from test_unified_agent import root,FixtureEvaluator


def fixture(excluded=False):
    grid=grid_metadata([3,20,40],[2.75,3.5,4.15])
    samples=[NS(name='science',event_sample_id='events',selection_id='fixed',binning_id=grid['binning_id'],counts=[0,1,7,12]),
        NS(name='AC_UDT',event_sample_id='control',selection_id='fixed_control',binning_id='AC_UDT',counts=[3])]
    keep=np.array([True]*4+[not excluded]);n=np.array([0,1,7,12,3])
    engine=NS(base=NS(counts=n,slices=dict(science=slice(0,4),AC_UDT=slice(4,5))),
        keep=keep,spec=NS(samples=samples),dataset_hash='fixed',likelihood_hash='fit')
    def evaluation(mu,aux):
        return dict(expected=list(mu),nll=float(-poisson.logpmf(n[keep],np.array(mu)[keep]).sum()+aux),
            auxiliary_nll=aux,parameters=dict(signal_strength=0. if aux==2. else 1.,background=10.))
    null=evaluation([.8,2.,5.,10.,0. if excluded else 2.5],2.)
    fit=evaluation([.2,1.,6.,11.,0. if excluded else 3.],2.7)
    return engine,null,fit,grid


def test_absolute_nll_residual_and_joint_auxiliary_reconstruction():
    e,n,f,g=fixture();d=build_feedback(e,n,f,g)
    for s in d['samples']:
        assert np.allclose(s['nll'],-poisson.logpmf(s['observed'],s['expected']),atol=1e-13)
        assert np.allclose(s['delta_q'],2*(np.array(s['nll_null'])-s['nll']),atol=1e-13)
    assert d['summary']['q_aux']==pytest.approx(-1.4)
    assert sum(s['totals']['delta_q'] for s in d['samples'])-1.4==pytest.approx(2*(n['nll']-f['nll']))
    assert d['samples'][0]['residual'][0]==pytest.approx(-np.sqrt(.4))
    assert d['samples'][0]['residual'][1]==0
    assert d['samples'][1]['layout']=='indexed_control'
    assert all('ix' not in r for r in d['summary']['worst_residuals'] if r['sample']=='AC_UDT')


@pytest.mark.parametrize('n,mu',[(0,0),(0,1e-300),(1,1e-300),(1000000,1000000.00001),(7,7.00000001),(1,1e200)])
def test_stable_extreme_poisson_terms(n,mu):
    nll,r,h=poisson_terms([n],[mu])
    assert np.isfinite(nll).all() and np.isfinite(r).all() and h[0]>=0
    assert nll[0]==pytest.approx(-poisson.logpmf(n,mu),rel=1e-8,abs=2e-8)
    if n and abs(mu-n)/n<1e-4:
        # Independent Decimal logarithm, not the implementation's series.
        from decimal import Decimal,localcontext
        with localcontext() as c:
            c.prec=60;a=Decimal(mu);b=Decimal(n)
            expected=a-b+b*(b/a).ln()
        assert h[0]==pytest.approx(float(expected),rel=2e-12,abs=1e-30)


@pytest.mark.parametrize('n,mu',[([1],[0]),([0],[-1]),([1.2],[1]),([1],[float('nan')]),([1,2],[1])])
def test_invalid_predictions_are_not_floored(n,mu):
    with pytest.raises(ArithmeticError):poisson_terms(n,mu)


def test_excluded_bins_explicit_and_do_not_contribute():
    e,n,f,g=fixture(excluded=True);d=build_feedback(e,n,f,g)
    s=d['samples'][1]
    assert s['observed']==[3] and s['expected']==[0]
    assert s['included']==[False] and s['nll']==[None] and s['delta_q']==[None]
    assert s['totals']['delta_q']==0
    json.dumps(d,allow_nan=False)


def test_axis_hash_layout_and_nll_checks():
    e,n,f,g=fixture()
    e.spec.samples[0].binning_id='wrong'
    with pytest.raises(ValueError,match='grid/hash'):build_feedback(e,n,f,g)
    e,n,f,g=fixture();f['nll']+=.01
    with pytest.raises(ArithmeticError,match='reconstruct'):build_feedback(e,n,f,g)
    e,n,f,g=fixture();d=build_feedback(e,n,f,g)
    row=next(r for r in d['summary']['worst_residuals'] if r['sample']=='science' and r['bin']==2)
    assert (row['ix'],row['iy'])==(1,0) and row['S1c_edges']==[20.,40.]


def test_full_grid_metadata_matches_actual_histogram():
    from dm_discovery.signal_contract import histogram_observations
    x=[3,20,40];y=[2.75,3.5,4.15]
    h=histogram_observations([[21,2.8]],x,y)
    assert h['counts']==[0,0,1,0] and h['binning_id']==grid_metadata(x,y)['binning_id']


def test_trusted_artifact_to_provider_and_explicit_rounding(tmp_path):
    e,n,f,g=fixture();d=build_feedback(e,n,f,g);key='a'*64
    path='work/physics/'+key+'.json';immutable(tmp_path/path,dict(value=dict(fit_feedback=d)))
    ref=dict(path=path,hash=digest(d))
    memory=[dict(round=1,candidate_id='s0',family='scalar',best=dict(q=1.,reward=1.,fit_feedback_ref=ref))]
    view=latest_feedback(memory,tmp_path)
    assert view['precision']['significant_digits']==6
    assert view['precision']['full_precision_hash']==digest(d)
    assert len(view['samples'][0]['observed'])==4
    assert 'expected_null' not in view['samples'][0] and 'expected_null' in d['samples'][0]
    memory[0]['best']['fit_feedback_ref']['hash']='bad'
    with pytest.raises(ValueError,match='Changed feedback'):latest_feedback(memory,tmp_path)
    memory[0]['best']['fit_feedback_ref']['path']='../outside.json'
    with pytest.raises(ValueError,match='Untrusted'):latest_feedback(memory,tmp_path)


def test_complete_diagnostics_retained_under_memory_compaction():
    e,n,f,g=fixture();view=provider_view(build_feedback(e,n,f,g))
    mem=[dict(round=i,candidate_id=str(i),family='scalar',best=dict(reward=i,q=i,card=dict(large='x'*1000))) for i in range(20)]
    ctx=dict(round=21,grammar=grammar(),memory=mem,memory_hash=digest(mem),fit_diagnostics=view)
    cap=len(encode_context(dict(ctx,memory=[])).encode())+2000
    out=bounded_context(ctx,cap)
    assert out['fit_diagnostics']==view and out['memory_hash']==digest(mem)
    assert out['memory_selection']['compacted'] and len(encode_context(out).encode())<=cap
    with pytest.raises(ValueError,match='essential feedback'):bounded_context(ctx,2000)


def test_bin_feedback_changes_mock_F_at_identical_scalar_reward():
    e,n,f,g=fixture();d=provider_view(build_feedback(e,n,f,g))
    ctx=dict(round=2,memory=[],memory_hash=digest([]),fit_diagnostics=d)
    a=UnifiedMockProvider().propose(ctx)
    modified=copy.deepcopy(ctx)
    modified['fit_diagnostics']['samples'][0]['residual']=[-v for v in d['samples'][0]['residual']]
    b=UnifiedMockProvider().propose(modified)
    assert residual_hint(ctx)==-residual_hint(modified)
    ca=json.loads(json.loads(a['text'])['candidates'][0]['amplitude_json'])
    cb=json.loads(json.loads(b['text'])['candidates'][0]['amplitude_json'])
    assert ca['mass_GeV']==cb['mass_GeV'] and ca['blocks']!=cb['blocks']


def test_budget_checked_before_any_live_provider_work():
    from dm_discovery.fit_feedback import check_feedback_budget
    with pytest.raises(ValueError,match='240000'):check_feedback_budget(100000)
    assert check_feedback_budget(300000)['configured']==300000


def test_mixed_graph_feedback_persisted_and_resume_no_replay(root,tmp_path):
    from dm_discovery.unified_agent import run
    from dm_discovery.unified_schema import UnifiedConfig
    class Evaluator(FixtureEvaluator):
        def evaluate(self,item,card):
            row=super().evaluate(item,card)
            e,n,f,g=fixture();d=build_feedback(e,n,f,g)
            key=digest(dict(fixture_feedback=card.identity))
            path='work/physics/'+key+'.json'
            immutable(self.ledger.out/path,dict(value=dict(fit_feedback=d)))
            return dict(row,fit_feedback_ref=dict(path=path,hash=digest(d)),fit_feedback_summary=d['summary'])
    class Provider(UnifiedMockProvider):
        def propose(self,ctx):
            if ctx['round']>1:
                assert ctx['fit_diagnostics']['selection']['round']==ctx['round']-1
                assert len(ctx['fit_diagnostics']['samples'][0]['observed'])==4
            return super().propose(ctx)
    cfg=UnifiedConfig(analysis_id='feedback_fixture',max_rounds=3,de_generations=0)
    kw=dict(evaluator_factory=Evaluator,provider=Provider());out=tmp_path/'run'
    a=run(root,cfg,out,pause_after_round=True,**kw)
    b=run(root,cfg,out,resume=True,**kw)
    c=run(root,cfg,out,resume=True,**kw)
    full=run(root,cfg,tmp_path/'full',**kw)
    assert a['status']=='paused' and b['status']=='completed'
    assert b['counters']==c['counters']==full['counters'] and b['memory']==full['memory']
    assert {r['family'] for r in b['memory']}=={'scalar','fermion_local','vector'}

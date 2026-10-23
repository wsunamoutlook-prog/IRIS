"""Numerical optimizer controls; no changes to experimental assumptions."""
from copy import deepcopy
from types import SimpleNamespace
import pytest
from dm_discovery.unified_evaluator import UnifiedEvaluator, ProfileUnresolved, PROFILE_FTOLS
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.execution_certificate import assess
from dm_discovery.profile_refinement import refined_profile
from test_lz_ec_measured import fixture


class Engine:
    likelihood_hash='fixed-test-likelihood'
    def __init__(self, resolves=True):
        self.calls=[]
        self.resolves=resolves
    def profile(self, fixed, **kwargs):
        self.calls.append(kwargs)
        fine=kwargs['objective_tolerance']<=1e-13 and self.resolves
        return dict(converged=fine,kkt=1e-7 if fine else 5.615e-5,
            message='function stopped',optimizer_evaluations=3,
            evaluation=dict(nll=10.,parameters={'x':1.}))


def test_profile_refines_objective_not_acceptance_tolerance_and_replays(tmp_path):
    cfg=UnifiedConfig(analysis_id='profile-recovery',max_profile_calls=3,max_profile_evaluations=100)
    ledger=WorkLedger(tmp_path,cfg)
    evaluator=object.__new__(UnifiedEvaluator);evaluator.config=cfg;evaluator.ledger=ledger
    engine=Engine()
    fit=evaluator.profile(engine,None,{'x':0.},'test')
    assert fit['converged'] and fit['kkt']<5e-5
    assert [k['objective_tolerance'] for k in engine.calls]==list(PROFILE_FTOLS)
    assert all(k['tolerance']==5e-5 and k['max_evaluations']==100 for k in engine.calls)
    counts=ledger.counters()
    assert counts['reserved']['profile']==3 and counts['optimizer_evaluations']==9
    assert evaluator.profile(engine,None,{'x':0.},'test')==fit
    assert len(engine.calls)==3 and ledger.counters()==counts


def test_failed_profile_retains_every_diagnostic_not_a_score(tmp_path):
    cfg=UnifiedConfig(analysis_id='profile-unresolved',max_profile_calls=3)
    evaluator=object.__new__(UnifiedEvaluator);evaluator.config=cfg;evaluator.ledger=WorkLedger(tmp_path,cfg)
    with pytest.raises(ProfileUnresolved) as exc:
        evaluator.profile(Engine(False),None,{'x':0.},'test')
    attempts=exc.value.diagnostics['attempts']
    assert len(attempts)==3 and all(a['kkt']>5e-5 for a in attempts)
    assert exc.value.diagnostics['kkt_tolerance']==5e-5
    assert evaluator.ledger.counters()['unresolved']==0  # known outcome, not lost work


def test_extracted_solver_preserves_likelihood_and_fixed_normalizations():
    engine=fixture()
    original=engine.profile({'signal_strength':0.})
    refined=refined_profile(engine,{'signal_strength':0.})
    for key,value in original.items():
        assert refined[key]==value
    assert refined['fixed']=={'signal_strength':0.,'Xe124':1.}
    limited=refined_profile(engine,max_evaluations=1,objective_tolerance=1e-13)
    assert not limited['converged'] and limited['optimizer_evaluations']==1
    with pytest.raises(ValueError):
        refined_profile(engine,objective_tolerance=1e-8)


def execution_report():
    row=dict(status='scored',q=1.,reward=.5)
    groups={g:[deepcopy(row),deepcopy(row)] for g in ('s05','s05_warm','s0','s1')}
    return dict(frozen_contract_equal=True,exact_counter_equality=True,
        exact_scientific_equality={g:True for g in groups},worker_pids=list(range(8)),
        results={m:deepcopy(groups) for m in ('serial','parallel')})


def test_execution_cert_accepts_matching_typed_failure_with_successful_controls():
    r=execution_report()
    for mode in r['results']:
        r['results'][mode]['s05'][1]=dict(status='numerical_unresolved',
            failure_class='numerical_unresolved',failure={'code':'profile_kkt_not_converged'},
            q=None,reward=None,reason='finite budget exhausted')
    assert assess(r)['status']=='passed'
    r['results']['parallel']['s05'][1]['reward']=-999
    assert assess(r)['status']=='failed'


@pytest.mark.parametrize('problem',['all_failed','missing_spin','different','unknown','nan'])
def test_execution_cert_still_fails_real_control_or_execution_errors(problem):
    r=execution_report()
    if problem=='all_failed':
        for groups in r['results'].values():
            for rows in groups.values():
                for row in rows:row.update(status='numerical_unresolved',q=None,reward=None)
    if problem=='missing_spin':r['results']['serial']['s1']=[]
    if problem=='different':r['exact_scientific_equality']['s05']=False
    if problem=='unknown':r['results']['serial']['s05'][0]['status']='unresolved'
    if problem=='nan':r['results']['serial']['s05'][0]['q']=float('nan')
    assert assess(r)['status']=='failed'

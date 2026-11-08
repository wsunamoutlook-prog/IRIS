import json
import pytest
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest
from benchmarks.d_interruption_recovery_20261024 import seal_cancelled_work


EVIDENCE = dict(old_job='fixture', old_job_exited=True, snapshot_verified=True)


def test_seals_only_unknown_cpu_work_preserving_results_budget_and_prefix(tmp_path):
    ledger=WorkLedger(tmp_path,UnifiedConfig(analysis_id='recovery_test'))
    old=dict(round=16,index=0);missing=dict(round=16,index=1);orphan=dict(round=16,index=2)
    ledger.perform('de',old,lambda:dict(status='scored',q=9.,reward=8.))
    saved=ledger.result_path('de',digest(old)).read_bytes()
    ledger.reserve('de',missing);ledger.reserve('physics',dict(card='abc'))
    ledger.reserve('de',orphan)
    immutable(ledger.result_path('de',digest(orphan)),dict(status='returned',value=dict(status='scored',q=2.,reward=1.)))
    prefix=ledger.path.read_bytes();counts=ledger.counters()['reserved']
    result=seal_cancelled_work(ledger,expected_round=16,card_ids={'abc'},evidence=EVIDENCE)
    assert result['outcomes']=={'de_interrupted':1,'physics_interrupted':1,'saved_result_reconciled':1}
    assert ledger.path.read_bytes().startswith(prefix)
    assert ledger.counters()['reserved']==counts and ledger.counters()['unresolved']==0
    assert ledger.result_path('de',digest(old)).read_bytes()==saved
    interrupted=ledger.reserve('de',missing)['value']
    assert interrupted['status']=='infrastructure_interrupted'
    assert interrupted['q'] is interrupted['reward'] is None and not interrupted['physical_exclusion']
    journal=ledger.path.read_bytes()
    assert seal_cancelled_work(WorkLedger(tmp_path,UnifiedConfig(analysis_id='recovery_test')),expected_round=16,card_ids={'abc'},evidence=EVIDENCE)==result
    assert ledger.path.read_bytes()==journal


@pytest.mark.parametrize('kind,identity',[
    ('provider',dict(round=16)),('profile',dict(fit='x')),
    ('de',dict(round=17)),('physics',dict(card='wrong'))])
def test_refuses_unrelated_or_unknown_external_work_without_mutation(tmp_path,kind,identity):
    ledger=WorkLedger(tmp_path,UnifiedConfig(analysis_id='recovery_test'));ledger.reserve(kind,identity)
    before=ledger.path.read_bytes()
    with pytest.raises(ValueError):
        seal_cancelled_work(ledger,expected_round=16,card_ids={'abc'},evidence=EVIDENCE)
    assert ledger.path.read_bytes()==before
    assert not (tmp_path/'interruption_recovery').exists()

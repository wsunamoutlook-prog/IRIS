"""Execution adapter tests; separate from the unchanged scientific fingerprint."""
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool
import json
import os
from pathlib import Path
import pytest

from dm_discovery import unitarity_gate as gate
from dm_discovery.schemas import digest
from dm_discovery.unified_schema import FAMILIES, UnifiedConfig
from cluster.parallel_runtime import ParallelPoints, point_task, unpack, adapter_hash
from cluster.parallel_campaign import check_certificate

ROOT = Path(__file__).resolve().parents[1]


def saved(spin):
    row = json.loads((ROOT/'benchmarks/mass_profile_20261018/delivery/summary.json').read_text())['best'][spin]
    return row['family'], FAMILIES[row['family']].model_validate(row['card'])


@pytest.mark.parametrize('spin', ['s0', 's05', 's1'])
def test_real_spawn_audits_exact_and_serial_function_restored(spin):
    family, card = saved(spin)
    original = gate._point
    policy = gate.UnitarityPolicy(energies_GeV=(.01, .1), geometric_midpoints=False)
    serial = gate.audit(card, family, policy)
    with ParallelPoints(2) as runtime:
        parallel = gate.audit(card, family, policy)
        # Repeat to cover batch draining, deterministic caching of angular tables.
        assert gate.audit(card, family, policy) == serial
        assert runtime.rows[-1]['points'] == 4
    assert parallel == serial
    assert gate._point is original


@pytest.mark.parametrize('error,kind', [
    (gate.GateFailure('physical_rejection', 'fixture_bound', 'bad', witness={'e': .5}), 'gate'),
    (gate.GateFailure('numerical_unresolved', 'fixture_convergence', 'unknown', attempts=[1]), 'gate'),
    (NotImplementedError('missing physics'), 'unsupported'),
    (ArithmeticError('cancellation'), 'numeric'),
    (ValueError('domain'), 'value_error')])
def test_error_envelope_preserves_typed_feedback(monkeypatch, error, kind):
    family, card = saved('s0')
    def fail(*args):
        raise error
    monkeypatch.setattr(gate, '_point', fail)
    payload = point_task(card.model_dump_json(), family, 'proton', .1, gate.UnitarityPolicy().model_dump(mode='json'))
    assert payload['outcome']['kind'] == kind
    with pytest.raises(type(error)) as caught:
        unpack(payload)
    assert str(caught.value) == str(error)
    if isinstance(error, gate.GateFailure):
        assert caught.value.feedback == error.feedback


class FakeExecutor:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.submitted = []
    def submit(self, fn, *args):
        self.submitted.append(args)
        future = Future()
        outcome = next(self.outcomes)
        if isinstance(outcome, Exception):
            future.set_exception(outcome)
        else:
            future.set_result(dict(outcome=outcome, pid=101, seconds=.1))
        return future


def test_first_failure_uses_original_energy_then_nucleon_order():
    family, card = saved('s0')
    policy = gate.UnitarityPolicy(energies_GeV=(.01, .1), geometric_midpoints=False)
    first = gate.GateFailure('numerical_unresolved', 'first', 'original first point')
    last = gate.GateFailure('physical_rejection', 'last', 'later point')
    executor = FakeExecutor([dict(kind='gate',status=first.status,feedback=first.feedback)] +
                            [dict(kind='gate',status=last.status,feedback=last.feedback)]*3)
    with ParallelPoints(2, executor=executor) as runtime:
        with pytest.raises(gate.GateFailure) as caught:
            gate.audit(card, family, policy)
        assert caught.value.feedback == first.feedback
        assert not runtime.broken
    assert [(args[2], args[3]) for args in executor.submitted] == [
        ('proton', .01), ('neutron', .01), ('proton', .1), ('neutron', .1)]


def test_broken_worker_is_not_physical_rejection():
    family, card = saved('s0')
    policy = gate.UnitarityPolicy(energies_GeV=(.01,), geometric_midpoints=False)
    executor = FakeExecutor([BrokenProcessPool('fixture exit')]*2)
    with ParallelPoints(2, executor=executor) as runtime:
        with pytest.raises(RuntimeError, match='not physical rejection'):
            gate.audit(card, family, policy)
        assert runtime.broken


def test_missing_physics_does_not_mark_executor_broken():
    family, card = saved('s0')
    policy = gate.UnitarityPolicy(energies_GeV=(.01,), geometric_midpoints=False)
    executor = FakeExecutor([dict(kind='unsupported',reason='missing')]*2)
    with ParallelPoints(2, executor=executor) as runtime:
        with pytest.raises(gate.GateFailure) as caught:
            gate.audit(card, family, policy)
        assert caught.value.status == 'unsupported_physics'
        assert not runtime.broken


def test_allocation_is_enforced(monkeypatch):
    monkeypatch.setenv('SLURM_CPUS_PER_TASK', '1')
    with pytest.raises(ValueError, match='allocated'):
        ParallelPoints(8)


def test_certificate_rejects_changed_adapter_and_inputs(tmp_path):
    from dm_discovery.search import source_fingerprint
    config = UnifiedConfig(analysis_id='parallel-certificate-test')
    contract = dict(source_hash=source_fingerprint(ROOT), experiment=dict(dataset_hash='data', background_hash='bg'))
    (tmp_path/'contract.json').write_text(json.dumps(contract))
    certificate = dict(status='passed',workers=8,api_calls=0,source_hash=contract['source_hash'],
        adapter_hash=adapter_hash(ROOT),config_hash=digest(config.model_dump(mode='json')),
        exact_audit_equality={'all':True},exact_full_equality={'all':True},worker_pids=list(range(8)),
        warm_full_speedup=1.5,dataset_hash='data',background_hash='bg')
    p=tmp_path/'certificate.json';p.write_text(json.dumps(certificate))
    assert check_certificate(ROOT, tmp_path, config, p) == certificate
    for key in ('source_hash','adapter_hash','config_hash','dataset_hash','background_hash'):
        p.write_text(json.dumps(dict(certificate, **{key:'changed'})))
        with pytest.raises(ValueError):
            check_certificate(ROOT, tmp_path, config, p)

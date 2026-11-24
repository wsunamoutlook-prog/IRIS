"""Operational integrity regression; synthetic data only, no physical claims."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cluster.recent_rounds_ledger import RecentJointLedger, file_sha
from cluster.ac_sm200_recent_startup import recent_ledger_scope, checked_resume_target
from dm_discovery import joint_search as js
from dm_discovery.amplitude_agent import IncompleteWork, BudgetExceeded
from dm_discovery.joint_policy import JointConfig
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json

ROOT = Path(os.environ.get('AIMPLITUDE_TEST_PROJECT', Path(__file__).resolve().parents[1]))


def fixture(tmp_path, rounds=6):
    out = tmp_path/'run_C'
    out.mkdir()
    cfg = js.runtime_config(JointConfig(arm='C', rounds=20, api_budget=20,
        population=8, generations=1, point_budget=200, workers=1))
    write_json(out/'contract.json', dict(synthetic=True, physics='unchanged'))
    ledger = js.JointLedger(out, cfg)
    for r in range(1, rounds+1):
        add_round(ledger, r)
    return out, cfg, ledger


def add_round(ledger, r):
    for kind in ('provider', 'profile', 'physics', 'point', 'de'):
        identity = dict(round=r, kind=kind)
        value = dict(round=r, optimizer_evaluations=r*7, converged=r%2 == 0,
            transport_attempted=True, response_received=True,
            usage=dict(input_tokens=3*r, output_tokens=r, total_tokens=4*r))
        assert ledger.reserve(kind, identity, units=r if kind=='profile' else 0) is None
        ledger.complete(kind, identity, dict(status='returned', value=value))


def result_path(out, kind, r):
    return out/'work'/kind/(digest(dict(round=r, kind=kind))+'.json')


@pytest.mark.parametrize('window', [1, 3])
def test_recent_results_are_read_and_old_verified_payloads_reused(tmp_path, monkeypatch, window):
    out, cfg, original = fixture(tmp_path)
    before = (out/'work.jsonl').read_bytes()
    full = RecentJointLedger(out, cfg, recent_rounds=window)
    assert full.verification_report['mode'] == 'full'
    reads = []
    old_read = Path.read_text
    def record_read(path, *a, **kw):
        if out/'work' in path.parents:
            reads.append(path)
        return old_read(path, *a, **kw)
    monkeypatch.setattr(Path, 'read_text', record_read)
    recent = RecentJointLedger(out, cfg, recent_rounds=window)
    assert recent.counters() == original.counters()
    assert recent.verification_report['deep_checked'] == dict(provider=6, profile=6,
        physics=window, point=window, de=window)
    assert recent.verification_report['all_journal_records_checked'] == 60
    assert len(reads) == 12+3*window
    assert all(result_path(out, 'physics', r) not in reads for r in range(1, 7-window))
    assert (out/'work.jsonl').read_bytes() == before


def test_every_unverified_tail_result_is_checked_even_outside_window(tmp_path):
    out, cfg, ledger = fixture(tmp_path, rounds=2)
    RecentJointLedger(out, cfg)
    for r in range(3, 8):
        add_round(ledger, r)
    recent = RecentJointLedger(out, cfg)
    assert recent.verification_report['deep_checked']['physics'] == 5
    assert recent.verification_report['reused_older_payloads']['physics'] == 2
    assert recent.counters() == js.JointLedger(out, cfg).counters()


@pytest.mark.parametrize('kind', ['physics', 'point', 'de', 'provider', 'profile'])
@pytest.mark.parametrize('r', [1, 6])
def test_changed_old_or_recent_result_fails_closed(tmp_path, kind, r):
    out, cfg, _ = fixture(tmp_path)
    RecentJointLedger(out, cfg)
    p = result_path(out, kind, r)
    v = json.loads(p.read_text()); v['value']['round'] = 999
    write_json(p, v)
    with pytest.raises(RuntimeError, match='Changed immutable'):
        RecentJointLedger(out, cfg)


@pytest.mark.parametrize('change', ['missing', 'symlink', 'touch'])
def test_metadata_change_never_reuses_old_payload(tmp_path, change):
    out, cfg, _ = fixture(tmp_path)
    RecentJointLedger(out, cfg)
    p = result_path(out, 'physics', 1)
    if change == 'touch':
        s = p.stat(); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns+1000000000))
        recent = RecentJointLedger(out, cfg)
        assert recent.verification_report['deep_checked']['physics'] == 4
    else:
        if change == 'symlink':
            moved = tmp_path/'linked.json'; p.rename(moved); p.symlink_to(moved)
        else:
            p.unlink()
        with pytest.raises(RuntimeError, match='Missing immutable|not a regular file'):
            RecentJointLedger(out, cfg)


@pytest.mark.parametrize('change', ['receipt', 'pointer', 'contract', 'config', 'force_full'])
def test_invalid_or_changed_receipt_falls_back_to_full_verification(tmp_path, change):
    out, cfg, _ = fixture(tmp_path)
    RecentJointLedger(out, cfg)
    latest = out/'startup_integrity/latest.json'
    if change == 'receipt':
        receipt = out/'startup_integrity'/json.loads(latest.read_text())['file']
        receipt.write_text(receipt.read_text()+' ')
    elif change == 'pointer':
        latest.write_text('{broken')
    elif change == 'contract':
        write_json(out/'contract.json', dict(synthetic=True, changed=True))
    elif change == 'config':
        cfg = cfg.model_copy(update={'seed':cfg.seed+1})
    recent = RecentJointLedger(out, cfg, force_full=change == 'force_full')
    assert recent.verification_report['mode'] == 'full'
    assert recent.verification_report['deep_checked']['physics'] == 6


def test_corrupt_cache_cannot_hide_corrupt_old_result(tmp_path):
    out, cfg, _ = fixture(tmp_path)
    RecentJointLedger(out, cfg)
    (out/'startup_integrity/latest.json').write_text('broken')
    result_path(out, 'physics', 1).write_text('{}')
    with pytest.raises(RuntimeError, match='Changed immutable'):
        RecentJointLedger(out, cfg)


@pytest.mark.parametrize('change', ['hash', 'partial', 'duplicate', 'unpaired'])
def test_entire_journal_still_verified(tmp_path, change):
    out, cfg, ledger = fixture(tmp_path)
    RecentJointLedger(out, cfg)
    if change == 'hash':
        rows = (out/'work.jsonl').read_text().splitlines()
        row = json.loads(rows[0]); row['units'] = 99
        rows[0] = json.dumps(row)
        (out/'work.jsonl').write_text('\n'.join(rows)+'\n')
    elif change == 'partial':
        with (out/'work.jsonl').open('a') as f:
            f.write('{')
    elif change == 'duplicate':
        ledger.append(event='reserved', kind='provider', key=digest(dict(round=1, kind='provider')),
            identity=dict(round=1, kind='provider'), units=0)
    else:
        ledger.append(event='completed', kind='physics', key='1'*64, result_hash='2'*64)
    with pytest.raises((ValueError, RuntimeError)):
        RecentJointLedger(out, cfg)


def test_unknown_paid_request_is_preserved_and_never_replayed(tmp_path):
    out, cfg, original = fixture(tmp_path)
    RecentJointLedger(out, cfg)
    cache = (out/'startup_integrity/latest.json').read_bytes()
    identity = dict(round=7, kind='provider')
    original.reserve('provider', identity)
    before = (out/'work.jsonl').read_bytes()
    recent = RecentJointLedger(out, cfg)
    assert recent.counters()['unresolved'] == 1
    with pytest.raises(IncompleteWork, match='no automatic retry'):
        recent.perform('provider', identity, lambda:pytest.fail('unknown request replayed'))
    assert recent.counters() == original.counters()
    assert (out/'work.jsonl').read_bytes() == before
    assert (out/'startup_integrity/latest.json').read_bytes() == cache


def test_runtime_cache_hit_still_checks_payload_and_original_budget(tmp_path):
    out, cfg, _ = fixture(tmp_path)
    RecentJointLedger(out, cfg)
    recent = RecentJointLedger(out, cfg)
    result_path(out, 'physics', 1).write_text('{}')
    with pytest.raises(RuntimeError, match='Changed immutable'):
        recent.reserve('physics', dict(round=1, kind='physics'))
    limited = cfg.model_copy(update={'max_rounds':6})
    # Budget guard is inherited unchanged; no extra proposal after six used slots.
    recent.config = limited
    with pytest.raises(BudgetExceeded):
        recent.reserve('provider', dict(round=7, kind='provider'))


def test_verified_at_write_receipt_is_extended_only_at_settled_boundary(tmp_path):
    out, cfg, _ = fixture(tmp_path, rounds=1)
    recent = RecentJointLedger(out, cfg)
    first = (out/'startup_integrity/latest.json').read_bytes()
    for r in range(2, 5):
        add_round(recent, r)
    recent.assert_unchanged()
    assert (out/'startup_integrity/latest.json').read_bytes() != first
    second = RecentJointLedger(out, cfg, recent_rounds=1)
    assert second.verification_report['reused_older_payloads']['physics'] == 3
    assert second.counters() == js.JointLedger(out, cfg).counters()
    recent.path.write_text(recent.path.read_text()+' ')
    with pytest.raises(RuntimeError, match='changed outside'):
        recent.assert_unchanged()


def recovery_seed(out, ledger):
    evidence = out.parent/'verified'; evidence.mkdir()
    (out/'rounds').mkdir()
    history = [dict(round=r, synthetic=True) for r in range(1, 7)]
    for r in history:
        write_json(out/'rounds'/f"{r['round']:04d}.json", r)
    boundary = dict(closed_rounds=6, journal_hash=ledger.rows[-1]['hash'], history_hash=digest(history))
    at = (datetime.now(timezone.utc)+timedelta(seconds=1)).isoformat()
    (evidence/'prior.log').write_text('synthetic full verification passed')
    proof = dict(successful_boundary=boundary, verified_at_utc=at, preflight_job='fixture',
        archived_files={'prior.log':file_sha(evidence/'prior.log')})
    write_json(evidence/'prior_phase_evidence.json', proof)
    receipt = dict(status='passed', real_api_calls=0, physical_scores=0, history_preserved=True,
        budget_preserved=True, startup_will_reverify_full_ledger=True, campaign=str(out.parent), arm='C',
        contract_sha256=file_sha(out/'contract.json'), journal_sha256=file_sha(out/'work.jsonl'),
        boundary=boundary, full_result_verification=dict(evidence_sha256=file_sha(evidence/'prior_phase_evidence.json'),
            verified_at_utc=at, reused_from_job='fixture'))
    write_json(evidence/'verification_passed.json', receipt)
    return evidence/'verification_passed.json'


def test_verified_legacy_full_scan_can_seed_recent_check_without_rehash_claim(tmp_path):
    out, cfg, ledger = fixture(tmp_path)
    seed = recovery_seed(out, ledger)
    recent = RecentJointLedger(out, cfg, verified_recovery=seed)
    assert recent.verification_report['cache_reason'] == 'verified_legacy_full_scan'
    assert recent.verification_report['reused_older_payloads']['physics'] == 3
    assert recent.verification_report['old_contents_rehashed'] is False
    assert recent.counters() == ledger.counters()


@pytest.mark.parametrize('change', ['archived', 'round', 'contract', 'receipt', 'journal_prefix'])
def test_changed_legacy_evidence_is_rejected(tmp_path, change):
    out, cfg, ledger = fixture(tmp_path)
    seed = recovery_seed(out, ledger)
    if change == 'archived':
        (seed.parent/'prior.log').write_text('changed')
    elif change == 'round':
        (out/'rounds/0001.json').write_text('{}')
    elif change == 'contract':
        (out/'contract.json').write_text('{}')
    elif change == 'receipt':
        r = json.loads(seed.read_text()); r['budget_preserved'] = False; write_json(seed, r)
    else:
        # Same logical rows, different byte prefix must invalidate the receipt.
        (out/'work.jsonl').write_text((out/'work.jsonl').read_text().replace(': ', ':'))
    with pytest.raises(ValueError):
        RecentJointLedger(out, cfg, verified_recovery=seed)


def test_legacy_seed_cannot_skip_files_changed_since_full_verification(tmp_path):
    out, cfg, ledger = fixture(tmp_path)
    seed = recovery_seed(out, ledger)
    p = result_path(out, 'physics', 1)
    s = p.stat(); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns+10000000000))
    recent = RecentJointLedger(out, cfg, verified_recovery=seed)
    assert recent.verification_report['deep_checked']['physics'] == 4


@pytest.mark.parametrize('window', [1, 3])
def test_real_graph_resume_uses_same_contract_checkpoint_and_no_replays(tmp_path, window):
    cfg = JointConfig(arm='C', rounds=4, api_budget=4, population=8,
        generations=1, point_budget=100, workers=1)
    out = tmp_path/'graph'
    initial = js.run(ROOT, cfg, out, pause_after_round=True)
    assert initial['status'] == 'paused'
    contract = (out/'contract.json').read_bytes()
    old_round = (out/'rounds/0001.json').read_bytes()
    original_class = js.JointLedger
    with recent_ledger_scope(expected_out=out, recent_rounds=window):
        final = js.run(ROOT, cfg, out, resume=True)
        before = (out/'work.jsonl').read_bytes()
        repeated = js.run(ROOT, cfg, out, resume=True)
    assert js.JointLedger is original_class
    assert final['rounds_completed'] == repeated['mock_calls'] == 4
    assert final['unresolved_work'] == 0
    assert (out/'work.jsonl').read_bytes() == before
    assert (out/'contract.json').read_bytes() == contract
    assert (out/'rounds/0001.json').read_bytes() == old_round
    assert all(json.loads(p.read_text())['physical_scores'] == 0
        for p in (out/'startup_integrity').glob('invocation_*.json'))


def test_SM_driver_rejected_proposals_resume_without_refund_or_replay(tmp_path):
    from cluster import ac_sm200_20261103 as driver
    from cluster.test_ac_sm200_proposal_skip import ReturnedProvider
    provider = ReturnedProvider()
    first = driver.run(ROOT, tmp_path, 'C', provider=provider, workers=1, rounds=5,
        pause_after_round=True)
    assert first['rounds_completed'] == 1
    out = tmp_path/'run_C'
    contract = (out/'contract.json').read_bytes()
    with recent_ledger_scope(expected_out=out):
        final = driver.run(ROOT, tmp_path, 'C', provider=provider, workers=1, rounds=5, resume=True)
    assert final['status'] == 'completed'
    assert provider.calls == [1, 2, 3, 4, 5]
    assert final['point_evaluations'] == 1
    assert final['unresolved_work'] == 0
    assert (out/'contract.json').read_bytes() == contract
    assert not (tmp_path/'STOP_AC.json').exists()


def test_opt_in_scope_restores_class_on_failure_and_keeps_existing_lock(tmp_path):
    out, cfg, _ = fixture(tmp_path)
    original_class = js.JointLedger
    with pytest.raises(ValueError, match='different output'):
        with recent_ledger_scope(expected_out=tmp_path/'other'):
            js.JointLedger(out, cfg)
    assert js.JointLedger is original_class
    with run_lock(out), pytest.raises(RuntimeError, match='already locked|already running|Another'):
        with run_lock(out):
            pytest.fail('run lock bypassed')


def test_wrapper_requires_existing_unfinished_C_and_preserves_stop(tmp_path):
    with pytest.raises(ValueError, match='contract and checkpoint'):
        checked_resume_target(tmp_path)
    out, _, _ = fixture(tmp_path)
    (out/'checkpoints.sqlite').touch()
    (out/'rounds').mkdir()
    write_json(out/'rounds/0001.json', dict(round=1))
    assert checked_resume_target(tmp_path) == out
    write_json(tmp_path/'STOP_AC.json', dict(reason='fixture'))
    with pytest.raises(ValueError, match='recorded stop'):
        checked_resume_target(tmp_path)
    assert (tmp_path/'STOP_AC.json').exists()
    (tmp_path/'STOP_AC.json').unlink()
    write_json(out/'summary.json', dict(status='completed'))
    with pytest.raises(ValueError, match='already complete'):
        checked_resume_target(tmp_path)

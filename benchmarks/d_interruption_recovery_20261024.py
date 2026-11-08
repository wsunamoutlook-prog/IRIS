"""Seal cancelled, already charged D work; never replay or invent physics."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest

VERSION = 'D-cancelled-work-recovery-1'


def seal_cancelled_work(ledger, *, expected_round, card_ids, evidence):
    """Call only on a verified snapshot after the old scheduler job has exited.

    Returned infrastructure records mean no result was recovered. They retain
    their original charged reservations; zero physics calls happen here.
    """
    if not evidence.get('old_job_exited') or not evidence.get('snapshot_verified'):
        raise ValueError('Stopped job and verified snapshot evidence required')
    ledger.assert_unchanged()
    receipt = ledger.out/'interruption_recovery'/'receipt.json'
    if receipt.exists():
        old = json.loads(receipt.read_text())
        if old['evidence'] != evidence or old['expected_round'] != expected_round:
            raise ValueError('Recovery evidence changed')
        return old
    pending = [(pair, row) for pair, row in ledger.reserved.items()
               if pair not in ledger.completed]
    # Validate everything before appending anything. A provider/profile outcome
    # needs a separate recovery, and cannot be hidden by this D-only mechanism.
    for (kind, key), row in pending:
        ident = row['identity']
        if kind not in ('de', 'physics'):
            raise ValueError('Refuse automatic recovery of '+kind)
        if kind == 'de' and ident.get('round') != expected_round:
            raise ValueError('Unexpected interrupted round')
        if kind == 'physics' and ident.get('card') not in card_ids:
            raise ValueError('Unlinked physics reservation')
    before_counts = ledger.counters()['reserved'].copy()
    prefix = ledger.path.read_bytes()
    intent = dict(version=VERSION, expected_round=expected_round, evidence=evidence,
        journal_prefix_sha256=hashlib.sha256(prefix).hexdigest(),
        pending=[dict(kind=k, key=h) for (k,h), _ in pending],
        budgets_reset=False, physics_replayed=0, real_api_calls=0)
    immutable(ledger.out/'interruption_recovery'/'intent.json', intent)
    outcomes = Counter()
    for (kind, key), row in pending:
        if ledger.result_path(kind,key).exists():
            ledger.reserve(kind,row['identity'],row['units'])
            outcomes['saved_result_reconciled'] += 1
            continue
        value = dict(status='infrastructure_interrupted', failure_class='infrastructure_interrupted',
            q=None, reward=None, physical_exclusion=False,
            reason='User-requested Slurm cancellation; no result recovered; original budget remains charged.',
            failure=dict(stage='scheduler', code='cancelled_work_no_result', category='infrastructure',
                         old_job=evidence['old_job'], recovery_version=VERSION),
            optimizer_action='Unscored interrupted work. Do not interpret as a physical or numerical rejection.')
        result = dict(status='returned',value=value,duration_seconds=None,
                      recovery_record=True,original_outcome_unknown=True)
        ledger.complete(kind,row['identity'],result)
        outcomes[kind+'_interrupted'] += 1
    assert ledger.counters()['reserved'] == before_counts
    assert ledger.path.read_bytes().startswith(prefix)
    report = dict(intent, outcomes=dict(outcomes), reserved_after=before_counts,
                  unresolved_after=ledger.counters()['unresolved'], original_prefix_preserved=True)
    immutable(receipt,report)
    return report

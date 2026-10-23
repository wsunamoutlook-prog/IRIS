"""Explicit operator recovery after a known authentication rejection.

Append a checkpoint that advances past the failed, already charged round.
Never replay that request, remove its memory, reset counters, or change physics.
This deployment helper is outside the scientific source fingerprint.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from types import SimpleNamespace

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langsmith import tracing_context

from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock
from dm_discovery.unified_agent import build_graph
from dm_discovery.unified_schema import UnifiedConfig


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write_new(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def verify_journal(output, summary, expected_round):
    """Stream the ledger; the production driver still verifies every result.

    Scheduling recovery does not evaluate/reuse any physics result. Validate
    the chain, reservations, completions, counters, and the rejected response
    without loading all historical result payloads a second time.
    """
    reserved, completed, counts, units = set(), set(), Counter(), Counter()
    provider_records = {}
    previous = '0' * 64
    with (output / 'work.jsonl').open() as stream:
        for line in stream:
            row = json.loads(line)
            body = {k: v for k, v in row.items() if k != 'hash'}
            if row['previous'] != previous or digest(body) != row['hash']:
                raise ValueError('Changed work journal')
            previous = row['hash']; pair = (row['kind'], row['key'])
            if row['event'] == 'reserved':
                if pair in reserved:
                    raise ValueError('Duplicate reservation')
                reserved.add(pair); counts[row['kind']] += 1; units[row['kind']] += row['units']
                if row['kind'] == 'provider':
                    provider_records[pair] = {'identity': row['identity']}
            elif row['event'] == 'completed':
                if pair not in reserved or pair in completed:
                    raise ValueError('Unpaired completion')
                completed.add(pair)
                if row['kind'] == 'provider':
                    provider_records[pair]['result_hash'] = row['result_hash']
            else:
                raise ValueError('Unknown journal event')
    if reserved != completed:
        raise ValueError('Unresolved work must not be replayed or advanced')
    counters = summary['counters']
    if (any(counts[k] != v for k, v in counters['reserved'].items())
            or any(k not in counters['reserved'] for k in counts)
            or len(completed) != counters['completed'] or counters['unresolved'] != 0
            or units['provider'] != counters['reserved_output_tokens']
            or units['profile'] != counters['reserved_profile_evaluations']):
        raise ValueError('Saved counters differ from journal')
    rejected = []
    for pair, record in provider_records.items():
        result = json.loads((output / 'work' / pair[0] / (pair[1] + '.json')).read_text())
        if digest(result) != record['result_hash']:
            raise ValueError('Changed provider result')
        if record['identity']['round'] == expected_round:
            rejected.append(result)
    if len(rejected) != 1:
        raise ValueError('Expected exactly one charged request for the failed round')
    return counters, rejected[0]


def recover(root, output, config, record, *, expected_round, credential_source, authorization):
    if not authorization:
        raise ValueError('Explicit operator authorization is required')
    root, output, record = map(Path, (root, output, record))
    if record.exists():
        raise ValueError('Recovery record already exists; inspect it instead of repeating recovery')
    with output.with_name(output.name + '.driver.lock').open('a') as driver_lock:
        fcntl.flock(driver_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with run_lock(output), tracing_context(enabled=False):
            summary = json.loads((output / 'summary.json').read_text())
            contract = json.loads((output / 'contract.json').read_text())
            if contract != summary['contract'] or contract['config'] != config.model_dump(mode='json'):
                raise ValueError('Scientific contract/config mismatch')
            if contract['source_hash'] != source_fingerprint(root):
                raise ValueError('Scientific source changed')
            failure = summary.get('error') or {}
            if (summary['status'] != 'blocked' or failure.get('type') != 'ProviderFailure'
                    or failure.get('code') != 'authentication'
                    or failure.get('http_status') not in (401, 403)
                    or failure.get('outcome_unknown') is not False):
                raise ValueError('Only a known authentication rejection can be advanced')
            if summary['rounds_completed'] != expected_round or expected_round >= config.max_rounds:
                raise ValueError('Unexpected round or exhausted proposal budget')
            counters, rejected_response = verify_journal(output, summary, expected_round)
            if counters['reserved']['provider'] >= min(config.max_rounds, config.provider.max_api_calls):
                raise ValueError('Provider budget exhausted')
            graph = build_graph(config, None, SimpleNamespace(contract=contract['experiment']),
                                None, output)
            with sqlite3.connect(output / 'checkpoints.sqlite', check_same_thread=False) as conn:
                saver = SqliteSaver(conn, serde=JsonPlusSerializer(allowed_msgpack_modules=[]))
                app = graph.compile(checkpointer=saver)
                options = {'configurable': {'thread_id': config.analysis_id}}
                before = app.get_state(options)
                state = before.values
                if before.next or before.tasks or state.get('round') != expected_round:
                    raise ValueError('Checkpoint is not the terminal authentication boundary')
                if state.get('memory') != summary['memory'] or state['memory'][-1]['round'] != expected_round:
                    raise ValueError('Checkpoint memory differs from saved history')
                if dict(type='ProviderFailure', **state.get('provider_failure', {})) != failure:
                    raise ValueError('Checkpoint failure differs from saved summary')
                result = state['response']
                if (result['status'] != 'returned'
                        or result != rejected_response
                        or result['value'].get('provider_failure') != state['provider_failure']
                        or result['value'].get('response_received') is not True):
                    raise ValueError('No confirmed rejection response')
                memory_file = output / 'memory' / f'round_{expected_round}.json'
                if json.loads(memory_file.read_text())['memory'] != state['memory']:
                    raise ValueError('Immutable memory artifact differs')
                protected = ['contract.json', 'summary.json', 'work.jsonl', 'graph_trace.jsonl',
                             str(memory_file.relative_to(output))]
                original_hashes = {name: file_hash(output / name) for name in protected}
                record.mkdir(parents=True)
                shutil.copy2(output / 'summary.json', record / 'summary.before.json')
                shutil.copy2(output / 'contract.json', record / 'contract.before.json')
                with sqlite3.connect(record / 'checkpoints.before.sqlite') as backup:
                    conn.backup(backup)
                plan = dict(version='operator-authentication-recovery-1',
                    authorized_at_utc=datetime.now(timezone.utc).isoformat(),
                    authorization=authorization, credential_source=str(credential_source),
                    failed_round_retained=expected_round, next_round=expected_round + 1,
                    before_checkpoint=before.config, before_next=list(before.next),
                    source_hash=contract['source_hash'], evaluator_version=contract['evaluator_version'],
                    experiment=contract['experiment'], counters_before=counters,
                    protected_hashes=original_hashes,
                    checkpoint_backup_sha256=file_hash(record / 'checkpoints.before.sqlite'),
                    audit_scope='Streamed journal and provider results; standard driver retains full historical result verification',
                    semantics='Append scheduling checkpoint; failure remains charged and in memory; no retry')
                write_new(record / 'plan.json', plan)
                # The real graph routes remember -> advance after the operator
                # clears only the terminal control flag. No node is executed here.
                app.update_state(options, {'provider_failure': {}, 'validation_error': ''}, as_node='remember')
                after = app.get_state(options)
                expected_state = dict(state, provider_failure={}, validation_error='')
                if after.values != expected_state or tuple(after.next) != ('advance',):
                    raise RuntimeError('Unexpected scheduling state; inspect preserved checkpoint backup')
                historical = app.get_state(before.config)
                if historical.values != before.values or historical.next != before.next:
                    raise RuntimeError('Historical checkpoint changed')
                unchanged = all(file_hash(output / name) == h for name, h in original_hashes.items())
                if not unchanged:
                    raise RuntimeError('Recovery unexpectedly changed history or budget')
                result = dict(plan, status='ready_to_resume_next_round',
                    after_checkpoint=after.config, after_next=list(after.next),
                    immutable_history_unchanged=True, counters_unchanged=True,
                    paid_requests_sent=0)
                write_new(record / 'recovery.json', result)
                return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'output', 'config', 'record', 'credential-source'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--expected-round', type=int, required=True)
    p.add_argument('--authorization', required=True)
    p.add_argument('--authorize-known-authentication-resume', action='store_true')
    args = p.parse_args()
    if not args.authorize_known_authentication_resume:
        p.error('Explicit authentication recovery flag is required')
    cfg = UnifiedConfig.model_validate_json(args.config.read_text())
    result = recover(args.root, args.output, cfg, args.record,
        expected_round=args.expected_round, credential_source=args.credential_source,
        authorization=args.authorization)
    print(json.dumps({k: result[k] for k in ('status', 'failed_round_retained', 'next_round',
        'immutable_history_unchanged', 'counters_unchanged', 'paid_requests_sent')}, indent=2))


if __name__ == '__main__':
    main()

"""Read-only operational gate before the rest of the authorized live campaign."""
import argparse
import json
from pathlib import Path
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedConfig


POLICY_VERSION = 'feedback-integrity-3'


def failure_signatures(rows):
    return {(f.get('status'), f.get('failure', {}).get('code'))
            for row in rows for f in row.get('failures', [])}


def assess(summary, contexts, memories, config, source, *, expected_rounds=3):
    errors = []
    def require(condition, message):
        if not condition:
            errors.append(message)
    contract = summary.get('contract', {})
    counters = summary.get('counters', {})
    require(summary.get('status') == 'paused', 'Smoke must pause cleanly')
    require(3 <= expected_rounds <= 500, 'Inspection round count must be within 3..500')
    require(summary.get('rounds_completed') == expected_rounds, 'Unexpected completed round count')
    require(not summary.get('error'), 'Run reported an error')
    # Rejected candidates are feedback, not failed infrastructure. Keep them
    # counted and require their delivery to the next context when it exists.
    full_memory = summary.get('memory', [])
    invalid = sum(bool(r.get('validation_error')) and not r.get('provider_failure')
                  for r in full_memory)
    require(summary.get('proposal_validation_failures') == invalid,
            'Proposal validation accounting mismatch')
    require(summary.get('scored_candidates', 0) == sum(bool(r.get('best')) for r in full_memory),
            'Scored-candidate accounting mismatch')
    require(contract.get('provider_evidence') == 'openai_responses', 'Not a real provider run')
    require(contract.get('config') == config, 'Changed configuration')
    require(contract.get('source_hash') == source, 'Changed source/dependency lock')
    require(config['max_rounds'] == config['provider']['max_api_calls'] == 500, 'Changed 500-call budget')
    require(config['provider']['model'] == 'gpt-6.1-sol', 'Unexpected model')
    for key in ('real_api_calls', 'reserved_api_calls', 'successful_api_responses', 'received_api_responses'):
        require(counters.get(key) == expected_rounds, 'Unexpected ' + key)
    require(counters.get('unresolved') == 0, 'Unresolved work cannot be replayed')
    require(counters.get('provider_failures') == 0, 'Provider failure requires inspection')
    require(counters.get('usage_incomplete') is False, 'Incomplete API usage accounting')
    feedback_seen = False
    failure_feedback_seen = False
    for n in range(2, expected_rounds + 1):
        ctx = contexts.get(n, {})
        mem = memories.get(n-1, {})
        require(ctx.get('round') == n, 'Missing round context ' + str(n))
        require('memory' in mem and ctx.get('memory_hash') == digest(mem.get('memory')),
                'Feedback memory mismatch in round ' + str(n))
        prior_score = any(row.get('best') for row in mem.get('memory', []))
        if prior_score:
            require(bool(ctx.get('fit_diagnostics')), 'Scored fit diagnostics absent from next context')
            feedback_seen = feedback_seen or bool(ctx.get('fit_diagnostics'))
        previous = [r for r in mem.get('memory', []) if r.get('round') == n-1]
        view = ctx.get('memory', [])
        history = ctx.get('history_summary', {})
        visible_errors = view + history.get('recent_validation_errors', [])
        for row in previous:
            error = row.get('validation_error')
            if error:
                require(any(v.get('round') == n-1 and
                            v.get('validation_error', '')[:700] == error[:700]
                            for v in visible_errors),
                        'Rejected-proposal feedback absent in round ' + str(n))
        visible_failures = failure_signatures([r for r in view if r.get('round') == n-1])
        visible_failures |= {(f.get('status'), f.get('failure', {}).get('code'))
                             for f in history.get('failure_witnesses', []) if f.get('round') == n-1}
        require(failure_signatures(previous) <= visible_failures,
                'Candidate failure feedback absent in round ' + str(n))
        failure_feedback_seen = failure_feedback_seen or bool(failure_signatures(previous))
    # Fixed three-spin execution controls already establish scoring ability
    # before paid work. Live candidates may all fail at first: that is useful
    # feedback, not evidence that transport/checkpoint infrastructure failed.
    require(feedback_seen or failure_feedback_seen, 'No scored or typed-failure feedback reached a later context')
    return dict(status='passed' if not errors else 'blocked', errors=errors,
                policy_version=POLICY_VERSION,
                scored_feedback_verified=feedback_seen,
                failure_feedback_verified=failure_feedback_seen,
                proposal_validation_failures=invalid,
                candidate_failure_policy='Reject candidate, retain reason and budget, continue proposals; no fitness or physics gate is relaxed',
                rounds_completed=summary.get('rounds_completed'),
                scored_candidates=summary.get('scored_candidates'),
                counters=counters, global_pvalue=None,
                scope='Live transport, native parsing, scoring and persisted next-round diagnostics only; not search-quality or discovery validation')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--expected-rounds', type=int, default=3)
    args = parser.parse_args()
    read = lambda p: json.loads(p.read_text())
    cfg = UnifiedConfig.model_validate_json((args.root/'configs/unified_live500_sol61_20261018.json').read_text())
    report = assess(read(args.output/'summary.json'),
        {n: read(args.output/'contexts'/f'round_{n}.json') for n in range(2, args.expected_rounds+1)},
        {n: read(args.output/'memory'/f'round_{n}.json') for n in range(1, args.expected_rounds)},
        cfg.model_dump(mode='json'), source_fingerprint(args.root), expected_rounds=args.expected_rounds)
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())

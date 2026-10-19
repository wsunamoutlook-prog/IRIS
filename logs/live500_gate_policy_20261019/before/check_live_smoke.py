"""Read-only operational gate before the rest of the authorized live campaign."""
import argparse
import json
from pathlib import Path
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedConfig


def assess(summary, contexts, memories, config, source):
    errors = []
    def require(condition, message):
        if not condition:
            errors.append(message)
    contract = summary.get('contract', {})
    counters = summary.get('counters', {})
    require(summary.get('status') == 'paused', 'Smoke must pause cleanly')
    require(summary.get('rounds_completed') == 3, 'Expected exactly three initial rounds')
    require(not summary.get('error'), 'Run reported an error')
    require(summary.get('proposal_validation_failures') == 0, 'Proposal validation errors need inspection')
    require(summary.get('scored_candidates', 0) >= 1, 'No successfully scored candidate')
    require(contract.get('provider_evidence') == 'openai_responses', 'Not a real provider run')
    require(contract.get('config') == config, 'Changed configuration')
    require(contract.get('source_hash') == source, 'Changed source/dependency lock')
    require(config['max_rounds'] == config['provider']['max_api_calls'] == 500, 'Changed 500-call budget')
    require(config['provider']['model'] == 'gpt-6.1-sol', 'Unexpected model')
    for key in ('real_api_calls', 'reserved_api_calls', 'successful_api_responses', 'received_api_responses'):
        require(counters.get(key) == 3, 'Expected three ' + key)
    require(counters.get('unresolved') == 0, 'Unresolved work cannot be replayed')
    require(counters.get('provider_failures') == 0, 'Provider failure requires inspection')
    require(counters.get('usage_incomplete') is False, 'Incomplete API usage accounting')
    feedback_seen = False
    for n in (2, 3):
        ctx = contexts.get(n, {})
        mem = memories.get(n-1, {})
        require(ctx.get('round') == n, 'Missing round context ' + str(n))
        require('memory' in mem and ctx.get('memory_hash') == digest(mem.get('memory')),
                'Feedback memory mismatch in round ' + str(n))
        prior_score = any(row.get('best') for row in mem.get('memory', []))
        if prior_score:
            require(bool(ctx.get('fit_diagnostics')), 'Scored fit diagnostics absent from next context')
            feedback_seen = feedback_seen or bool(ctx.get('fit_diagnostics'))
    require(feedback_seen, 'No scored result has reached a later proposal context')
    return dict(status='passed' if not errors else 'blocked', errors=errors,
                rounds_completed=summary.get('rounds_completed'),
                scored_candidates=summary.get('scored_candidates'),
                counters=counters, global_pvalue=None,
                scope='Live transport, native parsing, scoring and persisted next-round diagnostics only; not search-quality or discovery validation')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    read = lambda p: json.loads(p.read_text())
    cfg = UnifiedConfig.model_validate_json((args.root/'configs/unified_live500_sol61_20261018.json').read_text())
    report = assess(read(args.output/'summary.json'),
        {n: read(args.output/'contexts'/f'round_{n}.json') for n in (2, 3)},
        {n: read(args.output/'memory'/f'round_{n}.json') for n in (1, 2)},
        cfg.model_dump(mode='json'), source_fingerprint(args.root))
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())

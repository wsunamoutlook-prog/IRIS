"""Small offline orchestration timing; synthetic objective, not physics speedup."""
import contextlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_unified_agent import FixtureEvaluator
from test_live500_campaign import OnePointProvider
import dm_discovery.unified_agent as agent
from dm_discovery.unified_campaign import drive
from dm_discovery.unified_schema import UnifiedConfig
from dm_discovery.search import source_fingerprint


def main():
    out = ROOT / 'benchmarks/search_repair_runtime_verified_20261022'
    out.mkdir(exist_ok=False)
    config = UnifiedConfig(analysis_id='runtime-offline-control', max_rounds=20,
                           max_de_calls=20, max_physics_calls=20)
    records = []
    summaries = []
    old_ledger = agent.WorkLedger
    for repetition, modes in enumerate((('fresh_per_round', 'persistent'),
                                        ('persistent', 'fresh_per_round')), 1):
        for mode in modes:
            counts = dict(ledger=0, evaluator=0)
            class CountingLedger(old_ledger):
                def __init__(self, *args):
                    counts['ledger'] += 1
                    super().__init__(*args)
            class CountingEvaluator(FixtureEvaluator):
                def __init__(self, *args):
                    counts['evaluator'] += 1
                    super().__init__(*args)
            options = dict(provider=OnePointProvider(), evaluator_factory=CountingEvaluator)
            def fresh_runner(*args, **kwargs):
                return agent.run(*args, **kwargs, **options)
            run_out = out / f'{repetition}_{mode}'
            start = time.monotonic()
            with patch.object(agent, 'WorkLedger', CountingLedger), (out / f'{repetition}_{mode}.log').open('w') as f, contextlib.redirect_stdout(f):
                report = drive(ROOT, config, run_out, rounds_this_job=20,
                               runner=fresh_runner if mode == 'fresh_per_round' else agent.run,
                               run_options=options)
            summary = json.loads((run_out / 'summary.json').read_text())
            assert report['exit_code'] == 0 and summary['rounds_completed'] == 20
            assert summary['counters']['real_api_calls'] == 0
            assert counts == dict.fromkeys(('ledger', 'evaluator'), 20 if mode == 'fresh_per_round' else 1)
            if summaries:
                assert summary['memory'] == summaries[0]['memory']
                assert summary['counters'] == summaries[0]['counters']
            summaries.append(summary)
            records.append(dict(repetition=repetition, mode=mode,
                                seconds=time.monotonic()-start, constructors=counts))
            print(json.dumps(records[-1]), flush=True)
    result = dict(status='passed', inference_tier='synthetic_test',
                  source_hash=source_fingerprint(ROOT), rounds_per_run=20,
                  records=records, memory_identical=True, counters_identical=True,
                  scope='Same source and mock objective; old fresh-session driver pattern versus persistent session. Includes source snapshots, journals and context serialization. No claim about cluster DE or API speed.')
    (out / 'summary.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()

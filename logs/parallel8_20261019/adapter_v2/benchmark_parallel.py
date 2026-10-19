"""No API calls. Exact same-host serial/parallel audits and full evaluator replay."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import time

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unitarity_gate import audit, GateFailure
from dm_discovery.unified_schema import FAMILIES, UnifiedCandidate, UnifiedConfig
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_evaluator import UnifiedEvaluator
from cluster.parallel_runtime import ParallelPoints, adapter_hash


def timed(fn):
    start = time.monotonic()
    value = fn()
    return value, time.monotonic()-start


def audit_result(card, family, policy):
    try:
        return audit(card, family, policy)
    except GateFailure as exc:
        return dict(status=exc.status, feedback=exc.feedback)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    config = UnifiedConfig.model_validate_json((root/'configs/unified_live500_sol61_20261018.json').read_text())
    historical = json.loads((root/'benchmarks/mass_profile_20261018/delivery/summary.json').read_text())['best']
    live = json.loads(args.summary.read_text())
    best = max((row['best'] for row in live['memory'] if row.get('best')), key=lambda row: row['q'])
    fixtures = {spin: dict(family=historical[spin]['family'], card=historical[spin]['card'])
                for spin in ('s0', 's05', 's1')}
    fixtures['live'] = dict(family=best['family'], card=best['card'])
    (out/'fixtures.json').write_text(json.dumps(fixtures, indent=2))
    report = dict(status='running', source_hash=source_fingerprint(root),
        adapter_hash=adapter_hash(root), evaluator_version=EVALUATOR_VERSION,
        config_hash=digest(config.model_dump(mode='json')), fixture_hash=digest(fixtures),
        workers=8, allocated_cpus=int(os.environ.get('SLURM_CPUS_PER_TASK', os.cpu_count())),
        api_calls=0, inference_tier='approximate_recast', global_pvalue=None,
        exact_audit_equality={}, audit_seconds={}, full_seconds={}, exact_full_equality={})
    results = {}
    runtime_rows = []
    # Separate ledgers prevent a cache hit from masquerading as a speedup.
    for mode in ('serial', 'parallel'):
        runtime = ParallelPoints(8, journal=out/'workers.jsonl') if mode == 'parallel' else nullcontext()
        with runtime as pool:
            for label, fixture in fixtures.items():
                card = FAMILIES[fixture['family']].model_validate(fixture['card'])
                value, seconds = timed(lambda: audit_result(card, fixture['family'], config.unitarity))
                results[mode, label] = value
                report['audit_seconds'][mode+'_'+label] = seconds
                (out/(mode+'_'+label+'_audit.json')).write_text(json.dumps(value, indent=2))
                print(json.dumps(dict(stage='audit', mode=mode, fixture=label, seconds=seconds)), flush=True)
            # Run two fresh, complete evaluator replays with identical warm starts.
            for repeat in range(2):
                fixture = fixtures['live']
                item = UnifiedCandidate(id='parallel_replay', family=fixture['family'],
                    amplitude_json=json.dumps(fixture['card']), rationale='Execution equivalence replay')
                replay_dir = out/(mode+str(repeat))
                replay_dir.mkdir()
                ledger = WorkLedger(replay_dir, config)
                evaluator = UnifiedEvaluator(root, config, ledger)
                report['dataset_hash'] = evaluator.contract['dataset_hash']
                report['background_hash'] = evaluator.contract['background_hash']
                value, seconds = timed(lambda: evaluator.evaluate(item, item.card()))
                if value['status'] != 'scored':
                    raise RuntimeError('Live fixture did not score: '+str(value))
                results[mode, repeat] = value
                report['full_seconds'][mode+str(repeat)] = seconds
                print(json.dumps(dict(stage='full', mode=mode, repeat=repeat, seconds=seconds, q=value['q'])), flush=True)
            if pool is not None:
                runtime_rows = pool.rows
    for label in fixtures:
        report['exact_audit_equality'][label] = results['serial', label] == results['parallel', label]
    for repeat in range(2):
        report['exact_full_equality'][str(repeat)] = results['serial', repeat] == results['parallel', repeat]
    report['worker_pids'] = sorted({pid for row in runtime_rows for pid in row.get('pids', [])})
    report['warm_full_speedup'] = report['full_seconds']['serial1']/report['full_seconds']['parallel1']
    report['gate_speedup_live'] = report['audit_seconds']['serial_live']/report['audit_seconds']['parallel_live']
    report['status'] = 'passed' if (all(report['exact_audit_equality'].values())
        and all(report['exact_full_equality'].values()) and len(report['worker_pids']) == 8
        and report['warm_full_speedup'] > 1.) else 'failed'
    (out/'certificate.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2), flush=True)
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())

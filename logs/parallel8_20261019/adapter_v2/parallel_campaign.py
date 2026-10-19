"""Resume the same scientific campaign with a separately certified CPU adapter."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal

from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_campaign import drive
from dm_discovery.unified_schema import UnifiedConfig
from cluster.parallel_runtime import ParallelPoints, adapter_hash


def check_certificate(root, output, config, certificate):
    cert = json.loads(Path(certificate).read_text())
    contract = json.loads((output/'contract.json').read_text())
    expected = dict(source_hash=source_fingerprint(root), adapter_hash=adapter_hash(root),
                    config_hash=digest(config.model_dump(mode='json')))
    if cert.get('status') != 'passed' or cert.get('workers') != 8 or cert.get('api_calls') != 0:
        raise ValueError('Missing successful eight-worker no-API equivalence certificate')
    if any(cert.get(key) != value for key, value in expected.items()):
        raise ValueError('Execution certificate does not match current source/config/adapter')
    if contract['source_hash'] != expected['source_hash']:
        raise ValueError('Original scientific contract changed; execution adapter cannot migrate it')
    if not all(cert['exact_audit_equality'].values()) or not all(cert['exact_full_equality'].values()):
        raise ValueError('Serial/parallel physics differs')
    if len(cert['worker_pids']) != 8 or cert['warm_full_speedup'] <= 1:
        raise ValueError('No demonstrated eight-worker speedup')
    experiment = contract['experiment']
    for key in ('dataset_hash', 'background_hash'):
        if cert[key] != experiment[key]:
            raise ValueError('Execution certificate uses different experimental inputs')
    return cert


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'config', 'output', 'certificate'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--rounds-this-job', type=int, default=50)
    parser.add_argument('--max-seconds', type=float, default=72000)
    parser.add_argument('--allow-live-api', action='store_true')
    args = parser.parse_args()
    root, out = args.root.resolve(), args.output.resolve()
    config = UnifiedConfig.model_validate_json(args.config.read_text())
    cert = check_certificate(root, out, config, args.certificate)
    stop = [False]
    def request_stop(signum, frame):
        stop[0] = True
    signal.signal(signal.SIGUSR1, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    evidence = out/'execution_runtime'/stamp
    evidence.mkdir(parents=True, exist_ok=False)
    before = json.loads((out/'summary.json').read_text())
    manifest = dict(version='pure-unitarity-points-1', certificate=cert,
        certificate_hash=digest(cert), slurm_job_id=os.environ.get('SLURM_JOB_ID'),
        allocated_cpus=os.environ.get('SLURM_CPUS_PER_TASK'),
        started_at=stamp, starting_round=before['rounds_completed'], counters_before=before['counters'],
        scientific_contract_hash=digest(json.loads((out/'contract.json').read_text())),
        de_updating='immediate', de_workers=1, physics_point_workers=8, api_coordinators=1)
    (evidence/'manifest.json').write_text(json.dumps(manifest, indent=2))
    with ParallelPoints(8, journal=evidence/'workers.jsonl') as runtime:
        result = drive(root, config, out, rounds_this_job=args.rounds_this_job,
            max_seconds=args.max_seconds, allow_live=args.allow_live_api,
            stop_requested=lambda: stop[0] or runtime.broken)
        if runtime.broken:
            result.update(reason='worker_infrastructure_failure', exit_code=2)
        (evidence/'result.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())

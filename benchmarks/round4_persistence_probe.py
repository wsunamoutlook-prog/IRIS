"""Bounded, explicitly fault-injected persistence evidence for the frozen round-4 source.

This is an engineering probe on synthetic data, not a model-search result. It
never changes existing runs and writes new evidence once, with exclusive files.
"""
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch
import uuid

from dm_discovery import EVALUATOR_VERSION, search
from dm_discovery.detector import synthetic_dataset
from dm_discovery.pipeline import verify_evaluation
from dm_discovery.schemas import ModelSpec, Term, ScanConfig, digest
from dm_discovery.storage import read_jsonl, write_json

EXPECTED_SOURCE = 'e27bf646fe6ba697d4f5d4a6d34c280ed0add80fc545fccd0561485649e0acc9'
HISTORICAL_RUN = '20260913T220236Z-b715d469'


def file_inventory(directory):
    return {str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(directory.rglob('*')) if path.is_file()}


def main():
    root = Path(__file__).resolve().parents[1]
    source = search.source_fingerprint(root)
    validation = json.loads((root/'logs/validation_summary.json').read_text())
    if source != EXPECTED_SOURCE or validation['source_hash'] != source or validation['status'] != 'passed':
        raise RuntimeError('Probe requires the validated frozen round-4 source')
    log_dir = root/'logs/round4'
    for name in ('resume_probe.json', 'historical_report_guard.json'):
        if (log_dir/name).exists():
            raise RuntimeError('Existing evidence is immutable: '+name)
    probe_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    out = root/'benchmarks/resume_probes'/probe_id
    out.mkdir(parents=True)
    data = synthetic_dataset(4, 10000, 10)
    model = ModelSpec(terms=(Term(operator='O1', proton=1e-9, neutron=1e-9),))
    cfg = ScanConfig(seed=5, evaluations_per_model=12, max_physics_calls=12, toys=0)
    identity = dict(probe='round4-reserved-call-interruption-v1', inference_tier='synthetic_test',
        analysis_id=data['analysis_id'], dataset_hash=data['dataset_hash'], source_hash=source,
        evaluator_version=EVALUATOR_VERSION, config_hash=digest(cfg.model_dump()),
        injected_fault=dict(type='KeyboardInterrupt', reservation_call=10,
            point='after fsynced reservation, before evaluate_fixed', mechanism='temporary unittest.mock patch',
            fixture='tests/test_persistence_round4.py::test_resume_retains_prior_best_and_charges_all_reserved_calls'),
        probe_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    write_json(out/'dataset.json', data, True)
    write_json(out/'model.json', model.model_dump(mode='json'), True)
    write_json(out/'config.json', cfg.model_dump(mode='json'), True)
    (out/'probe_source.py').write_bytes(Path(__file__).read_bytes())
    write_json(out/'manifest.json', dict(identity, status='running', created_at=search.utc()))
    search.snapshot_sources(root, out)

    original_evaluator = search.evaluate_fixed
    invocation_calls = 0
    def interrupt(*args, **kwargs):
        nonlocal invocation_calls
        invocation_calls += 1
        if invocation_calls == 10:
            raise KeyboardInterrupt('Explicit round-4 reserved-call fault injection')
        return original_evaluator(*args, **kwargs)
    interrupted = False
    try:
        with patch.object(search, 'evaluate_fixed', interrupt):
            search.optimize(model, data, cfg, out, source, 1)
    except KeyboardInterrupt as exc:
        interrupted = True
        interruption_message = str(exc)
    if not interrupted:
        raise RuntimeError('Injected interruption did not fire')
    before = read_jsonl(out/'parameter_evaluations.jsonl')
    prefix = (out/'physics_calls.jsonl').read_bytes()
    prior_best = min(row['nll'] for row in before)
    write_json(out/'interrupted_state.json', dict(identity, status='intentionally_interrupted',
        exception=interruption_message, prior_valid_points=len(before), prior_best_nll=prior_best,
        reserved_calls=len(read_jsonl(out/'physics_calls.jsonl')),
        journal_prefix_length=len(prefix), journal_prefix_sha256=hashlib.sha256(prefix).hexdigest()), True)
    result = search.optimize(model, data, cfg, out, source, 1)
    write_json(out/'result.json', result, True)
    evaluation = json.loads((out/result['evaluator_artifact']['path']).read_text())
    verified_hash = verify_evaluation(evaluation, data)
    after_journal = (out/'physics_calls.jsonl').read_bytes()
    checks = dict(prior_best_retained=abs(result['nll_best']-prior_best) <= 1e-12,
        total_reserved_calls_12=result['physics_calls'] == 12 == len(read_jsonl(out/'physics_calls.jsonl')),
        current_calls_2=result['physics_calls_this_invocation'] == 2,
        restored_valid_points_9=result['resume_state']['restored_valid_points'] == 9,
        parameter_samples_11=len(result['parameter_samples']) == 11,
        journal_prefix_unchanged=after_journal.startswith(prefix),
        sample_prefix_unchanged=result['parameter_samples'][:len(before)] == before,
        final_recheck=result['parameter_samples'][-1]['final_recheck'] is True,
        final_evaluation_verified=verified_hash == result['evaluator_artifact']['result_hash'],
        final_evaluation_nll_matches=evaluation['nll'] == result['nll_best'])
    if not all(checks.values()):
        raise RuntimeError('Resume probe checks failed: '+json.dumps(checks))
    resume_summary = dict(identity, status='passed', output_dir=str(out), checks=checks,
        prior_best_nll=prior_best, resumed_best_nll=result['nll_best'], background_nll=result['nll_background'],
        total_reserved_calls=12, calls_this_invocation=2, restored_valid_points=9, parameter_samples=11,
        successful_evaluator_calls=11, intentionally_interrupted_reserved_calls=1,
        final_result_hash=verified_hash,
        limitations='No DE internal-state restoration; one reservation intentionally interrupted; synthetic engineering evidence only')
    write_json(out/'verification.json', resume_summary, True)
    write_json(out/'manifest.json', dict(identity, status='completed', finished_at=search.utc(), checks=checks))
    write_json(log_dir/'resume_probe.json', resume_summary, True)

    historical = root/'runs/synthetic_test'/HISTORICAL_RUN
    if not historical.is_dir():
        raise RuntimeError('Expected historical run does not exist')
    inventory_before = file_inventory(historical)
    message = None
    try:
        search.report(historical)
    except ValueError as exc:
        message = str(exc)
    inventory_after = file_inventory(historical)
    if message is None or 'source_hash' not in message or inventory_after != inventory_before:
        raise RuntimeError('Historical report guard failed or modified historical files')
    guard_summary = dict(status='passed', probe='round4-historical-report-guard-v1',
        historical_run=str(historical), source_hash=source, evaluator_version=EVALUATOR_VERSION,
        expected_exception='ValueError naming source_hash', actual_exception=message,
        files_checked=len(inventory_before), before_inventory_hash=digest(inventory_before),
        after_inventory_hash=digest(inventory_after), all_file_bytes_and_file_set_unchanged=True,
        before_files=inventory_before, after_files=inventory_after)
    write_json(log_dir/'historical_report_guard.json', guard_summary, True)
    if search.source_fingerprint(root) != source:
        raise RuntimeError('Frozen source changed during evidence collection')
    print(json.dumps(dict(resume_probe=str(log_dir/'resume_probe.json'), output_dir=str(out),
        total_reserved_calls=12, successful_evaluator_calls=11,
        historical_report_guard=str(log_dir/'historical_report_guard.json'),
        historical_files_unchanged=len(inventory_before)), indent=2))


if __name__ == '__main__':
    main()

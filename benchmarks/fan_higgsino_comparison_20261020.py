"""Fixed, independent Fan--Reece reference points; no proposal generation or DE."""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_key] = '1'

import argparse
import hashlib
import json
import time
from pathlib import Path

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.f_nuclear import write
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_evaluator import UnifiedEvaluator


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(root, inputs, output):
    started = time.monotonic()
    payload = json.loads(inputs.read_text())
    config = UnifiedConfig.model_validate(payload['evaluation_config'])
    items = [UnifiedCandidate.model_validate(c['item']) for c in payload['cases']]
    assert len(items) == 6 and len({x.id for x in items}) == 6
    assert all(not x.coordinates for x in items)
    assert config.provider.kind == 'mock'
    assert config.max_physics_calls == len(items)
    validation = json.loads((root / 'logs/validation_summary.json').read_text())
    source = source_fingerprint(root)
    assert source == payload['expected_source_hash'] == validation['source_hash']
    assert validation['status'] == 'passed' and validation['failed'] == 0
    assert EVALUATOR_VERSION == payload['expected_evaluator_version']
    output.mkdir(parents=True, exist_ok=False)
    write(output / 'inputs.json', payload)
    write(output / 'validation.json', validation)
    ledger = WorkLedger(output, config)
    evaluator = UnifiedEvaluator(root, config, ledger)
    # All experimental/physical settings must equal the active agent contract.
    assert evaluator.contract == payload['expected_experiment_contract']
    contract = dict(evaluator.contract, source_hash=source,
                    evaluator_version=EVALUATOR_VERSION,
                    runner_sha256=sha(__file__), inputs_sha256=sha(inputs),
                    job_id=os.environ.get('SLURM_JOB_ID'),
                    experiment='fixed Fan--Reece v3 thermal reference and saved champions',
                    real_API_calls=0, DE_calls=0, toys=0,
                    physics_budget=6, profile_budget=config.max_profile_calls,
                    search_comparison='saved-winner rescoring, not a matched-budget ablation',
                    paper_url='https://arxiv.org/html/2609.01504v3')
    write(output / 'contract.json', contract)
    snapshot_sources(root, output)
    null = evaluator.ensure_null()
    write(output / 'null.json', null)
    rows = []
    for case, item in zip(payload['cases'], items):
        before = time.monotonic()
        print(json.dumps(dict(event='case_started', id=item.id)), flush=True)
        row = evaluator.evaluate(item, item.card())
        if row['status'] == 'scored':
            assert row['fit']['converged']
            assert abs(row['q'] - 2 * (null['evaluation']['nll'] - row['fit']['nll'])) < 1e-10
            if item.normalization == 'fixed_particle':
                assert row['amplitude_scale'] == 1.
                assert row['selected_signal_count'] == row['reference_selected_count']
        row.update(case_id=item.id, provenance=case['provenance'],
                   elapsed_seconds=time.monotonic() - before)
        write(output / (item.id + '.json'), row)
        small = {k:row.get(k) for k in ('case_id', 'status', 'q', 'normalization',
            'selected_signal_count', 'reference_selected_count', 'amplitude_scale',
            'fitted_partial_wave', 'elapsed_seconds', 'reason')}
        small.update(mass_GeV=item.card().mass_GeV, delta_keV=item.card().delta_keV,
                     provenance=case['provenance'])
        rows.append(small)
        print(json.dumps(small), flush=True)
        write(output / 'progress.json', dict(completed=len(rows), total=len(items), results=rows))
    assert source_fingerprint(root) == source
    assert ledger._counts['provider'] == ledger._counts['de'] == 0
    summary = dict(contract=contract, results=rows, work_counts=ledger._counts,
                   null_nll=null['evaluation']['nll'], elapsed_seconds=time.monotonic()-started,
                   status='completed', scored=sum(x['status']=='scored' for x in rows))
    write(output / 'summary.json', summary)
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    run(args.root, args.inputs, args.output)

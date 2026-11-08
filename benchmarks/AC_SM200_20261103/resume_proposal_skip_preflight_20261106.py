"""Finish only the offline preflight if preparation 8483001 exhausts walltime.

Uses the deployed, frozen functions. Never loads an API key or retries a search.
Both original clone receipts must exist; incomplete copies require inspection.
"""
import copy
import hashlib
import json
import os
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

TOP = Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
MANIFEST = '0a6c2f20b1468b3f7d0b99351e7b0371907a1f808810fc60deae5566aa22feb1'


def read(path):
    return json.loads(path.read_text())


def closed_journal(path, expected):
    """No new reservations, missing completions or truncated tail may be reused.

    Frozen preflight subsequently verifies every chain and result hash twice.
    """
    data = path.read_bytes()
    if not data or not data.endswith(b'\n'):
        raise ValueError('Unclosed journal')
    rows = [json.loads(line) for line in data.splitlines()]
    reserved = [(r['kind'], r['key']) for r in rows if r['event'] == 'reserved']
    completed = [(r['kind'], r['key']) for r in rows if r['event'] == 'completed']
    counts = Counter(k for k, _ in reserved)
    if (len(set(reserved)) != len(reserved) or len(set(completed)) != len(completed)
            or set(reserved) != set(completed) or len(rows) != len(reserved) + len(completed)
            or any(counts[k] != v for k, v in expected['counts'].items())
            or set(counts) - set(expected['counts'])
            or rows[-1]['hash'] != expected['journal_hash']):
        raise ValueError('Historical boundary contains changed or pending work')


def main():
    from cluster.ac_sm200_proposal_skip import VERSION, RECEIPT, EVIDENCE, CALLS, SOURCE, check_protocol
    from cluster.ac_sm200_prompt_repair import preflight
    from cluster.ac_sm200_20261103 import config, protocol
    from cluster.prepare_ac_sm200_20261103 import verify
    from dm_discovery import joint_search as js
    from dm_discovery.schemas import digest
    from dm_discovery.three_spin_poles import load_certificate

    state = subprocess.check_output(
        ['sacct', '-X', '-n', '-j', '8483001', '--format=State', '-P'], text=True).strip()
    if state != 'TIMEOUT':
        raise ValueError('This recovery is only for the observed preparation walltime timeout')
    if not os.environ.get('SLURM_JOB_ID') or os.environ['SLURM_JOB_ID'] == '8483001':
        raise ValueError('A separate compute allocation is required')
    root = TOP / 'project_proposal_skip1'
    base = TOP / 'proposal_skip_campaign1'
    parent = TOP / 'numerical_skip_campaign1'
    if (base / 'continuation_prepared.json').exists() or (base / 'STOP_AC.json').exists():
        raise ValueError('Already prepared or stopped: inspect rather than repeat')
    if hashlib.sha256((root / 'deployment_manifest.json').read_bytes()).hexdigest() != MANIFEST:
        raise ValueError('Frozen deployment changed')
    ready = verify(root, base)
    evidence = read(root / EVIDENCE)
    if evidence['parent'] != str(parent) or digest(read(parent / 'STOP_AC.json')) != evidence['stop_hash']:
        raise ValueError('Parent boundary changed')
    pole_hash = digest(load_certificate(root / ready['checks'] / 'poles', SOURCE))
    records = {}
    for arm in ('A', 'C'):
        out = base / f'run_{arm}'
        record = read(out / RECEIPT)
        old = read(out / 'contract.before_proposal_skip.json')
        current = read(out / 'contract.json')
        expected = evidence['arms'][arm]
        cfg = config(arm)
        new = copy.deepcopy(old)
        new.update(protocol=protocol(root, arm), pole_certificate_hash=pole_hash)
        check_protocol(old['protocol'], new['protocol'])
        if (digest(old) != expected['contract_hash'] or current != new
                or old['config'] != cfg.model_dump(mode='json')):
            raise ValueError('Copied contract changed')
        canonical = dict(version=VERSION, arm=arm, parent=str(parent / f'run_{arm}'),
            closed_boundary=dict(expected, next_round=CALLS[arm]+1),
            next_round=CALLS[arm]+1, old_contract_hash=digest(old), new_contract_hash=digest(new),
            remaining_provider_slots=cfg.api_budget-CALLS[arm], total_provider_cap=cfg.api_budget,
            total_point_cap=cfg.point_budget, scientific_source_unchanged=True, configuration_unchanged=True,
            experimental_inputs_unchanged=True, history_preserved=True, checkpoint_state_preserved=True,
            real_api_calls=0, physical_scores=0, failed_calls_refunded=False, unscored_points_replayed=False)
        if record != canonical:
            raise ValueError('Clone receipt differs from verified boundary')
        rows = [read(p) for p in sorted((out / 'rounds').glob('*.json'))]
        if (len(rows) != CALLS[arm] or digest(rows) != expected['history_hash']
                or digest(rows[-1]) != expected['last_round_hash']):
            raise ValueError('Closed history changed')
        closed_journal(out / 'work.jsonl', expected)
        records[arm] = record
    # Separate outputs and run locks; no provider or physical evaluator work.
    with ProcessPoolExecutor(max_workers=2) as pool:
        pending = {a: pool.submit(preflight, root, base, a, ready) for a in ('A', 'C')}
        probes = {a: f.result() for a, f in pending.items()}
    js.immutable(base / 'continuation_prepared.json', dict(status='passed', version=VERSION,
        parent=str(parent), project=str(root), base=str(base), arms=records, real_api_calls=0,
        source_hash=SOURCE, preparation_hash=digest(ready), parent_evidence_hash=digest(evidence),
        actual_history_preflight=probes,
        recovery_origin=dict(original_preparation_job='8483001', reason='preparation_walltime',
            recovery_job=os.environ['SLURM_JOB_ID'], reused_complete_clone_receipts=True)))
    print(json.dumps(dict(status='passed', actual_history_preflight=probes)), flush=True)


if __name__ == '__main__':
    main()

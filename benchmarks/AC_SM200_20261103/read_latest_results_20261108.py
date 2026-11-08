"""Read closed winners and exit records only; no scheduler or provider writes."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

BASE = Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/proposal_skip_campaign2')
result = dict(retrieved_at_utc=datetime.now(timezone.utc).isoformat(), arms={})
for arm in ('A', 'C'):
    out = BASE / f'run_{arm}'
    contract = json.loads((out / 'contract.json').read_text())
    candidates = []
    for path in sorted((out / 'rounds').glob('*.json')):
        raw = path.read_bytes()
        row = json.loads(raw)
        if row.get('best_q') and row['best_q'].get('q') is not None:
            candidates.append((row['best_q']['q'], path, raw, row))
    _, path, raw, row = max(candidates, key=lambda item: item[0])
    experiment = contract['experiment']
    result['arms'][arm] = dict(
        round=row['round'], family=row.get('family'), branch=row.get('branch'),
        structure_id=row.get('structure_id'), best_q=row['best_q'],
        sm_choice=row.get('sm_choice'), round_file=str(path),
        round_file_sha256=hashlib.sha256(raw).hexdigest(),
        source_hash=contract['source_hash'], evaluator_version=contract['evaluator_version'],
        dataset_hash=experiment['dataset_hash'], inference_tier=experiment['inference_tier'],
        global_pvalue=contract.get('global_pvalue'),
    )
proc = subprocess.run([
    'sacct', '-j', '8518147,8518148', '--format=JobID,State,ExitCode,Start,End,Elapsed,AllocCPUS,TotalCPU,MaxRSS', '-P'
], text=True, capture_output=True)
result['accounting'] = dict(returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)
print(json.dumps(result, indent=2))

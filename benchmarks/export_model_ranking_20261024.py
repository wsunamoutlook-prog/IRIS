"""Read-only snapshot of committed A/B/C/D round winners, no live evaluation."""
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import hashlib
import json
import subprocess

base=Path('/oscar/scratch/wsun47/aimplitude_abc100_20261024_v0260')
result=dict(snapshot_utc=datetime.now(timezone.utc).isoformat(),
    scope='Committed-round q/reward winners only; unfinished-round points excluded',runs={})
for arm,directory in [('A','run_A'),('B','run_B_feedback_v1'),('C','run_C_feedback_v1'),('D','run_D_resume_v1')]:
    root=base/directory
    contract=json.loads((root/('protocol.json' if arm=='D' else 'contract.json')).read_text())
    experiment=json.loads((root/'experiment.json').read_text()) if arm=='D' else contract['experiment']
    rows=[]
    for path in sorted((root/'rounds').glob('*.json')):
        blob=path.read_bytes();raw=json.loads(blob)
        row={k:raw.get(k) for k in ('round','candidate_id','branch','selected','structure_id','structure_hash',
            'evaluations','scored','outcome_counts','policy','optimizer_point_attempts','budget_fill_point_attempts')}
        row.update(round_file=str(path),round_sha256=hashlib.sha256(blob).hexdigest(),winners={})
        for label,entry in [('q',raw.get('best_q')),('reward',raw.get('best_reward') or raw.get('best'))]:
            if not entry:continue
            physics_path=root/entry['fit_feedback_ref']['path'];physics_blob=physics_path.read_bytes()
            physics=json.loads(physics_blob)['value']
            assert physics['status']=='scored'
            assert abs(physics['q']-entry['q'])<1e-10
            value={k:entry.get(k) for k in ('status','q','reward','card','complexity','fit_feedback_ref')}
            value['details']={k:physics.get(k) for k in ('family','spin','population','normalization','amplitude_scale',
                'selected_signal_count','reference_selected_count','fitted_partial_wave','unitarity_summary',
                'profile_limit_active','normalization_cap','full_s_matrix_certificate','inference_tier','global_pvalue')}
            value['details'].update(fit=physics['fit'],matching_maximum_relative_error=physics['matching']['maximum_relative_error'],
                isotopes=physics['forward']['isotopes'],physics_file=str(physics_path),
                physics_sha256=hashlib.sha256(physics_blob).hexdigest())
            row['winners'][label]=value
        rows.append(row)
    result['runs'][arm]=dict(directory=str(root),contract=contract,experiment=experiment,rounds=rows,
        completed_rounds=len(rows),point_outcomes=dict(sum((Counter(r.get('outcome_counts') or {}) for r in rows),Counter())))
result['slurm']=subprocess.run(['squeue','-h','-u','wsun47','-o','%i %j %T %M %l %C'],check=True,capture_output=True,text=True).stdout
print(json.dumps(result,allow_nan=False))

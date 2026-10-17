"""Read-only verification of the final round-3 run artifacts."""
from pathlib import Path
import hashlib,json
from dm_discovery.search import source_fingerprint
from dm_discovery.pipeline import verify_stages
from dm_discovery.schemas import digest
from dm_discovery.backend_audit import verify_vendor

root=Path(__file__).resolve().parents[1];source=source_fingerprint(root)
validation=json.loads((root/'logs/validation_summary.json').read_text())
assert validation['status']=='passed' and validation['source_hash']==source
results=[]
for name in ['20260913T220236Z-b715d469','20260913T220236Z-1b745f79','20260913T220236Z-9cc0381f']:
 run=root/'runs/synthetic_test'/name
 manifest=json.loads((run/'run_manifest.json').read_text());data=json.loads((run/'dataset.json').read_text())
 d=dict(data);h=d.pop('dataset_hash');assert h==digest(d)==manifest['dataset_hash']
 assert manifest['source_hash']==source and manifest['status']=='completed_budgeted_run'
 rows=[json.loads(p.read_text()) for p in sorted((run/'attempts').glob('*.json'))]
 calls=[json.loads(x) for x in (run/'physics_calls.jsonl').read_text().splitlines()]
 samples=[json.loads(x) for x in (run/'parameter_evaluations.jsonl').read_text().splitlines()]
 assert manifest['completed']==len(rows)==15 and len(calls)<=manifest['config']['max_physics_calls']
 assert len(calls)==len(samples)==manifest['physics_calls']
 assert [c['call'] for c in calls]==list(range(1,len(calls)+1))
 for row in rows:
  assert row['status']=='completed' and row['physics_calls']<=manifest['config']['evaluations_per_model']
  ev=json.loads((run/row['evaluator_artifact']['path']).read_text())
  assert verify_stages(ev['stages'],ev['model_hash'])==row['evaluator_artifact']['result_hash']
  assert ev['nll']==row['nll_best'] and ev['dataset_hash']==h
  assert row['nll_best']<=row['nll_background']+1e-10
  assert row['parameter_samples'][-1]['final_recheck'] and row['parameter_samples'][-1]['status']=='valid'
 snapshot=json.loads((run/'source_snapshot_manifest.json').read_text())
 assert hashlib.sha256((run/'source_snapshot.zip').read_bytes()).hexdigest()==snapshot['zip_sha256']
 invalid=[x for x in samples if x['status']!='valid']
 assert all(x['nll'] is None and x['status']=='unreliable_nuclear_response' for x in invalid)
 assert len(invalid)==sum(r['invalid_parameter_points'] for r in rows)
 results.append(dict(run_id=name,analysis_id=manifest['analysis_id'],target=manifest['config']['target'],
  fit_parameterization=manifest['config']['fit_parameterization'],completed=len(rows),physics_calls=len(calls),
  valid_parameter_points=len(samples)-len(invalid),invalid_parameter_points=len(invalid),
  models_with_invalid_points=sum(bool(r['invalid_parameter_points']) for r in rows),
  best_delta_logL=max(r['delta_logL_vs_background'] for r in rows),source_hash=source,dataset_hash=h))
calibrations=[]
for p in (root/'calibrations/synthetic_test').glob('*/manifest.json'):
 m=json.loads(p.read_text())
 if m['source_hash']!=source:continue
 assert m['status']=='completed'
 summary=json.loads((p.parent/'summary.json').read_text())
 assert summary['background_toys']==20 and len(summary['toy_results'])==20
 assert len(list(p.parent.glob('toy_*/attempts/*.json')))==300
 assert all(x['models']==15 for x in summary['toy_results'])
 assert summary['p_plus_one']==(summary['exceedances']+1)/21
 calibrations.append(dict(directory=str(p.parent.relative_to(root)),**summary))
assert len(calibrations)==1
repeat=json.loads((root/'logs/round3/fixed_evaluation_repeatability.json').read_text())
resume=json.loads((root/'logs/round3/resume_integrity.json').read_text())
assert repeat['identical'] and resume['unchanged'] and resume['returncode']==0
verify_vendor(root)
out=dict(status='passed',validation=validation,runs=results,calibrations=calibrations,
 fixed_evaluation_repeatability=repeat,resume_checked_files=resume['checked_files'],vendor_integrity='passed',
 production_scan_physics_calls=sum(x['physics_calls'] for x in results),
 calibration_physics_calls=sum(x['total_physics_calls'] for x in calibrations),
 note='Counts exclude earlier intermediate runs, unit tests, fixture-generation rate calls, and standalone evaluate calls.')
(root/'logs/round3/verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ('calibrations','fixed_evaluation_repeatability')},indent=2))

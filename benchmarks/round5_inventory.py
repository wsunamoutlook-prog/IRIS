"""Read-only entity mapping of round-4 claims and the finite grammar."""
from pathlib import Path
import json,hashlib
from dm_discovery.pipeline import verify_evaluation
from dm_discovery.schemas import digest
from dm_discovery.grammar import proposals
from dm_discovery.matching import compile_model
root=Path(__file__).resolve().parents[1]
out=root/'logs/round5'
runs=[root/'runs/synthetic_test'/x for x in ['20260913T221822Z-9ce49bb6','20260913T221822Z-7c9a1193','20260913T221822Z-b0f12862']]
cal=root/'calibrations/synthetic_test/20260913T221822Z-db6b9666'
records=[];totals=[]
for directory in runs+[cal/'observed']+sorted(cal.glob('toy_*')):
    data=json.loads((directory/'dataset.json').read_text())
    attempts=[json.loads(p.read_text()) for p in sorted((directory/'attempts').glob('*.json'))]
    calls=(directory/'physics_calls.jsonl').read_text().splitlines()
    for a in attempts:
        if a['status']!='completed':continue
        artifact=directory/a['evaluator_artifact']['path'];ev=json.loads(artifact.read_text())
        assert verify_evaluation(ev,data)==a['evaluator_artifact']['result_hash']
        records.append(dict(fit_id=str(directory.relative_to(root))+f"/attempts/{a['attempt_id']:04d}.json",
          artifact=str(artifact.relative_to(root)),result_hash=ev['result_hash'],dataset_hash=data['dataset_hash']))
    totals.append(dict(directory=str(directory.relative_to(root)),attempts=len(attempts),
      completed=sum(a['status']=='completed' for a in attempts),physics_calls=len(calls)))
assert len({r['fit_id'] for r in records})==len({r['artifact'] for r in records})==141
assert sum(r['physics_calls'] for r in totals)==2631
declared=proposals(1,'expanded_elastic');nr=[compile_model(m)[0] for m in declared]
summary=dict(status='verified',historical_evaluator='deterministic-evaluator-0.3.0',
  historical_baseline_tests=json.loads((out/'baseline/validation_summary.json').read_text()),
  totals=totals,fit_to_artifact=records,total_fits=len(records),unique_result_hashes=len({r['result_hash'] for r in records}),
  main_scans=dict(attempts=39,completed_fits=36,physics_calls=1371),
  full_search_calibration=dict(observed_datasets=1,background_toys=6,candidate_fits=105,physics_calls=1260),
  expanded_grammar=dict(declarations=len(declared),nr_operator_structures=len({tuple(sorted(t.operator for t in m.terms)) for m in nr}),
    nr_structure_hashes=len({m.structure_hash for m in nr}),operators=sorted({t.operator for m in nr for t in m.terms})),
  llm_calls=0,note='Records map actual run/attempt IDs to files; 141 records are not independent physical validations. Test/generation/resume/fixed-template toys separately counted.')
(out/'historical_entity_audit.json').write_text(json.dumps(summary,indent=2)+'\n')
print({k:v for k,v in summary.items() if k not in ('totals','fit_to_artifact','historical_baseline_tests')})

"""Audit immutable evidence from the local screen/refinement campaigns."""
from pathlib import Path
import json, math
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
def verify(base,expected_rounds,point_budget):
 r=ROOT/base/'run';summary=json.loads((r/'summary.json').read_text());contract=json.loads((r/'contract.json').read_text())
 assert summary['status']=='completed',summary['status']
 assert summary['rounds_completed']==expected_rounds
 memory=json.loads((r/f'memory/round_{expected_rounds}.json').read_text())['memory']
 assert len(memory)==expected_rounds
 counters=summary['counters'];assert counters['real_api_calls']==0 and counters['mock_calls']==0
 assert counters['assistant_calls']==expected_rounds
 assert counters['reserved']['de']==expected_rounds*point_budget
 assert counters['unresolved']==0
 outcomes=Counter();rows=[];feedback_errors=[]
 for row in memory:
  outcomes.update(row.get('outcome_counts',{}))
  assert row.get('evaluations',0)==point_budget
  b=row.get('best')
  if not b:continue
  assert b['status']=='scored'
  assert b['unitarity_summary']['status']=='passed_tested_hard_gate'
  assert abs(b['reward']-(b['q']-contract['config']['complexity_weight']*b['complexity']['score']))<1e-8
  full=json.loads((r/b['fit_feedback_ref']['path']).read_text())['value']
  assert full['global_pvalue'] is None and full['inference_tier']=='approximate_recast'
  f=b['fit_feedback_summary'];assert abs(f['q_bins']+f['q_aux']-b['q'])<1e-7
  feedback_errors.append(f['reconstruction_error'])
  rows.append(dict(round=row['round'],id=row['candidate_id'],family=row['family'],q=b['q'],reward=b['reward'],mass_GeV=b['card']['mass_GeV'],delta_keV=b['card']['delta_keV'],signal_count=b['selected_signal_count'],scale=b['amplitude_scale'],structure_id=row.get('search_audit',{}).get('structure_id')))
 point_counts=Counter()
 for path in (r/'work/de').glob('*.json'):
  artifact=json.loads(path.read_text());assert artifact['status']=='returned',path
  v=artifact['value'];point_counts[v['status']]+=1
  if v['status']=='scored':
   assert math.isfinite(v['q']) and math.isfinite(v['reward'])
   assert abs(v['reward']-(v['q']-contract['config']['complexity_weight']*v['complexity']['score']))<1e-8
   assert v['unitarity_summary']['status']=='passed_tested_hard_gate'
   assert v['global_pvalue'] is None and v['inference_tier']=='approximate_recast'
  else:
   assert v['q'] is None and v['reward'] is None
 assert point_counts==outcomes,(point_counts,outcomes)
 parallel=[json.loads(x) for x in (r/'parallel_execution.jsonl').read_text().splitlines()]
 pids=sorted({p for x in parallel for p in x.get('worker_pids',[])})
 return dict(status='passed',point_artifacts_checked=sum(point_counts.values()),point_status_counts=dict(point_counts),contract=contract,counts=counters,outcomes=dict(outcomes),rows=rows,distinct_structures=len({x['structure_id'] for x in rows}),worker_pids=pids,largest_feedback_reconstruction_error=max(feedback_errors,default=0),batches=len(parallel),batch_seconds=sum(x['seconds'] for x in parallel))
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('--rounds',type=int,required=True);p.add_argument('--points',type=int,required=True);a=p.parse_args()
 result=verify(a.base,a.rounds,a.points);target=ROOT/a.base/'evidence_audit.json';target.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='contract'},indent=2))

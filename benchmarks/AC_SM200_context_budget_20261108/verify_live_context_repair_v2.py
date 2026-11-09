"""Read-only proof that actual C47 and C48 crossed the former context failure."""
import argparse,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
folder=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--initial-only',action='store_true')
args=parser.parse_args()
remote='''import contextlib,io,json,sqlite3,sys
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
initial_only=INITIAL_ONLY
T=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
R=T/'project_context_budget2';B=T/'context_budget_campaign2';P=T/'proposal_skip_campaign2'
sys.path[:0]=[str(R/'src'),str(R)]
from dm_discovery.schemas import digest
from dm_discovery.joint_context import unpack_diagnostics,encoded
from cluster.context_presentation import unpack,pack,wire as presentation_bytes,SCOREBOARD_POLICY
from cluster.ac_sm200_20261103 import config,guarded_context,CONTEXT_POLICY
from dm_discovery import joint_search as js
from dm_discovery.three_spin_policy import inventory
ready=json.loads((B/'continuation_prepared.json').read_text())
assert ready['status']=='passed' and not (B/'STOP_AC.json').exists()
prepared=json.loads((R/'logs/ac_sm200_preparation.json').read_text())
inv=inventory(R/prepared['checks']/'matching',ready['source_hash'])

def verify_checkpoint_context(arm,r,actual):
 source=P/f'run_{arm}';cfg=config(arm)
 history=[json.loads(p.read_text()) for p in sorted((source/'rounds').glob('*.json'))]
 contract=json.loads((source/'contract.json').read_text())
 with closing(sqlite3.connect('file:'+str(source/'checkpoints.sqlite')+'?mode=ro',uri=True,check_same_thread=False)) as conn:
  saver=js.SqliteSaver(conn,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
  app=js.build_graph(R,cfg,source,[],None,None,None).compile(checkpointer=saver)
  state=app.get_state(dict(configurable={'thread_id':'joint_'+arm}))
 memory=state.values['memory']
 assert state.next==('context',) and state.values['round']==r
 assert digest(memory)==digest(history) and memory==history
 counts=ready['arms'][arm]['boundary']['counts']
 points=js.read_points(history,source,{}) if arm=='C' else []
 diagnostics=js.latest_feedback(history,source,cfg.search_metric) if arm=='C' else None
 def build(rows):
  with contextlib.redirect_stdout(io.StringIO()):
   value=guarded_context(R,B,arm)(cfg,r,inv,rows,source,contract['experiment'])
  if arm=='C':
   from dm_discovery.joint_context import bounded_context
   value=bounded_context(value,rows,points,diagnostics,cfg,dict(
    provider_used=counts['provider'],provider_limit=cfg.api_budget,
    points_used=counts.get('de',0)+counts.get('point',0),points_limit=cfg.point_budget))
  return value
 recorded=build(history);checkpoint=build(memory)
 assert digest(recorded)==ready['arms'][arm]['actual_history_preflight']['context_hash']
 assert digest(checkpoint)==digest(actual), (arm,'actual context differs from original checkpoint reconstruction')
 views=[unpack(recorded),unpack(checkpoint)];sizes=[]
 for view in views:
  structure=view['agent_structure'];selection=structure.get('scoreboard_selection')
  if selection is None:sizes.append(None);continue
  rows=structure['scoreboard']
  assert all(selection[k]==v for k,v in SCOREBOARD_POLICY.items())
  size=len(presentation_bytes(pack({'agent_structure':{'scoreboard':rows}})))
  assert selection['encoded_view_bytes']==size<=SCOREBOARD_POLICY['max_bytes']
  assert len(rows)==selection['retained_rows']<=SCOREBOARD_POLICY['max_rows']
  assert selection['retained_hash']==digest(rows)
  assert selection['retained_rounds']==[row['round'] for row in rows]
  assert selection['original_rows']-selection['retained_rows']==selection['omitted_rows']
  sizes.append(size)
  # This derived transport-size annotation is checked above, never ignored.
  # All remaining values, including every retained row and selection receipt,
  # must match; JSON/SQLite dictionary key order alone may change table size.
  selection.pop('encoded_view_bytes')
 assert digest(views[0])==digest(views[1]), (arm,'decoded preflight content changed')
 return dict(recorded_preflight_context_hash=digest(recorded),
  original_checkpoint_context_hash=digest(checkpoint),actual_context_hash=digest(actual),
  exact_checkpoint_context_match=True,decoded_content_matches_preflight=True,
  decoded_content_hash_excluding_verified_byte_count=digest(views[0]),
  preflight_and_actual_encoded_hash_equal=digest(recorded)==digest(actual),
  independently_verified_scoreboard_bytes=dict(json_preflight=sizes[0],checkpoint=sizes[1]))

results={}
for arm,n,r in (('A',93,94),('C',46,47)):
 out=B/f'run_{arm}';parent=P/f'run_{arm}'
 assert not (B/f'STOP_CONTEXT_{arm}.json').exists()
 contract=json.loads((out/'contract.json').read_text());prior=json.loads((parent/'contract.json').read_text())
 assert contract['source_hash']==prior['source_hash']==ready['source_hash']
 assert contract['config']==prior['config']==config(arm).model_dump(mode='json')
 assert contract['experiment']==prior['experiment']
 assert contract['protocol']['context_policy']==CONTEXT_POLICY
 for i in range(1,n+1):
  rel=f'rounds/{i:04d}.json'
  assert (out/rel).read_bytes()==(parent/rel).read_bytes()
 ctx=json.loads((out/'contexts'/f'{r:04d}.json').read_text())
 request=json.loads((out/'provider_transport'/f'{r:04d}.request.json').read_text())
 assert request['context_hash']==digest(ctx)
 assert request['schema_hash']==digest(request['response_schema'])
 comparison=verify_checkpoint_context(arm,r,ctx)
 wire=request['context'];assert request['wire_hash']==digest(wire)
 unpack(wire);size=len(encoded(wire));assert size<=300000
 results[arm]={'first_new_round':r,'original_rounds_preserved':n,'context_comparison':comparison,
  'wire_bytes':size,'wire_hash':digest(wire),'scoreboard_selection':(wire.get('agent_structure') or {}).get('scoreboard_selection'),
  'request_model':request['model'],'experiment_unchanged':True,'config_and_budget_unchanged':True}
 if arm=='C':
  diagnostics=unpack_diagnostics(wire['fit_diagnostics'])
  assert digest(diagnostics)==ready['arms'][arm]['actual_history_preflight']['complete_diagnostic_hash']
  assert ctx['memory_selection']['total_points']==40000
  results[arm].update(complete_diagnostic_bins=sum(len(s['expected']) for s in diagnostics['samples']),
   complete_diagnostic_hash=digest(diagnostics),actual_input_point_records=40000)
  if not initial_only:
   closed=json.loads((out/'rounds/0047.json').read_text())
   following=json.loads((out/'contexts/0048.json').read_text())
   next_request=json.loads((out/'provider_transport/0048.request.json').read_text())
   assert next_request['context_hash']==digest(following)
   assert next_request['wire_hash']==digest(next_request['context'])
   unpack(next_request['context']);next_bytes=len(encoded(next_request['context']));assert next_bytes<=300000
   results[arm].update(closed_round=47,round_47_evaluations=closed.get('evaluations'),round_47_outcomes=closed.get('outcome_counts'),
    round_47_validation_error=closed.get('validation_error'),next_round_request=48,next_wire_bytes=next_bytes,
    next_context_point_records=following['memory_selection']['total_points'])
print(json.dumps({'status':'passed','at_utc':datetime.now(timezone.utc).isoformat(),'project':str(R),'base':str(B),
 'scope':'first_resumed_requests_only' if initial_only else 'C47_closed_and_C48_requested',
 'source_hash':ready['source_hash'],'evaluator_version':contract['evaluator_version'],
 'dataset_hash':contract['experiment']['dataset_hash'],'inference_tier':contract['experiment']['inference_tier'],
 'global_pvalue':None,'verification_real_api_calls':0,'arms':results},indent=2))
'''
remote=remote.replace('INITIAL_ONLY',repr(args.initial_only))
script="set -euo pipefail\nmodule load python/3.13.5-dz6t\n/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103/project_context_budget2/.venv-cluster/bin/python - <<'VERIFY_PY'\n"+remote+"\nVERIFY_PY\n"
p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu','bash -l -s'],input=script,text=True,capture_output=True)
if p.returncode:print(p.stderr);raise SystemExit(p.returncode)
result=json.loads(p.stdout);stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
name=('initial_context_requests_verified_' if args.initial_only else 'live_context_repair_verified_')+stamp+'.json'
with (folder/name).open('x') as f:f.write(p.stdout)
print(name);print(p.stdout)

"""One invocation, one SSH read; no recurring schedule or background process."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess
folder=Path(__file__).resolve().parent
p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu','python3 -B -'],input=(folder/'read_unitarity_skip_status_20261105.py').read_text(),text=True,capture_output=True)
if p.returncode:
 print(p.stderr);raise SystemExit(p.returncode)
previous=sorted(folder.glob('unitarity_skip1_status_*.json'),key=lambda p:p.stat().st_mtime)
old=json.loads(previous[-1].read_text()) if previous else {}
x=json.loads(p.stdout);name='unitarity_skip1_status_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json'
with (folder/name).open('x') as f:f.write(p.stdout)
print('snapshot',name,x['at_utc']);print(x['queue']['stdout'])
v=x.get('validation') or {};print('validation',{k:v.get(k) for k in ('status','tests','passed','failed','skipped')})
print('phase_progress',json.dumps(x.get('phase_progress')))
print('test_failures',json.dumps(x.get('test_failures')))
print('cpu_stats',(x.get('cpu_stats') or {}).get('stdout'))
for n,v in x.get('validation_progress',{}).items():
 if v!=old.get('validation_progress',{}).get(n):print(n,v['bytes'],v['tail'][-550:])
for n,v in x.get('logs',{}).items():
 if n.endswith('.err') and v['bytes']:print(n,v['tail'])
 if n.endswith('.out') and v!=old.get('logs',{}).get(n):print(n,v['bytes'],v['tail'][-450:])
print('controls',json.dumps(x.get('checks')), 'related_tests',json.dumps(x.get('related_tests')))
if x.get('stop'):print('STOP',json.dumps(x['stop']))
for a,v in x['arms'].items():
 brief={k:v.get(k) for k in ('migration','closed_rounds','closed_batches','reserved','completed','partial_journal_tail','best_q','best_reward')}
 provider=dict(v.get('latest_provider') or {})
 selection=provider.get('point_selection')
 if selection:
  provider['point_selection']={k:selection.get(k) for k in ('parameter_point_policy','received_rows','unique_rows','retained_rows','baseline_exploration_points','uniform_refill_points','fabricated_agent_points')}
 brief['latest_provider']=provider
 closed=v.get('latest_closed') or {}
 brief['latest_closed']={k:closed.get(k) for k in ('round','evaluations','outcome_counts','validation_error','provider_failure')}
 print(a,json.dumps(brief))
if x.get('continuation'):
 v=x['continuation'];print('continuation',{k:v.get(k) for k in ('status','source_hash','prepared_at_utc','version','actual_provider_calls')})

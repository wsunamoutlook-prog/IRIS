"""One read-only snapshot; no standing monitor, submission or API call."""
import json,subprocess
from datetime import datetime,timezone
from pathlib import Path
folder=Path(__file__).resolve().parent
p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu','python3 -B -'],input=(folder/'read_context_budget_status_v2.py').read_text(),text=True,capture_output=True)
if p.returncode:
 print(p.stderr);raise SystemExit(p.returncode)
x=json.loads(p.stdout)
prior=sorted(folder.glob('context_budget_v2_status_*.json'))
old=json.loads(prior[-1].read_text()) if prior else {}
name='context_budget_v2_status_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json'
with (folder/name).open('x') as f:f.write(p.stdout)
print('snapshot',name,x['at_utc'])
print(x['queue']['stdout']);print((x.get('accounting') or {}).get('stdout',''))
print('regression',x.get('related_tests'));print('shared_stop',x.get('stop'))
for a,v in x['arms'].items():
 brief={k:v.get(k) for k in ('migration','local_context_stop','closed_rounds','closed_batches','closed_point_attempts','reserved','completed','partial_journal_tail','best_q','best_reward')}
 ctx=v.get('latest_context') or {};brief['latest_context']={k:ctx.get(k) for k in ('round','bytes','presentation_version')}
 provider=v.get('latest_provider') or {};brief['latest_provider']={k:provider.get(k) for k in ('round','completed','format_error','provider_failure','response_received')}
 closed=v.get('latest_closed') or {}
 brief['latest_closed']={k:closed.get(k) for k in ('round','evaluations','outcome_counts','validation_error','provider_failure')}
 choice=closed.get('sm_choice') or {}
 brief['latest_closed']['sm_choice']={k:choice.get(k) for k in ('kind','scenario')}
 for label in ('best_q','best_reward'):
  if brief.get(label):brief[label]={k:brief[label].get(k) for k in ('round','q','reward','background_scenario','sm_kind')}
 print(a,json.dumps(brief))
for k,v in x.get('logs',{}).items():
 if v['bytes'] and v!=old.get('logs',{}).get(k) and not (k.startswith('check_') and len(x.get('jobs',[]))>1):print(k,v['bytes'],v['tail'][-1100:])
print('search_cpu',(x.get('search_cpu_stats') or {}).get('stdout'))
print('preparation_cpu',(x.get('cpu_stats') or {}).get('stdout'))

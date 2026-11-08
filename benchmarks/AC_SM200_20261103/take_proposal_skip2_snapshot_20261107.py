"""One invocation, one SSH read; no recurring schedule or background process."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess
folder=Path(__file__).resolve().parent
p=subprocess.run(['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=12','wsun47@ssh.ccv.brown.edu','python3 -B -'],input=(folder/'read_proposal_skip2_status_20261107.py').read_text(),text=True,capture_output=True)
if p.returncode:
 print(p.stderr);raise SystemExit(p.returncode)
previous=sorted(folder.glob('proposal_skip2_status_*.json'),key=lambda p:p.stat().st_mtime)
old=json.loads(previous[-1].read_text()) if previous else {}
x=json.loads(p.stdout);name='proposal_skip2_status_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json'
with (folder/name).open('x') as f:f.write(p.stdout)
print('snapshot',name,x['at_utc']);print(x['queue']['stdout'])
if x.get('validation')!=old.get('validation'):
 v=x.get('validation') or {};print('validation',{k:v.get(k) for k in ('status','tests','passed','failed','skipped')})
for key in ('physics_validation_origin','phase_progress','test_failures'):
 if x.get(key)!=old.get(key):print(key,json.dumps(x.get(key)))
print('cpu_stats',(x.get('cpu_stats') or {}).get('stdout'))
for n,v in x.get('validation_progress',{}).items():
 if v!=old.get('validation_progress',{}).get(n):print(n,v['bytes'],v['tail'][-550:])
for n,v in x.get('logs',{}).items():
 if n.endswith('.err') and v['bytes'] and v!=old.get('logs',{}).get(n):print(n,v['tail'])
 if n.endswith('.out') and v!=old.get('logs',{}).get(n):print(n,v['bytes'],v['tail'][-450:])
print('search_cpu_stats',(x.get('search_cpu_stats') or {}).get('stdout'))
if old.get('at_utc'):
 elapsed=(datetime.fromisoformat(x['at_utc'])-datetime.fromisoformat(old['at_utc'])).total_seconds()
 def cpu_seconds(snapshot):
  result={}
  for line in ((snapshot.get('search_cpu_stats') or {}).get('stdout') or '').splitlines()[1:]:
   fields=line.split('|')
   if len(fields)<2 or ':' not in fields[1]:continue
   value=fields[1];days=0
   if '-' in value:day,value=value.split('-',1);days=int(day)
   parts=[float(v) for v in value.split(':')]
   if len(parts)==3:result[fields[0]]=days*86400+parts[0]*3600+parts[1]*60+parts[2]
  return result
 before_cpu=cpu_seconds(old);after_cpu=cpu_seconds(x)
 if elapsed>0:
  for job,seconds in after_cpu.items():
   if job in before_cpu and seconds>=before_cpu[job]:
    print('interval_cpu',json.dumps(dict(job=job,window_seconds=round(elapsed,1),
     cpu_seconds=round(seconds-before_cpu[job],1),allocated_cpus=8,
     average_allocation_utilization_pct=round(100*(seconds-before_cpu[job])/(8*elapsed),1))))
  for arm,current in x['arms'].items():
   previous=old.get('arms',{}).get(arm,{})
   if 'completed' in current and 'completed' in previous:
    points=lambda v:sum(v['completed'].get(k,0) for k in ('de','point'))
    print('interval_progress',json.dumps(dict(arm=arm,window_seconds=round(elapsed,1),
     completed_points=points(current)-points(previous),
     closed_rounds=current['closed_rounds']-previous['closed_rounds'])))
if x.get('checks')!=old.get('checks') or x.get('related_tests')!=old.get('related_tests'):
 print('controls',json.dumps(x.get('checks')), 'related_tests',json.dumps(x.get('related_tests')))
if x.get('stop'):print('STOP',json.dumps(x['stop']))
for a,v in x['arms'].items():
 brief={k:v.get(k) for k in ('migration','closed_rounds','closed_batches','closed_point_attempts','category_coverage','reserved','completed','partial_journal_tail','best_q','best_reward')}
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

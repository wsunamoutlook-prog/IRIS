"""One-shot read-only snapshot; never submits, polls in a loop, or calls APIs."""
import json,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
T=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
B=T/'numerical_skip_campaign1';R=T/'project_numerical_skip1'
def read(p):return json.loads(p.read_text()) if p.exists() else None
def command(args):
 p=subprocess.run(args,text=True,capture_output=True)
 return dict(returncode=p.returncode,stdout=p.stdout.strip(),stderr=p.stderr.strip())
s=read(B/'submission.json');ids=[v['job_id'] for v in s['jobs'].values() if v.get('job_id')] if s else []
prep=s['jobs']['preparation']['job_id'] if s else None
x=dict(at_utc=datetime.now(timezone.utc).isoformat(),project=str(R),base=str(B),jobs=ids,
 queue=command(['squeue','-u','wsun47','-o','%i|%j|%T|%C|%M|%R']),
 accounting=command(['sacct','-X','-j',','.join(ids),'--format=JobID,State,ExitCode,Elapsed,AllocCPUS,TotalCPU','-P']) if ids else None,
 stop=read(B/'STOP_AC.json'),validation=read(R/'logs/validation_summary.json'),arms={},logs={})
for arm in ('A','C'):
 out=B/f'run_{arm}'
 if not out.exists():continue
 if not (out/'numerical_skip_continuation.json').exists():
  x['arms'][arm]=dict(migration='copy_or_verification_in_progress',budget_not_yet_read_from_target=True)
  continue
 journal=out/'work.jsonl';reserved={};completed={};partial=False
 if journal.exists():
  data=journal.read_bytes();partial=bool(data and not data.endswith(b'\n'))
  for line in data.splitlines()[:-1] if partial else data.splitlines():
   row=json.loads(line);key=(row['kind'],row['key'])
   (reserved if row['event']=='reserved' else completed)[key]=row
 rows=[read(p) for p in sorted((out/'rounds').glob('*.json'))]
 info=dict(closed_rounds=len(rows),closed_batches=sum(bool(r.get('points_ref')) for r in rows),
  reserved=dict(Counter(k[0] for k in reserved)),completed=dict(Counter(k[0] for k in completed)),
  partial_journal_tail=partial,pause=read(out/'boundary_pause.json'))
 providers=sorted([r for k,r in reserved.items() if k[0]=='provider'],key=lambda r:r['identity']['round'])
 if providers:
  r=providers[-1];wrapped=read(out/'work/provider'/(r['key']+'.json'));v=(wrapped or {}).get('value',{})
  info['latest_provider']=dict(round=r['identity']['round'],is_new_since_repair=r['identity']['round']>{'A':11,'C':7}[arm],completed=('provider',r['key']) in completed,
   wrapper_status=(wrapped or {}).get('status'),**{k:v.get(k) for k in ('transport_attempted','response_received','format_error','provider_failure','usage','point_selection')})
 info['latest_closed']={k:rows[-1].get(k) for k in ('round','evaluations','outcome_counts','validation_error','provider_failure','sm_choice')} if rows else None
 for label,metric in [('best_q','q'),('best_reward','reward')]:
  candidates=[(r['round'],r[label]) for r in rows if r.get(label)]
  if candidates:
   rr,best=max(candidates,key=lambda p:p[1][metric]);info[label]=dict(round=rr,**{k:best.get(k) for k in ('q','reward','q_bins','q_aux','inference_tier','evaluator_version','dataset_hash')})
 x['arms'][arm]=info
for p in sorted((B/'scheduler_logs').glob('*')):
 with p.open('rb') as f:
  f.seek(max(0,p.stat().st_size-1800));text=f.read().decode(errors='replace')
 x['logs'][p.name]=dict(bytes=p.stat().st_size,tail=text)
for name in ('ac_sm200_preparation.json',):
 v=read(R/'logs'/name)
 if v:x[name]={k:v.get(k) for k in ('status','source_hash','checks','base','real_provider_calls')}
v=read(B/'continuation_prepared.json')
if v:x['continuation']={k:v.get(k) for k in ('status','version','source_hash','actual_history_preflight')}
v=x.get('validation') or {}
if v.get('run_directory'):
 d=Path(v['run_directory']);x['validation_progress']={}
 for p in sorted(d.rglob('*')):
  if p.is_file() and p.suffix=='.log':
   with p.open('rb') as f:
    f.seek(max(0,p.stat().st_size-900));tail=f.read().decode(errors='replace')
   x['validation_progress'][p.relative_to(d).as_posix()]=dict(bytes=p.stat().st_size,tail=tail)
if v.get('run_directory'):
 d=Path(v['run_directory']);x['phase_progress']={p.parent.name:read(p) for p in d.rglob('progress.json')}
 x['test_failures']=[]
 for p in d.rglob('events.jsonl'):
  data=p.read_bytes();lines=data.splitlines()
  if data and not data.endswith(b'\n'):lines=lines[:-1]
  for line in lines:
   event=json.loads(line)
   if event.get('outcome') in ('failed','skipped'):x['test_failures'].append(dict(phase=p.parent.name,**event))
 x['cpu_stats']=command(['sstat','-j',prep+'.batch','--format=JobID,AveCPU,AveRSS,MaxRSS','-P'])
x['checks']={}
for name in ('matching','poles','fixed_forward','sm_profiles'):
 p=R/'benchmarks/AC_SM200_checks'/prep/name/'summary.json';v=read(p)
 if v:x['checks'][name]={k:v.get(k) for k in ('status','source_hash','failed')}
p=R/'logs/ac_sm200_related.xml'
if p.exists():
 try:
  e=ET.parse(p).getroot();suites=list(e) if e.tag=='testsuites' else [e]
  x['related_tests']={k:sum(int(s.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
 except ET.ParseError:x['related_tests']={'status':'file_not_yet_closed'}
print(json.dumps(x,indent=2))

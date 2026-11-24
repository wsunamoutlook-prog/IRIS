"""One-shot read-only snapshot; never submits, polls in a loop, or calls APIs."""
import json,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
T=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
B=T/'context_budget_campaign2';R=T/'project_context_budget2'
def read(p):return json.loads(p.read_text()) if p.exists() else None
def command(args):
 p=subprocess.run(args,text=True,capture_output=True)
 return dict(returncode=p.returncode,stdout=p.stdout.strip(),stderr=p.stderr.strip())
s=read(B/'submission.json');ids=[v['job_id'] for v in s['jobs'].values() if v.get('job_id')] if s else []
prep=s['jobs']['preparation']['job_id'] if s else None
x=dict(at_utc=datetime.now(timezone.utc).isoformat(),project=str(R),base=str(B),jobs=ids,
 job_by_arm={a:s['jobs'][a]['job_id'] for a in ('A','C')} if s else {},
 queue=command(['squeue','-u','wsun47','-o','%i|%j|%T|%C|%M|%R']),
 accounting=command(['sacct','-X','-j',','.join(ids),'--format=JobID,State,ExitCode,Elapsed,AllocCPUS,TotalCPU','-P']) if ids else None,
 stop=read(B/'STOP_AC.json'),validation=read(R/'logs/validation_summary.json'),arms={},logs={})
x['search_cpu_stats']=command(['sstat','-j',','.join(s['jobs'][a]['job_id']+'.batch' for a in ('A','C')),'--format=JobID,AveCPU,AveRSS,MaxRSS','-P']) if s and all(a in s['jobs'] for a in ('A','C')) else None
x['physics_validation_origin']=read(R/'logs/physics_validation_origin.json')
for arm in ('A','C'):
 out=B/f'run_{arm}'
 if not out.exists():continue
 if not (out/'context_budget_continuation.json').exists():
  checkpoint=out/'checkpoints.sqlite'
  copied_contract=out/'contract.before_context_budget.json'
  x['arms'][arm]=dict(migration='verifying_copied_results' if copied_contract.exists() else 'copy_in_progress',
   checkpoint_bytes=checkpoint.stat().st_size if checkpoint.exists() else None,
   budget_not_yet_read_from_target=True)
  continue
 journal=out/'work.jsonl';reserved={};completed={};partial=False
 if journal.exists():
  data=journal.read_bytes();partial=bool(data and not data.endswith(b'\n'))
  for line in data.splitlines()[:-1] if partial else data.splitlines():
   row=json.loads(line);key=(row['kind'],row['key'])
   (reserved if row['event']=='reserved' else completed)[key]=row
 rows=[read(p) for p in sorted((out/'rounds').glob('*.json'))]
 info=dict(local_context_stop=read(B/f'STOP_CONTEXT_{arm}.json'),closed_rounds=len(rows),closed_batches=sum(bool(r.get('points_ref')) for r in rows),
  closed_point_attempts=sum(r.get('evaluations') or 0 for r in rows),
  reserved=dict(Counter(k[0] for k in reserved)),completed=dict(Counter(k[0] for k in completed)),
  partial_journal_tail=partial,pause=read(out/'boundary_pause.json'))
 contract=read(out/'contract.json');experiment=contract['experiment']
 info['run_identity']=dict(source_hash=contract['source_hash'],evaluator_version=contract['evaluator_version'],
  dataset_hash=experiment['dataset_hash'],inference_tier=experiment['inference_tier'],global_pvalue=contract.get('global_pvalue'))
 providers=sorted([r for k,r in reserved.items() if k[0]=='provider'],key=lambda r:r['identity']['round'])
 if providers:
  r=providers[-1];wrapped=read(out/'work/provider'/(r['key']+'.json'));v=(wrapped or {}).get('value',{})
  context=read(out/'contexts'/f'{r["identity"]["round"]:04d}.json') or {}
  categories=context.get('agent_structure') or {}
  info['latest_context']=dict(round=r['identity']['round'],bytes=len(json.dumps(context,separators=(',',':')).encode()),presentation_version=(context.get('lossless_context_presentation') or {}).get('version'),memory_selection=context.get('memory_selection'))
  info['category_coverage']=dict(at_start_of_round=r['identity']['round'],
   completed_cells=categories.get('completed_cells'),total_cells=categories.get('total_cells'),
   phase=(context.get('policy') or {}).get('phase'),
   eligible_cells=[cell['id'] for cell in categories.get('eligible_cells',[])])
  info['latest_provider']=dict(round=r['identity']['round'],is_new_since_repair=r['identity']['round']>read(out/'context_budget_continuation.json')['boundary']['closed_rounds'],completed=('provider',r['key']) in completed,
   wrapper_status=(wrapped or {}).get('status'),**{k:v.get(k) for k in ('transport_attempted','response_received','format_error','provider_failure','usage','point_selection')})
 info['latest_closed']={k:rows[-1].get(k) for k in ('round','evaluations','outcome_counts','validation_error','provider_failure','sm_choice')} if rows else None
 for label,metric in [('best_q','q'),('best_reward','reward')]:
  candidates=[(r,r[label]) for r in rows if r.get(label)]
  if candidates:
   row,best=max(candidates,key=lambda p:p[1][metric]);choice=row.get('sm_choice') or {}
   info[label]=dict(round=row['round'],background_scenario=choice.get('scenario'),sm_kind=choice.get('kind'),
    **{k:best.get(k) for k in ('q','reward','q_bins','q_aux','inference_tier','evaluator_version','dataset_hash')})
 x['arms'][arm]=info
for p in sorted((B/'scheduler_logs').glob('*')):
 with p.open('rb') as f:
  f.seek(max(0,p.stat().st_size-1800));text=f.read().decode(errors='replace')
 x['logs'][p.name]=dict(bytes=p.stat().st_size,tail=text)
for name in ('ac_sm200_preparation.json',):
 v=read(R/'logs'/name)
 if v:x[name]={k:v.get(k) for k in ('status','source_hash','checks','base','real_provider_calls','evaluator_version','dataset_hash','inference_tier','global_pvalue')}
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
prepared_checks=(read(R/'logs/ac_sm200_preparation.json') or {}).get('checks')
for name in ('matching','poles','fixed_forward','sm_profiles'):
 p=(R/prepared_checks if prepared_checks else R/'benchmarks/AC_SM200_checks'/prep)/name/'summary.json';v=read(p)
 if v:x['checks'][name]={k:v.get(k) for k in ('status','source_hash','failed')}
p=R/'logs/ac_sm200_related.xml'
if p.exists():
 try:
  e=ET.parse(p).getroot();suites=list(e) if e.tag=='testsuites' else [e]
  x['related_tests']={k:sum(int(s.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
 except ET.ParseError:x['related_tests']={'status':'file_not_yet_closed'}
print(json.dumps(x,indent=2))

"""Read-only C250 snapshot. Never submits, authenticates to a provider, or edits runs."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess

TOP=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
PROJECT=TOP/'project_context_budget2'
BASE=TOP/'context_budget_campaign_C250_20261117'
PARENT=TOP/'context_budget_campaign2'
EVIDENCE=PARENT/'maintenance/c250_known_history_20261117'


def read(path):
    return json.loads(path.read_text()) if path.exists() else None


def command(args):
    p=subprocess.run(args,text=True,capture_output=True,timeout=30,env={**os.environ,'TZ':'UTC'})
    return dict(returncode=p.returncode,stdout=p.stdout.strip(),stderr=p.stderr.strip())


def tail(path,limit=1800):
    if not path.exists():return None
    size=path.stat().st_size
    with path.open('rb') as f:f.seek(max(0,size-limit));raw=f.read()
    return dict(bytes=size,tail=raw.decode('utf8','replace'))


def scan_journal(path):
    reserved={};completed=set();counts=Counter();done=Counter();per_round=defaultdict(Counter)
    units=Counter();latest_provider=None;round_index=0;duplicates=0;unpaired=0;partial=False;lines=0
    with path.open('rb') as f:
        for raw in f:
            if not raw.endswith(b'\n'):partial=True;break
            row=json.loads(raw);lines+=1;kind=row['kind'];key=(kind,row['key'])
            if row['event']=='reserved':
                if key in reserved:duplicates+=1
                if kind=='provider':
                    round_index=row['identity']['round'];latest_provider=row
                reserved[key]=round_index;counts[kind]+=1;units[kind]+=row['units']
                per_round[round_index][kind+'_reserved']+=1
            elif row['event']=='completed':
                if key in completed:duplicates+=1
                if key not in reserved:unpaired+=1
                completed.add(key);done[kind]+=1
                per_round[reserved.get(key,-1)][kind+'_completed']+=1
            else:raise ValueError('Unexpected journal event')
    unresolved=Counter(kind for kind,key in reserved if (kind,key) not in completed)
    return dict(lines=lines,partial_tail=partial,reserved=dict(counts),completed=dict(done),units=dict(units),
        unresolved=dict(unresolved),duplicate_events=duplicates,unpaired_completions=unpaired,
        current_round=round_index,current_round_counts=dict(per_round[round_index])),latest_provider,completed


def main():
    submission=read(BASE/'submission.json')
    job=str(submission['jobs']['C']['job_id']) if submission else None
    if job is not None and not job.isdecimal():raise ValueError('Invalid child job ID')
    result=dict(at_utc=datetime.now(timezone.utc).isoformat(),read_only=True,project=str(PROJECT),base=str(BASE),
        job_by_arm=dict(A='8654293',C=job),submission=submission,preparation=read(EVIDENCE/'preparation_passed.json'),
        queue=command(['squeue','-u','wsun47','-o','%i|%j|%T|%C|%M|%l|%R']),
        stop=read(BASE/'STOP_AC.json'),context_stop=read(BASE/'STOP_CONTEXT_C.json'))
    result['accounting']=command(['sacct','-j',','.join(['8654293','9232566']+([job] if job else [])),
        '-P','--format=JobID,State,ExitCode,Start,End,ElapsedRaw,AllocCPUS,TotalCPU'])
    result['search_cpu_stats']=command(['sstat','-j',job+'.batch','-P','--format=JobID,NTasks,AveCPU,AveRSS,MaxRSS']) if job else None
    if job:
        raw=command(['scontrol','show','job','-o',job]);result['allocation']=dict(returncode=raw['returncode'],stderr=raw['stderr'])
        fields=dict(part.split('=',1) for part in raw['stdout'].split() if '=' in part)
        result['allocation'].update({k:fields.get(k) for k in ('JobId','JobState','StartTime','EndTime','TimeLimit','NumCPUs','NodeList')})
    a=read(PARENT/'run_A/summary.json') or {}
    result['A']=dict(job_id='8654293',status=a.get('status'),rounds=a.get('rounds_completed'),
        points=a.get('point_evaluations'),stop_reason=a.get('stop_reason'),live_utilization=None)
    out=BASE/'run_C'
    if not (out/'c250_migration.json').exists():
        result['C']=dict(phase='preparing_history_copy_or_verification',migration_complete=False,new_search_submitted=bool(job))
    else:
        contract=read(out/'contract.json');history=[read(p) for p in sorted((out/'rounds').glob('*.json'))]
        ledger,provider,completed=scan_journal(out/'work.jsonl')
        info=dict(migration_complete=True,closed_rounds=len(history),closed_batches=sum(bool(r.get('points_ref')) for r in history),
            closed_point_attempts=sum(r.get('evaluations') or 0 for r in history),ledger=ledger,
            completed_parameter_attempts=ledger['completed'].get('point',0)+ledger['completed'].get('de',0),
            reserved_parameter_attempts=ledger['reserved'].get('point',0)+ledger['reserved'].get('de',0),
            pause=read(out/'boundary_pause.json'),summary=read(out/'summary.json'),
            identity={k:contract.get(k) for k in ('source_hash','evaluator_version','global_pvalue')},
            budgets={k:contract['config'][k] for k in ('rounds','api_budget','point_budget','workers')})
        info['identity'].update({k:contract['experiment'].get(k) for k in ('dataset_hash','inference_tier')})
        if provider:
            r=provider['identity']['round'];wrapped=read(out/'work/provider'/(provider['key']+'.json')) or {};v=wrapped.get('value') or {}
            info['latest_provider']=dict(round=r,completed=('provider',provider['key']) in completed,
                wrapper_status=wrapped.get('status'),**{k:v.get(k) for k in ('transport_attempted','response_received','provider_failure','format_error','usage')})
        for label,metric in (('best_q','q'),('best_reward','reward')):
            candidates=[r for r in history if r.get(label)]
            if candidates:
                row=max(candidates,key=lambda r:r[label][metric]);point=row[label]
                info[label]=dict(round=row['round'],**{k:point.get(k) for k in ('q','reward','evaluator_version','dataset_hash','inference_tier')})
        info['latest_closed']={k:history[-1].get(k) for k in ('round','evaluations','provider_failure','validation_error','outcome_counts')}
        # Report only context metadata, never its archived request contents.
        contexts=sorted((out/'contexts').glob('*.json'))
        if contexts:
            latest=contexts[-1];ctx=read(latest)
            info['latest_context']=dict(round=int(latest.stem),bytes=latest.stat().st_size,
                feedback_version=ctx.get('feedback_version'),memory_hash=ctx.get('memory_hash'))
        result['C']=info
    result['logs']={}
    if job:
        for suffix in ('out','err'):result['logs']['C_'+job+'.'+suffix]=tail(BASE/('C_'+job+'.'+suffix))
    else:
        for suffix in ('out','err'):result['logs']['prepare_9232566.'+suffix]=tail(EVIDENCE/('prepare_9232566.'+suffix))
    result['snapshot_finished_utc']=datetime.now(timezone.utc).isoformat()
    print(json.dumps(result))


if __name__=='__main__':main()

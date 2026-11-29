"""Read the receipt-bound C311 stage and most recent actual work, without a run lock."""
from datetime import datetime, timezone
import inspect
import json
from pathlib import Path
import subprocess


def remote(expect):
    from datetime import datetime, timezone
    import hashlib, json, os, re, subprocess
    from pathlib import Path
    top=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
    campaign=top/'context_budget_campaign_Astra_C311_20261126'
    stage=campaign/'maintenance/continuation'
    out=campaign/'run_C'
    def load(p): return json.loads(p.read_bytes())
    receipt=load(campaign/'submission.json')
    if receipt!=expect or receipt['target']!=str(out):
        raise ValueError('Local owner does not match remote child receipt')
    job=receipt['job_id']
    def slurm(*args):
        return subprocess.run(list(args),capture_output=True,text=True,timeout=30,check=True,
                              env=dict(os.environ,TZ='UTC')).stdout.splitlines()
    def tail(path,n):
        if not path.is_file():return []
        with path.open('rb') as f:
            f.seek(max(0,os.fstat(f.fileno()).st_size-n))
            return f.read().decode(errors='replace').splitlines()
    def last_event(path):
        for line in reversed(tail(path,49152)):
            try: row=json.loads(line)
            except (TypeError,ValueError):continue
            if isinstance(row,dict) and 'event' in row:
                return {k:row[k] for k in ('event','round','rounds','points','verified','logged_utc','status',
                        'job','files_checked','all_journal_records_checked') if k in row}
    markers=[str(p.relative_to(campaign)) for p in [campaign/'STOP_AC.json',campaign/'STOP_CONTEXT_C.json',
             out/'STOP_AFTER_ROUND',out/'boundary_pause.json',out/'STOP',out/'STOP.json'] if p.exists()]
    result=dict(observed_utc=datetime.now(timezone.utc).isoformat(),job_id=job,model=receipt['model'],slurm_timezone='UTC',
                slurm=slurm('sacct','-nP','-j',job,'--format=JobIDRaw,State,ExitCode,Elapsed,TotalCPU,Start,End,Timelimit,AllocCPUS'),
                queue=[v for v in slurm('squeue','-h','-u',str(os.getuid()),'-o','%i|%T|%r|%l|%L|%e') if v.startswith(job+'|')],
                latest_event=last_event(stage/(job+'.out')),stop_or_pause=markers,
                stderr_bytes=(stage/(job+'.err')).stat().st_size if (stage/(job+'.err')).exists() else None,
                completed_checks={}, child_directory_created=out.is_dir())
    for line in tail(stage/(job+'.out'),262144):
        if line.startswith('{') and 'files_checked' in line:
            try: value=json.loads(line)
            except ValueError: continue
            if value.get('status')=='passed' and value.get('real_api_calls')==0:
                result['base_files_verified']=value.get('files_checked')
        match=re.search(r'\[\s*(\d+)%\]',line)
        if match:
            result['regression_progress_percent']=int(match.group(1))
    for name,path in [('regressions',stage/'regressions.json'),('offline_parent',stage/'parent_C262_context.json'),
            ('preparation',out/'astra_c311_preparation.json'),('live_context',stage/'verified_live_C262_input.json')]:
        if path.is_file():
            v=load(path)
            result['completed_checks'][name]=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                **{k:v[k] for k in ('tests','failed','skipped','round','archive_rounds','archived_files','verified_dm_rows',
                                     'verified_point_memory_rows','input_bytes','bins','context_hash') if k in v})
    # Copied parent artifacts exist during preparation. Only child round numbers count as new work.
    for name,pattern in [('last_new_round','rounds/*.json'),('last_new_context','contexts/*.json'),
            ('last_new_request','provider_transport/*.request.json'),('last_new_response','provider_transport/*.receipt.json')]:
        ns=[int(p.name[:4]) for p in out.glob(pattern) if p.name[:4].isdigit() and int(p.name[:4])>=262]
        result[name]=max(ns,default=None)
    if (out/'summary.json').exists():
        summary=load(out/'summary.json')
        result['terminal']={k:summary.get(k) for k in ('status','stop_reason','rounds_completed','point_evaluations',
                                                     'unresolved_work','best_q','best_reward')}
    if result['last_new_context']:
        for line in reversed(tail(out/'work.jsonl',32768)):
            try:v=json.loads(line)
            except ValueError:continue
            if not isinstance(v,dict):continue
            result['latest_journal_event']={k:v.get(k) for k in ('event','kind','hash')}
            break
    return result


if __name__=='__main__':
    here=Path(__file__).resolve().parent
    expect=json.loads((here/'submission.json').read_bytes())
    script=inspect.getsource(remote)+'\nimport json\nprint(json.dumps(remote('+repr(expect)+')))\n'
    args=['ssh','-S','/tmp/aimplitude-wsun47-ccv.sock','-o','BatchMode=yes','-o','ConnectTimeout=15',
          'wsun47@ssh.ccv.brown.edu','python3 -']
    data=subprocess.run(args,input=script,text=True,stdout=subprocess.PIPE,check=True,timeout=100)
    info=json.loads(data.stdout)
    stamp=datetime.fromisoformat(info['observed_utc']).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    with (here/('snapshot_'+stamp+'.json')).open('x') as f:json.dump(info,f,indent=2);f.write('\n')
    print(json.dumps(info))

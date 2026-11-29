"""Observe the C461 dependency, its verification gates, and any later live owner."""
from datetime import datetime, timezone
import inspect
import json
from pathlib import Path
from register_extension import ssh
from control461 import load, save


def observe(expect):
    import hashlib,json,os,re,subprocess
    from pathlib import Path
    from datetime import datetime,timezone
    top=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
    campaign=top/'context_budget_campaign_Astra_C461_20261127'
    stage=campaign/'maintenance/extension'
    parent=top/'context_budget_campaign_Astra_C311_20261126'
    def read(p):return json.loads(p.read_bytes())
    def recent(path):
        if not path.is_file():return [],None
        with path.open('rb') as f:
            f.seek(max(0,path.stat().st_size-65536))
            lines=f.read().decode(errors='replace').splitlines()
        event=None
        for line in reversed(lines):
            if line.startswith('{'):
                try:v=json.loads(line)
                except ValueError:continue
                if isinstance(v,dict) and 'event' in v:
                    event={k:v[k] for k in ('event','round','verified','logged_utc','status') if k in v};break
        return lines,event
    def command(*args):return subprocess.check_output(list(args),text=True,timeout=40,env=dict(os.environ,TZ='UTC')).splitlines()
    if read(stage/'registered.json')!=expect:raise ValueError('Local and remote C461 registrations differ')
    entries={k:read(stage/(k+'_submission.json')) for k in ('verify','prepare')}
    if (campaign/'submission.json').is_file():entries['live']=read(campaign/'submission.json')
    parent_owner=read(parent/'submission.json')
    registered_jobs=dict(parent=expect['parent_job'],verify=expect['verification_job'],prepare=expect['preparation_job'])
    if (parent_owner['job_id']!=registered_jobs['parent'] or
            any(r['job_id']!=registered_jobs[k] or r['paid_search'] for k,r in entries.items() if k!='live')):
        raise ValueError('Observed job ownership differs')
    if 'live' in entries:
        owner=entries['live']
        if (owner['role']!='live' or not owner['paid_search'] or owner['afterok']!=[registered_jobs['prepare']]
                or owner['target']!=str(campaign/'run_C') or owner['manifest_sha256']!=expect['manifest_sha256']):
            raise ValueError('Unmatched live C461 submission')
        registered_jobs['live']=owner['job_id']
    ids=set(registered_jobs.values())
    q=command('squeue','-h','-u',str(os.getuid()),'-o','%i|%j|%T|%r|%E')
    ledger_files={k:p for k,p in [('regressions',stage/'cluster_regressions.json'),('C311_boundary',stage/'C311_boundary.json'),
        ('offline_input',stage/'parent_C312_context.json'),('preparation',campaign/'run_C/astra_c461_preparation.json'),
        ('live_input',stage/'verified_live_C312_input.json')] if p.is_file()}
    snap=dict(observed_utc=datetime.now(timezone.utc).isoformat(),jobs=registered_jobs,
        queue=[row for row in q if row.split('|')[0] in ids],
        accounting=command('sacct','-nP','-j',','.join(sorted(ids)),'--format=JobIDRaw,State,ExitCode,Elapsed,AllocCPUS,Start,Timelimit'),
        checks={},logs={},last_new_round={},last_request={},parent_queue_check={})
    # Match the running C311 driver's scheduler guard against the full job description.
    queued={row.split('|',1)[0] for row in q}
    for role in ('verify','prepare'):
        jid=registered_jobs[role]
        if jid in queued:
            desc=' '.join(command('scontrol','show','job','-o',jid))
            old_name='AImplitude-C-SM200'
            conflict=(any(r.startswith(jid+'|'+old_name) for r in q)
                      or str(top/'context_budget_campaign_Astra_20261123') in desc or parent.name in desc)
            snap['parent_queue_check'][role]=dict(job_id=jid,conflicts_with_C311=conflict)
    for role,job in registered_jobs.items():
        base=parent/'maintenance/continuation' if role=='parent' else stage
        err=base/(job+'.err')
        lines,event=recent(base/(job+'.out'))
        snap['logs'][role]=dict(event=event,stderr_bytes=err.stat().st_size if err.is_file() else None)
        for line in lines:
            if 'files_checked' in line and line.startswith('{'):
                try:snap['logs'][role]['base_files_checked']=json.loads(line)['files_checked']
                except (KeyError,ValueError):pass
            match=re.search(r'\[\s*(\d+)%\]',line)
            if match:snap['logs'][role]['tests_percent']=int(match.group(1))
    for k,p in ledger_files.items():
        v=read(p)
        snap['checks'][k]=dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
            **{s:v[s] for s in ('tests','failed','skipped','case_list_sha256','job_id','round','verified_point_memory_rows',
                                   'copied_files','archive_rounds','effective_cumulative_points') if s in v})
    for k,root,first in [('parent',parent/'run_C',262),('extension',campaign/'run_C',312)]:
        for field,pattern in [('last_new_round','rounds/*.json'),('last_request','provider_transport/*.request.json')]:
            ns=[int(p.name[:4]) for p in root.glob(pattern) if p.name[:4].isdigit() and int(p.name[:4])>=first]
            snap[field][k]=max(ns,default=None)
    regressions=ledger_files.get('regressions')
    return dict(snapshot=snap,receipts=entries,cluster_regressions=read(regressions) if regressions else None)


if __name__=='__main__':
    here=Path(__file__).resolve().parent
    revision=here/'receipt_fix_v2'
    if (revision/'registered.json').is_file():
        import os,sys
        os.execv(sys.executable,[sys.executable,str(revision/'observe_extension.py')])
    expected=load(here/'registered.json')
    data=json.loads(ssh(inspect.getsource(observe)+'\nimport json\nprint(json.dumps(observe('+repr(expected)+')))\n',120))
    for role,receipt in data['receipts'].items():
        path=here/('submission.json' if role=='live' else role+'_submission.json')
        if not path.exists():save(path,receipt)
        elif load(path)!=receipt:raise ValueError('Conflicting local '+role+' receipt')
    snap=data['snapshot']
    if data['cluster_regressions'] is not None:
        from control461 import sha
        path=here/'cluster_regressions.json'
        if not path.exists():save(path,data['cluster_regressions'])
        if sha(path)!=snap['checks']['regressions']['sha256']:raise ValueError('Cluster regression receipt hash differs')
    stamp=datetime.fromisoformat(snap['observed_utc']).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    save(here/('snapshot_'+stamp+'.json'),snap)
    print(json.dumps(snap))

"""Read-only review of the completed migration before a unique live submission.

Compare authorization JSON semantically across reserialization; compare the
original evidence file byte-for-byte against the preparation certificate.
No request bodies or credentials are retrieved.
"""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REMOTE = r'''
import hashlib,json,os,subprocess
from pathlib import Path
from datetime import datetime,timezone
top=Path('/oscar/scratch/wsun47/aimplitude_ac_sm200_sonnet55_20261103')
e=top/'context_budget_campaign2/maintenance/c250_known_history_20261117'
t=top/'context_budget_campaign_C250_20261117/run_C';p=top/'context_budget_campaign2/run_C'
def load(path):return json.loads(path.read_text())
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 return h.hexdigest()
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
c=load(e/'preparation_passed.json');r=load(t/'c250_migration.json');claim=load(p/'memory_continuation_claim.json')
a=load(t/'continuation_authorization.json');original_auth=load(e/'authorization.json')
contract=load(t/'contract.json');old=load(t/'parent_contract.json')
checks={
 'migration_receipt_sha':sha(t/'c250_migration.json')==c['receipt_sha256'],
 'context_passed':r['actual_context']==c['actual_context'] and c['actual_context']['status']=='passed' and c['actual_context']['next_round']==198,
 'offline_context_only':c['actual_context']['real_api_calls']==0 and c['actual_context']['physical_scores']==0,
 'unique_claim':claim==dict(version=r['version'],target=str(t),receipt_hash=digest(r)),
 'original_authorization_bytes':sha(e/'authorization.json')==c['authorization_sha256'],
 'child_authorization_semantics':a==original_auth and digest(a)==r['authorization_hash'],
 'contracts':digest(contract)==r['new_contract_hash'] and digest(old)==r['old_contract_hash'],
 'history_and_budget':r['boundary']['closed_rounds']==197 and r['boundary']['verified_points']==167000 and r['proposal_cap_new']==250 and r['point_cap_unchanged']==200000,
 'complete_accounting':r['boundary']['result_verification']['all_journal_records_checked']==976394 and r['boundary']['result_verification']['unresolved']==0,
 'preserved_unknown':r['unknown_flag_preserved'] and not r['failed_calls_refunded'] and r['abandoned_round']==197,
 'original_records':r['original_rows_unchanged'] and r['physics_cache_preserved'],
 'no_live_submit':not (e/'live_submission_started.json').exists() and not (t.parent/'submission.json').exists(),
 'no_child_stop':not any((t/n).exists() for n in ['STOP','STOP.json','STOP_AFTER_ROUND','boundary_pause.json']) and not any((t.parent/n).exists() for n in ['STOP_AC.json','STOP_CONTEXT_C.json']),
 'preflight_archived':r['archived'].get('provider_preflight.json')=='parent_provider_preflight.json' and not (t/'provider_preflight.json').exists(),
 'checkpoint_backup_present':all((t/'parent_checkpoint_files'/n).exists() for n in r['boundary']['checkpoint_files_sha256']),
 'eight_cpus':contract['config']['workers']==8,
 'science_source':contract['source_hash']=='d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3',
 'science_evaluator':contract['evaluator_version']=='deterministic-evaluator-0.30.1',
 'science_dataset':contract['experiment']['dataset_hash']=='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e',
 'science_inference':contract['experiment']['inference_tier']=='approximate_recast' and contract.get('global_pvalue') is None,
}
q=subprocess.check_output(['squeue','-h','-u','wsun47','-o','%i|%j|%T'],text=True)
acct=subprocess.check_output(['sacct','-j','9232566','-Pn','--format=JobID,State,ExitCode,Start,End,AllocCPUS,TotalCPU'],text=True,env={**os.environ,'TZ':'UTC'})
checks['queue_empty']=not q.strip();checks['preparation_completed']='9232566|COMPLETED|0:0|' in acct
print(json.dumps(dict(at_utc=datetime.now(timezone.utc).isoformat(),checks=checks,all_passed=all(checks.values()),
 preparation_sha256=sha(e/'preparation_passed.json'),migration_sha256=sha(t/'c250_migration.json'),claim=claim,
 actual_context=r['actual_context'],copied_files=len(r['copied_sha256']),archived=r['archived'],boundary_counts=r['boundary']['counts'],
 config={k:contract['config'][k] for k in ['arm','rounds','api_budget','point_budget','workers']},
 authorization_original_sha256=sha(e/'authorization.json'),authorization_child_sha256=sha(t/'continuation_authorization.json'),
 authorization_semantic_hash=digest(a),squeue=q,sacct=acct,read_only=True)))
'''


def main():
    result = subprocess.run(
        ['ssh', '-S', '/tmp/aimplitude-wsun47-ccv.sock', '-o', 'BatchMode=yes',
         '-o', 'ConnectTimeout=12', 'wsun47@ssh.ccv.brown.edu', 'python3 -B -'],
        input=REMOTE, text=True, capture_output=True, timeout=120,
    )
    record = dict(returncode=result.returncode, stderr=result.stderr,
                  result=json.loads(result.stdout) if not result.returncode else result.stdout)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path = HERE / ('prepared_audit_' + stamp + '.json')
    with path.open('x') as f:
        json.dump(record, f, indent=2)
    print(path)
    print(json.dumps(record, indent=2))
    if result.returncode or not record['result']['all_passed']:
        raise SystemExit('Preparation review failed; inspect preserved evidence')


if __name__ == '__main__':
    main()

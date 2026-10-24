"""Bounded real-Claude paired ablation, separate from old OpenAI campaigns."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
os.environ['LANGSMITH_TRACING']='false'
os.environ['LANGCHAIN_TRACING_V2']='false'
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import signal
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_agent import IncompleteWork
from dm_discovery.contact_claude import ClaudeContactProvider,ProposalJournal,load_private_key,MODEL
from dm_discovery.contact_search import (ARMS,DATA,BG,VERSION,config,load_inventory,
    make_context,materialize,mock_response,response_schema,save)
from dm_discovery.contact_adapter import PairedContactEvaluator
from dm_discovery.unified_agent import optimize,compact,failure_memory
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.parallel_de import ParallelDEPool
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import run_lock,write_json
from dm_discovery.schemas import digest
from dm_discovery.unified_schema import UnifiedCandidate
from dm_discovery.f_grammar import FCandidate
from dm_discovery.unified_evaluator import ProfileUnresolved

ROOT=Path(__file__).resolve().parents[1]
STOP=False


def request_stop(*_):
    global STOP
    STOP=True


def proposal_counts(journal,live):
    c=journal.counters()
    c['reserved_requests']=c['reserved_api_calls']
    c['mock_calls']=0 if live else c['reserved_requests']
    if not live:
        c['reserved_api_calls']=0
        c['received_api_responses']=0
        c['max_api_calls']=0
    return c


def run_config(mock=False):
    return config('expanded',mock=mock).model_copy(update=dict(analysis_id='contact_claude_paired_20261023',
        max_rounds=40,max_de_calls=20000,max_physics_calls=20010,max_profile_calls=140010,
        max_total_reserved_evaluations=700050000))


def point_bests(ledger,index):
    keys={r['key'] for r in ledger.rows if r['kind']=='de' and r['event']=='reserved' and r['identity']['round']==index}
    scored=[]
    for row in ledger.rows:
        if row['kind']!='de' or row['event']!='completed' or row['key'] not in keys:continue
        wrapped=json.loads(ledger.result_path('de',row['key']).read_text())
        if wrapped['status']=='returned' and wrapped['value'].get('status')=='scored':scored.append(wrapped['value'])
    def kept(row):
        return dict(compact(row),**{k:row[k] for k in ('inference_tier','global_pvalue','dataset_hash','source_hash','evaluator_version') if k in row})
    return dict(best_q=kept(max(scored,key=lambda r:r['q'])) if scored else None,
                best_reward=kept(max(scored,key=lambda r:r['reward'])) if scored else None)


def execute_round(context,response,cfg,ledger,evaluator,pool,index):
    row=dict(round=context['round'],arm=context['policy']['arm'],family='fermion',branch=context['policy']['branch'],
        uniform=context['policy']['uniform'],candidate_id=f'{context["policy"]["arm"]}_{context["round"]:02d}',
        best=None,best_q=None,best_reward=None,evaluations=0,outcome_counts={})
    if response.get('provider_failure'):
        return dict(row,status='provider_failed',provider_failure=response['provider_failure'])
    try:item,proposal=materialize(response['text'],context)
    except (ValueError,KeyError,TypeError,NotImplementedError) as exc:
        return dict(row,status='proposal_invalid',validation_error=str(exc)[:1500])
    row['selected']=[s.model_dump(mode='json') for s in proposal.selected]
    if item is None:return dict(row,status='null_draw',reason='Uniform support all off; not redrawn')
    started=time.monotonic()
    result=optimize(item,cfg,ledger,evaluator,index,parallel=pool)
    bests=point_bests(ledger,index)
    return dict(row,**{k:v for k,v in result.items() if k not in row},
        status='completed_candidate',best=result['best'],best_q=bests['best_q'],best_reward=bests['best_reward'],
        evaluations=result['evaluations'],outcome_counts=result['outcome_counts'],seconds=time.monotonic()-started)


def check_winner(out,arm,best,cfg):
    """Fresh ledger and nuisance starts; no new proposal or parameter search."""
    target=out/'winner_checks'/arm;target.mkdir(parents=True,exist_ok=True)
    path=target/'summary.json'
    if path.exists():return json.loads(path.read_text())
    ledger=WorkLedger(target,cfg);ev=PairedContactEvaluator(ROOT,cfg,ledger)
    card=FCandidate.model_validate(best['card'])
    item=UnifiedCandidate(id=arm+'_winner',family='fermion',amplitude_json=card.model_dump_json(),
        rationale='Current-run winner replay with independent nuisance starts; no DE or historical seeds')
    r=ev.evaluate(item,card);save(target/'replay.json',r)
    report=dict(status='unresolved',source_q=best['q'],replay_q=r.get('q'),q_tolerance=1e-5,
        inference_tier='approximate_recast',global_pvalue=None,api_calls=0)
    if r.get('status')=='scored':
        ev.load_forward();tensor,_,_=ev.forwards['fermion'](card);engine=ev.exp.make(tensor,cfg.background)
        upper=r['normalization_cap']['profile_upper'];engine.upper[engine.index['signal_strength']]=upper
        engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,upper=upper,normalization=item.normalization))
        try:
            null=ev.profile(engine,{'signal_strength':0.},None,'fresh_null')
            signal_fit=ev.profile(engine,None,None,'fresh_signal')
            save(target/'null.json',null);save(target/'signal.json',signal_fit)
            q=2*(null['evaluation']['nll']-signal_fit['evaluation']['nll'])
            report.update(independent_start_q=q,status='passed' if max(abs(q-best['q']),abs(r['q']-best['q']))<=1e-5 else 'profile_start_dependence_unresolved')
        except ProfileUnresolved as exc:report.update(reason=str(exc),diagnostics=exc.diagnostics)
    else:report.update(reason=r.get('reason'),failure=r.get('failure'))
    report['counters']=ledger.counters();save(path,report);return report


def run(out,inventory_path,*,live=False,credential=None,through_round=20,resume=False):
    if not 1<=through_round<=20:raise ValueError('At most 20 rounds per arm')
    source=source_fingerprint(ROOT);cfg=run_config(mock=not live)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=source:raise ValueError('Current source must pass full validation before any scan/API call')
    inventory=load_inventory(inventory_path,source)
    protocol=dict(version=VERSION,source_hash=source,evaluator_version=EVALUATOR_VERSION,
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        inventory_hash=digest(inventory),model=MODEL if live else None,provider_mode='claude_live' if live else 'offline_mock',
        config=cfg.model_dump(mode='json'),dataset_hash=DATA,background_hash=BG,
        inference_tier='approximate_recast',global_pvalue=None,prehistory_used=False,
        max_proposals=40,max_per_arm=20,exploration='rounds 1,5,9,13,17: independent uniform support switches, no null redraw',
        scope='Local d<=8, real Dirac only; t-linear for zero-momentum tensors; no new pole/cut search in this ablation',
        comparison='Equal upper budgets and coordinate bounds, different structural priors/dimensions; not a causal proof of superiority')
    if not resume:out.mkdir(parents=True,exist_ok=False)
    elif not out.is_dir():raise ValueError('Resume directory missing')
    with run_lock(out):
        save(out/'protocol.json',protocol);save(out/'matching_inventory.json',inventory)
        if not (out/'validation_summary.json').exists():save(out/'validation_summary.json',validation)
        elif json.loads((out/'validation_summary.json').read_text())['source_hash']!=source:
            raise RuntimeError('Saved validation belongs to different source')
        ledger=WorkLedger(out,cfg);evaluator=PairedContactEvaluator(ROOT,cfg,ledger)
        if evaluator.contract['dataset_hash']!=DATA or evaluator.contract['background_hash']!=BG:raise ValueError('Frozen data/background mismatch')
        save(out/'experiment.json',evaluator.contract)
        if live:
            if credential is None:raise ValueError('Explicit authorized credential file required')
            provider=ClaudeContactProvider(key=load_private_key(credential),allow_live=True)
            save(out/'provider_preflight.json',provider.preflight())
        else:provider=None
        journal=ProposalJournal(out/('claude_requests' if live else 'mock_requests'),limit=40)
        memory={arm:[] for arm in ARMS}
        progress=dict(status='running',completed_by_arm={a:0 for a in ARMS},best_q_by_arm={a:None for a in ARMS},
            proposal_counters=proposal_counts(journal,live),physics_counters=ledger.counters(),
            provider_mode=protocol['provider_mode'],global_pvalue=None)
        with ParallelDEPool(ROOT,cfg,ledger,evaluator) as pool:
            for r in range(1,through_round+1):
                for arm_idx,arm in enumerate(ARMS):
                    label=f'{arm}_{r:02d}';path=out/'rounds'/(label+'.json')
                    if path.exists():
                        row=json.loads(path.read_text())
                        receipt=json.loads((out/'receipts'/(label+'.json')).read_text())
                        if digest(row)!=receipt['round_hash']:raise RuntimeError('Changed completed round')
                    else:
                        if STOP:break
                        if source_fingerprint(ROOT)!=source:raise RuntimeError('Source changed during run')
                        ledger.assert_unchanged()
                        context=make_context(arm,r,inventory,memory[arm],out,evaluator.contract)
                        save(out/'contexts'/(label+'.json'),context)
                        identity=dict(label=label,context_hash=digest(context),protocol_hash=digest(protocol))
                        reply=journal.request(identity,lambda:provider.propose(context,response_schema()) if live else mock_response(context))
                        row=execute_round(context,reply,cfg,ledger,evaluator,pool,(r-1)*2+arm_idx+1)
                        save(path,row);save(out/'receipts'/(label+'.json'),dict(round_hash=digest(row),request=digest(identity)))
                    memory[arm].append(row)
                    progress=dict(status='running',completed_by_arm={a:len(memory[a]) for a in ARMS},
                        best_q_by_arm={a:max((v['best_q']['q'] for v in memory[a] if v.get('best_q')),default=None) for a in ARMS},
                        proposal_counters=proposal_counts(journal,live),physics_counters=ledger.counters(),
                        provider_mode=protocol['provider_mode'],global_pvalue=None)
                    write_json(out/'progress.json',progress)
                    print(json.dumps(dict(arm=arm,round=r,status=row['status'],evaluations=row['evaluations'],q=(row.get('best_q') or {}).get('q'),
                        reward=(row.get('best_reward') or {}).get('reward'),outcomes=row['outcome_counts'])),flush=True)
                    # Authentication/rate/transport faults should not burn all
                    # remaining calls. Bad scientific candidates do continue.
                    if row.get('provider_failure'):request_stop()
                if STOP:break
        state='completed' if all(len(memory[a])==20 for a in ARMS) else 'paused_at_boundary'
        summary=dict(progress,status=state,best_by_arm={a:max((v['best_q'] for v in memory[a] if v.get('best_q')),key=lambda b:b['q'],default=None) for a in ARMS},
            source_hash=source,inference_tier='approximate_recast',data_hash=DATA,background_hash=BG)
        if state=='completed' and live:
            summary['winner_checks']={arm:check_winner(out,arm,best,cfg) if best else None for arm,best in summary['best_by_arm'].items()}
        write_json(out/'progress.json',summary)
        if state=='completed':save(out/'summary.json',summary)
        return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--inventory',type=Path,required=True);p.add_argument('--allow-live-api',action='store_true')
    p.add_argument('--credential-file',type=Path);p.add_argument('--through-round',type=int,default=20)
    p.add_argument('--resume',action='store_true');args=p.parse_args()
    signal.signal(signal.SIGUSR1,request_stop);signal.signal(signal.SIGTERM,request_stop)
    summary=run(args.output.resolve(),args.inventory.resolve(),live=args.allow_live_api,credential=args.credential_file,
        through_round=args.through_round,resume=args.resume)
    print(json.dumps({k:summary[k] for k in ('status','completed_by_arm','best_q_by_arm','proposal_counters')}),flush=True)


if __name__=='__main__':main()

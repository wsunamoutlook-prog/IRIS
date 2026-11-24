"""Resume the pre-request C241 context boundary on the existing Astra checkpoint."""
from contextlib import closing, contextmanager
from pathlib import Path
import json
import os
import shutil
import signal
import sqlite3
import sys

import diagnostic_columns as columns
import warm_start as warm
from dm_discovery import joint_context
from dm_discovery.storage import run_lock, write_json
from dm_discovery.schemas import digest


m, js = warm.migration, warm.js
FAILED_JOB = '9519664'
TRACE_SHA = 'ce9498a2607d87de63b31d8b76a31f702fc349d959d446e90a083e92eb118af2'
NEXT = 241


def claim_boundary(out, stage):
    campaign = out.parent
    original = campaign/'maintenance/run'
    submission = m.load(campaign/'submission.json')
    preparation = m.load(out/'astra_preparation.json')
    auth = m.load(original/'authorization.json')
    contract = m.load(out/'contract.json')
    parent = Path(preparation['parent'])
    manifest = m.load(original/'manifest.json')
    if (submission['job_id'] != FAILED_JOB or submission['jobs']['C']['job_id'] != FAILED_JOB
            or submission['target'] != str(out) or submission['model'] != warm.MODEL
            or parent != campaign.parent/auth['parent'] or out != campaign.parent/auth['target']
            or submission['files_sha256'] != manifest
            or any(m.sha(original/n) != h for n,h in manifest.items())
            or m.sha(original/(FAILED_JOB+'.err')) != TRACE_SHA
            or m.sha(original/'manifest.json') != contract['protocol']['stage_manifest_sha256']
            or preparation['status'] != 'prepared' or preparation['target'] != str(out)
            or preparation['authorization'] != auth or preparation['child_contract_hash'] != digest(contract)
            or m.load(parent/m.CLAIM) != dict(version=warm.VERSION,target=str(out),receipt_hash=digest(preparation))):
        raise ValueError('Astra submission, failure evidence, ownership or original release differs')
    for file,key in [('contract.json','parent_contract_sha256'),('summary.json','parent_summary_sha256'),
                     ('continuation_authorization.json','prior_authorization_sha256'),('rounds/0231.json','last_round_sha256')]:
        if m.sha(parent/file) != auth[key]:
            raise ValueError('Changed original Astra parent '+file)
    old_auth = m.load(parent/'continuation_authorization.json')
    cfg = warm.continuation_config(m.load(parent/'contract.json'),auth)
    if (contract['config'] != cfg.model_dump(mode='json')
            or contract['source_hash'] != auth['source_hash'] or contract['evaluator_version'] != auth['evaluator_version']
            or contract['experiment']['dataset_hash'] != auth['dataset_hash']
            or contract['experiment']['inference_tier'] != auth['inference_tier'] or contract['global_pvalue'] is not None):
        raise ValueError('Astra scientific identity or configuration changed')
    for p in (out/'STOP',out/'STOP.json',out/'STOP_AFTER_ROUND',out/'boundary_pause.json',
              campaign/'STOP_AC.json',campaign/'STOP_CONTEXT_C.json',out/'summary.json',
              stage/'pre_provider_passed.json'):
        if p.exists():
            raise ValueError('Inspect existing marker or previous recovery: '+str(p))
    accounting = m.scheduler_check(out, 'C')
    if FAILED_JOB+'.batch|FAILED|1:0' not in accounting['accounting'].splitlines():
        raise ValueError('The original failed batch is not terminal')
    return contract, cfg, old_auth, preparation, accounting


def preserve_checkpoint(root, out, stage, cfg, ledger, history):
    # Normal resume is the first writer after our inspection. Keep an independent boundary copy.
    before = m.checkpoint_files(out)
    archive = stage/'checkpoint_before_C241'
    archive.mkdir()
    for name,sha in before.items():
        shutil.copyfile(out/name,archive/name)
        if m.sha(archive/name) != sha:
            raise ValueError('Checkpoint archive differs: '+name)
    if m.checkpoint_files(out) != before:
        raise ValueError('Checkpoint changed during its locked backup')
    with closing(sqlite3.connect((archive/'checkpoints.sqlite').as_uri()+'?mode=ro',uri=True,check_same_thread=False)) as db:
        saver = js.SqliteSaver(db,serde=js.JsonPlusSerializer(allowed_msgpack_modules=[]))
        graph = js.build_graph(root,cfg,out,[],ledger,None,None).compile(checkpointer=saver)
        state = graph.get_state({'configurable':{'thread_id':'joint_C'}})
        if (state.next != ('context',) or state.values.get('round') != NEXT
                or state.values.get('memory') != history or state.values.get('provider_failure') or state.values.get('error')):
            raise ValueError('SQLite is not at the C241 pre-provider context with the complete history')
    return before


def verify_ledger(root, out, stage, cfg, ledger, old_auth, prep):
    history = m.rows_in(out)
    if (len(history) != NEXT-1 or digest(history[:231]) != prep['parent_history_hash']
            or ledger._counts['provider'] != 240 or ledger._counts['de']+ledger._counts['point'] != 203002
            or warm.original.fault(history[-1],out) or ledger.rows[-1]['event'] != 'completed'):
        raise ValueError('Unexpected C240 history or charged boundary')
    warm.check_providers(ledger,history,old_auth)
    for directory in ('contexts','rounds','provider_transport','points'):
        if any(int(p.name[:4]) >= NEXT for p in (out/directory).glob('[0-9][0-9][0-9][0-9].*')):
            raise ValueError('Found an unclosed or future '+directory+' artifact')
    providers = {v['identity']['round']:v for v in ledger.reserved.values() if v['kind']=='provider'}
    for n in range(232,NEXT):
        prefix=out/'provider_transport'/f'{n:04d}'
        req,wire,receipt=(m.load(prefix.with_suffix('.'+s+'.json')) for s in ('request','wire','receipt'))
        wrapped=m.load(ledger.result_path('provider',providers[n]['key']))['value']
        if (req['round'] != n or req['model'] != warm.MODEL or receipt['model'] != warm.MODEL
                or req['context_hash'] != digest(m.load(out/'contexts'/f'{n:04d}.json'))
                or providers[n]['identity']['context'] != req['context_hash'] or digest(req['context']) != req['wire_hash']
                or any(receipt[k] != req[k] for k in ('round','context_hash','wire_hash','request_hash','schema_hash'))
                or not wire['response_id'] or not (wire['response_id']==receipt['response_id']==wrapped['response_id'])
                or wire['model'] != warm.MODEL or receipt['expanded_hash'] != digest(wrapped['text'])):
            raise ValueError('Astra paid response or context mismatch at '+str(n))
    cut=(Path(prep['parent'])/'work.jsonl').stat().st_size
    with (out/'work.jsonl').open('rb') as f:
        f.seek(max(0,cut-131072))
        if json.loads(f.read(cut-f.tell()).splitlines()[-1])['hash'] != prep['parent_journal_tail']:
            raise ValueError('Inherited journal anchor changed')
    return dict(history_hash=digest(history),counts=dict(ledger._counts),journal_tail=ledger.rows[-1]['hash'],
                journal_rows=len(ledger.rows),ledger_verification=ledger.verification_report,
                checkpoint_files=preserve_checkpoint(root,out,stage,cfg,ledger,history))


def verify_wire(ctx, history, diagnostics, cfg):
    if (ctx['round'] != NEXT or len(history) != NEXT-1 or ctx['memory_selection']['original_history_hash'] != digest(history)
            or not ctx['memory_selection']['diagnostic_complete'] or not ctx['parameter_memory']):
        raise ValueError('Incomplete C241 context or history')
    amp=warm.migration.fixture_revisit(warm.agent_structure.mock_proposal(ctx),ctx,history,cfg)
    native=warm.sm_competition.envelope_schema(warm.c_agent_transport.wire_schema(ctx))
    fixture=warm.sm_sonnet_transport.encode(warm.sm_competition.wrap(ctx,warm.named_base_from_vector(warm.encode_proposal(amp))),native)
    captured=[]
    def transport(payload,_key,_timeout):
        captured.append(payload)
        return dict(id='offline_C241',model=warm.MODEL,status='completed',usage=dict(input_tokens=0,output_tokens=0,total_tokens=0),
                    output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(fixture))])])
    offline=warm.AstraProvider('offline-C241-only',transport=transport,lookup=lambda _:dict(id=warm.MODEL))
    reply=offline.propose(ctx,warm.sm_competition.envelope_schema(warm.agent_structure.response_schema()))
    if reply.get('provider_failure') or reply.get('format_error') or len(captured)!=1:
        raise ValueError('C241 offline Astra proposal failed: '+str(reply.get('format_error')))
    _, restored=warm.sm_competition.unwrap(json.loads(reply['text']),ctx)
    if restored!=amp or len(restored['points'])!=750:
        raise ValueError('Changed C241 fixture proposal on the actual wire')
    native_proposal,selection=warm.agent_structure.resolve(restored,ctx,cfg,{r['structure_id'] for r in history if r.get('points_ref')})
    js.validate_proposal(native_proposal,selection,cfg,{r['structure_id'] for r in history if r.get('points_ref')})
    wire=json.loads(captured[0]['input'])
    decoded=columns.unpack(wire['fit_diagnostics'])
    if joint_context.encoded(decoded)!=joint_context.encoded(diagnostics):
        raise ValueError('The actual wire did not reproduce every original diagnostic bin')
    return dict(round=NEXT,context_hash=digest(ctx),wire_hash=digest(wire),original_diagnostics_hash=digest(diagnostics),
                original_history_hash=digest(history),input_bytes=len(captured[0]['input'].encode()),
                input_with_instructions_bytes=len((captured[0]['instructions']+captured[0]['input']).encode()),
                bins=sum(len(s['expected']) for s in decoded['samples']),selected_history_points=len(ctx['parameter_memory']),
                verified_dm_rows=len(restored['points']),offline_paid_requests=0,offline_physical_scores=0)


@contextmanager
def recovery_gates(root,out,stage,cfg,old_auth,prep,accounting):
    new_ledger,build = js.JointLedger,joint_context.bounded_context
    boundary={}
    def checked_ledger(path,runtime):
        ledger=new_ledger(path,runtime)
        boundary.update(verify_ledger(root,out,stage,cfg,ledger,old_auth,prep))
        warm.report('astra_C240_boundary_verified',round=NEXT-1,counts=boundary['counts'])
        return ledger
    def checked_context(base,history,points,diagnostics,config,budget_status=None):
        ctx=build(base,history,points,diagnostics,config,budget_status)
        if ctx['round']==NEXT:
            if not boundary or len(points)!=203000 or budget_status['points_used']!=203002 or budget_status['provider_used']!=240:
                raise ValueError('C241 memory or budget differs from the verified boundary')
            proof=verify_wire(ctx,history,diagnostics,cfg)
            write_json(stage/'pre_provider_passed.json',dict(boundary=boundary,context=proof,scheduler=accounting,
                release_sha256=m.sha(stage/'manifest.json'),contract_sha256=m.sha(out/'contract.json')),exclusive=True)
            warm.report('astra_C241_pre_provider_passed',**proof)
        elif ctx['round']<NEXT or not (stage/'pre_provider_passed.json').exists():
            raise ValueError('Unexpected Astra recovery round')
        return ctx
    js.JointLedger,joint_context.bounded_context=checked_ledger,checked_context
    try:
        yield
    finally:
        js.JointLedger,joint_context.bounded_context=new_ledger,build


def main(root,stage):
    campaign=stage.parent.parent
    out=campaign/'run_C'
    auth=m.load(campaign/'maintenance/run/authorization.json')
    parent=root.parent/auth['parent']
    if out != root.parent/auth['target'] or stage.name!='recovery_c241':
        raise ValueError('Unexpected Astra recovery location')
    stop=[False]
    def pause(*_):
        stop[0]=True
    for sig in (signal.SIGUSR1,signal.SIGTERM):
        signal.signal(sig,pause)
    with run_lock(parent):
        with run_lock(out):
            contract,cfg,old_auth,prep,accounting=claim_boundary(out,stage)
        checks=root/m.load(root/'logs/ac_sm200_preparation.json')['checks']
        warm.migration.scientific_inputs(root,m.load(parent/'parent_contract.json'),checks/'matching',checks/'poles')
        provider=warm.AstraProvider(warm.application_key(),allow_live=True,audit_dir=out/'provider_transport')
        provider.preflight()
        try:
            with (warm.c250.policy_scope(old_auth,out),columns.presentation(),warm.feedback.feedback_session(),
                  recovery_gates(root,out,stage,cfg,old_auth,prep,accounting)):
                summary=js.run(root,cfg,out,provider=provider,inventory=checks/'matching',pole_certificate=checks/'poles',
                    physical=True,allow_live=True,resume=True,protocol=contract['protocol'],
                    context_factory=warm.feedback.context_factory(root,campaign,'C',stop))
        except (warm.original.APause,warm.original.CPause) as exc:
            last=m.rows_in(out)[-1]
            write_json(out/'boundary_pause.json',dict(status='paused',job=os.environ['SLURM_JOB_ID'],
                round=last['round'],reason=type(exc).__name__),exclusive=True)
            return 75
        last=m.rows_in(out)[-1]
        why=warm.original.fault(last,out)
        if why or summary['status']=='blocked':
            warm.original.mark_fault(campaign,'C',why or dict(kind='blocked_run'),last['round'])
            return 2
        warm.report('astra_driver_finished',status=summary['status'],rounds=summary['rounds_completed'],
                    points=summary['point_evaluations'],stop_reason=summary['stop_reason'])
        return 0 if summary['status']=='completed' else 75


if __name__=='__main__':
    raise SystemExit(main(*(Path(v).resolve() for v in sys.argv[1:])))

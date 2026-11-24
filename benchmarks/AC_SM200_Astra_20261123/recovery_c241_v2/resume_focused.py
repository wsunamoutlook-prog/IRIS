"""Opt in to focused Astra history at the verified, pre-request C241 boundary."""
from contextlib import contextmanager
from pathlib import Path
import os
import signal
import subprocess
import sys

import astra_provider
import focused_history
import resume_c241 as previous
from cluster.context_presentation import unpack
from dm_discovery import joint_context
from dm_discovery.schemas import digest
from dm_discovery.storage import run_lock, write_json

warm = previous.warm
LAST_RECOVERY = '9533834'
ERROR_SHA = '5d149cef85b511dd729446d6d9f43d951dabfd50b6629f49088c63e80608d462'


def verify_previous(stage):
    prior = stage.parent/'recovery_c241'
    receipt = warm.migration.load(prior/'submission.json')
    checks = subprocess.check_output(['sacct','-nP','-j',LAST_RECOVERY,'--format=JobIDRaw,State,ExitCode'],
                                     text=True,timeout=30).splitlines()
    if (receipt['job_id'] != LAST_RECOVERY or receipt['previous_job_id'] != previous.FAILED_JOB
            or warm.migration.sha(prior/(LAST_RECOVERY+'.err')) != ERROR_SHA
            or LAST_RECOVERY+'.batch|FAILED|1:0' not in checks
            or (prior/'pre_provider_passed.json').exists() or (stage/'focused_input_passed.json').exists()):
        raise ValueError('Prior pre-provider failure or present recovery proof differs')


def verify_focus(ctx, history, native_proof):
    wire, amplitude = warm.c_agent_transport.prepare(ctx)
    native_schema = warm.sm_competition.envelope_schema(amplitude)
    schema = astra_provider.sm_prompt_json.prompt_schema(warm.sm_sonnet_transport.wire_schema(native_schema))
    wire = astra_provider.sm_prompt_json.prompt_context(wire, schema)
    selection = ctx['sm_history_selection']
    restored = unpack(ctx)['sm_competition']['history']
    # The immutable native proof is from a full call through the Astra adapter, with an offline transport.
    if (digest(wire) != native_proof['wire_hash'] or wire.get('sm_history_selection') != selection
            or selection['archive_hash'] != digest(history) or selection['selected_rows_hash'] != digest(restored)
            or selection['archived_rounds'] != len(history)
            or selection['selected_rows'] + selection['omitted_rows'] != selection['original_rows']
            or selection['version'] != focused_history.VERSION or native_proof['verified_dm_rows'] != 750
            or native_proof['bins'] != 2869 or native_proof['selected_history_points'] < 2):
        raise ValueError('Focused wire lacks the archived history binding, full bins or comparative points')
    return dict(selection=selection, returned_points=native_proof['selected_history_points'],
                returned_measured_pairs=len(ctx['relationship_memory'])+len(ctx['combination_memory']),
                selected_point_reasons=ctx['memory_selection']['selected_point_reasons'],
                mandatory_bytes=ctx['memory_selection']['mandatory_bytes'], model_input_bytes=native_proof['input_bytes'],
                input_plus_instructions_bytes=native_proof['input_with_instructions_bytes'],
                full_bins=native_proof['bins'], verified_proposal_points=native_proof['verified_dm_rows'],
                context_hash=digest(ctx), wire_hash=digest(wire))


@contextmanager
def focused_inputs(stage):
    original = joint_context.bounded_context
    def bounded(base,history,points,diagnostics,cfg,budget_status=None):
        focused = focused_history.focus_context(base, history)
        ctx = original(focused,history,points,diagnostics,cfg,budget_status)
        if ctx['round'] == previous.NEXT:
            proof = warm.migration.load(stage/'pre_provider_passed.json')
            result = verify_focus(ctx,history,proof['context'])
            write_json(stage/'focused_input_passed.json',result,exclusive=True)
            warm.report('astra_focused_input_verified',round=ctx['round'],points=result['returned_points'],
                        pairs=result['returned_measured_pairs'],bins=result['full_bins'],model_bytes=result['model_input_bytes'])
        elif not (stage/'focused_input_passed.json').is_file():
            raise ValueError('Missing original C241 focused wire proof')
        return ctx
    joint_context.bounded_context = bounded
    try:
        yield
    finally:
        joint_context.bounded_context = original


def main(root, stage):
    campaign = stage.parent.parent
    out = campaign/'run_C'
    auth = warm.migration.load(campaign/'maintenance/run/authorization.json')
    parent = root.parent/auth['parent']
    if out != root.parent/auth['target'] or stage.name != 'recovery_c241_v2':
        raise ValueError('Unexpected focused recovery location')
    stop = [False]
    def pause(*_):
        stop[0] = True
    for sig in (signal.SIGUSR1,signal.SIGTERM):
        signal.signal(sig,pause)
    with run_lock(parent):
        with run_lock(out):
            verify_previous(stage)
            contract,cfg,old_auth,prep,accounting = previous.claim_boundary(out,stage)
        checks = root/warm.migration.load(root/'logs/ac_sm200_preparation.json')['checks']
        warm.migration.scientific_inputs(root,warm.migration.load(parent/'parent_contract.json'),
                                         checks/'matching',checks/'poles')
        provider = warm.AstraProvider(warm.application_key(),allow_live=True,audit_dir=out/'provider_transport')
        provider.preflight()
        try:
            with (warm.c250.policy_scope(old_auth,out),previous.columns.presentation(),warm.feedback.feedback_session(),
                  previous.recovery_gates(root,out,stage,cfg,old_auth,prep,accounting),focused_inputs(stage)):
                summary = warm.js.run(root,cfg,out,provider=provider,inventory=checks/'matching',pole_certificate=checks/'poles',
                                      physical=True,allow_live=True,resume=True,protocol=contract['protocol'],
                                      context_factory=warm.feedback.context_factory(root,campaign,'C',stop))
        except (warm.original.APause,warm.original.CPause) as exc:
            last = warm.migration.rows_in(out)[-1]
            write_json(out/'boundary_pause.json',dict(status='paused',job=os.environ['SLURM_JOB_ID'],
                       round=last['round'],reason=type(exc).__name__),exclusive=True)
            return 75
        last = warm.migration.rows_in(out)[-1]
        fault = warm.original.fault(last,out)
        if fault or summary['status']=='blocked':
            warm.original.mark_fault(campaign,'C',fault or dict(kind='blocked_run'),last['round'])
            return 2
        warm.report('astra_driver_finished',status=summary['status'],rounds=summary['rounds_completed'],
                    points=summary['point_evaluations'],stop_reason=summary['stop_reason'])
        return 0 if summary['status']=='completed' else 75


if __name__=='__main__':
    raise SystemExit(main(*(Path(v).resolve() for v in sys.argv[1:])))

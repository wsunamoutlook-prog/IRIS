"""Read-only readiness checks. Never construct a provider or send a request."""
import importlib.metadata
import json
import os
from pathlib import Path
from . import EVALUATOR_VERSION
from .search import source_fingerprint
from .unified_provider import grammar
from .unified_context import bounded_context,encode_context
from .unified_evaluator import UnifiedEvaluator
from .schemas import digest
from .fit_feedback import check_feedback_budget


def preflight(root,config):
    root=Path(root).resolve();checks=[];warnings=[];experiment=None
    def check(name,fn):
        try:
            value=fn();checks.append(dict(name=name,status='passed',details=value));return value
        except Exception as exc:
            # Only local checks run here; no transport errors or credentials.
            checks.append(dict(name=name,status='blocked',reason=str(exc)[:1500],error_type=type(exc).__name__))
    def validated():
        source=source_fingerprint(root)
        v=json.loads((root/'logs/validation_summary.json').read_text())
        if v['status']!='passed' or v['source_hash']!=source:
            raise ValueError('Run .venv/bin/python -m dm_discovery validate --config configs/validation.yaml for current source')
        return dict(source_hash=source,tests=v['passed'],evaluator_version=EVALUATOR_VERSION)
    check('current_source_validation',validated)
    check('dependencies',lambda:{n:importlib.metadata.version(n) for n in
        ('numpy','scipy','pydantic','langgraph','langgraph-checkpoint','langgraph-checkpoint-sqlite')})
    if config.de_workers>1:
        def parallel_resources():
            allocated=int(os.environ.get('SLURM_CPUS_PER_TASK',os.cpu_count() or 1))
            if config.de_workers>allocated:raise ValueError('DE workers exceed allocated CPUs')
            return dict(workers=config.de_workers,allocated_cpus=allocated,updating=config.de_updating,
                execution='whole DE points; single ledger/provider coordinator; no nested unitarity pool',
                timeout_seconds=config.de_worker_timeout_seconds)
        check('parallel_resources',parallel_resources)
    def assets():
        evaluator=UnifiedEvaluator(root,config,None);evaluator.load_forward()
        p=root/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json'
        warm=json.loads(p.read_text())['evaluation']['parameters']
        if not isinstance(warm,dict):raise ValueError('Invalid saved null-profile initial point')
        engine=evaluator.exp.make(evaluator.dummy,config.background)
        if set(warm)!=set(engine.names):raise ValueError('Saved null-profile names differ from frozen likelihood')
        return evaluator.contract
    experiment=check('frozen_inputs_and_forward_assets',assets)
    def context():
        ctx=dict(round=1,memory=[],memory_hash=digest([]),candidate_budget=config.candidates_per_round,
            grammar=grammar(),reward=dict(unitarity_policy=config.unitarity.model_dump(mode='json')),
            frozen_experiment=experiment or {},budgets={},run_bounds=config.model_dump(exclude={'provider'}))
        if config.search_policy != 'off':
            from .unified_agent import policy_module
            ctx['search_policy']=policy_module(config).select_context([],1,config)
        if config.family_reflection!='off':
            from .f_family_reflection import context as family_context
            ctx['family_reflection']=family_context([],1,config)
        ctx=bounded_context(ctx,config.provider.max_context_bytes)
        return dict(bytes=len(encode_context(ctx).encode()),limit=config.provider.max_context_bytes,
            note='Initial context check; later histories use the deterministic bounded view')
    check('initial_context_budget',context)
    check('complete_bin_feedback_budget',lambda:check_feedback_budget(config.provider.max_context_bytes))
    if config.provider.kind=='openai_responses':
        def model():
            if config.provider.model.upper().startswith(('REPLACE_','SET_EXACT_','YOUR_')):
                raise ValueError('Replace template model with an exact API model identifier')
            return dict(configured_model=config.provider.model,availability='not_checked_without_live_call')
        check('model_declaration',model)
        def credential():
            if not os.environ.get(config.provider.key_env):
                raise ValueError('Set '+config.provider.key_env+' in this process environment; do not put the key in JSON or chat')
            return dict(environment_variable=config.provider.key_env,present=True,validity='not_checked')
        check('credential_presence',credential)
        if config.provider.max_api_calls<config.max_rounds:
            warnings.append('API call budget is smaller than max_rounds; a budget stop is expected before all rounds finish.')
        warnings.append('A live run additionally requires --allow-live-api; this preflight does not authorize or test a paid request.')
    worst=config.max_rounds*config.candidates_per_round*config.de_population*(config.de_generations+1)
    if worst>config.max_de_calls:warnings.append(f'Worst-case continuous DE work is {worst} points, exceeding max_de_calls; budget stop is possible.')
    if config.provider.max_output_tokens<4096:
        warnings.append('A small output budget may truncate a native amplitude JSON, especially with reasoning tokens; incomplete responses stop the run.')
    return dict(status='ready_for_declared_offline_checks' if all(c['status']=='passed' for c in checks) else 'blocked',
        project=str(root),provider_kind=config.provider.kind,checks=checks,warnings=warnings,
        live_provider_access_validated=False,real_api_calls=0,
        note='Local readiness only. Physical coverage, live model quality and external account access are separate.')

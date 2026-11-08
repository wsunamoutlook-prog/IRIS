"""Versioned, bounded B/C feedback adapter for an already running campaign.

Only the uncompiled context node is replaced. Scientific modules, point
evaluation, budgets, checkpoints, proposal validation and A/D are unchanged.
Full point histories stay on disk; the provider receives selected evidence.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from dm_discovery.amplitude_agent import immutable
from dm_discovery.contact_claude import ClaudeContactProvider, load_private_key
from dm_discovery.joint_policy import JointConfig, joint_base_context, response_schema
from dm_discovery.joint_memory import read_points, retrieve
from dm_discovery.fit_feedback import latest_feedback
from dm_discovery.response_capability import FEEDBACK_RULE
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from benchmarks.abc_c_output_recovery_20261024 import CompactCProvider, wire_context, wire_schema

VERSION = 'BC-bounded-evidence-context-1'
ROOT = Path(__file__).resolve().parents[1]
TRANSPORT_RESERVE = 16000
RECEIPT_RESERVE = 8000


def encoded(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()


def short_failure(value):
    """Bounded witness, explicitly labeled; never synthesize a physical score."""
    if value is None:
        return None
    if len(encoded(value)) <= 2400:
        return copy.deepcopy(value)
    result = {k: value.get(k) for k in ('stage', 'code', 'category', 'physical_exclusion',
                                       'preference_update')}
    for k in ('message', 'reason', 'remedy'):
        if k in value:
            result[k] = str(value[k])[:600]
    result.update(witness_omitted=True, full_failure_hash=digest(value),
                  note='Full witness remains in the referenced point; not included in provider context.')
    return result


def point_view(point, refs):
    result = point.get('result') or {}
    view = {k: copy.deepcopy(point[k]) for k in ('id', 'round', 'structure_id', 'branch',
              'origin', 'parameters', 'delta_keV', 'status', 'q', 'reward')}
    view.update(failure=short_failure(result.get('failure')),
                failure_class=result.get('failure_class'),
                provenance=dict(point_hash=digest(point), points_ref=refs.get(point['round'])))
    summary = result.get('fit_feedback_summary') or {}
    # Preserve scalar likelihood decomposition; bin maps occur exactly once.
    view['fit_scalar_summary'] = {k: summary[k] for k in
        ('q', 'q_bins', 'q_aux', 'auxiliary_nll', 'auxiliary_nll_null', 'reconstruction_error') if k in summary}
    return view


def coverage(history, points, context):
    scored = [p for p in points if p['status'] == 'scored' and p.get('q') is not None
              and p.get('reward') is not None]
    def best(metric):
        if not scored:
            return None
        p = max(scored, key=lambda p: (p[metric], p['id']))
        return {k: p[k] for k in ('id', 'round', 'branch', 'structure_id', 'q', 'reward')}
    by_branch = {}
    for branch in ('elastic', 'endo', 'exo'):
        rows = [r for r in history if r.get('branch') == branch]
        valid = [r for r in rows if r.get('points_ref')]
        by_branch[branch] = dict(proposals=len(rows), evaluated_structures=len(valid),
            unique_structures=len({r.get('structure_id') for r in valid if r.get('structure_id')}),
            cardinality_counts=dict(sorted(Counter(str(len(r.get('selected', []))) for r in valid).items())),
            tensor_round_counts=dict(sorted(Counter(s['tensor_id'] for r in valid
                                                   for s in r.get('selected', [])).items())))
    return dict(completed_rounds=len(history), evaluated_points=len(points),
        status_counts=dict(sorted(Counter(p['status'] for p in points).items())),
        proposal_errors=sum(bool(r.get('validation_error')) for r in history),
        relationship_status_counts=dict(sorted(Counter(x['status'] for r in history
                                                       for x in r.get('relationships', [])).items())),
        by_branch=by_branch, best_q=best('q'), best_reward=best('reward'),
        meaning='Counts describe evaluated work in this arm only; no coverage or significance claim.',
        current_branch=context['policy']['branch'])


def bounded_context(base, history, points, diagnostics, cfg, budget_status=None):
    """Deterministic evidence selection; mandatory contract/maps are never trimmed."""
    if cfg.arm not in ('B', 'C') or base['arm'] != cfg.arm:
        raise ValueError('Feedback adapter is restricted to B/C')
    ctx = copy.deepcopy(base)
    # The caller passes a fresh joint_base_context, not a previously trimmed one.
    refs = {r['round']: r.get('points_ref') for r in history}
    lookup = {p['id']: p for p in points}
    if len(lookup) != len(points):
        raise ValueError('Duplicate point IDs in memory')
    ctx.update(feedback_version=VERSION, fit_diagnostics=copy.deepcopy(diagnostics),
        parameter_memory=[], structure_memory=[], relationship_memory=[], capability_gaps=[],
        coverage=coverage(history, points, ctx), capability_feedback_rule=FEEDBACK_RULE,
        budget_status=copy.deepcopy(budget_status),
        feedback_instructions=(
            'Use the complete latest science AND control bin maps, including empty bins. '
            'Historical points contain exact parameters/scores and scalar likelihood decomposition, not repeated maps. '
            'q measures likelihood improvement; reward also includes the declared complexity penalty. '
            'Check both and the control-sample/auxiliary contributions. '
            'Relationship comparisons are local measured pairs, not universal or causal laws. '
            'Only relationship pairs whose actual parameter points are present are supplied. '
            'Use history:<point id> for a new comparison; old batch labels belong to their source round. '
            'Missing capability and numerical failures have no physical exclusion score. '
            'Coverage and failures guide questions; do not invent measurements or change physics. '
            'Full archives are retained, but paths/hashes alone cannot be read by this provider. '
            'Selection/omission counts describe this bounded view, not deletion of the history.'))
    limit = cfg.context_bytes - TRANSPORT_RESERVE - RECEIPT_RESERVE
    essential = len(encoded(ctx))
    if essential > limit:
        raise ValueError(f'Fixed contract plus complete diagnostics need {essential} bytes; '
                         f'available {limit}. No bins were discarded and no provider call was made.')
    selected_ids = set()
    selection_reasons = {}

    def admit(section, value):
        ctx[section].append(value)
        if len(encoded(ctx)) > limit:
            ctx[section].pop()
            return False
        return True

    def take(p, reason):
        if p['id'] in selected_ids:
            reasons = selection_reasons[p['id']]
            if reason not in reasons:
                reasons.append(reason)
            return True
        if len(selected_ids) >= cfg.memory_points:
            return False
        if not admit('parameter_memory', point_view(p, refs)):
            return False
        selected_ids.add(p['id']); selection_reasons[p['id']] = [reason]
        return True

    scored = [p for p in points if p['status'] == 'scored'
              and p.get('q') is not None and p.get('reward') is not None]
    for metric in ('q', 'reward'):
        if scored:
            take(max(scored, key=lambda p: (p[metric], p['id'])), 'global_best_' + metric)
    failures = {}
    for p in reversed(points):
        if p['status'] == 'scored':
            continue
        result = p.get('result') or {}; f = result.get('failure') or {}
        key = (p['status'], result.get('failure_class'), f.get('category'), f.get('code'))
        failures.setdefault(key, p)
    # Do not let many witness variants crowd out the major failure categories.
    seen_categories = set()
    failure_order = []
    for key, p in failures.items():
        category = key[2] or key[0]
        if category not in seen_categories:
            failure_order.append((key, p)); seen_categories.add(category)
    failure_order += [(k, p) for k, p in failures.items() if p['id'] not in {v['id'] for _, v in failure_order}]
    for _, p in failure_order[:4]:
        take(p, 'failure_category')
    wanted = set(ctx['policy']['suggested_support']); branch = ctx['policy']['branch']
    def similarity(p):
        own = {s['tensor_id'] for s in p['parameters']['selected']}
        return (p['branch'] == branch, len(wanted & own) / max(1, len(wanted | own)))
    if scored:
        take(max(scored, key=lambda p: (similarity(p), p['q'], p['id'])), 'relevant_good')
        most_similar = max(similarity(p) for p in scored)
        take(min((p for p in scored if similarity(p) == most_similar), key=lambda p: (p['q'], p['id'])), 'relevant_poor')
    if points:
        take(points[-1], 'recent')

    # Relationships and their two parameter points are admitted atomically.
    relations = [(r['round'], x) for r in history for x in r.get('relationships', [])]
    diverse = []
    for status in ('contradicted_ordering', 'supported_ordering', 'inconclusive'):
        match = next(((r, x) for r, x in reversed(relations) if x['status'] == status), None)
        if match:
            diverse.append(match)
    diverse += list(reversed(relations[-24:]))
    seen_relations = set()
    for r, rel in diverse:
        rh = digest(dict(round=r, relation=rel))
        if rh in seen_relations or len(ctx['relationship_memory']) >= 6:
            continue
        seen_relations.add(rh)
        evidence = rel.get('evidence', [])
        if len(evidence) != 2 or any(pid not in lookup for pid in evidence):
            continue
        if rel.get('evidence_hashes') != [digest(lookup[pid]) for pid in evidence]:
            raise ValueError('Changed relationship evidence')
        old_points = len(ctx['parameter_memory']); old_ids = selected_ids.copy()
        old_reasons = copy.deepcopy(selection_reasons)
        accepted = all(take(lookup[pid], 'relationship_evidence') for pid in evidence)
        if accepted:
            accepted = admit('relationship_memory', dict(copy.deepcopy(rel), source_round=r,
                history_references=['history:' + pid for pid in evidence], relation_hash=rh))
        if not accepted:
            del ctx['parameter_memory'][old_points:]
            selected_ids = old_ids; selection_reasons = old_reasons

    for p in retrieve(points, ctx['policy']['suggested_support'], cfg.memory_points):
        take(p, 'diverse_retrieval')
    # Recent proposal errors are part of the feedback; not negative physics.
    interesting = sorted({r['round'] for r in history[-8:]} |
                         {r['round'] for r in history if r.get('validation_error')} )
    row_lookup = {r['round']: r for r in history}
    for r in reversed(interesting[-12:]):
        row = row_lookup[r]
        admit('structure_memory', dict(round=r, structure_id=row.get('structure_id'),
            branch=row.get('branch'), support=[{k:s[k] for k in ('tensor_id', 'degree')}
                    for s in row.get('selected', [])], outcome_counts=row.get('outcome_counts'),
            best_q=(row.get('best_q') or {}).get('q'), best_reward=(row.get('best') or {}).get('reward'),
            validation_error=row.get('validation_error'), row_hash=digest(row)))
    for key, p in failure_order[:12]:
        if key[2] == 'capability_gap':
            admit('capability_gaps', dict(failure=short_failure(p['result'].get('failure')),
                example_point_id=p['id'], failure_class=p['result'].get('failure_class'),
                physical_exclusion=False, preference_update='none'))

    ctx['memory_selection'] = dict(version=VERSION, total_points=len(points),
        returned_points=len(ctx['parameter_memory']), omitted_points=len(points)-len(ctx['parameter_memory']),
        selected_point_reasons=selection_reasons, total_structures=len(history),
        returned_structures=len(ctx['structure_memory']), total_relationships=len(relations),
        returned_relationships=len(ctx['relationship_memory']),
        diagnostic_hash=digest(diagnostics), diagnostic_complete=True,
        mandatory_bytes=essential, context_limit_bytes=cfg.context_bytes,
        transport_headroom_bytes=TRANSPORT_RESERVE,
        full_records='Immutable rounds/*.json, points/*.json and work/physics/*.json; hashes verified by coordinator.',
        history_hash=digest(history), weights_and_forced_policy_unchanged=True)
    # Check the actual C input after its additional wire instructions as well.
    wire = wire_context(ctx) if cfg.arm == 'C' else ctx
    schema = wire_schema() if cfg.arm == 'C' else response_schema()
    if len(encoded(ctx)) > cfg.context_bytes - TRANSPORT_RESERVE:
        raise ValueError('Feedback receipt exceeded its reserved byte allowance')
    if len(encoded(wire)) + len(encoded(schema)) + 4096 > cfg.context_bytes:
        raise ValueError('Context, schema and transport envelope exceed declared bound')
    return ctx


def make_context(root, cfg, out, inventory, ledger, evaluator, state, cache=None):
    ledger.assert_unchanged()
    history = state['memory']; r = state['round']
    points = read_points(history, out, cache)
    base = joint_base_context(cfg, r, inventory, history, out, evaluator.contract)
    counts = ledger.counters()['reserved']
    budget = dict(provider_used=counts.get('provider', 0), provider_limit=cfg.api_budget,
        points_used=counts.get('de', 0)+counts.get('point', 0), point_limit=cfg.point_budget,
        next_allocation=cfg.points_per_round, rounds_limit=cfg.rounds)
    return bounded_context(base, history, points, latest_feedback(history, out), cfg, budget)


@contextmanager
def context_adapter():
    """Narrow, tested adapter to the pinned LangGraph builder, before compile."""
    import dm_discovery.joint_search as core
    original = core.build_graph
    def build(root, cfg, out, inventory, ledger, evaluator, provider, parallel=None, live=False):
        graph = original(root, cfg, out, inventory, ledger, evaluator, provider, parallel, live)
        if cfg.arm == 'A':
            return graph
        if cfg.arm not in ('B', 'C') or set(graph.nodes) != {'context','propose','validate','evaluate','remember','advance'}:
            raise ValueError('Unexpected graph; refuse context-only adapter')
        cache = {}
        def context(state):
            ctx = make_context(root, cfg, out, inventory, ledger, evaluator, state, cache)
            immutable(out/'contexts'/f'{state["round"]:04d}.json', ctx)
            with (out/'graph_trace.jsonl').open('a') as f:
                f.write(json.dumps(dict(node='context', round=state['round'], feedback_version=VERSION))+'\n')
            return dict(context=ctx, items=[], proposal={}, result={}, error='', provider_failure={}, points_ref={})
        # Node registry is a pinned-version integration point. Edges and all
        # other NodeSpecs are retained and regression-tested by identity.
        del graph.nodes['context']
        graph.add_node('context', context)
        return graph
    core.build_graph = build
    try:
        yield
    finally:
        core.build_graph = original


def audit_checkpoint(root, out, inventory):
    """Read-only reconstruction of the failed context; zero API/physics calls."""
    import dm_discovery.joint_search as core
    from dm_discovery.contact_search import load_inventory
    contract = json.loads((out/'contract.json').read_text())
    if source_fingerprint(root) != contract['source_hash']:
        raise ValueError('Scientific source differs from saved contract')
    cfg = JointConfig.model_validate(contract['config'])
    if cfg.arm not in ('B', 'C'):
        raise ValueError('Only stopped B/C runs may be resumed')
    live = contract['provider'].startswith('claude:')
    ledger = core.JointLedger(out, core.runtime_config(cfg, live))
    if ledger.counters()['unresolved']:
        raise ValueError('Unresolved work requires separate audit; no reset or retry')
    with sqlite3.connect('file:'+str(out/'checkpoints.sqlite')+'?mode=ro', uri=True) as conn:
        saver = SqliteSaver(conn, serde=JsonPlusSerializer(allowed_msgpack_modules=[]))
        saver.is_setup = True  # Existing tables; forbid setup writes in this read-only audit.
        saved = saver.get_tuple(dict(configurable={'thread_id':'joint_'+cfg.arm}))
    if saved is None:
        raise ValueError('Missing checkpoint')
    state = {k:v for k,v in saved.checkpoint['channel_values'].items() if k in core.State.__annotations__}
    history = state['memory']
    # The first activation is permitted only at a completed-round boundary.
    if state['round'] != len(history)+1:
        raise ValueError('Expected completed-round boundary')
    class ContractOnly:
        pass
    evaluator = ContractOnly(); evaluator.contract = contract['experiment']
    inv = load_inventory(inventory, contract['source_hash'])
    if digest(inv) != contract['inventory_hash']:
        raise ValueError('Inventory differs from saved contract')
    with sqlite3.connect('file:'+str(out/'checkpoints.sqlite')+'?mode=ro', uri=True) as conn:
        saver = SqliteSaver(conn, serde=JsonPlusSerializer(allowed_msgpack_modules=[]))
        saver.is_setup = True
        graph = core.build_graph(root, cfg, out, inv, ledger, evaluator, core.MockProvider())
        snapshot = graph.compile(checkpointer=saver).get_state(
            dict(configurable={'thread_id':'joint_'+cfg.arm}))
        if snapshot.next != ('context',) or digest(snapshot.values) != digest(state):
            raise ValueError('Checkpoint is not waiting at the audited context node')
    context = make_context(root, cfg, out, inv, ledger, evaluator, state)
    receipt = dict(version=VERSION, arm=cfg.arm, pending_round=state['round'],
        checkpoint_id=saved.config['configurable']['checkpoint_id'], history_hash=digest(history),
        contract_hash=digest(contract), counters=ledger.counters(),
        context_hash=digest(context), context_bytes=len(encoded(context)),
        full_diagnostic_hash=digest(context['fit_diagnostics']),
        parameter_points=len(context['parameter_memory']), relationships=len(context['relationship_memory']),
        pending_nodes=list(snapshot.next),
        real_api_calls=0, physical_calls=0)
    return receipt, context


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True); p.add_argument('--audit-only', action='store_true')
    p.add_argument('--audit-output', type=Path); p.add_argument('--credential', type=Path)
    p.add_argument('--allow-live', action='store_true')
    a = p.parse_args(); root=a.root.resolve(); out=a.output.resolve()
    if a.audit_only:
        receipt, context = audit_checkpoint(root, out, a.inventory)
        if a.audit_output:
            immutable(a.audit_output/'receipt.json', receipt)
            immutable(a.audit_output/'context.json', context)
        print(json.dumps(receipt, indent=2)); return
    if not a.allow_live or a.credential is None:
        p.error('Continuation requires explicit live authorization and private credential path')
    marker = out/'feedback_recovery_v1'/'activation.json'
    if not marker.exists():
        receipt, context = audit_checkpoint(root, out, a.inventory)
        receipt['adapter_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        immutable(marker, receipt)
    elif json.loads(marker.read_text())['adapter_sha256'] != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError('Feedback adapter changed after activation')
    contract = json.loads((out/'contract.json').read_text())
    cfg = JointConfig.model_validate(contract['config'])
    key = load_private_key(a.credential)
    provider = (CompactCProvider(key=key, allow_live=True, audit_dir=out/'wire_transport_v1')
                if cfg.arm == 'C' else ClaudeContactProvider(key=key, allow_live=True))
    import dm_discovery.joint_search as core
    with context_adapter():
        summary = core.run(root, cfg, out, inventory=a.inventory, physical=True,
                           provider=provider, allow_live=True, resume=True)
    print(json.dumps(summary, indent=2))
    if summary['status'] == 'blocked':
        raise SystemExit(1)


if __name__ == '__main__':
    main()

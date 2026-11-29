"""Round-parameterized offline proof for the focused Astra wire and complete diagnostic bins."""
import json
import diagnostic_columns
from resume_focused import verify_focus
from continue_astra import focused, js, m, warm
from dm_discovery import joint_context
from dm_discovery.schemas import digest


def wire_proof(ctx, history, diagnostics, cfg, first_round):
    if (ctx['round'] != first_round or len(history) != first_round-1 or not ctx['memory_selection']['diagnostic_complete']
            or ctx['memory_selection']['original_history_hash'] != digest(history)):
        raise ValueError('Boundary offline fixture lacks the complete C261 lineage')
    amp = m.fixture_revisit(warm.agent_structure.mock_proposal(ctx), ctx, history, cfg)
    native = warm.sm_competition.envelope_schema(warm.c_agent_transport.wire_schema(ctx))
    sample = warm.sm_sonnet_transport.encode(warm.sm_competition.wrap(
        ctx, warm.named_base_from_vector(warm.encode_proposal(amp))), native)
    sent = []
    def transport(payload, _key, _timeout):
        sent.append(payload)
        return dict(id=f'offline_C{first_round}', model=warm.MODEL, status='completed',
                    usage=dict(input_tokens=0, output_tokens=0, total_tokens=0),
                    output=[dict(type='message', content=[dict(type='output_text', text=json.dumps(sample))])])
    provider = warm.AstraProvider(f'offline-C{first_round}-fixture', transport=transport, lookup=lambda _: dict(id=warm.MODEL))
    response = provider.propose(ctx, warm.sm_competition.envelope_schema(warm.agent_structure.response_schema()))
    if response.get('provider_failure') or response.get('format_error') or len(sent) != 1:
        raise ValueError('Boundary offline Astra proposal failed: ' + str(response.get('format_error')))
    _, restored = warm.sm_competition.unwrap(json.loads(response['text']), ctx)
    if restored != amp or len(restored['points']) != cfg.agent_points:
        raise ValueError('Boundary offline candidate changed in transport')
    seen = {r['structure_id'] for r in history if r.get('points_ref')}
    proposal, selection = warm.agent_structure.resolve(restored, ctx, cfg, seen)
    js.validate_proposal(proposal, selection, cfg, seen)
    wire = json.loads(sent[0]['input'])
    decoded = diagnostic_columns.unpack(wire['fit_diagnostics'])
    if joint_context.encoded(decoded) != joint_context.encoded(diagnostics):
        raise ValueError('Incomplete boundary diagnostic bins on the actual Astra wire')
    proof = dict(round=first_round, context_hash=digest(ctx), wire_hash=digest(wire),
                 input_bytes=len(sent[0]['input'].encode()),
                 input_with_instructions_bytes=len((sent[0]['instructions'] + sent[0]['input']).encode()),
                 verified_dm_rows=len(restored['points']), selected_history_points=len(ctx['parameter_memory']),
                 bins=sum(len(s['expected']) for s in decoded['samples']))
    focus = verify_focus(ctx, history, proof)
    return dict(**proof, history_hash=digest(history), diagnostics_hash=digest(diagnostics),
                selected_rounds=focus['selection']['selected_rows'], archive_rounds=len(history),
                paid_requests=0, physics_points=0)


def offline_context(root, out, old, cfg, inventory, history, ledger, first_round):
    points = js.read_points(history, out, {})
    diagnostics = js.latest_feedback(history, out, cfg.search_metric)
    budget = dict(provider_used=ledger._counts['provider'], provider_limit=cfg.api_budget,
                  points_used=ledger._counts['point']+ledger._counts['de'], points_limit=cfg.point_budget)
    with focused():
        base = warm.feedback.context_factory(root, out.parent, 'C')(cfg, first_round, inventory, history, out, old['experiment'])
        ctx = joint_context.bounded_context(base, history, points, diagnostics, cfg, budget)
        proof = wire_proof(ctx, history, diagnostics, cfg, first_round)
    return dict(**proof, verified_point_memory_rows=len(points), budget=budget)

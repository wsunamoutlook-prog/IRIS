"""Bounded, layered B/C evidence context for the interleaved policy.

Derived from the deployed feedback recovery; all current bins remain mandatory.
Historical deployment adapters are preserved for their frozen campaigns.
"""
from collections import Counter
import copy
import json
from .joint_policy import response_schema
from .joint_memory import retrieve, layered_candidates
from .joint_transport import wire_context, wire_schema
from .response_capability import FEEDBACK_RULE
from .schemas import digest
VERSION = 'BC-layered-combination-context-1'
TRANSPORT_RESERVE = 16000
RECEIPT_RESERVE = 8000
ARRAY_ENCODING = 'complete-bin-arrays-v1'


def encoded(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()


def pack_diagnostics(value):
    """Readable lossless arrays; retain all bins and the original view hash.

    Only repeated observations/masks and exact nll/expected coincidences are
    encoded. Predictions, residuals, delta_q, shape, edges and provenance stay
    in their original form. This does not change provider-view precision.
    """
    if value is None:  # No scored diagnostic exists yet (including offline mocks).
        return None
    result = copy.deepcopy(value)
    if not isinstance(result, dict) or 'lossless_array_encoding' in result:
        raise ValueError('Expected unencoded diagnostic object')
    changed = False
    for sample in result.get('samples', []):
        for name in ('included', 'observed', 'nll'):
            array = sample.get(name)
            if not isinstance(array, list) or not array:
                continue
            tokens = [encoded(x) for x in array]  # distinguish 0, 0.0, -0.0, false
            if name == 'nll':
                reference = sample.get('expected')
                if not isinstance(reference, list) or len(reference) != len(array):
                    continue
                payload = dict(encoding='reference', length=len(array), reference='expected',
                    exceptions=[[i, x] for i, x in enumerate(array) if encoded(x) != encoded(reference[i])])
            else:
                default_token = Counter(tokens).most_common(1)[0][0]
                payload = dict(encoding='default', length=len(array), default=json.loads(default_token),
                    exceptions=[[i, x] for i, x in enumerate(array) if tokens[i] != default_token])
            if len(encoded(payload)) < len(encoded(array)):
                sample[name] = payload
                changed = True
    if changed:
        result['lossless_array_encoding'] = dict(version=ARRAY_ENCODING, original_view_hash=digest(value),
            instructions='Every index 0..length-1 is present in the original flattened bin order and shape. '
                'For encoding=default initialize every bin to default; for encoding=reference copy the '
                'same sample expected array. Apply each [zero_based_index,exact_value] exception. '
                'Empty and excluded bins are retained. All other fields are unchanged; no rounding or inference.')
        if encoded(unpack_diagnostics(result)) != encoded(value):
            raise ValueError('Diagnostic encoding is not lossless')
    return result


def unpack_diagnostics(value):
    """Strict inverse for complete-bin-arrays-v1, never fill missing input."""
    if value is None:
        return None
    result = copy.deepcopy(value)
    if not isinstance(result, dict):
        raise ValueError('Expected diagnostic object')
    meta = result.pop('lossless_array_encoding', None)
    if meta is None:
        return result
    if (not isinstance(meta, dict) or set(meta) != {'version', 'original_view_hash', 'instructions'}
            or meta['version'] != ARRAY_ENCODING):
        raise ValueError('Unknown diagnostic array encoding')
    for sample in result.get('samples', []):
        reference = sample.get('expected')
        for name in ('included', 'observed', 'nll'):
            payload = sample.get(name)
            if not isinstance(payload, dict):
                continue
            mode = payload.get('encoding')
            field = 'default' if mode == 'default' else 'reference'
            if (mode not in ('default', 'reference')
                    or set(payload) != {'encoding', 'length', field, 'exceptions'}
                    or type(payload['length']) is not int or payload['length'] < 0
                    or not isinstance(reference, list) or payload['length'] != len(reference)
                    or not isinstance(payload['exceptions'], list)):
                raise ValueError('Malformed diagnostic array')
            if mode == 'reference':
                if name != 'nll' or payload['reference'] != 'expected':
                    raise ValueError('Unknown diagnostic reference')
                array = copy.deepcopy(reference)
            else:
                if name not in ('included', 'observed') or isinstance(payload['default'], (list, dict)):
                    raise ValueError('Invalid diagnostic default')
                array = [payload['default']] * payload['length']
            previous = -1
            for pair in payload['exceptions']:
                if (not isinstance(pair, list) or len(pair) != 2 or type(pair[0]) is not int
                        or not previous < pair[0] < len(array) or isinstance(pair[1], (dict, list))):
                    raise ValueError('Invalid or repeated diagnostic index')
                previous = pair[0]
                array[previous] = pair[1]
            sample[name] = array
    if digest(result) != meta['original_view_hash']:
        raise ValueError('Diagnostic view hash differs after decoding')
    return result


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
    if 'background_scenario' in point:view['background_scenario']=point['background_scenario']
    if 'family' in point:view.update(family=point['family'],spin=point.get('spin'))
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
    separate = bool(context.get('sm_competition'))
    def best(metric, rows):
        if not rows:
            return None
        p = max(rows, key=lambda p: (p[metric], p['id']))
        return {k: p.get(k) for k in ('id', 'round', 'branch', 'structure_id', 'q', 'reward', 'background_scenario')}
    by_branch = {}
    for branch in ('elastic', 'endo', 'exo'):
        rows = [r for r in history if r.get('branch') == branch]
        valid = [r for r in rows if r.get('points_ref')]
        by_branch[branch] = dict(proposals=len(rows), evaluated_structures=len(valid),
            interaction_class_counts=dict(Counter(r.get('interaction_class','C') for r in valid)),
            pole_count_counts=dict(Counter(str(len(r.get('poles',[]))) for r in valid)),
            unique_structures=len({r.get('structure_id') for r in valid if r.get('structure_id')}),
            cardinality_counts=dict(sorted(Counter(str(len(r.get('selected', []))) for r in valid).items())),
            tensor_round_counts=dict(sorted(Counter(s['tensor_id'] for r in valid
                                                   for s in r.get('selected', [])).items())))
    return dict(completed_rounds=len(history), evaluated_points=len(points),
        status_counts=dict(sorted(Counter(p['status'] for p in points).items())),
        proposal_errors=sum(bool(r.get('validation_error')) for r in history),
        relationship_status_counts=dict(sorted(Counter(x['status'] for r in history
                                                       for x in r.get('relationships', [])).items())),
        by_branch=by_branch, best_q=None if separate else best('q',scored),
        best_reward=None if separate else best('reward',scored),
        best_by_background={s:{m:best(m,[p for p in scored if p.get('background_scenario')==s])
            for m in ('q','reward')} for s in sorted({p.get('background_scenario') for p in scored})} if separate else {},
        meaning='Counts describe evaluated work in this arm only; no coverage or significance claim.',
        current_branch=context['policy']['branch'])


def bounded_context(base, history, points, diagnostics, cfg, budget_status=None):
    """Deterministic evidence selection; mandatory contract/maps are never trimmed."""
    if cfg.arm not in ('B', 'C') or base['arm'] != cfg.arm:
        raise ValueError('Feedback adapter is restricted to B/C')
    ctx = copy.deepcopy(base)
    diagnostic_view = (pack_diagnostics(diagnostics) if
        ctx.get('diagnostic_array_encoding') == ARRAY_ENCODING else copy.deepcopy(diagnostics))
    # The caller passes a fresh joint_base_context, not a previously trimmed one.
    refs = {r['round']: r.get('points_ref') for r in history}
    lookup = {p['id']: p for p in points}
    if len(lookup) != len(points):
        raise ValueError('Duplicate point IDs in memory')
    ctx.update(feedback_version=VERSION, fit_diagnostics=diagnostic_view,
        parameter_memory=[], structure_memory=[], relationship_memory=[], combination_memory=[], capability_gaps=[],
        coverage=coverage(history, points, ctx), capability_feedback_rule=FEEDBACK_RULE,
        budget_status=copy.deepcopy(budget_status),
        feedback_instructions=(
            'Use the complete latest science AND control bin maps, including empty bins. '
            'Historical points contain exact parameters/scores and scalar likelihood decomposition, not repeated maps. '
            'Optimize the declared search_objective (q by default); reward is diagnostic in q mode. '
            'Check both and the control-sample/auxiliary contributions. '
            'Relationship comparisons are local measured pairs, not universal or causal laws. '
            'Only relationship pairs whose actual parameter points are present are supplied. '
            'Use history:<point id> for a new comparison; old batch labels belong to their source round. '
            'Missing capability and numerical failures have no physical exclusion score. '
            'Coverage and failures guide questions; do not invent measurements or change physics. '
            'Single-term performance cannot eliminate a combination. Prefer matched combination evidence; no evidence means untested. '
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

    related_points=points
    if ctx.get('theory_scope')=='three_spin_contact':
        related_points=[p for p in points if p.get('family')==ctx['policy']['family']]
        ctx['spin_scoreboard']=ctx['policy']['allocation']
    lanes=layered_candidates(related_points,ctx['policy']['suggested_support'],
                             ctx['policy']['branch'],cfg.search_metric)
    if ctx.get('theory_scope')=='three_spin_contact':
        from .search_objective import winner
        for family in ('scalar','fermion','vector'):
            own=[p for p in points if p.get('family')==family]
            scenarios=sorted({p['background_scenario'] for p in own}) if ctx.get('sm_competition') else [None]
            for scenario in scenarios:
                champion=winner([p for p in own if scenario is None or p.get('background_scenario')==scenario],cfg.search_metric)
                if champion is not None:take(champion,'spin_champion_'+family+('_'+scenario if scenario else ''))
    for name,candidates,count in lanes[:3]:
        for p in candidates[:count]:
            take(p,name)

    # Relationships and their two parameter points are admitted atomically.
    relations = [(r['round'], x) for r in history for x in r.get('relationships', [])]
    diverse = []
    for status in ('contradicted_ordering', 'supported_ordering', 'inconclusive'):
        match = next(((r, x) for r, x in reversed(relations) if x['status'] == status), None)
        if match:
            diverse.append(match)
    diverse += list(reversed(relations[-24:]))
    combos=[(r['round'],x) for r in history for x in r.get('combination_feedback',[])]
    candidates=[(r,x,'combination_memory') for r,x in reversed(combos[-24:])] + [(r,x,'relationship_memory') for r,x in diverse]
    seen_relations = set()
    for r, rel, section in candidates:
        rh = digest(dict(round=r, relation=rel))
        if rh in seen_relations or len(ctx[section]) >= 3:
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
            accepted = admit(section, dict(copy.deepcopy(rel), source_round=r,
                history_references=['history:' + pid for pid in evidence], relation_hash=rh))
        if not accepted:
            del ctx['parameter_memory'][old_points:]
            selected_ids = old_ids; selection_reasons = old_reasons

    for name,candidates,count in lanes[3:]:
        for p in candidates[:count]:
            take(p,name)
    # Fill only after reserved layers and atomic evidence pairs.
    for p in retrieve(points,ctx['policy']['suggested_support'],cfg.memory_points,cfg.search_metric):
        take(p,'diverse_retrieval')
    # Recent proposal errors are part of the feedback; not negative physics.
    interesting = sorted({r['round'] for r in history[-8:]} |
                         {r['round'] for r in history if r.get('validation_error')} )
    row_lookup = {r['round']: r for r in history}
    for r in reversed(interesting[-12:]):
        row = row_lookup[r]
        admit('structure_memory', dict(round=r, structure_id=row.get('structure_id'),
            background_scenario=(row.get('sm_choice') or {}).get('scenario'),
            family=row.get('family'),branch=row.get('branch'), support=[{k:s[k] for k in ('tensor_id', 'degree')}
                    for s in row.get('selected', [])], outcome_counts=row.get('outcome_counts'),
            best_q=(row.get('best_q') or {}).get('q'), best_reward=(row.get('best_reward') or row.get('best') or {}).get('reward'),
            validation_error=row.get('validation_error'),
            proposal_diagnostic=short_failure(row.get('proposal_diagnostic')), row_hash=digest(row)))
    capabilities=[];seen_capabilities=set()
    for p in reversed(points):
        f=(p.get('result') or {}).get('failure') or {}
        key=(f.get('category'),f.get('code'))
        if key not in seen_capabilities and f.get('category')=='capability_gap':
            seen_capabilities.add(key);capabilities.append(p)
        if len(capabilities)>=12:break
    for p in capabilities:
            admit('capability_gaps', dict(failure=short_failure(p['result'].get('failure')),
                example_point_id=p['id'], failure_class=p['result'].get('failure_class'),
                physical_exclusion=False, preference_update='none'))

    ctx['memory_selection'] = dict(version=VERSION, total_points=len(points),
        returned_points=len(ctx['parameter_memory']), omitted_points=len(points)-len(ctx['parameter_memory']),
        selected_point_reasons=selection_reasons, total_structures=len(history),
        returned_structures=len(ctx['structure_memory']), total_relationships=len(relations),
        returned_relationships=len(ctx['relationship_memory']),
        total_combinations=len(combos),returned_combinations=len(ctx['combination_memory']),
        layers={name:dict(available=len(candidates),selected=sum(p['id'] in selected_ids for p in candidates[:count]),
                          target_slots=count) for name,candidates,count in lanes},
        missing_evidence=[name for name,candidates,count in lanes if not candidates],
        diagnostic_hash=digest(diagnostics), diagnostic_complete=True,
        mandatory_bytes=essential, context_limit_bytes=cfg.context_bytes,
        transport_headroom_bytes=TRANSPORT_RESERVE,
        full_records='Immutable rounds/*.json, points/*.json and work/physics/*.json; hashes verified by coordinator.',
        history_hash=digest(history), structure_policy=cfg.structure_policy,search_metric=cfg.search_metric)
    # Check the actual C input after its additional wire instructions as well.
    compact=cfg.arm=='C' or (cfg.arm=='B' and ctx.get('theory_scope')=='three_spin_contact')
    wire = wire_context(ctx) if compact else ctx
    if compact:schema=wire_schema(ctx.get('theory_scope')=='three_spin_contact',ctx.get('pole_search',False))
    elif ctx.get('theory_scope')=='three_spin_contact':
        from .three_spin_policy import response_schema as three_schema
        schema=three_schema(ctx.get('pole_search',False))
    else:schema=response_schema()
    if len(encoded(ctx)) > cfg.context_bytes - TRANSPORT_RESERVE:
        raise ValueError('Feedback receipt exceeded its reserved byte allowance')
    if len(encoded(wire)) + len(encoded(schema)) + 4096 > cfg.context_bytes:
        raise ValueError('Context, schema and transport envelope exceed declared bound')
    return ctx


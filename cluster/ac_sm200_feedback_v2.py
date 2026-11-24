"""Opt-in SM200 feedback revision; no evaluator, sampling or budget changes.

Old run files and the frozen scientific source remain untouched. This driver
version changes derived evidence selection only, and must be named in a new
contract. Scores always come from verified original point records.
"""
from collections import defaultdict
from contextlib import contextmanager
import copy
import math
import threading

from dm_discovery.schemas import digest
from dm_discovery.search_objective import value
from dm_discovery import joint_memory as jm
from dm_discovery.joint_context import (encoded, pack_diagnostics, point_view,
    coverage, short_failure, TRANSPORT_RESERVE, RECEIPT_RESERVE, ARRAY_ENCODING)
from dm_discovery.joint_policy import response_schema
from dm_discovery.joint_transport import wire_context, wire_schema
from dm_discovery.response_capability import FEEDBACK_RULE

VERSION = 'AC-SM200-feedback-memory-2'
POLICY = dict(version=VERSION, free_choice_retrieval='background/family/branch balanced',
    comparisons='diverse measured local pairs, including contact versus pole signs',
    background_comparison='conditional only; never rank q across backgrounds',
    A_diagnostics='complete latest science/control maps',
    point_sampling='unchanged', budgets='inherited; no reset',
    statistical_claim='approximate_recast; global_pvalue=null; no discovery claim')


def background(row):
    return row.get('background_scenario', (row.get('sm_choice') or {}).get('scenario'))


def grouped_order(rows, rank, group=background):
    """Rank within groups, then deterministic round robin WITHOUT score pooling."""
    groups = defaultdict(list)
    for row in rows:
        groups[group(row)].append(row)
    lists = [sorted(groups[k], key=rank, reverse=True) for k in sorted(groups, key=repr)]
    return [rows[i] for i in range(max(map(len, lists), default=0)) for rows in lists if i < len(rows)]


def active_poles(point):
    # Stored endpoints share a fixed normalization. An exchange vanishes if
    # either endpoint is exactly zero; no numerical tolerance deletes terms.
    return [p for p in point['parameters'].get('poles', [])
            if any(p.get(k, 0) != 0 for k in ('dark_s', 'dark_p'))
            and any(p.get(k, 0) != 0 for k in ('proton_s', 'proton_p', 'neutron_s', 'neutron_p'))]


def components(point):
    return len(jm.coefficients(point)) + len(active_poles(point))


def nonzero_exchange_sum(point):
    """Exact endpoint algebra for equal-mass cancellation; no physical scoring."""
    from fractions import Fraction
    terms = defaultdict(Fraction)
    for pole in active_poles(point):
        for dark in ('dark_s', 'dark_p'):
            for nucleus in ('proton_s', 'proton_p', 'neutron_s', 'neutron_p'):
                terms[pole['mass_GeV'], dark, nucleus] += Fraction(pole.get(dark, 0)) * Fraction(pole.get(nucleus, 0))
    return any(terms.values())


def combination_comparison(left, right, tolerance=1e-5):
    row = jm.combination_comparison(left, right, tolerance)
    if row['kind'] == 'global_sign_flip' and nonzero_exchange_sum(left):
        # Legacy global means all CONTACT blocks flipped. With unchanged,
        # nonzero exchanges this is a relative sign, not a global amplitude.
        row.update(kind='contact_pole_relative_sign_flip', controlled=True)
        delta = row['delta_q']
        row['status'] = ('measured_local_difference' if delta is not None and abs(delta) > tolerance
                         else 'inconclusive')
        row['reason'] = ('unscored_endpoint' if delta is None else
                         'within_tolerance' if abs(delta) <= tolerance else 'evaluated_pair')
    row.update(feedback_version=VERSION, active_components_left=components(left),
               active_components_right=components(right))
    return row


def compare_relationships(claims, current, history, tolerance=1e-5):
    result = jm.compare_relationships(claims, current, history, tolerance)
    lookup = {p['id']: p for p in [*history, *current]}
    for row in result:
        if len(row['evidence']) == 2:
            a, b = (lookup[k] for k in row['evidence'])
            row['combination_diagnostic'] = combination_comparison(a, b, tolerance)
    return result


def diverse_comparisons(rows, limit, offset=0):
    """Spread slots over kind, changed block/pole AND outcome; stable to input order."""
    unique = {tuple(sorted(r['evidence'])): r for r in rows if r.get('controlled')}
    def outcome(r):
        d = r.get('delta_q')
        return 'inconclusive' if r['status'] == 'inconclusive' else ('positive' if d > 0 else 'negative')
    groups = defaultdict(list)
    for r in unique.values():
        groups[(r['kind'], outcome(r))].append(r)
    for key in groups:
        # Pair order, not delta magnitude: both weak and strong counterexamples
        # remain eligible. Additional block diversity is handled per group.
        rows = sorted(groups[key], key=lambda r: tuple(r['evidence']))
        groups[key] = grouped_order(rows, lambda r: tuple(r['evidence']),
            lambda r: (tuple(r.get('changed_blocks', [])), tuple(r.get('changed_poles', []))))
    def merge(lists):
        return [r[i] for i in range(max(map(len, lists), default=0)) for r in lists if i < len(r)]
    kinds = sorted({k for k,_ in groups})
    if not kinds:
        return []
    shift = offset % len(kinds)
    kinds = kinds[shift:]+kinds[:shift]
    lanes = []
    for kind in kinds:
        outcomes = sorted(o for k,o in groups if k == kind)
        shift = (offset//len(kinds)) % len(outcomes)
        outcomes = outcomes[shift:]+outcomes[:shift]
        lanes.append(merge([groups[kind,o] for o in outcomes]))
    return merge(lanes)[:limit]


def combination_feedback(current, history, limit=12):
    seeds = sorted((p for p in current if p['origin'] == 'agent'), key=lambda p: (p['label'] != 'a0', p['id']))
    if not seeds:
        return []
    anchor = seeds[0]
    pairs = [(p, anchor) for p in seeds[1:]]
    # Bound history comparisons and enforce family/background before selection.
    related = [p for p in history if background(p) == background(anchor)
        and p.get('family') == anchor.get('family') and p['branch'] == anchor['branch']
        and math.isclose(p['parameters']['mass_GeV'], anchor['parameters']['mass_GeV'], rel_tol=1e-12, abs_tol=1e-12)
        and math.isclose(p['delta_keV'], anchor['delta_keV'], rel_tol=1e-12, abs_tol=1e-9)]
    pairs.extend((anchor, p) for p in sorted(related, key=lambda p: p['id'])[-24:])
    return diverse_comparisons([combination_comparison(a, b) for a, b in pairs], limit)


def focus_points(points, context):
    agent = context.get('agent_structure') or {}
    if not agent.get('exploration'):
        return points  # compiler example family/branch is not a model choice
    cells = agent.get('eligible_cells', [])
    allowed = {(c['family'], c['branch']) for c in cells}
    return [p for p in points if (p.get('family'), p['branch']) in allowed]


def layered_candidates(points, support=(), branch=None, metric='q'):
    scored = [p for p in points if value(p, metric) is not None]
    def cell(p):
        return background(p), p.get('family'), p['branch']
    def rank(p):
        return p[metric], p['id']
    def ranked(rows, low=False):
        return grouped_order(rows, (lambda p: (-p[metric], p['id'])) if low else rank, cell)
    champions = []
    for key in sorted({cell(p) for p in scored}, key=repr):
        champions.append(max((p for p in scored if cell(p) == key), key=rank))
    multi = [p for p in scored if components(p) > 1]
    single = [p for p in scored if components(p) == 1]
    failures = grouped_order([p for p in points if value(p, metric) is None], lambda p: p['id'],
        lambda p: (cell(p), p['status'], ((p.get('result') or {}).get('failure') or {}).get('code')))
    champions = grouped_order(champions, lambda p: (p['branch'], p['id']),
                              lambda p: (background(p), p.get('family')))
    background_champions = [max((p for p in scored if background(p) == s), key=rank)
                            for s in sorted({background(p) for p in scored}, key=repr)]
    return [('conditional_background_champions', background_champions, len(background_champions)),
            ('multicomponent_good', ranked(multi), 2), ('multicomponent_counterexample', ranked(multi, True), 2),
            ('conditional_cell_champions', champions, min(6, len(champions))),
            ('single_component', ranked(single), 3), ('failure_category', failures, 3),
            ('recent', grouped_order(points, lambda p: p['id'], cell), 3), ('related', ranked(scored), 8)]


def retrieve(points, support, limit, metric='q'):
    lanes = layered_candidates(points, metric=metric)
    chosen = {}
    for _, rows, cap in lanes:
        for p in rows[:cap]:
            chosen.setdefault(p['id'], p)
    return list(chosen.values())[:limit]


class DerivedHistory:
    """Session-local derived view; immutable parent rows/point hashes stay original."""
    def __init__(self):
        self.cache = {}

    def build(self, history, points):
        by_round = defaultdict(list)
        lookup = {p['id']: p for p in points}
        for p in points:
            by_round[p['round']].append(p)
        prior, result = [], []
        prefix = digest([])
        for row in history:
            current = by_round[row['round']]
            key = digest(dict(policy=POLICY, prefix=prefix, row=row))
            if key not in self.cache:
                self.cache[key] = combination_feedback(current, prior)
            derived = dict(row, combination_feedback=self.cache[key])
            relationships = copy.deepcopy(row.get('relationships', []))
            for relation in relationships:
                ids = relation.get('evidence', [])
                if len(ids) == 2 and all(pid in lookup for pid in ids):
                    a, b = [lookup[pid] for pid in ids]
                    if relation.get('evidence_hashes') != [digest(a), digest(b)]:
                        raise ValueError('Changed historical relationship evidence')
                    relation['combination_diagnostic'] = combination_comparison(a, b)
            if 'relationships' in row:
                derived['relationships'] = relationships
            result.append(derived)
            prior.extend(current)
            prefix = digest([prefix, digest(row)])
        return result


def scoreboard(history):
    return [dict(round=r['round'], background_scenario=background(r), family=r.get('family'), branch=r.get('branch'),
        support=[[s['tensor_id'], s['degree']] for s in r.get('selected', [])], poles=len(r.get('poles', [])),
        structure_id=r.get('structure_id'), evaluations=r.get('evaluations', 0), outcomes=r.get('outcome_counts', {}),
        q=(r.get('best_q') or {}).get('q'), reward=(r.get('best_q') or {}).get('reward'),
        validation_error=r.get('validation_error'), provider_failure=r.get('provider_failure'), record_hash=digest(r))
        for r in history]


def bound_scoreboard(context, history, max_rows=64, max_bytes=8000):
    from cluster.context_presentation import pack, wire
    ctx = copy.deepcopy(context)
    rows = scoreboard(history)
    def score(r):
        return r['q'] if r['q'] is not None else -math.inf, r['round']
    category = lambda r: (background(r), r['family'], r['branch'], min(len(r['support']), 2), min(r['poles'], 2))
    best = {category(r): r for r in sorted(rows, key=lambda r: r['round'])}
    for r in rows:
        if score(r) > score(best[category(r)]):
            best[category(r)] = r
    # Compare q only within a background (also when merging category winners).
    priority = grouped_order(list(best.values()), score) + grouped_order(rows, lambda r: r['round'])
    selected, seen = [], set()
    for r in priority:
        if r['round'] in seen or len(selected) >= max_rows:
            continue
        seen.add(r['round'])
        if len(wire(pack({'agent_structure': {'scoreboard': selected + [r]}}))) <= max_bytes:
            selected.append(r)
    ctx['agent_structure']['scoreboard'] = selected
    ctx['scoreboard_selection'] = dict(version=VERSION, total=len(rows), selected=len(selected),
        complete_history_hash=digest(history), comparison='within_background_only')
    return ctx


def a_feedback(context, history, diagnostics, cfg):
    """A keeps round-level memory and receives exact latest bin diagnostics."""
    from cluster.context_presentation import pack
    ctx = copy.deepcopy(context)
    scored = [r for r in history if (r.get('best_q') or {}).get('q') is not None]
    champions = []
    for s in sorted({background(r) for r in scored}, key=repr):
        champions.append(max((r for r in scored if background(r) == s), key=lambda r: (r['best_q']['q'], r['round'])))
    chosen = {r['round']: r for r in [*history[-3:], *champions]}
    ctx['memory'] = [{k: r.get(k) for k in ('round', 'family', 'branch', 'selected', 'best_q', 'validation_error', 'outcome_counts')}
        | dict(background_scenario=background(r), record_hash=digest(r)) for r in chosen.values()]
    ctx.update(feedback_version=VERSION, feedback_policy=POLICY,
        fit_diagnostics=pack_diagnostics(diagnostics),
        diagnostic_feedback=dict(complete=True, original_hash=digest(diagnostics),
            meaning='Complete latest science/control maps; conditional on their recorded background.'),
        memory_scope='Verified parent history plus this continuation; budget and provenance are cumulative.')
    ctx = pack(ctx)
    if len(encoded(ctx)) > cfg.context_bytes - TRANSPORT_RESERVE:
        raise ValueError('A complete diagnostics exceed context budget; no bins truncated or provider called')
    return ctx


def context_factory(root, base, arm, stop=None):
    from cluster.ac_sm200_20261103 import guarded_context
    from cluster.context_presentation import pack, unpack
    from dm_discovery.joint_search import latest_feedback
    original = guarded_context(root, base, arm, stop)
    def build(cfg, r, inventory, memory, out, contract):
        ctx = unpack(original(cfg, r, inventory, memory, out, contract))
        ctx = bound_scoreboard(ctx, memory)
        ctx.update(feedback_version=VERSION, feedback_policy=POLICY,
            memory_scope='Verified parent history plus this continuation; budget and provenance are cumulative.')
        if arm == 'A':
            return a_feedback(ctx, memory, latest_feedback(memory, out, cfg.search_metric), cfg)
        return pack(ctx)
    return build


_SESSION_LOCK = threading.Lock()


@contextmanager
def feedback_session():
    """Explicit single-coordinator driver scope. Legacy runs use original hooks."""
    from dm_discovery import joint_context as jc, joint_search as js
    if not _SESSION_LOCK.acquire(blocking=False):
        raise RuntimeError('Feedback driver session already active')
    owner = threading.get_ident()
    original_context, original_combinations = jc.bounded_context, js.combination_feedback
    original_relationships = js.compare_relationships
    derived = DerivedHistory()
    def context(base, history, points, diagnostics, cfg, budget_status=None):
        if base.get('feedback_version') != VERSION or threading.get_ident() != owner:
            return original_context(base, history, points, diagnostics, cfg, budget_status)
        view = derived.build(history, points)
        result = bounded_context(base, view, points, diagnostics, cfg, budget_status)
        result['memory_selection']['original_history_hash'] = digest(history)
        result['memory_selection']['derived_history_hash'] = digest(view)
        if len(encoded(result)) > cfg.context_bytes - TRANSPORT_RESERVE:
            raise ValueError('Derived provenance exceeded the reserved context budget')
        return result
    def combinations(current, history, limit=12):
        if threading.get_ident() != owner:
            return original_combinations(current, history, limit)
        return combination_feedback(current, history, limit)
    def relationships(claims, current, history, tolerance=1e-5):
        if threading.get_ident() != owner:
            return original_relationships(claims, current, history, tolerance)
        return compare_relationships(claims, current, history, tolerance)
    jc.bounded_context, js.combination_feedback = context, combinations
    js.compare_relationships = relationships
    try:
        yield
    finally:
        jc.bounded_context, js.combination_feedback = original_context, original_combinations
        js.compare_relationships = original_relationships
        _SESSION_LOCK.release()


# Admission and byte-accounting scaffold retained from frozen joint_context.
def bounded_context(base, history, points, diagnostics, cfg, budget_status=None):
    """Deterministic evidence selection; mandatory contract/maps are never trimmed."""
    if cfg.arm != 'C' or base['arm'] != cfg.arm:
        raise ValueError('Feedback v2 is restricted to C')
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

    related_points = focus_points(points, ctx)
    lanes = layered_candidates(related_points, metric=cfg.search_metric)
    if not (ctx.get('agent_structure') or {}).get('exploration'):
        ctx['coverage']['current_branch'] = None
    ctx['retrieval_scope'] = dict(version=VERSION,
        policy='eligible exploration cells' if (ctx.get('agent_structure') or {}).get('exploration') else 'all family/branch/background groups',
        compiler_placeholder_is_selection=False, available_points=len(related_points))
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
    # The context has only three pair slots. Rotate kind/outcome priorities by
    # proposal number so alphabetical order cannot permanently hide a probe.
    chosen_combos = diverse_comparisons([x for _, x in combos[-120:]], 12, ctx['round']-1)
    source_round = {digest(x): r for r, x in combos}
    candidates = [(source_round[digest(x)], x, 'combination_memory') for x in chosen_combos] + [(r,x,'relationship_memory') for r,x in diverse]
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
    for p in retrieve(related_points,(),cfg.memory_points,cfg.search_metric):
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


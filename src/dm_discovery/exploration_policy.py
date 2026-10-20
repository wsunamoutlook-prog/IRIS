"""Finite, auditable exploration quota; no modification to physical rewards.

Novelty is relative to declared coordinates in this run, not a theorem that two
amplitudes are physically inequivalent. Parameter cells cover m and delta only.
"""
from collections import defaultdict
from fractions import Fraction
import json
import math
import random

from .schemas import digest

VERSION = 'quarter-exploration-1'
MASS_LOG_STEP = .5
DELTA_ASINH_STEP = 1.


def structure_id(item):
    """Polynomial support after exact combination, including free zero leaves.

Free coefficient leaves are formal variables. Thus cancellation of fixed x-x
is removed, while independently variable coefficients are not falsely cancelled.
The expansion cap is a policy limit, never a physical exclusion.
"""
    card = item.card()
    free = sorted(p.path for p in item.coordinates if p.path.startswith(('terms.', 'blocks.')))
    runtime=item.runtime()
    if runtime is not None:
        # For the SUPPORT signature, expose every bound leaf as formally free.
        # Correlations are accounted separately, never by an accidental zero seed.
        free=sorted(set(free)|{b.path for b in runtime.definition.bindings})
    active_paths={p.path for p in item.coordinates}|set(free)
    variables = {p: i + 2 for i, p in enumerate(free)}
    zero = (0,) * (len(free) + 2)
    operations = [0]

    def add(a, b):
        out = dict(a)
        for k, v in b.items():
            out[k] = out.get(k, Fraction(0)) + v
            if not out[k]: del out[k]
        if len(out) > 4096: raise ValueError('Novelty canonicalization budget exceeded; simplify the proposal')
        return out

    def multiply(a, b):
        out = {}
        for k, v in a.items():
            for l, w in b.items():
                operations[0] += 1
                if operations[0] > 100000:
                    raise ValueError('Novelty canonicalization budget exceeded; simplify the proposal')
                key = tuple(x + y for x, y in zip(k, l))
                out[key] = out.get(key, Fraction(0)) + v * w
                if not out[key]: del out[key]
                if len(out) > 4096: raise ValueError('Novelty canonicalization budget exceeded; simplify the proposal')
        return out

    def polynomial(e, path):
        if e.op == 'constant':
            key = list(zero)
            if path + '.value' in variables:
                key[variables[path + '.value']] = 1
                return {tuple(key): Fraction(1)}
            return {zero: Fraction(e.value)} if e.value else {}
        if e.op in ('x', 'y'):
            key = list(zero); key[0 if e.op == 'x' else 1] = 1
            return {tuple(key): Fraction(1)}
        args = [polynomial(a, path + '.args.' + str(i)) for i, a in enumerate(e.args)]
        if e.op == 'add':
            out = {}
            for a in args: out = add(out, a)
        else:
            out = {zero: Fraction(1)}
            for a in (args if e.op == 'multiply' else args * e.power): out = multiply(out, a)
        return out

    base = 'terms' if hasattr(card, 'terms') else 'blocks'
    grouped = {}
    for i, term in enumerate(getattr(card, base)):
        tensor = term.model_dump(mode='json', exclude={'proton', 'neutron', 'proton_imag', 'neutron_imag'})
        for name in ('proton', 'neutron', 'proton_imag', 'neutron_imag'):
            if not hasattr(term, name): continue
            key = json.dumps([tensor, name], sort_keys=True)
            grouped[key] = add(grouped.get(key, {}), polynomial(getattr(term, name), f'{base}.{i}.{name}'))
    support = {k: sorted({(p[0], p[1]) for p in poly}) for k, poly in grouped.items() if poly}
    # Exchange species and vertex-component support are structural; masses and
    # nonzero coupling magnitudes are continuous parameters, not new structures.
    exchanges = []
    for i, e in enumerate(card.exchanges):
        d = e.model_dump(mode='json'); shape = {'kind': d['kind']}
        for key, value in d.items():
            if key == 'kind' or key.endswith('GeV'): continue
            if isinstance(value, (tuple, list)):
                shape[key] = [bool(v) or f'exchanges.{i}.{key}.{j}' in active_paths
                              for j, v in enumerate(value)]
            elif isinstance(value, (int, float)):
                shape[key] = bool(value) or f'exchanges.{i}.{key}' in active_paths
            else: shape[key] = value
        exchanges.append(json.dumps(shape, sort_keys=True))
    return digest(dict(family=item.family, species=card.species,
        branch='elastic' if card.delta_keV == 0 else 'endo' if card.delta_keV > 0 else 'exo',
        support=support, exchanges=sorted(exchanges)))


def parameter_cell(card):
    # Exact elastic is a separate branch. A cell is not an experimental bin.
    m = min(9, max(0, math.floor(math.log10(card.mass_GeV) / MASS_LOG_STEP)))
    d = None if not card.delta_keV else math.floor(math.asinh(abs(card.delta_keV)) / DELTA_ASINH_STEP)
    return f'{m}:{"elastic" if d is None else ("endo" if card.delta_keV > 0 else "exo") + str(d)}'


def cell_bounds(card):
    m, branch = parameter_cell(card).split(':'); m = int(m)
    out = {'mass_GeV': [10**(m * MASS_LOG_STEP), min(100000., 10**((m + 1) * MASS_LOG_STEP))]}
    if branch != 'elastic':
        i = int(branch[4:] if branch.startswith('endo') else branch[3:])
        lo, hi = math.sinh(i * DELTA_ASINH_STEP), math.sinh((i + 1) * DELTA_ASINH_STEP)
        out['delta_keV'] = [lo, min(1000., hi)] if branch.startswith('endo') else [max(-200000., -hi), -lo]
    return out


def archive(memory):
    known = defaultdict(set)
    for row in memory:
        audit = row.get('search_audit', {})
        if audit.get('structure_id'):
            known[audit['structure_id']].update(audit.get('visited_cells', []))
    return dict(known)


def select_context(memory, round_index, config):
    audits = [r['search_audit'] for r in memory if r.get('search_audit')]
    admitted = [a for a in audits if a.get('admitted')]
    explored = sum(a['mode'] == 'explore' for a in admitted)
    # Scheduled slots enforce the attempted quota. Admission debt prevents a
    # rejected exploration from being silently followed by exploitation.
    debt = bool(audits and audits[-1]['mode'] == 'explore' and not audits[-1].get('admitted'))
    mode = 'explore' if (round_index - 1) % 4 == 0 or debt or 4 * explored <= len(admitted) else 'exploit'
    known = archive(memory)
    champions = {}
    for row in memory:
        a = row.get('search_audit', {}); b = row.get('best')
        if not b or not a.get('admitted') or not isinstance(b.get('reward'), (int, float)) or not math.isfinite(b['reward']): continue
        key = a['structure_id']
        if key not in champions or b['reward'] > champions[key]['best']['reward']: champions[key] = row
    ranked = sorted(champions.values(), key=lambda r: (-r['best']['reward'], r['round']))[:8]
    parent = None
    if mode == 'exploit' and ranked:
        chosen = random.Random(config.seed + 7919 * round_index).choices(ranked, weights=[1/(i+1) for i in range(len(ranked))])[0]
        a = chosen['search_audit']
        parent = dict(id='parent', family=chosen['family'], amplitude_json=json.dumps(chosen['best']['card']),
            rationale='Refine this score-selected structure', coordinates=a['coordinates'], normalization=a['normalization'])
        if a.get('fitted_family_candidate'):
            parent=dict(a['fitted_family_candidate'],id='parent',rationale='Refine this score-selected correlated F family')
    elif mode == 'exploit': mode = 'explore'  # no scored parent, no invented reward
    return dict(version=VERSION, mode=mode, minimum_exploration_fraction=.25,
        counts=dict(attempted=len(audits), admitted=len(admitted), admitted_exploration=explored),
        known_structure_ids=sorted(known),
        recent_parameter_cells={k: sorted(v) for k, v in list(known.items())[-8:]},
        selected_parent=parent, selected_parent_structure_id=structure_id_from_row(chosen) if parent else None,
        parent_ranking=[dict(round=r['round'], candidate_id=r['candidate_id'], structure_id=structure_id_from_row(r),
                            reward=r['best']['reward'], rank_weight=1/(i+1)) for i, r in enumerate(ranked)],
        instructions=[
            'Mode is assigned by the coordinator, not chosen by the agent. Exactly one candidate per proposal.',
            'Explore: propose a structure absent from known_structure_ids OR a previously unevaluated mass/splitting cell of that structure. Renaming, float jitter, adding exact zero terms or reordering polynomial ASTs does not count.',
            'For a repeated structure, put the seed in a new cell AND keep its mass/delta DE bounds inside that cell: mass log10 step 0.5, abs(delta/keV) asinh step 1, elastic separate. Full history validates novelty even if recent_parameter_cells is truncated.',
            'Exploit: retain selected_parent spin/species/branch and canonical polynomial/exchange support; optimize approved coefficients, seeds and bounds. Its initial card is the fitted parent. New structures belong in exploration slots.',
            'Parent sampling uses inverse rank among the best eight distinct scored structures; this changes proposal allocation, never the physics reward.',
            'Parameter novelty currently tracks m and delta, not full coefficient-volume coverage. Novel coordinates do not prove a physically new theory. No global optimum or global p-value is certified.'])


def structure_id_from_row(row):
    return row['search_audit']['structure_id']


def check_candidate(item, policy, memory):
    sid = structure_id(item); cell = parameter_cell(item.card()); known = archive(memory)
    kind = 'new_structure' if sid not in known else 'new_mass_splitting_cell' if cell not in known[sid] else 'revisit'
    runtime=item.runtime();family_id=None if runtime is None else runtime.family_id
    used_families={r.get('search_audit',{}).get('family_id') for r in memory if r.get('evaluations',0)>0}
    if family_id and family_id not in used_families:kind='new_registered_family'
    if policy['mode'] == 'explore':
        if kind == 'revisit':
            raise ValueError('Exploration duplicate: this structure and mass/splitting cell have already been evaluated; choose a different structure or a new cell. Structure '+sid+'; visited cells: '+', '.join(sorted(known[sid])))
        if kind == 'new_mass_splitting_cell':
            bounds = cell_bounds(item.card())
            for p in item.coordinates:
                if p.path in bounds:
                    lo, hi = bounds[p.path]
                    if p.lower < lo - 1e-12 * max(1, abs(lo)) or p.upper > hi + 1e-12 * max(1, abs(hi)):
                        raise ValueError('Repeated-structure exploration must confine mass/splitting DE bounds to its new cell: ' + json.dumps(bounds))
    elif sid != policy['selected_parent_structure_id'] or item.normalization != policy['selected_parent']['normalization']:
        raise ValueError('Exploitation must retain the score-selected parent structure; use exploration slots for structural changes')
    if policy['mode']=='exploit':
        from .unified_schema import UnifiedCandidate
        parent_runtime=UnifiedCandidate.model_validate(policy['selected_parent']).runtime()
        parent_id=None if parent_runtime is None else parent_runtime.family_id
        if family_id!=parent_id:raise ValueError('Changing a correlated family belongs in an exploration slot')
    return dict(mode=policy['mode'], admitted=True, novelty=kind, structure_id=sid, seed_cell=cell,
        coordinates=[p.model_dump(mode='json') for p in item.coordinates], normalization=item.normalization,
        selected_parent_structure_id=policy.get('selected_parent_structure_id'),
        **({} if family_id is None else {'family_id':family_id}))


def report(memory):
    audits = [r['search_audit'] for r in memory if r.get('search_audit')]
    explore = [a for a in audits if a['mode'] == 'explore']
    admitted = [a for a in audits if a.get('admitted')]
    novel = [a for a in admitted if a['mode'] == 'explore']
    return dict(version=VERSION, attempted_proposals=len(audits), exploration_attempts=len(explore),
        admitted_proposals=len(admitted), admitted_exploration=len(novel),
        exploration_attempt_fraction=len(explore)/len(audits) if audits else None,
        admitted_exploration_fraction=len(novel)/len(admitted) if admitted else None,
        new_structure_proposals=sum(a.get('novelty') == 'new_structure' for a in novel),
        new_parameter_cell_proposals=sum(a.get('novelty') == 'new_mass_splitting_cell' for a in novel),
        new_registered_family_proposals=sum(a.get('novelty') == 'new_registered_family' for a in novel),
        exploration_de_evaluations=sum(r.get('evaluations', 0) for r in memory if r.get('search_audit', {}).get('mode') == 'explore'),
        exploitation_de_evaluations=sum(r.get('evaluations', 0) for r in memory if r.get('search_audit', {}).get('mode') == 'exploit'),
        assigned_worker_pool='all configured DE workers shared dynamically; no dedicated exploration CPUs',
        global_optimum_certified=False)


def adapt_mock(proposal, context):
    """Deterministic policy fixture, not live reasoning or new physics evidence."""
    from .unified_schema import UnifiedCandidate, Coordinate
    policy = context['search_policy']; n = context['round']
    if policy['mode'] == 'exploit':
        d = dict(policy['selected_parent'], id=f'mock_r{n}', rationale='Mock: refine the score-selected parent')
        proposal['candidates'] = [d]
    else:
        # Mixed spins, with explicit cell stepping after structural novelty is
        # exhausted. All changes stay inside the existing native grammar.
        item = UnifiedCandidate.model_validate(proposal['candidates'][0])
        sid = structure_id(item)
        if sid in policy['known_structure_ids']:
            seen = set(policy['recent_parameter_cells'].get(sid, []))
            cells_available = sid in policy['recent_parameter_cells']
            data = item.card().model_dump(mode='json')
            found = False
            for i in range(10) if cells_available else ():
                data['mass_GeV'] = 10**((i + .5) * MASS_LOG_STEP)
                try:
                    card = type(item.card()).model_validate(data)
                    if parameter_cell(card) in seen: continue
                    bounds = cell_bounds(card)
                    coords = [Coordinate(path='mass_GeV', lower=bounds['mass_GeV'][0], upper=bounds['mass_GeV'][1])]
                    item = UnifiedCandidate.model_validate(dict(item.model_dump(), amplitude_json=card.model_dump_json(), coordinates=coords))
                    found = True
                    break
                except ValueError: continue
            if not found:
                # Finite mock fixture only. The live provider retains the full
                # native AST grammar; these are not the production menu.
                from .fermion_space import FermionSpace, ComplexBlock
                from .f_matching import term
                for mask in range(1, 256):
                    blocks=tuple(ComplexBlock(contact=term(label)) for i,label in enumerate(('SS','SP','PS','PP','VV','VA','AV','AA')) if mask & (1 << i))
                    card=FermionSpace(name='mock_novel_combination',mass_GeV=1800.,blocks=blocks)
                    trial=UnifiedCandidate(id=f'mock_r{n}',family='fermion_local',amplitude_json=card.model_dump_json(),
                        rationale='Finite mock combination for allocation tests',coordinates=(Coordinate(path='mass_GeV',lower=1.,upper=100000.),))
                    if structure_id(trial) not in policy['known_structure_ids']:
                        item=trial;break
            proposal['candidates'] = [item.model_dump(mode='json')]
    proposal['strategy'] = 'Deterministic mock assigned ' + policy['mode'] + '; not a live AI result'
    return proposal

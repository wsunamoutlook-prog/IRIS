"""Coverage-constrained agent structure selection for opt-in A and C.

Cells are resource-allocation categories, not an enumeration of theories or
physical exclusions. Historical fixed/frontier protocols do not use this module.
"""
import copy
from collections import Counter

from .schemas import digest
from .joint_policy import structure_id
from .novel_theory import witnessed
from .three_spin_policy import FAMILIES, base_context, policy, response_schema as native_schema
from .contact_search import BRANCHES

VERSION = 'A-agent-structure-1'
C_VERSION = 'C-agent-structure-1'
POLICIES = ('agent_structure_v1', 'agent_structure_c_v1')


def cells(detail):
    if detail not in ('27', '54'):
        raise ValueError('Coverage detail must be explicitly 27 or 54')
    variants = [('C', 'any', None), ('P', 'none', None), ('CP', 'any', None)]
    if detail == '54':
        variants = [('C', 'single', None), ('C', 'multi', None),
                    ('P', 'none', 1), ('P', 'none', 2),
                    ('CP', 'single', None), ('CP', 'multi', None)]
    # Alternate families and branches while visiting category strata.
    return [dict(id=f'{f}:{b}:{kind}:{size}:{n or "any"}', family=f, branch=b,
                 interaction_class=kind, contact_cardinality=size, pole_count=n)
            for kind, size, n in variants for b in BRANCHES for f in FAMILIES]


def contains(cell, family, branch, selected, pole_count):
    n = len(selected)
    kind = ('C' if n else '') + ('P' if pole_count else '')
    size = cell['contact_cardinality']
    return (cell['family'] == family and cell['branch'] == branch
            and cell['interaction_class'] == kind and 0 <= pole_count <= 2
            and (cell['pole_count'] is None or cell['pole_count'] == pole_count)
            and (size == 'any' or size == 'none' and n == 0
                 or size == 'single' and n == 1 or size == 'multi' and n >= 2))


def coverage(history, category_cells, points_per_round, *, separate_backgrounds=False):
    rows = {c['id']: dict(completed_batches=0, scored_points=0, outcomes={},
                          structure_ids=[], best=None) for c in category_cells}
    for r in history:
        # Parse/API failures and unfinished batches cannot satisfy startup.
        if not r.get('points_ref') or r.get('evaluations') != points_per_round:
            continue
        selected, poles = r.get('selected', []), r.get('poles', [])
        family, branch = r.get('family'), r.get('branch')
        matches = [c for c in category_cells if contains(c, family, branch, selected, len(poles))]
        if len(matches) != 1:
            raise ValueError('Completed structure has no unique coverage category')
        from .novel_theory import descriptor
        sid = descriptor(family, branch, selected, len(poles))['structure_id']
        if r.get('structure_id') != sid:
            raise ValueError('Coverage structure identity differs from archived support')
        counts = r.get('outcome_counts', {})
        if any(type(v) is not int or v < 0 for v in counts.values()) or sum(counts.values()) != points_per_round:
            raise ValueError('Coverage requires complete point outcome accounting')
        row = rows[matches[0]['id']]
        row['completed_batches'] += 1
        row['scored_points'] += counts.get('scored', 0)
        row['outcomes'] = dict(Counter(row['outcomes']) + Counter(counts))
        if sid not in row['structure_ids']:
            row['structure_ids'].append(sid)
        best = r.get('best_q')
        if best and best.get('status') == 'scored' and best.get('q') is not None:
            value=dict(round=r['round'], q=best['q'], reward=best.get('reward'))
            if separate_backgrounds:
                scenario=r['sm_choice']['scenario']
                old=row.setdefault('best_by_background',{}).get(scenario)
                if old is None or best['q']>old['q']:row['best_by_background'][scenario]=value
            elif row['best'] is None or best['q'] > row['best']['q']:
                row['best'] = value
    return rows


def category_size(cell, allowed):
    # Dynamic polynomial counts by contact cardinality; no huge enumeration.
    counts = [1]
    for r in allowed:
        degree_choices = r['max_degree'] + 1
        counts = [counts[0]] + [counts[k] + degree_choices*counts[k-1]
                    for k in range(1, len(counts))] + [degree_choices*counts[-1]]
    size = cell['contact_cardinality']
    n = counts[1] if size == 'single' else sum(counts[2:]) if size == 'multi' else sum(counts[1:])
    if cell['interaction_class'] == 'P':
        return 1 if cell['pole_count'] else 2
    return n * (2 if cell['interaction_class'] == 'CP' else 1)


def build_context(cfg, r, inventory, history, out, contract, *, detail):
    if cfg.structure_policy not in POLICIES:
        raise ValueError('Agent structure context requires its explicit protocol')
    version = C_VERSION if cfg.arm == 'C' else VERSION
    category_cells = cells(detail)
    allowed = {(f,b): witnessed(inventory,f,b) for f in FAMILIES for b in BRANCHES}
    if any(category_size(c, allowed[c['family'],c['branch']]) == 0 for c in category_cells):
        raise ValueError('Requested coverage contains an unavailable category; no silent removal')
    counts = coverage(history, category_cells, cfg.points_per_round,separate_backgrounds=cfg.sm_competition)
    missing = [c for c in category_cells if counts[c['id']]['completed_batches'] == 0]
    startup = bool(missing)
    # This proposal-index clock is never reset by a rejection or a preference.
    dm_attempt = 1+sum(not row.get('sm_choice') or row['sm_choice']['kind']=='dm_plus_background' for row in history) if cfg.sm_competition else r
    explore = startup or (dm_attempt-1) % 4 == 0
    if explore:
        minimum = min(counts[c['id']]['completed_batches'] for c in category_cells)
        eligible = [c for c in category_cells if counts[c['id']]['completed_batches'] == minimum]
        # Failed proposals rotate rather than pinning every spin behind one failure.
        attempts = Counter(row.get('policy', {}).get('agent_structure_cell') for row in history
                           if not row.get('sm_choice') or row['sm_choice']['kind']=='dm_plus_background')
        cell = min(eligible, key=lambda c: (attempts[c['id']], category_cells.index(c)))
        choices = [cell]
    else:
        choices = category_cells
        cell = choices[0]  # compiler/example context only, NOT an agent constraint
    legacy_cfg = cfg.model_copy(update={'structure_policy':'interleaved_v1'})
    pol = policy(legacy_cfg, r, inventory, history)
    pol.update(family=cell['family'], spin={'scalar':0.,'fermion':.5,'vector':1.}[cell['family']],
        branch=cell['branch'], allowed=allowed[cell['family'],cell['branch']],
        forced_support=None, forced_degrees=None, forced_pole_ids=None,
        forced_interaction_class=None, suggested_support=[], K=None, stratum='agent_choice',
        phase='category_coverage' if startup else 'adaptive_agent_structure',
        exploration=explore, policy_version=version, startup_slots=None,
        minimum_long_run_spin_fraction=None, contact_cardinality_schedule='agent_selected',
        planned_contact_K=None, planned_contact_stratum='agent_selected',
        agent_structure_cell=cell['id'] if explore else None,
        suggested_interaction_class=cell['interaction_class'],
        suggested_pole_count=cell['pole_count'] or (0 if cell['interaction_class']=='C' else 1),
        unavailable_constructions=[], minimum_exploration_fraction=.25,
        sampling_measure='Agent selects structures within a required coverage category on exploration; all covered categories are available for exploitation.')
    ctx = base_context(legacy_cfg, r, inventory, history, out, contract, policy_override=pol)
    registry = []
    for f in FAMILIES:
        for row in inventory:
            if row['family'] != f:
                continue
            branches = [b for b in BRANCHES if any(v['id']==row['id'] for v in allowed[f,b])]
            if branches:
                registry.append({**{k:row[k] for k in ('id','family','tensor','max_degree')},
                                 'pilot_branches':branches})
    scoreboard = [dict(round=row['round'], background_scenario=row.get('sm_choice',{}).get('scenario'), family=row.get('family'), branch=row.get('branch'),
        support=[[s['tensor_id'],s['degree']] for s in row.get('selected',[])],
        poles=len(row.get('poles',[])), structure_id=row.get('structure_id'),
        evaluations=row.get('evaluations',0), outcomes=row.get('outcome_counts',{}),
        q=(row.get('best_q') or {}).get('q'), reward=(row.get('best_q') or {}).get('reward'),
        validation_error=row.get('validation_error'), provider_failure=row.get('provider_failure'),
        record_hash=digest(row)) for row in history]
    ctx['agent_structure'] = dict(version=version, detail=detail, startup=startup,
        exploration=explore, eligible_cells=choices, coverage=counts,
        total_cells=len(category_cells), completed_cells=len(category_cells)-len(missing),
        registry=registry, scoreboard=scoreboard,
        category_universe_sizes={c['id']:str(category_size(c,allowed[c['family'],c['branch']])) for c in choices},
        meaning='Completed category batches are attempts, not exhaustive theory coverage or physical exclusions. Scored outcomes are tracked separately.',
        exploration_rule='Startup covers every declared category with a full DM batch. Thereafter DM-attempt indices 1 mod 4 are exploration; rejected DM attempts count and background-only rounds cannot consume this clock. Failures do not refund calls.',
        preference_rule='After coverage, choose any eligible family/branch/structure using this run evidence AND physical hypotheses. No automatic score-to-structure substitution.',
        repeat_rule='Exploration chooses an unseen declared structure within its category while one remains; locally exhausted pure-pole categories allow explicit revisits.')
    ctx['allocation_protocol'] = dict(adaptive=True, unit='structure category',dm_attempt_index=dm_attempt,
        startup='Full category coverage before preference concentration',
        agent_chooses=['family and branch among eligible cells','contact support','legal degrees','registered pole count','one parameter seed'],
        coordinator_chooses='Under-covered exploration category only; no fixed contact IDs or degrees',
        minimum_structural_exploration_fraction=.25)
    ctx['response_instructions'] = (
        'Return exactly one native parameter point a0 and required top-level family and branch. '
        'Choose a cell from agent_structure.eligible_cells, then choose your own contact IDs, legal degrees, '
        'zero/one/two registered scalar t poles, and parameter seed using the registry for that family/branch. '
        'policy.family/branch/allowed are an example compiler context on exploitation, not a fixed structure. '
        'There is no fixed support or degree pattern. During exploration obey the displayed category cardinality/pole-count limits. '
        'After category coverage you may favor promising theories using measured q, its event/auxiliary contributions, '
        'and physical reasoning; uncertainty and untested combinations remain explicit. '
        f'DE optimizes continuous parameters within your chosen structure, with {cfg.points_per_round} total attempts; it cannot add omitted terms. '
        'Use new mode for an unseen structural signature or revisit with its exact prior structure_id. '
        'Exploration forbids a repeat until that category has no unseen declared structures. '
        'Use allocation_update=null and empty k_weights, structure_weights, relationships: choose directly, not via weights. '
        'Keep a concise rationale. Read the complete coverage scoreboard and recent error feedback. '
        'No loops, undeclared physics, executable text, fabricated scores, changes to data/background/response/unitarity, or extra budgets.')
    ctx['grammar'].update(instructions=ctx['response_instructions'],
        scope='Choose the family and scattering branch explicitly from agent_structure.eligible_cells; registry entries and derivative limits remain binding.')
    ctx['de_allocation'] = dict(total_parameter_attempts=cfg.points_per_round,
        population=cfg.population, maximum_generations=cfg.generations, agent_initial_seeds=1,
        broad_initial_points=cfg.population-1, polish=False, updating='deferred',
        early_convergence_remainder='Independent broad draws labelled budget_fill',
        historical_fitted_parameters_imported=False,
        structural_exploration_is_not_parameter_fraction=True)
    if cfg.arm == 'C':
        ctx.pop('de_allocation')
        ctx['explicit_agent_point_requirement'] = 750
        ctx['allocation_protocol']['agent_chooses'][-1] = '750 distinct explicit parameter points'
        ctx['response_instructions'] = (
            'Return required top-level family and branch and exactly 750 distinct explicit parameter points, '
            'all with one structure. Choose a cell from agent_structure.eligible_cells, then compose your own '
            'contact support, legal degrees and zero/one/two registered scalar t poles using the registry. '
            'policy.family/branch/allowed are an example compiler context on exploitation, not restrictions. '
            'No generated frontier or fixed list of theories restricts your choices. Exploration constrains '
            'only the category and prefers unseen signatures within it. After category coverage, choose '
            'promising structures or explicitly revisit evaluated ones without exhausting the global space. '
            'Use within-run evidence AND physical reasoning, including hypotheses for untested regions. '
            'Maximize q, keep reward and event/auxiliary contributions distinct. '
            'No DE or intra-batch feedback: all 750 points are chosen before scoring; the coordinator adds '
            '250 separately labelled broad draws. Missing LLM points are NEVER filled. '
            'Use new or revisit mode with the exact prior structure_id; allocation_update=null and empty weights. '
            'Optional relationships must predict batch/history comparisons before measurement and consume '
            'ordinary batch points. Keep a concise rationale. Read complete diagnostics and mandatory error feedback. '
            'No loops, new physics, executable code, fabricated scores, or changes to data/background/response/unitarity/budgets.')
        ctx['grammar']['instructions'] = ctx['response_instructions']
    if cfg.sm_competition:
        from .sm_competition import add_context
        ctx=add_context(ctx,history)
    return ctx


def response_schema():
    schema = native_schema(True)
    schema['properties'].update(family=dict(type='string',enum=list(FAMILIES)),
                                branch=dict(type='string',enum=list(BRANCHES)))
    schema['required'] = list(schema['properties'])
    return schema


def resolve(raw, context, cfg, history_structures):
    """Validate the choice, then bind the unchanged native compiler to it."""
    if cfg.structure_policy not in POLICIES or not context.get('agent_structure'):
        raise ValueError('Missing agent structural protocol')
    from .three_spin_policy import proposal_class
    if not isinstance(raw,dict) or set(raw) != set(response_schema()['properties']):
        raise ValueError('Agent structure proposal fields differ from schema')
    family, branch = raw['family'], raw['branch']
    if family not in FAMILIES or branch not in BRANCHES:
        raise ValueError('Unknown family or scattering branch')
    native = {k:v for k,v in raw.items() if k not in ('family','branch')}
    proposal = proposal_class(True).model_validate(native)
    if proposal.round != context['round'] or proposal.memory_hash != context['memory_hash']:
        raise ValueError('Stale round or memory hash')
    if len(proposal.points) != cfg.agent_points:
        raise ValueError(f'{cfg.arm} requires exactly {cfg.agent_points} explicit points')
    if cfg.arm == 'C' and context.get('explicit_agent_point_requirement') != 750:
        raise ValueError('C requires the explicit 750-point protocol')
    if proposal.mode == 'weighted' or proposal.allocation_update or proposal.k_weights or proposal.structure_weights or (cfg.arm == 'A' and proposal.relationships):
        raise ValueError('Choose the structure directly; weight updates and unrecorded comparisons are disabled')
    point = proposal.points[0]
    spec = context['agent_structure']
    matches = [c for c in spec['eligible_cells'] if contains(c,family,branch,point.selected,len(point.poles))]
    if len(matches) != 1:
        raise ValueError('Structure must obey one eligible coverage category')
    cell = matches[0]
    sid = structure_id(branch,point,family)
    seen = spec['coverage'][cell['id']]['structure_ids']
    if sid in history_structures and proposal.mode != 'revisit':
        raise ValueError('An evaluated structure requires explicit revisit provenance')
    if spec['exploration'] and sid in history_structures and len(seen) < int(spec['category_universe_sizes'][cell['id']]):
        raise ValueError('Explore a new structure while this category has unseen choices')
    ctx = copy.deepcopy(context)
    allowed = [row for row in spec['registry'] if row['family']==family and branch in row['pilot_branches']]
    ctx['policy'].update(family=family,spin={'scalar':0.,'fermion':.5,'vector':1.}[family],
        branch=branch,allowed=allowed,agent_structure_cell=cell['id'],K=len(point.selected),
        stratum=cell['contact_cardinality'],suggested_support=[s.tensor_id for s in point.selected],
        suggested_interaction_class=cell['interaction_class'],suggested_pole_count=len(point.poles))
    ctx['agent_selection'] = dict(version=C_VERSION if cfg.arm == 'C' else VERSION, family=family, branch=branch,
        cell_id=cell['id'], structure_id=sid, request_context_hash=digest(context),
        selected_by='agent', forced_support=False, forced_degrees=False)
    return native, ctx


def mock_proposal(context):
    """Offline protocol fixture only; not a demonstration of agent learning."""
    from .three_spin_poles import mock_proposal as native_mock
    ctx = copy.deepcopy(context)
    cell = ctx['agent_structure']['eligible_cells'][0]
    allowed = [r for r in ctx['agent_structure']['registry']
               if r['family']==cell['family'] and cell['branch'] in r['pilot_branches']]
    k = 0 if cell['interaction_class']=='P' else 2 if cell['contact_cardinality']=='multi' else 1
    ctx['policy'].update(family=cell['family'],branch=cell['branch'],allowed=allowed,
        forced_support=[r['id'] for r in allowed[:k]],
        suggested_interaction_class=cell['interaction_class'],
        suggested_pole_count=cell['pole_count'] or (0 if cell['interaction_class']=='C' else 1))
    raw = native_mock(ctx)
    raw.update(family=cell['family'],branch=cell['branch'],relationships=[],
               rationale='Synthetic protocol fixture; no empirical learning-performance claim.')
    return raw

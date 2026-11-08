"""Flat named-base C transport with agent-selected spin, branch and support.

All supplied points are validated before pre-score subsampling. This module
never evaluates physics, synthesizes missing points, or calls a provider.
"""
import copy
from collections import Counter

from dm_discovery.agent_structure import C_VERSION, resolve
from dm_discovery.contact_search import BRANCHES, Selection
from dm_discovery.joint_policy import JointConfig, ParameterPoint
from dm_discovery.joint_transport import decode_wire
from dm_discovery.three_spin_policy import FAMILIES, proposal_class, materialize_point
from dm_discovery.three_spin_poles import FIELDS, Pole

VERSION = 'C-agent-structure-flat-1'
CONTACT_FIELDS = ('proton0','neutron0','proton1','neutron1')


def is_agent_c(context):
    return context.get('agent_structure',{}).get('version') == C_VERSION


def coordinate_contract(context):
    """Numeric index tables cover any legal support, not a menu of theories."""
    sizes = Counter(row['family'] for row in context['agent_structure']['registry'])
    nc = min(64,max(sizes.values()))
    def bounds(cls,fields):
        props=cls.model_json_schema()['properties']
        return {k:[props[k]['minimum'],props[k]['maximum']] for k in fields}
    return dict(version=VERSION,contact_fields=list(CONTACT_FIELDS),pole_fields=list(FIELDS),
        leading_indices={'mass_GeV':0,'splitting_coordinate':1},
        contact_index_tables=[list(range(2+4*i,6+4*i)) for i in range(nc)],
        pole_index_tables={str(n):[list(range(2+4*n+7*j,9+4*n+7*j)) for j in range(2)] for n in range(nc+1)},
        bounds=dict(leading=bounds(ParameterPoint,('mass_GeV','splitting_coordinate')),
                    contacts=bounds(Selection,CONTACT_FIELDS),poles=bounds(Pole,FIELDS)),
        interpretation='Choose support in your own explicit order. Table entry i indexes support[i]; '
            'pole_index_tables[str(len(support))][j] indexes phi0/phi1 in order. '
            'Width is 2+4*len(support)+7*len(pole_support). Named contacts and poles follow that same order. '
            'These tables list coordinates, not allowed theories; use the family/branch registry for eligibility.',
        fixed_zeros='For every degree-zero contact, proton1 and neutron1 are exactly zero in base AND patches. '
            'For scalar/vector DM every pole dark_p is exactly zero. Fermion dark_p is allowed. '
            'Elastic splitting_coordinate is exactly zero; endo/exo require 0 < splitting_coordinate <= 1. '
            'All rows share the same support, degrees and pole IDs. No inferred, clipped or omitted base values.')


def wire_schema(context):
    from cluster.joint_sonnet import novel_flat_schema
    schema=novel_flat_schema(context)
    schema['properties'].update(family=dict(type='string',enum=list(FAMILIES)),
                                branch=dict(type='string',enum=list(BRANCHES)))
    # The example compiler family must not forbid a later fermion choice.
    schema['properties']['base_row']['properties']['poles']['items']['properties']['dark_p'].pop('const',None)
    schema['required']=list(schema['properties'])
    return schema


def prepare(context):
    from dm_discovery.joint_transport import wire_context
    if not is_agent_c(context) or context['arm']!='C' or context.get('explicit_agent_point_requirement')!=750:
        raise ValueError('Missing strict C agent structural transport contract')
    ctx=wire_context(context)
    guide=ctx.pop('proposal_coordinate_contract')
    if guide != coordinate_contract(context):
        raise ValueError('Changed universal coordinate contract')
    ctx['wire_format']=dict(version=VERSION,coordinate_contract=guide,
        base_row='Named object {mass_GeV, splitting_coordinate, contacts, poles}. Every listed field is required. '
            'Contacts contain proton0,neutron0,proton1,neutron1; poles contain the seven named pole_fields. '
            'Use [] for absent contacts/poles. No vector-form base, inferred defaults, or arbitrary key ordering.',
        rows_layout=dict(format='single_flat_array',required_unique=750,maximum_supplied=1500),
        row='rows is a flat array of explicit [integer_index,value,...] patches into the named base. '
            'Empty [] means the base point once. rows[0] is a0; rows[1] is a1; and so on.',
        exact='Explicitly supply 750 distinct valid points for your chosen structure. '
            'No formulas, loops, ellipses or omitted rows. Fewer than 750 unique points rejects the proposal; no refill.',
        selection='All supplied rows pass native family/branch/support/bounds validation BEFORE selection. '
            'If more than 750 unique valid points are supplied (up to 1500 raw rows), retain a0 and relationship '
            'endpoints, then use the declared seeded sampling without scores. Duplicate rows are aliases, never extra points. '
            'Only 250 additional baseline broad points are generated. No DE or intra-batch feedback.',
        labels='After subsampling, batch endpoints are remapped; history references are unchanged.')
    return ctx,wire_schema(context)


def normalize(wire,context):
    from cluster.joint_sonnet import expand_named_base, normalize_novel_C_wire
    if not is_agent_c(context) or context.get('explicit_agent_point_requirement') != 750:
        raise ValueError('Missing strict C agent structural transport contract')
    if not isinstance(wire,dict) or set(wire)!=set(wire_schema(context)['properties']):
        raise ValueError('C agent structure wire fields differ from schema')
    family,branch=wire['family'],wire['branch']
    if family not in FAMILIES or branch not in BRANCHES:
        raise ValueError('Unknown family or scattering branch')
    if not any(c['family']==family and c['branch']==branch for c in context['agent_structure']['eligible_cells']):
        raise ValueError('Family/branch outside eligible coverage categories')
    if not isinstance(wire['base_row'],dict):
        raise ValueError('C agent structure requires an explicit named base')
    native={k:v for k,v in wire.items() if k not in ('family','branch')}
    flat=expand_named_base(native)
    rows=flat['rows']
    if not isinstance(rows,list) or not 750<=len(rows)<=1500:
        raise ValueError('Need 750..1500 explicit rows before unique-point validation; no refill')
    bound=copy.deepcopy(context)
    bound['policy'].update(family=family,branch=branch,spin={'scalar':0.,'fermion':.5,'vector':1.}[family],
        allowed=[r for r in context['agent_structure']['registry'] if r['family']==family and branch in r['pilot_branches']])
    # Validate even extras that the deterministic selector will not retain.
    # Materialization only compiles typed candidates; it does not run matching,
    # detector response, likelihood, or any physical score.
    for start in range(0,len(rows),750):
        chunk=rows[start:start+750]
        chunk_ctx=copy.deepcopy(bound);chunk_ctx['optimizer']['agent_batch']=len(chunk)
        decoded=decode_wire(dict(flat,rows=chunk,relationships=[]),chunk_ctx)
        p=proposal_class(True).model_validate(decoded)
        for point in p.points:
            materialize_point(point,bound,'transport_check',p.rationale)
    full,audit=normalize_novel_C_wire(native,bound)
    full.update(family=family,branch=branch)
    cfg=JointConfig(arm='C',theory_scope='three_spin_contact',pole_search=True,
        structure_policy='agent_structure_c_v1',batch_size=1000,point_budget=1000)
    seen={sid for row in context['agent_structure']['coverage'].values() for sid in row['structure_ids']}
    resolve(full,context,cfg,seen)
    audit.update(structure_transport_version=VERSION,all_supplied_rows_native_validated=True)
    return full,audit

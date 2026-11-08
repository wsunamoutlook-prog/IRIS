"""Lossless C base-row/explicit-overrides transport.

No checkpoint migration here. Known truncated proposals are unscored; unknown
transport outcomes still stop dispatch to prevent duplicate paid requests.
"""
import copy
import json
import math
from pathlib import Path
from .agent_providers import strict_json
from .amplitude_agent import immutable
from .contact_claude import ClaudeContactProvider, MODEL, http
from .joint_policy import JointProposal, response_schema
from .schemas import digest
VERSION = 'C-shared-structure-base-overrides-3'


def wire_schema(three_spin=False,poles=False):
    if three_spin:
        from .three_spin_policy import response_schema as factory
        schema=factory(poles)
    else:schema = response_schema()
    schema['properties'].pop('points')
    schema['properties']['support'] = dict(type='array', items=dict(type='object',
        properties=dict(tensor_id=dict(type='string'), degree=dict(type='integer')),
        required=['tensor_id', 'degree'], additionalProperties=False))
    schema['properties']['rows'] = dict(type='array', items=dict(type='array', items=dict(type='number')))
    schema['properties']['base_row'] = dict(type='array', items=dict(type='number'))
    if poles:
        schema['properties']['pole_support']=dict(type='array',items=dict(type='string',enum=['phi0','phi1']))
    schema['required'] = list(schema['properties'])
    # Remove unused long-point definitions from the request, keeping weights
    # and relationship schemas. This does not change their validators.
    for name in ('ParameterPoint', 'Selection', 'PolePoint', 'Pole'):
        schema.get('$defs', {}).pop(name, None)
    return schema


def wire_context(context):
    if context.get('arm')!='C' and not (context.get('arm')=='B' and context.get('theory_scope')=='three_spin_contact'):
        raise ValueError('Compact transport is restricted to C and unified three-spin B')
    out = copy.deepcopy(context)
    n = context['optimizer']['agent_batch']
    out['wire_format'] = dict(version=VERSION, required_rows=n,
        support='Declare the shared ordered [{tensor_id,degree},...] once. All rows use exactly this order.',
        base_row='One complete [mass_GeV, splitting_coordinate, proton0_0, neutron0_0, proton1_0, neutron1_0, ...four coefficients per support item...] vector.',
        row='Each rows entry is [index0, replacement_value0, index1, replacement_value1, ...]. Indices are unique zero-based integers into base_row. Unlisted coordinates explicitly equal base_row, NOT the previous row. An empty row means exactly base_row.',
        labels='Rows have automatic labels a0, a1, ...; use batch:a0 etc in relationships. Do not output labels.',
        exact='Output exactly '+str(n)+' explicit rows whose decoded parameter points are distinct. Never interpolate, use code, or omit a row. Correlated probes can override only the coordinates being varied; arbitrary dense overrides are also legal.',
        precision='Ordinary JSON numbers with enough precision for your intended parameters; avoid unnecessary decimal digits.',
        unchanged='All original physical bounds, forced support, memory, weights and relationship rules still apply. Degree zero requires proton1=neutron1=0.',
        size='Use base_row and explicit replacements to avoid repeating unchanged coefficients. Keep rationale concise. Do not reproduce bin arrays or narrate every row; dense arbitrary overrides can still hit the output ceiling.')
    if context.get('pole_search'):
        out['wire_format'].update(pole_support='Ordered [] / [phi0] / [phi0,phi1]. Contact support may be empty only with nonempty poles.',
            base_row='[mass_GeV, splitting_coordinate, four contact coefficients per support item as above, then seven values per pole: mass_GeV,dark_s,dark_p,proton_s,proton_p,neutron_s,neutron_p]. Scalar/vector dark_p=0.',
            pole_rule='Exactly these explicit endpoints and propagators; no extra residues or loops. The same pole_support applies to every row.')
    # All original feedback and memory values survive unchanged.
    if len(json.dumps(out, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()) > 300000:
        raise ValueError('Essential context plus compact-wire instructions exceeds original limit')
    return out


def decode_wire(raw, context):
    enabled=context.get('pole_search',False)
    if not isinstance(raw, dict) or set(raw) != set(wire_schema(context.get('theory_scope')=='three_spin_contact',enabled)['properties']):
        raise ValueError('Compact proposal keys differ from schema')
    support = raw['support']; rows = raw['rows']; base = raw['base_row']
    if not isinstance(support, list) or not (0 if enabled else 1) <= len(support) <= (64 if context.get('theory_scope')=='three_spin_contact' else 48):
        raise ValueError('Invalid shared support')
    for entry in support:
        if (not isinstance(entry, dict) or set(entry) != {'tensor_id', 'degree'}
                or not isinstance(entry['tensor_id'], str)
                or type(entry['degree']) is not int or entry['degree'] not in (0, 1)):
            raise ValueError('Invalid shared support entry')
    if len({s['tensor_id'] for s in support}) != len(support):
        raise ValueError('Duplicate shared support')
    if not isinstance(rows, list) or len(rows) != context['optimizer']['agent_batch']:
        raise ValueError(f"Exactly {context['optimizer']['agent_batch']} numeric rows required")
    pole_ids=raw.get('pole_support',[])
    if enabled and (not isinstance(pole_ids,list) or len(pole_ids)>2 or pole_ids!=['phi'+str(i) for i in range(len(pole_ids))]):
        raise ValueError('Invalid ordered pole support')
    if not support and not pole_ids:raise ValueError('Empty shared support')
    width=2+4*len(support)+7*len(pole_ids)
    if not isinstance(base,list) or len(base)!=width or any(
            type(v) not in (int,float) or not math.isfinite(v) for v in base):
        raise ValueError('Base row must specify every finite numeric coordinate')
    for i,entry in enumerate(support):
        if entry['degree']==0 and (base[4+4*i]!=0 or base[5+4*i]!=0):
            raise ValueError('Degree-zero base derivatives must be zero')
    points = []
    for index, patch in enumerate(rows):
        if not isinstance(patch,list) or len(patch)%2 or len(patch)>2*width:
            raise ValueError('Overrides require index/value pairs within the row width')
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in patch):
            raise ValueError('Rows require finite JSON numbers; no booleans or expressions')
        indices=patch[::2]
        if any(type(i) is not int or not 0<=i<width for i in indices) or len(set(indices))!=len(indices):
            raise ValueError('Override indices must be unique bounded integers')
        row=list(base)
        for i,v in zip(indices,patch[1::2]):row[i]=v
        selected = []
        for i, entry in enumerate(support):
            p0, n0, p1, n1 = row[2+4*i:6+4*i]
            if entry['degree'] == 0 and (p1 != 0 or n1 != 0):
                raise ValueError('Degree-zero derivative coefficients must be zero')
            selected.append(dict(entry, proton0=p0, neutron0=n0, proton1=p1, neutron1=n1))
        point=dict(label='a'+str(index), mass_GeV=row[0], splitting_coordinate=row[1], selected=selected)
        if enabled:
            from .three_spin_poles import FIELDS
            start=2+4*len(support)
            point['poles']=[dict(id=key,**dict(zip(FIELDS,row[start+7*i:start+7*(i+1)]))) for i,key in enumerate(pole_ids)]
        points.append(point)
    full = {k:v for k,v in raw.items() if k not in ('support', 'rows', 'base_row','pole_support')}
    full['points'] = points
    if context.get('theory_scope')=='three_spin_contact':
        from .three_spin_policy import proposal_class
        proposal=proposal_class(enabled).model_validate(full)
    else:proposal = JointProposal.model_validate(full)
    if proposal.round != context['round'] or proposal.memory_hash != context['memory_hash']:
        raise ValueError('Stale round or memory hash')
    # Existing graph validation still enforces duplicate-point, forced-support,
    # branch, degree, relationship and all amplitude/physical conditions.
    return proposal.model_dump(mode='json')


def encode_proposal(proposal):
    """Deterministic lossless inverse, for tests/export; never generates points."""
    raw=copy.deepcopy(proposal);points=raw.pop('points')
    if not points:raise ValueError('No points to encode')
    support=[{k:s[k] for k in ('tensor_id','degree')} for s in points[0]['selected']]
    enabled='poles' in points[0]
    pole_ids=[p['id'] for p in points[0].get('poles',[])]
    vectors=[]
    for index,p in enumerate(points):
        if p['label']!='a'+str(index):raise ValueError('Compact labels must be a0, a1, ...')
        if [{k:s[k] for k in ('tensor_id','degree')} for s in p['selected']]!=support:
            raise ValueError('Rows must share ordered support')
        row=[p['mass_GeV'],p['splitting_coordinate']]+[s[k] for s in p['selected']
            for k in ('proton0','neutron0','proton1','neutron1')]
        if enabled:
            from .three_spin_poles import FIELDS
            if [x['id'] for x in p['poles']]!=pole_ids:raise ValueError('Rows must share pole support')
            row.extend(x[k] for x in p['poles'] for k in FIELDS)
        vectors.append(row)
    base=vectors[0]
    raw.update(support=support,base_row=base,
               rows=[[z for i,v in enumerate(row) if v!=base[i] for z in (i,v)] for row in vectors])
    if enabled:raw['pole_support']=pole_ids
    return raw


class CompactCProvider(ClaudeContactProvider):
    def __init__(self, *, audit_dir=None, transport=None, **kwargs):
        self.audit_dir = None if audit_dir is None else Path(audit_dir)
        self.response_meta = None
        backend = transport or http
        def observed(path, key, payload=None):
            value = backend(path, key, payload)
            if payload is not None and isinstance(value, dict):
                # Never retain hidden thinking, secret headers, or raw transport.
                self.response_meta = dict(model=value.get('model'), stop_reason=value.get('stop_reason'),
                                          has_stop_details=bool(value.get('stop_details')))
            return value
        super().__init__(transport=observed, **kwargs)
        self.offline = transport is not None
        if transport is None and not kwargs.get('allow_live', False):
            raise ValueError('Explicit live opt-in required')

    def propose(self, context, schema):
        self.response_meta = None
        wire = wire_context(context); schema = wire_schema(context.get('theory_scope')=='three_spin_contact',context.get('pole_search',False))
        identity = dict(round=context['round'], original_context_hash=digest(context),
                        wire_context_hash=digest(wire), schema_hash=digest(schema), version=VERSION)
        if self.audit_dir is not None:
            immutable(self.audit_dir/f'{context["round"]:04d}.request.json',
                      dict(identity, context=wire, response_schema=schema))
        reply = super().propose(wire, schema)
        receipt = dict(identity, safe_response=self.response_meta,
                       usage=reply.get('usage'), response_id=reply.get('response_id'))
        known_cut = (self.response_meta is not None
                     and self.response_meta['model'] == MODEL
                     and self.response_meta['stop_reason'] == 'max_tokens'
                     and reply.get('response_received')
                     and not (reply.get('provider_failure') or {}).get('outcome_unknown'))
        if known_cut:
            reply = {k:v for k,v in reply.items() if k != 'provider_failure'}
            message = context['arm']+' proposal rejected: output truncated at max_tokens; no points scored. Use one base_row with explicit sparse overrides and a concise rationale.'
            # A JSON string is deliberately not a JointProposal. The unchanged
            # validator records a proposal error, learns it and advances. The
            # received, charged request is never retried or refunded.
            reply.update(text=json.dumps(message), known_output_failure='max_tokens')
            receipt['validation_error'] = message
        elif not reply.get('provider_failure'):
            receipt['wire_response_hash'] = digest(reply.get('text', ''))
            try:
                full = decode_wire(strict_json(reply['text']), context)
                reply['text'] = json.dumps(full, separators=(',', ':'), allow_nan=False)
                receipt['expanded_proposal_hash'] = digest(full)
            except (ValueError, KeyError, TypeError) as exc:
                message = context['arm']+' compact proposal rejected: '+str(exc)[:600]
                reply['text'] = json.dumps(message)
                receipt['validation_error'] = message
        reply['transport_version'] = VERSION
        reply['wire_receipt'] = receipt
        if self.audit_dir is not None:
            immutable(self.audit_dir/f'{context["round"]:04d}.receipt.json', receipt)
        return reply


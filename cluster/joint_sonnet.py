"""Exact-model Sonnet transport for bounded A/C proposals; no hidden retries."""
import copy,json,random,re,time
from pathlib import Path
from urllib.request import Request,build_opener
from urllib.error import HTTPError
from dm_discovery.contact_claude import NoRedirect,load_private_key
from dm_discovery.agent_providers import strict_json
from dm_discovery.joint_transport import wire_context,wire_schema,decode_wire
from dm_discovery.amplitude_agent import immutable
from dm_discovery.schemas import digest

MODEL='claude-sonnet-5-5'
API='https://api.anthropic.com/v1/'
DOC='https://platform.claude.com/docs/en/models/sonnet-5-5/overview'
ROW_VERSION='C-flexible-row-blocks-4'
ROW_FACTORS=(5,6)
ROWS_PER_BLOCK=25
MAX_EXPLICIT_ROWS=1500
ROW_SELECTION_SEED=2026102802
NAMED_BASE_VERSION='novelty-named-base-2'
FLAT_NOVEL_VERSION='novelty-named-base-flat-3'
CONTACT_FIELDS=('proton0','neutron0','proton1','neutron1')
INDEX_TABLE_VERSION='named-coordinate-index-tables-2'


def named_base_schema(context):
    """Names prevent accidental p0,p1,n0,n1 ordering and long zero counting.

    Bounds remain enforced by the unchanged decoder, not repaired after output.
    The provider schema uses its supported object/array subset.
    """
    from dm_discovery.three_spin_poles import FIELDS
    def obj(fields):
        return dict(type='object',properties={k:dict(type='number') for k in fields},
                    required=list(fields),additionalProperties=False)
    contacts=obj(CONTACT_FIELDS);poles=obj(FIELDS)
    if context['policy']['family']!='fermion':
        poles['properties']['dark_p']['const']=0
    props=dict(mass_GeV=dict(type='number'),splitting_coordinate=dict(type='number'),
        contacts=dict(type='array',items=contacts),poles=dict(type='array',items=poles))
    return dict(type='object',properties=props,required=list(props),additionalProperties=False)


def expand_named_base(wire):
    """Lossless adapter. Legacy vectors remain readable for historical replay."""
    if not isinstance(wire,dict) or not isinstance(wire.get('base_row'),dict):return wire
    from dm_discovery.three_spin_poles import FIELDS
    base=wire['base_row']
    if set(base)!={'mass_GeV','splitting_coordinate','contacts','poles'}:
        raise ValueError('Named base requires mass_GeV, splitting_coordinate, contacts and poles')
    support=wire.get('support');pole_ids=wire.get('pole_support',[])
    if not isinstance(support,list) or not isinstance(pole_ids,list):raise ValueError('Invalid base support')
    values=[base['mass_GeV'],base['splitting_coordinate']]
    for name,fields,count in (('contacts',CONTACT_FIELDS,len(support)),('poles',FIELDS,len(pole_ids))):
        entries=base[name]
        if not isinstance(entries,list) or len(entries)!=count:
            raise ValueError(f'Named base {name} requires exactly {count} entries')
        for i,entry in enumerate(entries):
            if not isinstance(entry,dict) or set(entry)!=set(fields):
                raise ValueError(f'Named base {name}[{i}] requires exactly {list(fields)}')
            values.extend(entry[k] for k in fields)
    return dict(wire,base_row=values)


def named_base_from_vector(wire):
    """Exact test/export helper; never fill or reinterpret a missing coordinate."""
    from dm_discovery.three_spin_poles import FIELDS
    out=copy.deepcopy(wire);base=out['base_row'];nc=len(out['support']);np=len(out.get('pole_support',[]))
    if not isinstance(base,list) or len(base)!=2+4*nc+7*np:
        raise ValueError('Cannot name an incomplete base vector')
    out['base_row']=dict(mass_GeV=base[0],splitting_coordinate=base[1],
        contacts=[dict(zip(CONTACT_FIELDS,base[2+4*i:6+4*i])) for i in range(nc)],
        poles=[dict(zip(FIELDS,base[2+4*nc+7*i:2+4*nc+7*(i+1)])) for i in range(np)])
    return out


def novelty_coordinate_guides(context):
    """Exact flat override positions for EVERY offered structure, including poles."""
    from dm_discovery.joint_policy import ParameterPoint
    from dm_discovery.contact_search import Selection
    from dm_discovery.three_spin_poles import Pole,FIELDS
    def bounds(cls,fields):
        props=cls.model_json_schema()['properties']
        return {k:[props[k]['minimum'],props[k]['maximum']] for k in fields}
    pol=context['policy'];guides=[]
    for entry in pol['novelty']['frontier']:
        contacts=[];zeros=[1] if pol['branch']=='elastic' else []
        for i,s in enumerate(entry['support']):
            indices=dict(zip(CONTACT_FIELDS,range(2+4*i,6+4*i)))
            if s['degree']==0:zeros.extend((indices['proton1'],indices['neutron1']))
            contacts.append(dict(tensor_id=s['tensor_id'],degree=s['degree'],indices=indices))
        start=2+4*len(contacts);poles=[]
        for i in range(entry['pole_count']):
            indices=dict(zip(FIELDS,range(start+7*i,start+7*(i+1))))
            if pol['family']!='fermion':zeros.append(indices['dark_p'])
            poles.append(dict(id='phi'+str(i),indices=indices))
        guides.append(dict(structure_id=entry['structure_id'],contacts=contacts,poles=poles,
            flattened_width=start+7*len(poles),fixed_zero_indices=zeros))
    return dict(version=NAMED_BASE_VERSION,
        coordinates_0_1={'0':'mass_GeV','1':'splitting_coordinate'},
        bounds=dict(point=bounds(ParameterPoint,('mass_GeV','splitting_coordinate')),
                    contacts=bounds(Selection,CONTACT_FIELDS),poles=bounds(Pole,FIELDS)),
        frontier=guides,
        rules=['Choose exactly one frontier entry and copy its ordered support/pole IDs.',
               'base_row is a named object, not a long flat array. Include one named contacts object per support item and one named poles object per pole ID.',
               'Only override rows use the flat zero-based indices listed here. They replace absolute values, not increments or factors.',
               'Contact flattening is proton0, neutron0, proton1, neutron1. Degree zero means both named derivative fields are exactly zero; equal leading p/n coupling is proton0=neutron0, NOT proton0=proton1.',
               'All base and override values must obey bounds, including rows not retained. Mass values are GeV, not log10(mass); splitting is a fraction, not keV.',
               'Fixed zeros apply in the base and every override. Missing values, nonzero forbidden derivatives and out-of-bound rows reject the whole proposal; no clipping or implicit completion.',
               'Do not reproduce these guides in your answer. They are transport coordinates, not additional physics or a new prior.'])


def row_layout(n):
    if type(n) is not int or n!=750:raise ValueError('This campaign requires exactly 750 explicit points')
    return ROW_FACTORS


def pack_coordinate_guides(full,context):
    """Lossless dictionary encoding of repeated named index maps, not truncation.

    Keep every frontier/tensor/degree/zero/bound, with one explicit numeric index
    map per distinct slot. The model follows table references; no arithmetic or
    reconstruction of missing physical values is required.
    """
    if full.get('version')==INDEX_TABLE_VERSION:return copy.deepcopy(full)
    out=copy.deepcopy(full);contacts=[];poles={}
    for guide in out['frontier']:
        rows=guide.pop('contacts');pr=guide.pop('poles');nc=len(rows)
        for i,row in enumerate(rows):
            if i==len(contacts):contacts.append(row['indices'])
            elif contacts[i]!=row['indices']:raise ValueError('Conflicting contact coordinate table')
        if pr:
            target=poles.setdefault(str(nc),[])
            for i,row in enumerate(pr):
                if i==len(target):target.append(row['indices'])
                elif target[i]!=row['indices']:raise ValueError('Conflicting pole coordinate table')
        guide.update(contact_count=nc,pole_count=len(pr))
    out.update(version=INDEX_TABLE_VERSION,expanded_version=full['version'],
        contact_index_tables=contacts,pole_index_tables=poles,
        index_table_rule='For a structure_id, use its ordered support in policy.novelty.frontier: contact_index_tables[i] gives ALL numeric indices for support[i]. For poles use pole_index_tables[str(contact_count)][j], with id phi0/phi1 in order. Each frontier guide retains its counts, width and fixed zeros. Tensor IDs and degrees are the SAME already-listed support, not an additional menu or inferred values.')
    if unpack_coordinate_guides(out,context)!=full:
        raise ValueError('Coordinate table encoding changed the declared frontier')
    return out


def unpack_coordinate_guides(packed,context):
    """Exact audit inverse, with no model or physics evaluation."""
    if packed.get('version')!=INDEX_TABLE_VERSION:return copy.deepcopy(packed)
    out=copy.deepcopy(packed);out['version']=out.pop('expanded_version')
    contacts=out.pop('contact_index_tables');poles=out.pop('pole_index_tables');out.pop('index_table_rule')
    frontier={e['structure_id']:e for e in context['policy']['novelty']['frontier']}
    for guide in out['frontier']:
        nc=guide.pop('contact_count');np=guide.pop('pole_count');entry=frontier[guide['structure_id']]
        if nc!=len(entry['support']) or np!=entry['pole_count']:raise ValueError('Coordinate frontier differs')
        guide['contacts']=[dict(tensor_id=s['tensor_id'],degree=s['degree'],indices=copy.deepcopy(contacts[i]))
                           for i,s in enumerate(entry['support'])]
        guide['poles']=[dict(id='phi'+str(j),indices=copy.deepcopy(poles[str(nc)][j])) for j in range(np)]
    return out


def fixed_row_schema(context):
    schema=wire_schema(True,context.get('pole_search',False))
    factors=row_layout(context['optimizer']['agent_batch']);defs=schema.setdefault('$defs',{})
    child=dict(type='array',items=dict(type='array',items=dict(type='number')),
               description='Aim for 25 explicit override rows; unequal block sizes including 26 or 27 are accepted.')
    # Only 30 blocks are expanded in the provider grammar. The API cannot
    # compile 750 individual row schemas. Block lengths are deliberately flexible.
    for depth in reversed(range(len(factors))):
        slots=[f'r{i}' for i in range(factors[depth])];name=f'RowsLevel{depth}'
        defs[name]=dict(type='object',properties={s:copy.deepcopy(child) for s in slots},
                       required=slots,additionalProperties=False)
        child={'$ref':'#/$defs/'+name}
    schema['properties']['rows']=child
    for name in ('round','memory_hash'):
        schema['properties'][name]=dict(type='integer' if name=='round' else 'string',const=context[name])
    if context['policy'].get('novelty'):
        schema['properties']['base_row']=named_base_schema(context)
    return schema


def novel_flat_schema(context):
    """Small stable wire grammar; full proposal constraints remain local.

    The provider rejected the named-base + 30 nested blocks schema at round
    43. Flat rows remove repeated grammar objects; no coordinate or point is
    removed. Round/hash values remain in the prompt and are checked by the
    decoder, avoiding a different compiled grammar for every request.
    """
    schema=wire_schema(True,context.get('pole_search',False))
    schema['properties']['base_row']=named_base_schema(context)
    schema['properties']['round']={'type':'integer'}
    schema['properties']['memory_hash']={'type':'string'}
    return schema


def group_rows(wire):
    """Lossless fixture/export helper; never synthesize parameter points."""
    out=copy.deepcopy(wire);rows=out['rows']
    if not isinstance(rows,list):raise ValueError('Expected explicit rows')
    factors=row_layout(len(rows));index=iter(rows)
    def build(depth):
        if depth==len(factors):return [next(index) for _ in range(ROWS_PER_BLOCK)]
        return {f'r{i}':build(depth+1) for i in range(factors[depth])}
    out['rows']=build(0)
    return out


def ungroup_rows(wire,context):
    """Flatten numeric block order; validate the TOTAL, not individual lengths."""
    n=context['optimizer']['agent_batch'];factors=row_layout(n)
    if not isinstance(wire,dict):raise ValueError('Expected grouped proposal object')
    flat=[]
    def visit(node,depth,path):
        if depth==len(factors):
            if not isinstance(node,list):
                raise ValueError(f'{path} must contain an array of explicit rows')
            flat.extend(node);return
        slots=[f'r{i}' for i in range(factors[depth])]
        if not isinstance(node,dict) or set(node)!=set(slots):
            raise ValueError(f'Exactly {n} explicit rows required: missing/extra slots at {path}, or legacy row array')
        for slot in slots:visit(node[slot],depth+1,path+'/'+slot)
    visit(wire.get('rows'),0,'rows')
    minimum=1 if context['policy'].get('novelty') else n
    if not minimum<=len(flat)<=MAX_EXPLICIT_ROWS:
        raise ValueError(f'Total explicit rows must be {n}..{MAX_EXPLICIT_ROWS}; received {len(flat)}. Block lengths may vary; no points are fabricated.')
    return dict(wire,rows=flat)


def normalize_C_wire(wire,context):
    """Validate ALL supplied points; select a budgeted subset before scoring.

    No point synthesis, optimization, q-based selection or implicit paid retry.
    Raw a0 and declared comparison endpoints survive deterministic subsampling.
    """
    from cluster.c_agent_transport import is_agent_c,normalize
    if is_agent_c(context):
        return normalize(wire,context)
    if context['policy'].get('novelty'):
        return normalize_novel_C_wire(wire,context)
    flat=ungroup_rows(wire,context);rows=flat['rows'];n=context['optimizer']['agent_batch']
    seen=set()
    # The physics proposal envelope allows at most 750 points; validate larger
    # explicit batches in bounded chunks, then decode the retained envelope.
    for start in range(0,len(rows),n):
        chunk=rows[start:start+n];ctx=copy.deepcopy(context)
        ctx['optimizer']['agent_batch']=len(chunk)
        decoded=decode_wire(dict(flat,rows=chunk,relationships=[]),ctx)
        for p in decoded['points']:
            identity=digest({k:v for k,v in p.items() if k!='label'})
            if identity in seen:raise ValueError('Duplicate explicit parameter points')
            seen.add(identity)
    relationships=copy.deepcopy(flat['relationships'])
    if not isinstance(relationships,list) or len(relationships)>8:
        raise ValueError('At most eight relationship hypotheses are supported')
    mandatory={0}
    for claim in relationships:
        if not isinstance(claim,dict):raise ValueError('Invalid relationship object')
        for side in ('left','right'):
            ref=claim.get(side)
            if not isinstance(ref,str):raise ValueError('Invalid relationship reference')
            if ref.startswith('batch:'):
                match=re.fullmatch(r'batch:a(0|[1-9][0-9]*)',ref)
                if match is None or int(match[1])>=len(rows):raise ValueError('Unknown raw batch relationship endpoint')
                mandatory.add(int(match[1]))
    seed=digest(dict(version=ROW_VERSION,round=context['round'],campaign_seed=ROW_SELECTION_SEED))
    selected=list(range(len(rows)))
    if len(rows)>n:
        pool=[i for i in selected if i not in mandatory]
        selected=sorted(mandatory|set(random.Random(int(seed,16)).sample(pool,n-len(mandatory))))
    mapping={f'a{old}':f'a{new}' for new,old in enumerate(selected)}
    for claim in relationships:
        for side in ('left','right'):
            if claim[side].startswith('batch:'):claim[side]='batch:'+mapping[claim[side][6:]]
    full=decode_wire(dict(flat,rows=[rows[i] for i in selected],relationships=relationships),context)
    chosen=set(selected)
    audit=dict(version=ROW_VERSION,received_rows=len(rows),retained_rows=n,
        block_counts={f'r{i}/r{j}':len(wire['rows'][f'r{i}'][f'r{j}']) for i in range(5) for j in range(6)},
        method='identity' if len(rows)==n else 'mandatory_probe_endpoints_then_seeded_sample_without_replacement',
        seed=seed,mandatory_raw_indices=sorted(mandatory),selected_raw_indices=selected,
        unselected_raw_indices=[i for i in range(len(rows)) if i not in chosen],raw_to_evaluated_label=mapping,
        uses_physics_scores=False,fabricated_points=0)
    return full,audit


def normalize_novel_C_wire(wire,context):
    """Keep distinct explicit points; declared uniform refill is done by the graph.

    Every raw row still receives schema/bounds validation. No invalid point is
    repaired. Duplicate rows are aliases, not failed physics or new evaluations.
    This opt-in policy never changes historical matched A/C runs.
    """
    expanded=expand_named_base(wire)
    if isinstance(expanded,dict) and isinstance(expanded.get('rows'),list):
        # Current flat wire form. Historical named-block replies remain replayable.
        flat=expanded
        if not 1<=len(flat['rows'])<=MAX_EXPLICIT_ROWS:
            raise ValueError('Total explicit rows must be 1..1500; no points are fabricated')
    else:flat=ungroup_rows(expanded,context)
    rows=flat['rows'];n=context['optimizer']['agent_batch']
    strict=context.get('explicit_agent_point_requirement')
    if strict is not None and (type(strict) is not int or strict!=n or n!=750):
        raise ValueError('Invalid explicit agent point requirement')
    def canonical(o):
        if isinstance(o,dict):return {k:canonical(v) for k,v in o.items() if k!='label'}
        if isinstance(o,list):return [canonical(v) for v in o]
        if isinstance(o,(float,int)) and o==0:return 0
        return o
    seen={};representatives={};unique=[];examples=[]
    for start in range(0,len(rows),n):
        chunk=rows[start:start+n];ctx=copy.deepcopy(context);ctx['optimizer']['agent_batch']=len(chunk)
        decoded=decode_wire(dict(flat,rows=chunk,relationships=[]),ctx)
        for offset,p in enumerate(decoded['points']):
            raw_index=start+offset;key=digest(canonical(p))
            if key not in seen:
                seen[key]=raw_index;unique.append(raw_index)
            elif len(examples)<8:
                examples.append(dict(first=seen[key],duplicate=raw_index,
                    first_override=rows[seen[key]][:20],duplicate_override=rows[raw_index][:20],
                    parameter_hash=key,overrides_truncated=len(rows[seen[key]])>20 or len(rows[raw_index])>20))
            representatives[raw_index]=seen[key]
    if strict is not None and len(unique)<n:
        raise ValueError(f'Explicit agent point requirement: need {n} distinct valid LLM points; received {len(rows)} rows / {len(unique)} unique. No coordinator refill is permitted.')
    relationships=copy.deepcopy(flat['relationships'])
    if not isinstance(relationships,list) or len(relationships)>8:raise ValueError('At most eight relationships')
    mandatory={representatives[0]}
    for claim in relationships:
        if not isinstance(claim,dict):raise ValueError('Invalid relationship object')
        for side in ('left','right'):
            ref=claim.get(side)
            if not isinstance(ref,str):raise ValueError('Invalid relationship reference')
            if ref.startswith('batch:'):
                m=re.fullmatch(r'batch:a(0|[1-9][0-9]*)',ref)
                if m is None or int(m[1])>=len(rows):raise ValueError('Unknown raw batch relationship endpoint')
                mandatory.add(representatives[int(m[1])])
    seed=digest(dict(version='novelty-distinct-rows-1',round=context['round'],campaign_seed=ROW_SELECTION_SEED))
    selected=unique
    if len(unique)>n:
        pool=[i for i in unique if i not in mandatory]
        selected=sorted(mandatory|set(random.Random(int(seed,16)).sample(pool,n-len(mandatory))))
    labels={old:f'a{new}' for new,old in enumerate(selected)}
    mapping={f'a{old}':labels[rep] for old,rep in representatives.items() if rep in labels}
    for claim in relationships:
        for side in ('left','right'):
            if claim[side].startswith('batch:'):claim[side]='batch:'+mapping[claim[side][6:]]
    ctx=copy.deepcopy(context);ctx['optimizer']['agent_batch']=len(selected)
    full=decode_wire(dict(flat,rows=[rows[i] for i in selected],relationships=relationships),ctx)
    audit=dict(version='novelty-distinct-rows-1',received_rows=len(rows),unique_rows=len(unique),
        retained_rows=len(selected),duplicate_rows=len(rows)-len(unique),duplicate_examples=examples,
        method='exact_parameter_deduplication_then_seeded_unique_selection',seed=seed,
        mandatory_raw_indices=sorted(mandatory),selected_raw_indices=selected,
        raw_to_evaluated_label=mapping,uses_physics_scores=False,fabricated_agent_points=0,
        uniform_refill_points=n-len(selected),refill_source='coordinator_uniform_not_agent',
        total_point_allocation=context['optimizer']['total_batch'])
    if strict is not None:
        audit.update(parameter_point_policy='explicit_750_v1',required_agent_points=n,
                     uniform_refill_points=0,refill_source=None,
                     baseline_exploration_points=context['optimizer']['total_batch']-n)
    return full,audit


def read_stream(response):
    """Accumulate final text/usage only; discard thinking and require message_stop."""
    start=time.monotonic();total=0;pending=[];message=None;blocks={};active=set()
    while True:
        line=response.readline(1048577)
        total+=len(line)
        if len(line)>1048576 or total>32*1048576 or time.monotonic()-start>1800:
            raise RuntimeError('Bounded stream limit exceeded')
        if not line:raise RuntimeError('Stream ended without message_stop')
        if line.startswith(b'data:'):pending.append(line[5:].strip())
        if line.strip() or not pending:continue
        event=strict_json(b'\n'.join(pending).decode(),max_bytes=2*1048576);pending=[]
        kind=event.get('type')
        if kind=='error':raise RuntimeError('Provider stream error; no automatic retry')
        if kind=='message_start':
            if message is not None:raise ValueError('Duplicate message_start')
            m=event['message'];message={k:m.get(k) for k in ('id','model','stop_reason','stop_details')}
            message['usage']=dict(m.get('usage') or {})
        elif kind=='content_block_start':
            index=event['index'];block=event['content_block']
            if index in blocks or index in active:raise ValueError('Duplicate content block')
            active.add(index)
            if block.get('type')=='text':blocks[index]=[block.get('text','')]
            elif block.get('type') not in ('thinking','redacted_thinking'):raise ValueError('Unexpected content type')
        elif kind=='content_block_delta':
            index=event['index'];delta=event['delta']
            if index not in active:raise ValueError('Delta outside active block')
            if delta.get('type')=='text_delta':
                if index not in blocks:raise ValueError('Text in nontext block')
                blocks[index].append(delta['text'])
        elif kind=='content_block_stop':active.remove(event['index'])
        elif kind=='message_delta':
            if message is None:raise ValueError('Missing message_start')
            d=event.get('delta') or {}
            for k in ('stop_reason','stop_details'):
                if k in d:message[k]=d[k]
            message['usage'].update(event.get('usage') or {})
        elif kind=='message_stop':
            if message is None or active:raise ValueError('Incomplete stream')
            message['content']=[dict(type='text',text=''.join(blocks[k])) for k in sorted(blocks)]
            if len(json.dumps(message).encode())>2*1048576:raise ValueError('Oversized final text')
            return message


def http(path,key,payload=None):
    if path not in ('models/'+MODEL,'messages'):raise ValueError('Undeclared API path')
    if payload is not None:payload=dict(payload,stream=True)
    req=Request(API+path,data=None if payload is None else json.dumps(payload,allow_nan=False).encode(),
        headers={'x-api-key':key,'anthropic-version':'2023-06-01','content-type':'application/json'},
        method='GET' if payload is None else 'POST')
    with build_opener(NoRedirect()).open(req,timeout=30 if payload is None else 900) as response:
        if payload is not None:return read_stream(response)
        raw=response.read(2*1048576+1)
    return strict_json(raw.decode(),max_bytes=2*1048576)


class SonnetProvider:
    provider_id='anthropic:'+MODEL
    def __init__(self,key,*,arm,allow_live=False,transport=None,audit_dir=None,on_format_failure=None,sm_wire=False,sm_json_prompt=False):
        if arm not in ('A','C'):raise ValueError('Authorized A/C only')
        if transport is None and not allow_live:raise ValueError('Explicit live authorization required')
        self.key=key;self.arm=arm;self.transport=transport or http;self.offline=transport is not None
        self.audit_dir=Path(audit_dir) if audit_dir else None;self.receipt=None
        self.max_output_tokens=65536 if arm=='C' else 32768
        self.on_format_failure=on_format_failure
        self.consecutive_format_failures=0
        self.sm_wire=sm_wire
        if sm_json_prompt and not sm_wire:raise ValueError('Prompt JSON requires the exact SM wire contract')
        self.sm_json_prompt=sm_json_prompt

    def format_failed(self):
        self.consecutive_format_failures+=1
        if self.consecutive_format_failures>=3 and self.on_format_failure:self.on_format_failure()

    def preflight(self):
        if self.receipt:return dict(self.receipt)
        if not self.key:raise ValueError('Missing selected Claude credential')
        try:r=self.transport('models/'+MODEL,self.key)
        except Exception:raise RuntimeError('Sonnet model/authentication lookup failed; no generation requested') from None
        if r.get('id')!=MODEL:raise ValueError('Exact requested Sonnet model unavailable')
        self.receipt=dict(status='passed_model_lookup',model=MODEL,generation_requests=0,offline=self.offline)
        return dict(self.receipt)

    def propose(self,context,schema):
        if context['arm']!=self.arm:raise ValueError('Wrong arm for provider')
        from cluster.c_agent_transport import is_agent_c,prepare,VERSION as C_AGENT_WIRE
        agent_c=is_agent_c(context)
        compact=self.arm=='C';ctx=wire_context(context) if compact else context
        schema=(novel_flat_schema(context) if context['policy'].get('novelty') else fixed_row_schema(context)) if compact else schema
        if agent_c:
            ctx,schema=prepare(context)
        if compact and not agent_c:
            layout=row_layout(context['optimizer']['agent_batch'])
            ctx['wire_format'].update(version=ROW_VERSION,
                rows_layout=dict(factors=layout,keys='outer r0 through r4; inner r0 through r5',target_rows_per_block=ROWS_PER_BLOCK,
                    example_point='rows.r0.r0[0]',local_validation='Block lengths may vary, including 26 or 27. Total must be 750..1500 explicit distinct points; aim for 750.'),
                row='Each rows[rI][rJ][K] is an explicit [index,value,...] override array into base_row. Integer indices only. Empty array means base_row.',
                exact='Output all 30 blocks. Prefer 750 distinct explicit rows overall; up to 1500 are accepted and subsampled to 750 BEFORE scoring. Never interpolate or output code. Fewer than 750 overall is an explicit underflow.',
                selection='With extras, raw a0 and declared within-batch comparison endpoints are retained. The remaining slots are sampled without replacement using a fixed version/round seed, without any physics scores. Extra rows do not buy extra evaluations. All supplied rows must pass numeric/bounds validation.',
                labels='Concatenate blocks in numeric key order using their ACTUAL lengths, then assign a0,a1,... . No fixed-25 label formula. Comparison endpoints are remapped after sampling; history references are unchanged.')
            if context['policy'].get('novelty'):
                ctx['wire_format']['rows_layout']['local_validation']=(
                    'Block lengths may vary, including empty blocks. Total must be 1..1500 valid rows; '
                    'aim for 750 distinct rows. Duplicates are aliases with labelled uniform refill.')
                ctx['wire_format'].update(version=NAMED_BASE_VERSION,
                    base_row='Named object {mass_GeV, splitting_coordinate, contacts, poles}. contacts is an ordered list of {proton0, neutron0, proton1, neutron1}; poles is an ordered list of {mass_GeV, dark_s, dark_p, proton_s, proton_p, neutron_s, neutron_p}. No field may be omitted. Use [] for absent contacts/poles.',
                    row='Each rows[rI][rJ][K] is an explicit [index,value,...] patch into the FLATTENED coordinate vector in coordinate_contract. The named base is flattened by field names, never JSON object key order. Empty [] means exactly the named base. Integer indices only.',
                    coordinate_contract=pack_coordinate_guides(ctx.pop('proposal_coordinate_contract',None) or novelty_coordinate_guides(context),context),
                    exact='Choose one listed unseen theory, then aim for 750 distinct explicit parameter rows. '
                          'All 30 blocks remain required; 1..1500 total rows are accepted. '
                          'Duplicate full points become aliases, not batch failures. Unique rows above 750 are subsampled before scoring.',
                    selection='Keep a0 and comparison endpoints. Any shortfall below 750 unique agent points is filled '
                              'by separately labelled coordinator uniform exploration. Total stays 1000, broad fraction at least 25%. '
                              'No extra API call or hidden agent point is manufactured.')
            ctx['response_instructions']=ctx['response_instructions'].replace(
                'with exactly the requested numerical batch.',
                'with the flexible explicit-row transport described in wire_format (750 retained agent points).')
            ctx['grammar']['instructions']=ctx['response_instructions']
            support=context['policy'].get('forced_support')
            degrees=context['policy'].get('forced_degrees',{})
            if support is not None and all(k in degrees for k in support):
                ctx['wire_format']['coordinate_guide']=dict(
                    for_support_order=support,
                    coordinates=[dict(index=0,name='mass_GeV'),dict(index=1,name='splitting_coordinate')]+
                        [dict(index=2+4*i+j,tensor_id=key,name=name,must_be_zero=degrees[key]==0 and j>=2)
                         for i,key in enumerate(support) for j,name in enumerate(('proton0','neutron0','proton1','neutron1'))],
                    rule='Guide assumes this support order. If reordered, recompute indices. Degree-zero proton1 and neutron1 MUST be zero in base_row AND every override. They are not neutron/proton leading coefficients.')
            if context['policy'].get('novelty'):
                fmt=ctx['wire_format']
                fmt.pop('coordinate_guide',None)  # superseded complete all-frontier guide
                fmt['rows_layout']=dict(format='single_flat_array',
                    local_validation='1..1500 total rows; aim for 750 distinct explicit rows. Duplicates are aliases with labelled uniform refill.')
                fmt.update(version=FLAT_NOVEL_VERSION,
                    row='rows is ONE flat array of explicit [index,value,...] override arrays into the named base flattened as listed in coordinate_contract. No r0/r1 block objects. Empty [] is the base point. Integer indices only.',
                    exact='Choose one listed unseen theory, then aim for 750 distinct explicit rows in rows. '
                          '1..1500 total rows are accepted; all supplied rows must pass validation. '
                          'Duplicate full points become aliases with separately labelled uniform refill; '
                          'extra distinct rows are subsampled before scoring. Total stays 1000 points.',
                    labels='rows[0] is a0, rows[1] is a1, etc. Comparison endpoints are remapped after sampling; history references are unchanged.')
        ctx=dict(ctx,output_contract=dict(
            agent_output_points=context['optimizer']['agent_batch'],
            explanation='A returns exactly ONE point, label a0; DE evaluates the remaining points. C returns 30 named blocks of flexible length, targeting 750 explicit agent points total; oversupply up to 1500 is subsampled to 750 before evaluation. Neither arm returns evaluator outputs.',
            concise='Keep rationale below 900 characters. Use allocation_update=null and empty weights in this matched experiment. Integer override indices must be written as JSON integers, never decimals.'))
        if context['policy'].get('novelty'):
            ctx['output_contract'].update(
                explanation='Select an unseen theory from the frontier and supply its parameter batch. Duplicate rows are aliases; '
                            'the coordinator adds labelled uniform exploration to retain the original total allocation.',
                concise='Keep rationale below 900 characters. Coefficient correlations and structure selection may use only this run feedback. '
                        'Use integer override indices. Allocation updates retain the existing evidence requirements.')
        if context.get('agent_structure') and not agent_c:
            if self.arm!='A' or context['agent_structure']['version']!='A-agent-structure-1':
                raise ValueError('Agent structural transport requires the explicit A protocol')
            ctx['output_contract'].update(
                explanation='A chooses family, branch, contact IDs/degrees and registered poles within an eligible coverage category, and returns exactly one point a0. DE then uses the 400-attempt allocation.',
                concise='Explain your structural hypothesis and relevant within-run evidence. You choose the support and degrees; no shared fixed schedule applies. Use null allocation_update and empty weight/relationship arrays.')
        if agent_c:
            ctx['output_contract'].update(
                explanation='C chooses family, branch, contact IDs/degrees and registered poles within eligible categories, then explicitly supplies 750 distinct points plus 250 coordinator exploration points. No DE or intra-batch feedback.',
                concise='Explain your structural hypothesis and relevant within-run evidence. Choose exact support and degrees yourself, with null allocation_update and empty weights. Relationships may predict comparisons before scoring; never output evaluator scores.')
        strict=context.get('explicit_agent_point_requirement')
        if strict is not None and not agent_c:
            if self.arm!='C' or not context['policy'].get('novelty') or type(strict) is not int or strict!=750:
                raise ValueError('Invalid explicit agent point requirement')
            fmt=ctx['wire_format']
            fmt['rows_layout']['local_validation']='At least 750 DISTINCT valid explicit parameter rows are REQUIRED; at most 1500 supplied rows. Target exactly 750.'
            fmt.update(exact='Choose one listed unseen theory and explicitly write 750 distinct parameter rows in the flat rows array. '
                'Every retained point must come from your response. Fewer than 750 unique valid points rejects the proposal before physics. '
                'No formulas, loops, interpolation instructions, ellipses or omitted rows. Empty [] specifies the base point once only.',
                selection='Only 250 additional points are generated for baseline broad exploration. Missing LLM rows are NEVER filled. '
                'If you supply more than 750 unique valid rows, 750 are retained before scoring using the declared seed; '
                'a0 and relationship endpoints are protected. All supplied rows must obey the existing bounds.',
                planning='Use the current-run fit diagnostics and failure feedback to choose promising masses, splittings and correlated couplings, '
                'while covering alternative parameter regions within the chosen structure. Sparse overrides inherit the explicit named base exactly. '
                'Avoid duplicate points or trivial padding just to meet the count; check your row count before finishing.')
            ctx['response_instructions']='Return the supplied compact wire schema with 750 distinct explicitly chosen valid parameter points; no coordinator refill.'
            ctx['grammar']['instructions']=ctx['response_instructions']
            ctx['output_contract'].update(explanation='C requires 750 distinct LLM-specified points plus 250 coordinator exploration points; no DE or intra-batch feedback.',
                concise='Keep rationale below 900 characters and use concise sparse numeric overrides. Use empty weights unless supplying valid unique keys. Do not output evaluator scores.')
        if context.get('sm_competition'):
            from dm_discovery.sm_competition import envelope_schema
            if compact:schema=envelope_schema(schema)
            ctx['output_contract']['sm_envelope']='Return {round,memory_hash,explanation,amplitude}. For background_only or research_only amplitude is null: no points or dummy family. DM-only point instructions apply inside a non-null amplitude.'
        native_schema=None
        if self.sm_wire:
            if not context.get('sm_competition'):raise ValueError('SM wire requires the native SM contract')
            from cluster.sm_sonnet_transport import wire_schema as sm_schema,INSTRUCTIONS,VERSION as SM_WIRE
            native_schema=copy.deepcopy(schema)
            schema=sm_schema(native_schema)
            ctx['sm_wire_transport']=dict(version=SM_WIRE,instructions=INSTRUCTIONS)
        if self.sm_json_prompt:
            from cluster.sm_prompt_json import prompt_context,prompt_schema,INSTRUCTIONS as JSON_INSTRUCTIONS,VERSION as JSON_VERSION
            schema=prompt_schema(schema)
            ctx=prompt_context(ctx,schema)
        text=json.dumps(ctx,allow_nan=False,sort_keys=True,separators=(',',':'))
        if len(text.encode())>300000 or not self.key or self.key in text:raise ValueError('Invalid bounded context')
        payload=dict(model=MODEL,max_tokens=self.max_output_tokens,service_tier='standard_only',
            system='Return amplitude parameter data only within the supplied fixed physical grammar and shared structure. '
                'Maximize q; reward is diagnostic. Learn from this arm only. Obey fixed support, degrees, pole IDs, '
                'total retained point budget, parameter bounds and the 25% broad exploration allocation. Do not change data, background, '
                'unitarity or budgets. No tools or code. Numerical failure and missing response are not physical exclusions. '
                'Keep q_bins and q_aux distinct. Use explicit sparse row overrides for C, no formulas or interpolation. '
                'Specify every requested point, using concise numbers and rationale. There is no intra-batch feedback.',
            messages=[dict(role='user',content=text)],
            output_config=dict(effort='high',format=dict(type='json_schema',schema=schema)))
        if context['policy'].get('novelty'):
            payload['system']=('Choose a previously untested structural family from the supplied frontier, '
                'using this run feedback unless the exploration slot forces a choice. Return data only within '
                'the fixed physical grammar. Supply explicit parameter rows for that one chosen structure; '
                'never fabricate evaluator outputs or executable code. Follow the supplied novelty wire contract. '
                'Read mandatory_proposal_repair_feedback and the coordinate contract before proposing; '
                'proposal-format errors are not physical exclusions.')
        if context.get('agent_structure') and not agent_c:
            payload['system']=('You select the amplitude structure and one parameter seed for A. '
                'Choose top-level family and branch and a concrete structure within agent_structure.eligible_cells. '
                'Coverage categories constrain exploration, not the exact contact IDs or degrees. '
                'After category coverage you may favor promising structures using within-run evidence and physical reasoning. '
                'Maximize q; reward is diagnostic. DE performs continuous optimization after your proposal; '
                'it cannot add omitted amplitude terms. Keep the finite registry, bounds, data, backgrounds, '
                'response, matching, unitarity and budgets unchanged. Numerical failures and missing responses '
                'are not physical exclusions. No tools, code, fabricated scores or historical champion imports.')
        if agent_c:
            payload['system']=('You select the amplitude structure AND 750 distinct parameter points for C. '
                'Choose top-level family and branch and compose your own legal structure within agent_structure.eligible_cells. '
                'Exploration constrains a category, not exact contact IDs, degrees or a generated theory menu. '
                'After category coverage you may favor or explicitly revisit promising structures using within-run evidence '
                'AND physical reasoning. Do not wait for global combinatorial exhaustion. Maximize q; reward is diagnostic. '
                'Keep q_bins and q_aux distinct. Read complete diagnostics, mandatory error feedback and coordinate_contract. '
                'All points are specified before scoring; no DE, intra-batch feedback, formulas or interpolation. '
                'Keep the registry, bounds, data, backgrounds, response, matching, unitarity and budgets unchanged. '
                'Numerical failures and missing responses are not physical exclusions. No code or fabricated scores.')
        if strict is not None:
            payload['system']+=' REQUIRED: explicitly supply all 750 distinct valid parameter points. A short sample is not a complete answer. No missing points will be generated for you.'
        if context.get('sm_competition'):
            payload['system']=('Select a registered SM/background explanation, the same background plus DM, or a missing-input research request. '
                'Return the explanation envelope. Background-only/research uses amplitude=null and zero DM points. '
                'sm_process also uses amplitude=null, with one explicit typed process card in explanation.process. '
                'It consumes one process point and bounded nuisance profiles; it is not a 400/1000-point DM batch. '
                'Use the sm_competition.processes capability registry; missing ER responses are unscored. '
                'All following amplitude/750-point rules apply ONLY to dm_plus_background. '
                'Registered background scenarios in sm_competition are permitted; arbitrary modifications are forbidden. '
                'Do not rank different background scenarios by q/reward or raw total NLL. ')+payload['system']
        if self.sm_wire:payload['system']+=' OUTPUT ENCODING: '+INSTRUCTIONS
        if self.sm_json_prompt:
            payload['output_config'].pop('format')
            payload['system']+=' JSON RESPONSE: '+JSON_INSTRUCTIONS
        ident=dict(round=context['round'],model=MODEL,context_hash=digest(context),wire_hash=digest(ctx),
            schema_hash=digest(schema),max_output_tokens=self.max_output_tokens,
            row_transport_version=(C_AGENT_WIRE if agent_c else FLAT_NOVEL_VERSION if compact and context['policy'].get('novelty') else ROW_VERSION if compact else None))
        if self.sm_wire:ident['sm_wire_version']=SM_WIRE
        if self.sm_json_prompt:ident['json_response_mode']=JSON_VERSION
        if self.audit_dir:immutable(self.audit_dir/f'{context["round"]:04d}.request.json',dict(ident,context=ctx,response_schema=schema))
        meta=dict(model=MODEL,transport_attempted=True,response_received=False,
            source='offline_sonnet_fixture' if self.offline else 'external_anthropic_messages')
        def fail(code,unknown=False,**kw):return dict(meta,provider_failure=dict(code=code,outcome_unknown=unknown,**kw))
        try:r=self.transport('messages',self.key,payload)
        except HTTPError as e:
            detail={}
            try:
                err=strict_json(e.read(16385).decode(),max_bytes=16384).get('error') or {}
                if isinstance(err,dict):
                    if isinstance(err.get('type'),str):detail['error_type']=err['type'][:100]
                    if isinstance(err.get('message'),str):
                        safe=err['message'].replace(self.key,'[REDACTED]')
                        detail['message']=re.sub(r'sk-[A-Za-z0-9_-]+','[REDACTED]',safe)[:1200]
            except Exception:pass
            return dict(fail('http_error',e.code>=500,http_status=e.code,**detail),response_received=True)
        except Exception:return fail('transport_outcome_unknown',True)
        meta['response_received']=True
        if not isinstance(r,dict):return fail('malformed_response')
        if r.get('model')!=MODEL:return fail('unexpected_model')
        rid=r.get('id');meta['response_id']=rid if isinstance(rid,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,200}',rid) else None
        usage=r.get('usage') or {}
        if not isinstance(usage,dict):return fail('invalid_usage')
        meta['usage']={k:usage[k] for k in ('input_tokens','output_tokens','cache_creation_input_tokens','cache_read_input_tokens') if k in usage}
        if any(type(v)!=int or v<0 for v in meta['usage'].values()):return fail('invalid_usage')
        if meta['usage'].get('output_tokens',0)>self.max_output_tokens:return fail('output_budget_exceeded')
        reason=r.get('stop_reason')
        parts=r.get('content',[])
        if not isinstance(parts,list):return fail('malformed_content')
        texts=[b.get('text') for b in parts if isinstance(b,dict) and b.get('type')=='text']
        if any(not isinstance(t,str) for t in texts):return fail('malformed_text')
        if any(self.key in t for t in texts):return fail('credential_echo_redacted')
        if self.audit_dir:
            immutable(self.audit_dir/f'{context["round"]:04d}.wire.json',dict(
                stop_reason=reason,texts=texts,usage=meta['usage']))
        if reason=='max_tokens':
            reply=dict(meta,text=json.dumps('Known output truncation. No points scored; use concise explicit sparse overrides.'),known_output_failure='max_tokens')
            if not context['policy'].get('novelty'):self.format_failed()
        elif reason!='end_turn' or r.get('stop_details'):return fail('incomplete_response')
        else:
            if len(texts)!=1 and not self.sm_json_prompt:return fail('malformed_text')
            try:
                if len(texts)!=1:
                    raise ValueError('Expected one final JSON text; received '+str(len(texts)))
                if self.sm_json_prompt:
                    from cluster.sm_prompt_json import parse_response
                    full=parse_response(texts[0],schema,max_bytes=2*1048576)
                else:
                    full=strict_json(texts[0],max_bytes=2*1048576)
                if self.sm_wire:
                    from cluster.sm_sonnet_transport import decode as decode_sm_wire
                    full=decode_sm_wire(full,native_schema)
                selection=None
                if context.get('sm_competition'):
                    from dm_discovery.sm_competition import unwrap
                    choice,amp=unwrap(full,context)
                    if amp is not None and compact:amp,selection=normalize_C_wire(amp,context)
                    full=dict(full,amplitude=amp)
                elif compact:full,selection=normalize_C_wire(full,context)
                expanded=json.dumps(full,separators=(',',':'),allow_nan=False)
                if len(expanded.encode())>16*1048576:raise ValueError('Expanded proposal exceeds bound')
                reply=dict(meta,text=expanded)
                if selection is not None:reply['point_selection']=selection
                self.consecutive_format_failures=0
            except (ValueError,TypeError,KeyError) as exc:
                diagnostic=json.dumps(exc.errors(include_input=False,include_url=False),default=str) if hasattr(exc,'errors') else str(exc)
                diagnostic=diagnostic.replace(self.key,'[REDACTED]')[:1600]
                reply=dict(meta,text=json.dumps('Invalid proposal; no points scored. '+diagnostic),format_error=diagnostic)
                if not context['policy'].get('novelty'):self.format_failed()
        if strict is not None and (reply.get('format_error') or reply.get('known_output_failure')) and self.on_format_failure:
            self.on_format_failure()  # charge/remember this attempt, then pause before the next call
        if self.audit_dir:immutable(self.audit_dir/f'{context["round"]:04d}.receipt.json',dict(ident,usage=meta['usage'],
            response_id=meta['response_id'],expanded_hash=digest(reply['text']),known_output_failure=reply.get('known_output_failure'),format_error=reply.get('format_error'),
            consecutive_format_failures=self.consecutive_format_failures,point_selection=reply.get('point_selection')))
        return reply

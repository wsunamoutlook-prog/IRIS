"""Opt-in SM JSON transport with an exact local wire-schema gate."""
import copy
import json
import math
import re

from dm_discovery.agent_providers import strict_json

VERSION = 'SM-prompt-JSON-5'
_JSON_BLOCK = re.compile(r"```json\r?\n(.*?)\r?\n```", re.DOTALL)
INSTRUCTIONS = (
    'Return exactly one JSON object matching response_json_schema in the user '
    'context. The schema is supplied as text; every field and type remains '
    'mandatory and is checked locally before any physics. No Markdown fences, '
    'prose outside JSON, comments, NaN, duplicate keys, omitted points or '
    'executable instructions. Return the same nullable-array wire encoding. '
    'A malformed, incomplete or out-of-bounds proposal is rejected and charged '
    'with no scored points. The next proposal receives the diagnostic; no '
    'values are repaired, no points refilled and no failed call retried.'
    ' For every explanation kind, rationale and companion_prediction are '
    'required nonempty strings of 1..1200 characters. companion_prediction '
    'must state a testable accompanying consequence in the joint samples or '
    'auxiliary controls; it is not optional for a DM proposal. Check these '
    'fields and every requested point before finishing.'
)


def prompt_schema(schema):
    """Restore native explanation lengths omitted for server grammar support."""
    from dm_discovery.sm_competition import Choice
    out=copy.deepcopy(schema)
    props=out['properties']['explanation']['properties']
    native=Choice.model_json_schema()['properties']
    for name in ('rationale','companion_prediction'):
        for key in ('minLength','maxLength'):
            props[name][key]=native[name][key]
    props['required_inputs']['maxItems']=native['required_inputs']['maxItems']
    return out


def check_schema(schema):
    """Fail closed if this finite wire schema acquires an unsupported keyword."""
    allowed = {'$defs', '$ref', 'type', 'properties', 'required',
               'additionalProperties', 'items', 'enum', 'minLength', 'maxLength', 'maxItems'}
    def visit(node):
        if not isinstance(node, dict) or set(node)-allowed:
            raise ValueError('Unsupported local JSON schema keyword')
        if '$ref' in node:
            ref=node['$ref']
            if (set(node)!={'$ref'} or not isinstance(ref,str) or
                    not ref.startswith('#/$defs/') or ref.count('/')!=2 or
                    ref.rsplit('/',1)[1] not in schema.get('$defs',{})):
                raise ValueError('Unknown JSON schema reference')
            return
        if node.get('type') not in ('object','array','string','number','integer','boolean','null'):
            raise ValueError('Unsupported local JSON schema type')
        for key,kind in (('minLength','string'),('maxLength','string'),('maxItems','array')):
            if key in node and (node['type']!=kind or type(node[key]) is not int or node[key]<0):
                raise ValueError('Invalid local JSON schema bound')
        if node['type']=='object':
            props=node.get('properties',{})
            if node.get('additionalProperties') is not False or set(node.get('required',[]))!=set(props):
                raise ValueError('All wire properties must be required')
            for value in props.values():visit(value)
        if node['type']=='array':visit(node['items'])
        for value in node.get('$defs',{}).values():visit(value)
    visit(schema)


def prompt_context(context,schema):
    check_schema(schema)
    out=copy.deepcopy(context)
    out['response_json_schema']=copy.deepcopy(schema)
    out['json_response_mode']=dict(version=VERSION,instructions=INSTRUCTIONS,
        validation='Strict JSON and exact wire schema, then unchanged native scientific validators')
    return out


def parse_response(text, schema, *, max_bytes):
    """Ignore text around one complete JSON payload; never execute or repair it."""
    if not isinstance(text, str) or len(text.encode('utf-8')) > max_bytes:
        raise ValueError('Proposal must be bounded JSON text')
    block = _JSON_BLOCK.fullmatch(text.strip(' \t\r\n'))
    if block is None:
        blocks = list(_JSON_BLOCK.finditer(text))
        if len(blocks) == 1:
            candidate = blocks[0]
            outside = text[:candidate.start()] + text[candidate.end():]
            # Multiple payloads/blocks are ambiguous. Ordinary prose and XML
            # wrappers are just text, not tools or executable instructions.
            if '```' not in outside and not any(c in outside for c in '{}[]'):
                block = candidate
    if block is not None:
        value = strict_json(block.group(1), max_bytes=max_bytes)
    else:
        try:
            value = strict_json(text, max_bytes=max_bytes)
        except ValueError:
            start = text.find('{')
            if start < 0:
                raise
            # Locate only the first complete object. The strict parser below
            # still rejects duplicate keys and nonfinite numbers. It receives
            # an exact substring; no parameters or JSON syntax are repaired.
            _, end = json.JSONDecoder().raw_decode(text, start)
            outside = text[:start] + text[end:]
            if '```' in outside or any(c in outside for c in '{}[]'):
                raise ValueError('Ambiguous or incomplete JSON framing')
            value = strict_json(text[start:end], max_bytes=max_bytes)
    validate(value, schema)
    return value


def validate(value,schema):
    """No coercion or defaults; native validators still enforce all physics."""
    check_schema(schema)
    def walk(v,node,path):
        if '$ref' in node:
            return walk(v,schema['$defs'][node['$ref'].rsplit('/',1)[1]],path)
        kind=node['type']
        ok={'object':lambda:type(v) is dict,'array':lambda:type(v) is list,
            'string':lambda:type(v) is str,'integer':lambda:type(v) is int,
            'number':lambda:type(v) is int or (type(v) is float and math.isfinite(v)),
            'boolean':lambda:type(v) is bool,'null':lambda:v is None}[kind]()
        if not ok:raise ValueError(path+' requires JSON '+kind)
        if 'enum' in node and v not in node['enum']:
            raise ValueError(path+' is outside the declared enum')
        if kind=='string' and not node.get('minLength',0)<=len(v)<=node.get('maxLength',float('inf')):
            raise ValueError(path+' violates native text length bounds')
        if kind=='array' and len(v)>node.get('maxItems',float('inf')):
            raise ValueError(path+' exceeds native array length bound')
        if kind=='object':
            props=node['properties']
            if set(v)!=set(props):raise ValueError(path+' has missing or extra fields')
            for k,spec in props.items():walk(v[k],spec,path+'/'+k)
        elif kind=='array':
            for i,item in enumerate(v):walk(item,node['items'],path+'/'+str(i))
    walk(value,schema,'')

"""Exact shared JSON values for the opt-in A protocol's existing memories."""
import copy
import json
from collections import Counter

from dm_discovery.schemas import digest

REF = '__a_shared_value__'
META = 'lossless_history_encoding'
VERSION = 'A-shared-history-1'
INSTRUCTIONS = ('Only memory and agent_structure.scoreboard use shared values. '
    'An object with the sole key __a_shared_value__ and integer i means the exact '
    'JSON value at lossless_history_encoding.values[i], recursively. All other '
    'objects, numbers, arrays, errors and ordering retain their usual meaning. '
    'No historical record, coefficient, bin or score has been removed or rounded.')


def wire(value):
    return json.dumps(value, allow_nan=False, separators=(',', ':')).encode()


def unpack(context):
    """Verify and restore an encoded view, without trusting reference indices."""
    if META not in context:
        return copy.deepcopy(context)
    restored = copy.deepcopy(context)
    meta = restored.pop(META)
    if (set(meta) != {'version', 'instructions', 'values', 'original_hash'}
            or meta['version'] != VERSION or meta['instructions'] != INSTRUCTIONS
            or not isinstance(meta['values'], list)):
        raise ValueError('Invalid shared history encoding')
    values = meta['values']
    active, cache = set(), {}

    def decode(value):
        if isinstance(value, dict):
            if REF in value:
                i = value[REF]
                if set(value) != {REF} or type(i) is not int or not 0 <= i < len(values):
                    raise ValueError('Invalid shared history reference')
                if i in active:
                    raise ValueError('Cyclic shared history reference')
                if i not in cache:
                    active.add(i)
                    cache[i] = decode(values[i])
                    active.remove(i)
                return copy.deepcopy(cache[i])
            return {k: decode(v) for k, v in value.items()}
        if isinstance(value, list):
            return [decode(v) for v in value]
        return value

    restored['memory'] = decode(restored['memory'])
    restored['agent_structure']['scoreboard'] = decode(restored['agent_structure']['scoreboard'])
    if set(cache) != set(range(len(values))) or digest(restored) != meta['original_hash']:
        raise ValueError('Shared history does not reproduce the original context hash')
    return restored


def pack(context, *, target_bytes):
    """Intern repeated containers only; never trim or change memory selection."""
    if META in context:
        raise ValueError('Context has already been encoded')
    before = wire(context)
    if len(before) <= target_bytes:
        return context
    counts = Counter()

    def count(value):
        if isinstance(value, dict):
            if REF in value:
                raise ValueError('Reserved shared history marker in original input')
            for v in value.values():
                count(v)
        elif isinstance(value, list):
            for v in value:
                count(v)
        else:
            return
        key = wire(value)
        if len(key) >= 96:
            counts[key] += 1

    for value in (context['memory'], context['agent_structure']['scoreboard']):
        count(value)
    indices, values = {}, []

    def encode(value):
        if not isinstance(value, (dict, list)):
            return value
        key = wire(value)
        shared = counts[key] > 1
        if shared and key in indices:
            return {REF: indices[key]}
        if shared:
            i = len(values)
            indices[key] = i
            values.append(None)
        result = ({k: encode(v) for k, v in value.items()} if isinstance(value, dict)
                  else [encode(v) for v in value])
        if shared:
            values[i] = result
            return {REF: i}
        return result

    packed = copy.deepcopy(context)
    packed['memory'] = encode(context['memory'])
    packed['agent_structure']['scoreboard'] = encode(context['agent_structure']['scoreboard'])
    packed[META] = dict(version=VERSION, instructions=INSTRUCTIONS, values=values,
                        original_hash=digest(context))
    if wire(unpack(packed)) != before:
        raise ValueError('Shared history failed exact serialization round trip')
    return packed if len(wire(packed)) < len(before) else context

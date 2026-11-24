"""Exact, human-readable decimal blocks for the Astra diagnostic input only."""
from contextlib import contextmanager
import copy
from decimal import Decimal
import math

from dm_discovery import joint_context as native
from dm_discovery.schemas import digest
from cluster import ac_sm200_feedback_v2 as feedback


FIELDS = ('expected', 'residual', 'delta_q')
BLOCK = 8
MARKER = 'astra_decimal_blocks'
RULE = ('In expected, residual and delta_q, a blocks object lists consecutive groups in '
        'the original bin order. Each group is [power, value1, ...]. If power is null, '
        'the values are the original floats. Otherwise each integer value times 10^power '
        'is the exact decimal for that bin; the string "-0" denotes negative zero. '
        'Expand these groups before following lossless_array_encoding. No bin is omitted.')


def block(values):
    plain = [None, *values]
    if any(type(x) is not float or not math.isfinite(x) for x in values):
        return plain
    numbers = [Decimal(str(x)) for x in values]
    power = min((x.as_tuple().exponent for x in numbers if x), default=0)
    if any(x and x.adjusted() - power > 14 for x in numbers):
        return plain
    scaled = [power, *['-0' if x.is_zero() and x.is_signed() else int(x.scaleb(-power)) for x in numbers]]
    return min((plain, scaled), key=lambda v: len(native.encoded(v)))


def unpack(value):
    if not isinstance(value, dict) or MARKER not in value:
        return native.unpack_diagnostics(value)
    data = copy.deepcopy(value)
    meta = data.pop(MARKER)
    if (not isinstance(meta, dict) or set(meta) != {'version','instructions','packed_hash'}
            or meta['version'] != 1 or meta['instructions'] != RULE):
        raise ValueError('Unknown Astra decimal-block metadata')
    for sample in data['samples']:
        for key in FIELDS:
            column = sample.get(key)
            if not isinstance(column, dict):
                continue
            if set(column) != {'blocks'} or not isinstance(column['blocks'], list) or not column['blocks']:
                raise ValueError('Invalid decimal-block column')
            values = []
            for i, group in enumerate(column['blocks']):
                if (not isinstance(group, list) or not 2 <= len(group) <= BLOCK + 1
                        or (i + 1 < len(column['blocks']) and len(group) != BLOCK + 1)):
                    raise ValueError('Invalid decimal-block shape')
                power, *parts = group
                if power is None:
                    values.extend(parts)
                    continue
                if (type(power) is not int or not -324 <= power <= 308
                        or any(x != '-0' and (type(x) is not int or abs(x) >= 10**15) for x in parts)):
                    raise ValueError('Invalid decimal-block coefficient or power')
                values.extend(float(f'{x}e{power}') for x in parts)
            sample[key] = values
    if digest(data) != meta['packed_hash']:
        raise ValueError('Changed Astra diagnostic column')
    return native.unpack_diagnostics(data)


def pack(value):
    old = native.pack_diagnostics(value)
    if old is None:
        return old
    data = copy.deepcopy(old)
    for sample in data.get('samples', []):
        for key in FIELDS:
            column = sample.get(key)
            if not isinstance(column, list) or len(column) < BLOCK:
                continue
            candidate = {'blocks': [block(column[i:i+BLOCK]) for i in range(0, len(column), BLOCK)]}
            if len(native.encoded(candidate)) < len(native.encoded(column)):
                sample[key] = candidate
    data[MARKER] = dict(version=1, instructions=RULE, packed_hash=digest(old))
    if len(native.encoded(data)) >= len(native.encoded(old)):
        return old
    if native.encoded(unpack(data)) != native.encoded(value):
        raise ValueError('Astra decimal blocks did not restore the exact diagnostic view')
    return data


@contextmanager
def presentation():
    # Dedicated single-coordinator Astra process. The base deployment and earlier contexts stay immutable.
    previous_pack = feedback.pack_diagnostics
    feedback.pack_diagnostics = pack
    try:
        yield
    finally:
        feedback.pack_diagnostics = previous_pack

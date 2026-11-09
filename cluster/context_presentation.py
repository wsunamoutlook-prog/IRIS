"""Readable, exact tables for advisory context fields; native physics stays plain.

This changes presentation only. Registry entries, eligibility, coefficient
bounds, coverage structure IDs and complete bin diagnostics are never encoded.
"""
import copy
import json
from collections import Counter

from dm_discovery.schemas import digest

VERSION = 'AC-readable-context-1'
META = 'lossless_context_presentation'
MARKERS = frozenset(('$v', '$r', '$t'))
SCOREBOARD_POLICY = dict(version='AC-scoreboard-view-1', max_rows=64, max_bytes=8000,
    priority='latest two and global best q/reward; category/background champions; then recency',
    archive='all original rounds remain on disk; native coverage and seen structure IDs stay complete')
INSTRUCTIONS = (
    'Only the fields listed in paths use this exact JSON representation. '
    '{"$v":i} is values[i]; {"$r":[s,values]} is one object whose keys are '
    'columns[s]; {"$t":[s,rows]} is a list of such objects. Decode recursively. '
    'All values, types, row order and historical records are retained. This is '
    'a data table, not executable code. Decode this layer before any older '
    'lossless_history_encoding. original_hash covers the ordered list of '
    '[path,original_value] pairs only, not other context fields. Native operator '
    'registry, eligibility, bounds and complete diagnostic bins remain unchanged.'
)


def wire(value):
    return json.dumps(value, allow_nan=False, separators=(',', ':')).encode()


def bound_scoreboard(context):
    """Select an explicit bounded advisory view from the complete stored history.

    This does not change parameter-memory retrieval, physical feedback, native
    eligibility or the complete category/seen-structure ledger.
    """
    rows = context.get('agent_structure', {}).get('scoreboard')
    if not isinstance(rows, list):
        return context
    def size(items):
        return len(wire(pack({'agent_structure': {'scoreboard': items}})))
    if len(rows) <= SCOREBOARD_POLICY['max_rows'] and size(rows) <= SCOREBOARD_POLICY['max_bytes']:
        return context
    def score(row, name='q'):
        value = row.get(name)
        return value if type(value) in (int, float) else float('-inf')
    champions = {}
    for i, row in enumerate(rows):
        support, poles = row.get('support') or [], row.get('poles') or 0
        category = (row.get('family'), row.get('branch'), row.get('background_scenario'),
                    min(len(support), 2), min(poles, 2),
                    tuple(sorted(set(s[1] for s in support))))
        if category not in champions or score(row) >= score(rows[champions[category]]):
            champions[category] = i
    best_q = sorted(range(len(rows)), key=lambda i: (score(rows[i]), i), reverse=True)
    best_reward = sorted(range(len(rows)), key=lambda i: (score(rows[i], 'reward'), i), reverse=True)
    recent = list(range(len(rows)-1, -1, -1))
    priority = recent[:2] + best_q[:2] + best_reward[:1]
    priority += sorted(champions.values(), key=lambda i: (score(rows[i]), i), reverse=True)
    priority += recent[2:8] + best_q[2:16] + best_reward[1:8] + recent
    selected, visited = [], set()
    for i in priority:
        if i in visited:
            continue
        visited.add(i)
        proposal = sorted(selected + [i])
        if size([rows[j] for j in proposal]) <= SCOREBOARD_POLICY['max_bytes']:
            selected = proposal
        if len(selected) == SCOREBOARD_POLICY['max_rows']:
            break
    result = copy.deepcopy(context)
    retained = [rows[i] for i in selected]
    result['agent_structure']['scoreboard'] = retained
    result['agent_structure']['scoreboard_selection'] = dict(SCOREBOARD_POLICY,
        original_rows=len(rows), retained_rows=len(retained), omitted_rows=len(rows)-len(retained),
        original_hash=digest(rows), retained_hash=digest(retained),
        retained_rounds=[r['round'] for r in retained], encoded_view_bytes=size(retained),
        interpretation='Only this advisory scoreboard is selected. Omitted rows are not physical exclusions. '
            'Complete native coverage, seen IDs, current bins and parameter-memory retrieval are unchanged.')
    return result


def paths(context):
    selected = []
    for path in (('memory',), ('agent_structure', 'scoreboard'),
                 ('sm_competition', 'history'), ('sm_competition', 'recent_hypotheses'),
                 ('sm_competition', 'recent_process_fits'),
                 ('sm_competition', 'latest_background_fits')):
        value = context
        for key in path:
            if not isinstance(value, dict) or key not in value:
                break
            value = value[key]
        else:
            selected.append(list(path))
    for i, row in enumerate(context.get('policy', {}).get('allowed', [])):
        for field in ('finite_controls', 'certificate', 'scope'):
            if field in row:
                selected.append(['policy', 'allowed', i, field])
    return selected


def get(value, path):
    for key in path:
        value = value[key]
    return value


def put(value, path, item):
    for key in path[:-1]:
        value = value[key]
    value[path[-1]] = item


def unpack(context):
    if META not in context:
        return copy.deepcopy(context)
    result = copy.deepcopy(context)
    meta = result.pop(META)
    if (not isinstance(meta, dict)
            or set(meta) != {'version', 'instructions', 'paths', 'columns', 'values', 'original_hash'}
            or meta['version'] != VERSION or meta['instructions'] != INSTRUCTIONS
            or meta['paths'] != paths(result)
            or not isinstance(meta['columns'], list) or not isinstance(meta['values'], list)):
        raise ValueError('Invalid context presentation contract')
    columns, values = meta['columns'], meta['values']
    for keys in columns:
        if (not isinstance(keys, list) or not keys or any(not isinstance(k, str) for k in keys)
                or len(keys) != len(set(keys)) or MARKERS.intersection(keys)):
            raise ValueError('Invalid context table columns')
    used_columns, active, cache = set(), set(), {}
    remaining = [2_000_000]

    def decode(value):
        remaining[0] -= 1
        if remaining[0] < 0:
            raise ValueError('Context presentation expansion exceeds bound')
        if isinstance(value, dict):
            markers = MARKERS.intersection(value)
            if markers:
                if len(value) != 1:
                    raise ValueError('Ambiguous context presentation marker')
                kind = next(iter(markers)); payload = value[kind]
                if kind == '$v':
                    if type(payload) is not int or not 0 <= payload < len(values):
                        raise ValueError('Invalid context value reference')
                    if payload in active:
                        raise ValueError('Cyclic context value reference')
                    if payload not in cache:
                        active.add(payload); cache[payload] = decode(values[payload]); active.remove(payload)
                    return copy.deepcopy(cache[payload])
                if (not isinstance(payload, list) or len(payload) != 2
                        or type(payload[0]) is not int or not 0 <= payload[0] < len(columns)
                        or not isinstance(payload[1], list)):
                    raise ValueError('Invalid context table reference')
                index, rows = payload; used_columns.add(index); keys = columns[index]
                rows = [rows] if kind == '$r' else rows
                if any(not isinstance(row, list) or len(row) != len(keys) for row in rows):
                    raise ValueError('Context table row has wrong width')
                decoded = [{k: decode(v) for k, v in zip(keys, row)} for row in rows]
                return decoded[0] if kind == '$r' else decoded
            return {k: decode(v) for k, v in value.items()}
        if isinstance(value, list):
            return [decode(v) for v in value]
        return value

    restored = []
    for path in meta['paths']:
        value = decode(get(result, path)); put(result, path, value); restored.append([path, value])
    if (set(cache) != set(range(len(values))) or used_columns != set(range(len(columns)))
            or digest(restored) != meta['original_hash']):
        raise ValueError('Context presentation does not restore the original evidence')
    return result


def pack(context):
    if META in context:
        raise ValueError('Context presentation has already been encoded')
    selected = paths(context)
    original = [[path, get(context, path)] for path in selected]
    counts, schemas = Counter(), Counter()

    def count(value):
        if isinstance(value, dict):
            if MARKERS.intersection(value):
                raise ValueError('Reserved context presentation marker in original evidence')
            schemas[tuple(value)] += 1
            for item in value.values(): count(item)
        elif isinstance(value, list):
            for item in value: count(item)
        elif not isinstance(value, str):
            return
        token = wire(value)
        if len(token) >= (48 if isinstance(value, str) else 96): counts[token] += 1

    for _, value in original: count(value)
    values, indices, columns, column_indices = [], {}, [], {}

    def schema(keys):
        if keys not in column_indices:
            column_indices[keys] = len(columns); columns.append(list(keys))
        return column_indices[keys]

    def worthwhile(keys):
        return bool(keys) and schemas[keys] > 1 and sum(map(len, keys)) > 32

    def encode(value):
        if not isinstance(value, (dict, list, str)):
            return value
        token = wire(value); shared = counts[token] > 1
        if shared and token in indices:
            return {'$v': indices[token]}
        if shared:
            index = len(values); indices[token] = index; values.append(None)
        if (isinstance(value, list) and len(value) > 1
                and all(isinstance(row, dict) and tuple(row) == tuple(value[0]) for row in value)
                and worthwhile(tuple(value[0]))):
            result = {'$t': [schema(tuple(value[0])), [[encode(v) for v in row.values()] for row in value]]}
        elif isinstance(value, dict) and worthwhile(tuple(value)):
            result = {'$r': [schema(tuple(value)), [encode(v) for v in value.values()]]}
        elif isinstance(value, dict):
            result = {k: encode(v) for k, v in value.items()}
        elif isinstance(value, list):
            result = [encode(v) for v in value]
        else:
            result = value
        if shared:
            values[index] = result
            return {'$v': index}
        return result

    packed = copy.deepcopy(context)
    for path, value in original: put(packed, path, encode(value))
    packed[META] = dict(version=VERSION, instructions=INSTRUCTIONS, paths=selected,
                        columns=columns, values=values, original_hash=digest(original))
    if wire(unpack(packed)) != wire(context):
        raise ValueError('Context presentation failed exact round trip')
    return packed if len(wire(packed)) < len(wire(context)) else context

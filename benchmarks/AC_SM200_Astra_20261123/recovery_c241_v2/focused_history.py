"""Build a model-facing selection from the verified round archive."""
from collections import Counter, defaultdict
from itertools import zip_longest

from cluster.context_presentation import pack, unpack
from dm_discovery.schemas import digest

VERSION = 'astra-conditional-history-1'
MAX_HISTORY_ROWS = 24


def error_kind(row):
    provider = row.get('provider_failure')
    if provider:
        return ('provider_unknown' if provider.get('outcome_unknown') else 'provider_rejection',
                str(provider.get('http_status') or provider.get('code') or 'unknown'))
    if row.get('validation_error'):
        return ('invalid_proposal', str(row['validation_error']).split(':', 1)[0][:80])
    result = row.get('sm_result') or {}
    if result.get('status') in ('not_evaluable', 'numerical_unresolved', 'unsupported_physics'):
        return (result['status'], str((row.get('sm_choice') or {}).get('focus', '')))
    return None


def conditional_leaders(history):
    groups = defaultdict(dict)
    for row in history:
        for metric in ('q', 'reward'):
            result = row.get('best_' + metric)
            if not result or result.get(metric) is None:
                continue
            scenario = (row.get('sm_choice') or {}).get('scenario')
            null = result.get('paired_null_hash')
            if not scenario or result.get('background_scenario') != scenario or not null:
                raise ValueError('Scored point lacks its matched background and null')
            winners = groups[scenario, null]
            if metric not in winners or result[metric] > winners[metric][metric]:
                winners[metric] = dict(round=row['round'], q=result['q'], reward=result['reward'],
                                       result_hash=digest(result))
    return [dict(scenario=s, paired_null_hash=n, **groups[s, n]) for s, n in sorted(groups)]


def round_robin(groups):
    queues = [groups[key] for key in sorted(groups)]
    return [r for turn in zip_longest(*queues) for r in turn if r is not None]


def focus_context(base, history):
    ctx = unpack(base)
    sm = ctx['sm_competition']
    rows = sm['history']
    native = {r['round']: r for r in history if r.get('sm_choice')}
    def archived_summary(n, raw):
        choice = raw['sm_choice']
        result = raw.get('best_q') or {}
        return dict(round=n, kind=choice['kind'], scenario=choice['scenario'], focus=choice['focus'],
                    q=result.get('q'), reward=result.get('reward'), status=(raw.get('sm_result') or {}).get('status'),
                    record_hash=digest(raw))
    if len(native) != len(rows) or any(
            row != archived_summary(n, raw) for row, (n, raw) in zip(rows, native.items())):
        raise ValueError('SM history rows do not match the original ordered archive')
    leaders = conditional_leaders(history)
    failures = {}
    for raw in reversed(history):
        kind = error_kind(raw)
        if kind:
            failures.setdefault(kind, raw)
    # Rare failures before the latest few rounds remain visible as examples.
    errors = [dict(round=r['round'], category=k[0], reason=k[1], record_hash=digest(r))
              for k, r in list(failures.items())[:8]]
    by_background = defaultdict(list)
    latest_per_cell = {}
    for row in reversed(rows):
        raw = native[row['round']]
        by_background[row['scenario']].append(row['round'])
        cell = (row['scenario'], row['kind'], raw.get('family'), raw.get('branch'), row['focus'])
        latest_per_cell.setdefault(cell, row['round'])
    cells = defaultdict(list)
    for cell, n in latest_per_cell.items():
        cells[cell[0]].append(n)
    choices = [r['round'] for r in rows[-4:][::-1]]
    choices += [group[m]['round'] for group in leaders for m in ('q', 'reward') if m in group]
    choices += [r['round'] for r in errors if r['round'] in native]
    choices += round_robin(cells) + round_robin(by_background)
    chosen = set()
    for n in choices:
        if len(chosen) >= MAX_HISTORY_ROWS:
            break
        chosen.add(n)
    selected = [r for r in rows if r['round'] in chosen]
    sm['history'] = selected
    ctx['sm_history_selection'] = dict(
        version=VERSION, archived_rounds=len(history), archive_hash=digest(history),
        original_rows=len(rows), selected_rows=len(selected), omitted_rows=len(rows)-len(selected),
        original_rows_hash=digest(rows), selected_rows_hash=digest(selected),
        archived_by_background=dict(Counter(r['scenario'] for r in rows)),
        selected_by_background=dict(Counter(r['scenario'] for r in selected)),
        conditional_leaders=leaders, recent_distinct_errors=errors,
        guide=('Scores in each leader entry come from one recorded point. Compare only within the same scenario '
               'and paired null. Selected rows cover recent decisions and distinct families or failures. '
               'Unscored failures carry no physical exclusion. All original rounds remain in the checkpoint.'))
    return pack(ctx)

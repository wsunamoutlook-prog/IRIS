"""Shared selection semantics. Physics feasibility is decided by the evaluator."""
import math

VERSION = 'explicit-search-metric-1'
METRICS = ('q', 'reward')


def value(row, metric='q'):
    if metric not in METRICS:
        raise ValueError('Unknown search metric: '+str(metric))
    if not row or row.get('status', 'scored') != 'scored':
        return None
    score = row.get(metric)
    return score if isinstance(score, (int, float)) and not isinstance(score, bool) and math.isfinite(score) else None


def winner(rows, metric='q'):
    eligible = [r for r in rows if value(r, metric) is not None]
    return max(eligible, key=lambda r: value(r, metric)) if eligible else None


def specification(metric='q'):
    if metric not in METRICS:
        raise ValueError('Unknown search metric: '+str(metric))
    return dict(version=VERSION, metric=metric, direction='maximize',
        instruction=('Maximize the existing signed q among feasible scored points. '
                     'Complexity and reward are post-fit diagnostics only; do not use them to penalize '
                     'DE, select parents or favor simpler proposals.' if metric == 'q' else
                     'Legacy control: maximize reward = signed q minus the declared complexity penalty.'),
        hard_gates='All existing physics, unitarity, support and numerical checks remain mandatory. '
                   'Invalid, unsupported or unresolved points are not eligible, regardless of a score field.',
        tie_break='First evaluated point; no hidden complexity tie-break', global_pvalue=None)

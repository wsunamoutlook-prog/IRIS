"""Execution equivalence is distinct from universal profile convergence."""
import math
from collections import Counter


VERSION = 'typed-outcome-equivalence-1'


def assess(report):
    errors = []
    results = report.get('results', {})
    if not report.get('frozen_contract_equal'):
        errors.append('Frozen inputs differ')
    if not report.get('exact_counter_equality'):
        errors.append('Work counters differ')
    groups = ('s05', 's05_warm', 's0', 's1')
    if not all(report.get('exact_scientific_equality', {}).get(g) for g in groups):
        errors.append('Scientific values or typed outcomes differ')
    if len(set(report.get('worker_pids', []))) != 8:
        errors.append('Eight distinct workers required')
    counts = {}
    for mode in ('serial', 'parallel'):
        for group in groups:
            rows = results.get(mode, {}).get(group, [])
            counts[mode + '_' + group] = dict(Counter(r.get('status') for r in rows))
            if not any(r.get('status') == 'scored' for r in rows):
                errors.append(f'No scored control in {mode}/{group}')
            for row in rows:
                status = row.get('status')
                if status == 'scored':
                    if not all(isinstance(row.get(k), (float, int)) and math.isfinite(row[k])
                               for k in ('q', 'reward')):
                        errors.append(f'Nonfinite scored control in {mode}/{group}')
                elif status == 'numerical_unresolved':
                    if (row.get('failure_class') != status or
                        not row.get('failure', {}).get('code') or
                        not row.get('reason') or
                        row.get('q') is not None or row.get('reward') is not None):
                        errors.append(f'Numerical failure lacks unscored diagnostics in {mode}/{group}')
                else:
                    # These fixed, known-compatible fixtures must not suddenly
                    # fail physical/coverage tests, nor hide unknown work errors.
                    errors.append(f'Unexpected control outcome {status!r} in {mode}/{group}')
    return dict(status='passed' if not errors else 'failed', errors=errors,
                policy=VERSION, outcome_counts=counts,
                scope='Exact execution and typed-outcome equivalence with scored controls for each spin; not universal optimizer convergence')

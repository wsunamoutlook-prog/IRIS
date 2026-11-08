"""Render the completed local pilot from immutable collected records only."""
from pathlib import Path
from collections import Counter
import json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'benchmarks/ABC_local10_20261027'


def read(path):
    return json.loads(path.read_text())


def main():
    report = read(BASE / 'revised_comparison.json')
    assert report['full_study_complete'] and report['status'] == 'passed_accounting'
    lines = [
        '# Local A/B/C pilot, with the user-directed C budget increase', '',
        'This is a completed assistant-guided local pilot, with real physical scoring, '
        'no paid API calls and no cluster submission. It is not an equal-budget '
        'algorithm comparison or an official LZ likelihood reproduction.', '',
        '| Arm | Macro allocations | Parameter attempts | Scored | Unsupported | Numerical unresolved | Other unscored | Best q | Best reward |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for arm, data in report['arms'].items():
        c = data['outcome_counts']
        other = sum(v for k, v in c.items() if k not in ('scored', 'unsupported_physics', 'numerical_unresolved'))
        lines.append(f"| {arm} | 10 | {data['point_attempts']} | {c.get('scored', 0)} | "
                     f"{c.get('unsupported_physics', 0)} | {c.get('numerical_unresolved', 0)} | {other} | "
                     f"{data['best_q']:.9f} | {data['best_reward']:.9f} |")
    lines += ['', 'Failure codes below retain the evaluator\'s original classifications; '
        'a null score is not a physical exclusion.', '',
        '| Arm | Failure code | Attempts |', '|---|---|---:|']
    for arm, data in report['arms'].items():
        for code, count in sorted(data['failures'].items()):
            lines.append(f'| {arm} | `{code}` | {count} |')
    lines += ['', '## Protocol and interpretation', '',
        '- A/B: 10 allocations x 100 points, using DE. C: six original allocations '
        'x 100 points, then four allocations x 1000 points, without DE.',
        '- Each new C allocation uses ten sequential feedback batches: 75 assistant '
        'points and 25 independent broad points per batch. Support, polynomial '
        'degree and pole slots stay fixed inside each 1000-point allocation.',
        '- The current chat assistant authored responses after reading that arm\'s '
        'own feedback. No earlier winning cards were imported. The same assistant '
        'can see all arms; this is not a blinded independent-agent experiment.',
        '- A startup support policy differs from B/C. The first nine allocations '
        'cover contact spin/branch slots; the tenth is a scalar pole slot. These '
        'ten allocations do not establish full spin or mediator coverage.',
        '- q is the profiled likelihood-ratio improvement. Reward is retained as '
        'a structural-cost diagnostic; optimizing and ranking use q. Neither '
        'sqrt(q) nor a global significance is reported for this adaptive search.',
        '- Unsupported responses, an invalid NR approximation and numerical '
        'failures retain null q/reward. They consume attempts and are not physical '
        'exclusions. The original C cancellation at slot 7 is the documented '
        'budget transition, not a failed physical model.', '',
        '## Best fitted amplitudes and parameters', '']
    for arm, data in report['arms'].items():
        directory = Path(data['output_directory'])
        full = read(directory / 'best_q_full_result.json')
        point = data['best_point']
        check = read(BASE / 'winner_rechecks' / arm / 'summary.json')
        assert check['status'] == 'passed'
        feedback = full['fit_feedback_summary']
        lines += [f'### {arm}', '',
            f"Point `{point['id']}`, {point['family']}, {point['branch']}; "
            f"q={point['q']:.12g}, reward={point['reward']:.12g}.", '',
            f"Likelihood decomposition: q_bins={feedback['q_bins']:.12g}, "
            f"q_aux={feedback['q_aux']:.12g}. The total is a joint-fit improvement, "
            'not the significance of one event.', '',
            '```json', json.dumps(dict(parameters=point['parameters'],
                delta_keV=point['delta_keV'],
                fitted_amplitude_scale=full['amplitude_scale'],
                fitted_selected_signal_count=full['selected_signal_count'],
                unitarity_summary=full['unitarity_summary']), indent=2), '```', '',
            f"The exact native amplitude card and background fit are in "
            f"`{directory.relative_to(ROOT)}/best_q_full_result.json`. "
            'The coefficients above specify the proposal normalization; the fitted '
            'amplitude scale must also be applied. They are not a unique UV coupling inference.', '',
            f"Fresh-process repeatability check: |delta q|={check['absolute_q_error']:.3g}, "
            f"|delta count|={check['absolute_count_error']:.3g}. This repeats the same "
            'evaluator and is not an independent physical validation.', '']
    lines += ['## C: benefit of the larger allocations', '',
        '| Macro allocation | Family / branch | First 100 best q | Full 1000 best q | Scored / 1000 |',
        '|---|---|---:|---:|---:|']
    directory = BASE / 'C1000/C'
    for macro in range(7, 11):
        first = 7 + (macro - 7) * 10
        rows = [read(directory / 'rounds' / f'{r:04d}.json') for r in range(first, first + 10)]
        qs = [(r.get('best_q') or {}).get('q') for r in rows]
        best = max((v for v in qs if v is not None), default=None)
        fmt = lambda q: 'not scored' if q is None else f'{q:.9f}'
        lines.append(f"| {macro} | {rows[0]['family']} / {rows[0]['branch']} | "
                     f"{fmt(qs[0])} | {fmt(best)} | "
                     f"{sum(r['outcome_counts'].get('scored', 0) for r in rows)} |")
    lines += ['', 'These prefixes are diagnostic, not a new equal-budget ablation: '
        'later macro proposals have seen the extra earlier C feedback.', '',
        '## Evaluated coverage', '',
        '| Arm | Family / branch / class | Attempts | Scored |',
        '|---|---|---:|---:|']
    for arm in 'ABC':
        dirs = [(BASE / arm, 1, 10)] if arm != 'C' else [(BASE / 'C', 1, 6), (BASE / 'C1000/C', 7, 46)]
        coverage = {}
        for directory, first, last in dirs:
            for r in range(first, last + 1):
                row = read(directory / 'rounds' / f'{r:04d}.json')
                key = (row['family'], row['branch'], row['interaction_class'])
                count = coverage.setdefault(key, [0, 0])
                count[0] += row['evaluations']
                count[1] += row['outcome_counts'].get('scored', 0)
        for key, (attempts, scored) in sorted(coverage.items()):
            lines.append(f"| {arm} | {' / '.join(key)} | {attempts} | {scored} |")
    lines += ['',
        '## Work accounting', '']
    for arm in 'ABC':
        dirs = [BASE / arm] if arm != 'C' else [BASE / 'C', BASE / 'C1000/C']
        counts = Counter()
        for directory in dirs:
            rows = [json.loads(line) for line in (directory / 'work.jsonl').read_text().splitlines()]
            counts.update(e['kind'] for e in rows if e['event'] == 'completed')
        lines += [f"- {arm} completed ledger operations: `{dict(counts)}`. "
            f"Scored native construction signatures: {len({p['structure_id'] for p in read(Path(report['arms'][arm]['output_directory']) / 'ranking_by_q.json')})}. "
            f"Offline proposal batches used: {report['arms'][arm]['feedback_batches']}."]
    lines += ['', 'Neither construction-signature counts nor physics/profile counts '
        'prove a count of independent physical theories; on-shell or coefficient '
        'relations can relate representations. C provider operations include the deliberately '
        'cancelled original slot 7 in addition to its 46 submitted feedback batches. '
        'All external API/LLM transport calls in this pilot are zero.', '',
        '## Verification', '']
    validation = read(ROOT / 'logs/validation_summary.json')
    assert validation['source_hash'] == report['source_hash'] and validation['status'] == 'passed'
    lines += [f"- The unchanged physics source has {validation['passed']} passing validation checks, "
        f"{validation['failed']} failed and {validation['skipped']} skipped. This source-matched "
        'validation was completed before the scans; it was not rerun merely to increase the test count.',
        '- Separate synthetic coordinator checks passed for the 1000-point allocation, '
        '75/25 batching, preservation of the original 600 points, fixed-structure '
        'enforcement, and checkpoint resume. These mock tests do not provide physics scores.',
        '- Final collection verifies complete work ledgers, exact budgets, null scores '
        'for unscored points, unchanged experiment hashes, passed finite unitarity gates '
        'for scored points, and likelihood-ratio reconstruction.',
        '- All three arm winners passed fresh-process repeatability checks with the '
        'same frozen evaluator.', '',
        '## Provenance and remaining limitations', '',
        f"- Source hash: `{report['source_hash']}`.",
        f"- Evaluator: `{report['evaluator_version']}`.",
        f"- Dataset hash: `{report['experiment']['dataset_hash']}`.",
        f"- Background hash: `{report['experiment']['background_hash']}`.",
        f"- Response kernel hash: `{report['experiment']['kernel_hash']}`.",
        f"- Inference tier: `{report['inference_tier']}`; `global_pvalue=null`.",
        '- Data/background/response and the hard unitarity thresholds were frozen. '
        'The NEST-moment response remains an approximate recast; official ER/EC '
        'extreme tails and full detector systematic correlations are not certified.',
        '- Passing the hard gate covers the declared tree channels and tested '
        'energy grid, not the complete S matrix at every energy.',
        '- Macro C7 has no scored points. Missing nuclear currents for some isotopes '
        'and kinematic/approximation limits cannot be repaired merely by sampling '
        '1000 parameter points. See `C1000/macro7_capability_report.json`.',
        '- The raw unsupported count includes one unclassified root-bracketing '
        'exception, C point r0012_p0026. This classification is unresolved; it is '
        'not evidence of missing response or physical exclusion. The record and '
        'null score are preserved.',
        '- Two independently inspected B light-pole points expose a forward symmetry-zero reconstruction '
        'problem. They remain numerical failures under this frozen evaluator. '
        'See `light_pole_endpoint_exact_work_diagnostic.json`; no absolute-value '
        'fix or weakened unitarity threshold was applied.',
        '- The C pole allocation also records partial-wave nonconvergence, including '
        'pure nucleon-pseudoscalar endpoints with a 10 MeV mediator in batch 37. '
        'The failure-code table counts these separately. Their scores remain null; '
        'a successful scan of other pole points does not certify all light mediators.',
        '- C batch 42 records 15 negative/nonfinite nuclear-response failures in '
        'the pure-scalar cancellation scan. They are numerical unresolved points '
        'with null scores, not excluded models; no clipping or PSD repair was used. '
        'See `C1000/macro10_scalar_response_failures_batch42.json`. The precise '
        'root cause is not resolved by this frozen-search comparison.',
        '- Search attempts, offline proposal batches, cached physics work and '
        'winner rechecks are different counts. Three fresh winner rechecks are '
        'outside the 6600 allocated search attempts. Four partial-wave diagnostic '
        'calculations do not evaluate a new likelihood.', '']
    target = ROOT / 'docs/ABC_LOCAL10_REPORT_20261027.md'
    target.write_text('\n'.join(lines) + '\n')
    print(target)


if __name__ == '__main__':
    main()

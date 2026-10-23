"""Four fixed-card regressions; no DE search, provider calls or live mutation."""
import json
import os
from pathlib import Path
import time

os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_evaluator import UnifiedEvaluator

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).resolve().parent


def main():
    live = json.loads((BASE / 'raw/summary.json').read_text())
    cfg = UnifiedConfig.model_validate(live['contract']['config'])
    source = source_fingerprint(ROOT)
    validation = json.loads((ROOT / 'logs/validation_summary.json').read_text())
    assert source == live['contract']['source_hash'] == validation['source_hash']
    assert validation['status'] == 'passed'
    out = BASE / 'fixed_replay'
    out.mkdir(exist_ok=False)
    ledger = WorkLedger(out, cfg)
    evaluator = UnifiedEvaluator(ROOT, cfg, ledger)
    for key in ('dataset_hash', 'background_hash', 'kernel_hash',
                'auxiliary_and_template_hash', 'unitarity_policy'):
        assert evaluator.contract[key] == live['contract']['experiment'][key], key
    controls = []
    for spin in ('s0', 's05', 's1'):
        prior_path = ROOT / 'benchmarks/unitarity_hard_campaign_20261018' / spin / 'summary.json'
        prior = json.loads(prior_path.read_text())
        row = max((r for r in prior['memory'] if r.get('best')), key=lambda r: r['best']['q'])
        controls.append((spin, row['family'], row['best']['card'], row['best']['q'], str(prior_path)))
    row = next(r for r in live['memory'] if r['round'] == 68)
    controls.append(('live_r68', row['family'], row['best']['card'], row['best']['q'], 'raw/summary.json:round68'))
    report = dict(source_hash=source, evaluator_version=EVALUATOR_VERSION,
                  experiment=evaluator.contract, inference_tier='approximate_recast',
                  global_pvalue=None, protocol='Four fixed cards; profile normalization and nuisance; no DE/API',
                  q_replay_absolute_tolerance=1e-4, results=[])
    (out / 'protocol.json').write_text(json.dumps(report, indent=2) + '\n')
    for label, family, card, old_q, origin in controls:
        item = UnifiedCandidate(id='audit_' + label, family=family,
            amplitude_json=json.dumps(card), rationale='Fixed historical card regression, not a new proposal',
            coordinates=(), normalization='profiled_amplitude')
        started = time.monotonic()
        result = evaluator.evaluate(item, item.card())
        (out / (label + '.json')).write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
        q = result.get('q')
        entry = dict(label=label, source_record=origin, status=result['status'],
            seconds=time.monotonic()-started, old_q=old_q, q=q,
            q_difference=None if q is None else q-old_q,
            within_declared_replay_tolerance=q is not None and abs(q-old_q)<=1e-4,
            reason=result.get('reason'), selected_signal_count=result.get('selected_signal_count'),
            fitted_partial_wave=result.get('fitted_partial_wave'),
            normalization_cap=result.get('normalization_cap'))
        report['results'].append(entry)
        report['counters'] = ledger.counters()
        assert report['counters']['reserved']['provider'] == 0
        assert report['counters']['reserved']['de'] == 0
        (out / 'summary.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
        print(json.dumps(entry), flush=True)


if __name__ == '__main__':
    main()

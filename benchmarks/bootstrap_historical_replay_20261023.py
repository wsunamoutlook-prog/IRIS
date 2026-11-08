"""Fixed historical diagnostics only: no search, no changes to old rankings."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[key] = '1'
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks.bootstrap_adapter_compare_20261023 import ROOT, config, frozen, save
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedCandidate
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.bootstrap_adapter import BootstrapNuclearEvaluator, from_native
from dm_discovery.f_grammar import FCandidate, FBlock


def main():
    out = ROOT / 'benchmarks/bootstrap_historical_replay_20261023'
    source = source_fingerprint(ROOT)
    validation = json.loads((ROOT / 'logs/validation_summary.json').read_text())
    assert validation['status'] == 'passed' and validation['source_hash'] == source
    out.mkdir(exist_ok=False)
    old_dir = ROOT / 'benchmarks/three_spin_cpl20_check_20261023/controls'
    original = json.loads((old_dir / 's05.json').read_text())
    real = json.loads((old_dir / 's05_real.json').read_text())
    # Preserve its exact real local polynomial; this is NOT the complex original.
    c = real['card']
    card = FCandidate(**{k:c[k] for k in ('name', 'mass_GeV', 'delta_keV', 'species',
        'reference_GeV', 'coefficient_GeV_minus2', 'halo', 'population')}, max_degree=1,
        blocks=tuple(FBlock(**{k:b[k] for k in ('contact','proton','neutron')}) for b in c['blocks']))
    from_native(card)  # Confirm this exact real point is in the current adapter.
    protocol = dict(scope='Three fixed, history-informed diagnostics; no DE or proposal search',
        source_hash=source, evaluator_version=EVALUATOR_VERSION, q_absolute_tolerance=1e-5,
        inference_tier='approximate_recast', global_pvalue=None, real_api_calls=0,
        original_reference_q=original['q'], real_reference_q=real['q'])
    save(out / 'protocol.json', protocol)
    rows = []
    shared_forwards = None
    for label, cls, family, data, reference in (
        ('original_native', UnifiedEvaluator, original['family'], original['card'], original['q']),
        ('real_native', UnifiedEvaluator, 'fermion', card.model_dump(mode='json'), real['q']),
        ('real_adapter', BootstrapNuclearEvaluator, 'fermion', card.model_dump(mode='json'), real['q'])):
        target = out / label
        target.mkdir()
        cfg = config(label).model_copy(update={'de_workers':1})
        ledger = WorkLedger(target, cfg)
        ev = cls(ROOT, cfg, ledger)
        frozen(ev)
        if shared_forwards is not None:
            ev.forwards = shared_forwards
        item = UnifiedCandidate(id=label, family=family, amplitude_json=json.dumps(data),
            rationale='Fixed historical reproducibility diagnostic, not a new discovery')
        result = ev.evaluate(item, item.card())
        shared_forwards = ev.forwards
        save(target / 'result.json', result)
        row = dict(label=label, status=result['status'], q=result.get('q'),
            reference_q=reference, difference=None if result.get('q') is None else result['q']-reference,
            reason=result.get('reason'), reward=result.get('reward'), counters=ledger.counters(),
            experiment=ev.contract)
        rows.append(row)
        save(target / 'summary.json', row)
        print(json.dumps({k:v for k,v in row.items() if k not in ('counters','experiment')}), flush=True)
    passed = all(r['status']=='scored' and abs(r['difference'])<1e-5 for r in rows)
    save(out / 'summary.json', dict(protocol, status='passed' if passed else 'unresolved', rows=rows))
    assert passed


if __name__ == '__main__':
    main()

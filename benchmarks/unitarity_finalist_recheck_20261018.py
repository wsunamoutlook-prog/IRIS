"""Fresh-source finalist replay; never rewrite the historical graph campaign."""
import json
from pathlib import Path
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate, FAMILIES
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_agent import run
from dm_discovery.unitarity_gate import audit, enforce, UnitarityPolicy, GateFailure
from dm_discovery.storage import write_json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'benchmarks/unitarity_hard_campaign_20261018'


def main():
    previous = json.loads((BASE / 'comparison.json').read_text())
    assert previous['status'] == 'completed'
    source = source_fingerprint(ROOT)
    validation = json.loads((ROOT / 'logs/validation_summary.json').read_text())
    assert validation['status'] == 'passed' and validation['source_hash'] == source
    out = BASE / 'postfix_verification'
    out.mkdir(exist_ok=False)
    snapshot_sources(ROOT, out)
    result = dict(evaluator_version=EVALUATOR_VERSION, source_hash=source,
        previous_source_hash=previous['source_hash'],
        dataset_hash=previous['dataset_hash'], background_hash=previous['background_hash'],
        inference_tier='approximate_recast', global_pvalue=None,
        official_reproduction=False, validation=validation, spins={})
    for spin in ('s0', 's05', 's1'):
        cfg = UnifiedConfig.model_validate_json((ROOT / f'configs/unitarity_hard_{spin}_20261018.json').read_text())
        # Changed source must refuse a historical graph resume, before new work.
        try:
            run(ROOT, cfg, BASE / spin, resume=True)
        except ValueError as exc:
            assert 'contract mismatch' in str(exc)
            refused = str(exc)
        else:
            raise AssertionError('Changed-source resume unexpectedly accepted')
        dest = out / spin
        dest.mkdir()
        ledger = WorkLedger(dest, cfg)
        evaluator = UnifiedEvaluator(ROOT, cfg, ledger)
        for key in ('dataset_hash', 'background_hash'):
            assert evaluator.contract[key] == previous[key]
        records = previous['spins'][spin]
        checked = []
        finalists = {r['candidate_id']: r for r in (records['best_reward'], records['best_q'])}
        for record in finalists.values():
            item = UnifiedCandidate.model_validate(record['proposal'])
            card = FAMILIES[item.family].model_validate(record['best']['card'])
            assert card.delta_keV != 0  # The degenerate-species repair cannot alter this branch.
            row = evaluator.evaluate(item, card)
            assert row['status'] == 'scored'
            dq = row['q'] - record['best']['q']
            da = row['fitted_partial_wave'] - record['best']['fitted_partial_wave']
            assert abs(dq) < 1e-4 and abs(da) < 1e-10
            stress_bound = None
            try:
                stress = audit(card, item.family, UnitarityPolicy(energies_GeV=(1.,), geometric_midpoints=False))
                stress_bound = stress['largest'] * row['amplitude_scale']
                stress_result = enforce(stress, row['amplitude_scale'])
            except GateFailure as exc:
                stress_result = dict(status=exc.status, **exc.feedback)
            checked.append(dict(candidate=record['candidate_id'], q=row['q'], q_difference=dq,
                fitted_partial_wave=row['fitted_partial_wave'], partial_wave_difference=da,
                selected_signal_count=row['selected_signal_count'], amplitude_scale=row['amplitude_scale'],
                mass_GeV=card.mass_GeV, delta_keV=card.delta_keV,
                gate=row['unitarity_summary'], stress_1_GeV=stress_result, stress_1_GeV_bound=stress_bound))
        result['spins'][spin] = dict(old_resume_refused=refused, checks=checked, counters=ledger.counters())
        write_json(out / 'summary.json', result)
        print(json.dumps(dict(spin=spin, checked=[{k: r[k] for k in ('candidate', 'q_difference', 'partial_wave_difference')} for r in checked])), flush=True)
    result['status'] = 'completed'
    write_json(out / 'summary.json', result)


if __name__ == '__main__':
    main()

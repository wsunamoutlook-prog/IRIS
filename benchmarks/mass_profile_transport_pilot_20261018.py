"""Two recorded neighbor-transport controls, not an additional theory search."""
import hashlib
import json
import os
from pathlib import Path

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[name] = '1'

import mass_profile_20261018 as scan
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_agent import immutable
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig


def main():
    out = scan.BASE / 'transport_pilot_20261018'
    out.mkdir(exist_ok=True)
    cfg = UnifiedConfig(analysis_id='mass-neighbor-transport-pilot', complexity_weight=0,
                        max_physics_calls=10, max_profile_calls=30,
                        max_total_reserved_evaluations=150000)
    ledger = WorkLedger(out, cfg)
    evaluator = UnifiedEvaluator(scan.ROOT, cfg, ledger)
    source_path = scan.BASE / 's0/500/summary.json'
    source = json.loads(source_path.read_text())['best']
    rows = []
    for mass in (400., 300.):
        x = list(source['x'])
        x[0] += 122. * 248. * (1 / 500. - 1 / mass)
        family, card = scan.make_card('s0', mass, 'endothermic', x)
        item = UnifiedCandidate(id='neighbor_transport', family=family,
            amplitude_json=card.model_dump_json(),
            rationale='Extra fixed-recoil parameter transport check; no new DE, original profiles retained')
        result = evaluator.evaluate(item, card)
        rows.append(dict(source_mass_GeV=500., target_mass_GeV=mass, x=x, result=result))
        print(json.dumps(dict(target_mass_GeV=mass, delta_keV=x[0], q=result.get('q'), status=result['status'])), flush=True)
    immutable(out / 'summary.json', dict(rows=rows, source_card=source['card'],
        contract=evaluator.contract, counters=ledger.counters(),
        inference_tier='approximate_recast', global_pvalue=None))
    immutable(out / 'run_manifest.json', dict(
        evaluator_version=EVALUATOR_VERSION, source_hash=source_fingerprint(scan.ROOT),
        driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        input_summary_sha256=hashlib.sha256(source_path.read_bytes()).hexdigest(),
        result_sha256=hashlib.sha256((out / 'summary.json').read_bytes()).hexdigest(),
        inference_tier='approximate_recast', global_pvalue=None,
        command='.venv/bin/python benchmarks/mass_profile_transport_pilot_20261018.py'))


if __name__ == '__main__':
    main()

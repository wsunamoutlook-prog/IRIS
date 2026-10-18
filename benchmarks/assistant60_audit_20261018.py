"""Audit completed assistant-directed runs; never mutate scores or histories."""
import hashlib
import json
import math
from pathlib import Path

from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.unified_schema import UnifiedConfig, parse_proposal, FAMILIES
from benchmarks.assistant60_transport_20261018 import ROOT, BASE, SPINS


def structure(row):
    c = FAMILIES[row['family']].model_validate(row['card'])
    blocks = getattr(c, 'terms', getattr(c, 'blocks', ()))
    signatures = []
    for b in blocks:
        d = b.model_dump(mode='json')
        for key in ('proton', 'neutron', 'proton_imag', 'neutron_imag'):
            if hasattr(b, key):
                d[key] = sorted([list(p) for p in getattr(b, key).polynomial()])
        signatures.append(d)
    exchanges = []
    for e in c.exchanges:
        d = e.model_dump(mode='json')
        exchanges.append({k: (v if isinstance(v, str) or v is None else
            [bool(z) for z in v] if isinstance(v, (list, tuple)) else bool(v)) for k,v in d.items()})
    return digest(dict(family=row['family'], species=c.species,
        branch='elastic' if not c.delta_keV else 'endo' if c.delta_keV > 0 else 'exo',
        blocks=signatures, exchanges=exchanges))


def audit():
    summaries = [json.loads((BASE/s/'summary.json').read_text()) for s in SPINS]
    source = source_fingerprint(ROOT)
    experiment = summaries[0]['contract']['experiment']
    validation = json.loads((ROOT/'logs/validation_summary.json').read_text())
    assert validation['status'] == 'passed' and validation['source_hash'] == source
    report = dict(source_hash=source, experiment=experiment, spins={},
        inference_tier='approximate_recast', global_pvalue=None,
        ranking_warning='Finite search; reward is coordinate-dependent, not evidence or significance.')
    all_rounds = []
    for s, summary in zip(SPINS, summaries):
        assert summary['status'] == 'completed' and summary['rounds_completed'] == 20
        assert summary['contract']['source_hash'] == source
        assert summary['contract']['experiment'] == experiment
        assert summary['counters']['assistant_calls'] == 20
        assert summary['counters']['real_api_calls'] == summary['counters']['mock_calls'] == 0
        assert summary['counters']['unresolved'] == 0  # Journal integrity, not physics coverage.
        cfg = UnifiedConfig.model_validate(summary['contract']['config'])
        rounds = []
        for n in range(1, 21):
            ctx = json.loads((BASE/s/'contexts'/f'round_{n}.json').read_text())
            previous = [] if n == 1 else json.loads((BASE/s/'memory'/f'round_{n-1}.json').read_text())['memory']
            assert ctx['memory'] == previous and ctx['memory_hash'] == digest(previous)
            proposal = parse_proposal((BASE/'proposals'/s/f'round_{n}.json').read_text(), ctx, cfg)
            assert len(proposal.candidates) == 1
            matches = list((BASE/s/'rounds').glob(f'{n}_*.json'))
            assert len(matches) == 1
            r = json.loads(matches[0].read_text())
            assert r['proposal'] == proposal.candidates[0].model_dump(mode='json')
            assert r['evaluations'] <= 12
            b = r['best']
            if b:
                assert all(math.isfinite(b[k]) for k in ('q', 'reward', 'selected_signal_count', 'amplitude_scale'))
                assert b['reward'] <= b['q'] + 1e-12
                card = proposal.candidates[0].at(r['best_coordinates'])
                assert card.model_dump(mode='json') == b['card']
            rounds.append(dict(round=n, spin=s, candidate_id=r['candidate_id'], family=r['proposal']['family'],
                rationale=r['proposal']['rationale'], best=b, evaluations=r['evaluations'], scored=r['scored'],
                failures=r['failures'], DE_converged=r['DE_converged'], coordinates=r['proposal']['coordinates']))
        physics = [json.loads(p.read_text()) for p in (BASE/s/'work/physics').glob('*.json')]
        for p in physics:
            v = p.get('value', {})
            if v.get('status') == 'scored':
                assert v['fit']['converged']
                assert v['fitted_partial_wave'] <= .5*(1+1e-10)
                assert v['global_pvalue'] is None and v['local_pvalue'] is None
        good = [r for r in rounds if r['best']]
        report['spins'][s] = dict(rounds=20, evaluated_parameter_points=sum(r['evaluations'] for r in rounds),
            scored_points=sum(r['scored'] for r in rounds),
            successful_rounds=len(good), counters=summary['counters'],
            syntactic_structures=len({structure(dict(family=r['family'],card=json.loads(
                json.loads((BASE/'proposals'/s/f'round_{r["round"]}.json').read_text())['candidates'][0]['amplitude_json']))) for r in rounds}),
            structure_count_definition='Native family, species/branch, spin blocks, polynomial monomial support, registered exchange topology; not independent physical theories.',
            best_reward=max(good, key=lambda r:r['best']['reward']), best_q=max(good, key=lambda r:r['best']['q']))
        all_rounds.extend(rounds)
    report['artifact_hashes'] = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
        [ROOT/'docs/ASSISTANT_60_ROUND_GOALS_20261018.md', Path(__file__),
         ROOT/'benchmarks/assistant60_transport_20261018.py']}
    target = BASE/'delivery'
    target.mkdir(exist_ok=False)
    (target/'audit.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    (target/'all_rounds.json').write_text(json.dumps(all_rounds, indent=2, allow_nan=False)+'\n')
    print(json.dumps({s:{k:v for k,v in report['spins'][s].items() if k not in ('best_reward','best_q')} for s in SPINS},indent=2))


if __name__ == '__main__':
    audit()

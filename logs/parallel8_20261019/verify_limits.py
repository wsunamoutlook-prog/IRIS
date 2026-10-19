"""Offline corner-case equivalence; no data fitting or API calls."""
import json
from pathlib import Path
from dm_discovery import unitarity_gate as gate
from dm_discovery.unified_schema import FAMILIES
from dm_discovery.search import source_fingerprint
from cluster.parallel_runtime import ParallelPoints, adapter_hash

ROOT = Path(__file__).resolve().parents[2]


def outcome(family, card, policy):
    try:
        wave = gate.audit(card, family, policy)
        try:
            gate.enforce(wave, .6/wave['largest'], policy)
            raise AssertionError('Known over-limit normalization was not rejected')
        except gate.GateFailure as exc:
            assert exc.status == 'physical_rejection'
            return dict(wave=wave, physical_failure=exc.feedback)
    except gate.GateFailure as exc:
        return dict(status=exc.status, feedback=exc.feedback)


def main():
    saved = json.loads((ROOT/'benchmarks/mass_profile_20261018/delivery/summary.json').read_text())['best']
    fixtures = []
    for label in ('s0', 's05', 's1'):
        row = saved[label]
        for delta in (0., -300.):
            d = dict(row['card'], delta_keV=delta)
            if delta == 0.:
                if label != 's05':
                    d['species'] = 'complex_elastic'
                for term in d.get('terms', d.get('blocks')):
                    term['neutron_imag'] = {'op':'constant','value':0.,'args':[],'power':None}
            fixtures.append((label+'_'+str(delta), row['family'], FAMILIES[row['family']].model_validate(d),
                gate.UnitarityPolicy(energies_GeV=(1e-5,.01), geometric_midpoints=False)))
    live = json.loads((ROOT/'logs/live500_progress_20261019_200837/summary.json').read_text())
    failed = live['memory'][2]['failures'][0]
    fixtures.append(('live_numerical_failure', 'fermion', FAMILIES['fermion'].model_validate(failed['card']),
                     gate.UnitarityPolicy(energies_GeV=(.5,), geometric_midpoints=False)))
    serial = {label:outcome(family, card, policy) for label,family,card,policy in fixtures}
    assert serial['live_numerical_failure']['status'] == 'numerical_unresolved'
    with ParallelPoints(8) as runtime:
        parallel = {label:outcome(family, card, policy) for label,family,card,policy in fixtures}
    assert parallel == serial
    report = dict(status='passed', exact_equivalence=True, api_calls=0,
        source_hash=source_fingerprint(ROOT), adapter_hash=adapter_hash(ROOT),
        outcomes=serial, worker_events=runtime.rows)
    (Path(__file__).with_name('limits_report.json')).write_text(json.dumps(report, indent=2))
    print(json.dumps(dict(status=report['status'], cases=list(serial), exact_equivalence=True, api_calls=0)))


if __name__ == '__main__':
    main()

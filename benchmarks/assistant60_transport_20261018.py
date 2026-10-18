"""File transport/reporting only. Proposals are authored by the chat assistant.

No mock, automated candidate policy, API calls or score edits occur here.
Run with --initialize once; otherwise run one pending proposal per selected spin.
"""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import time

from dm_discovery.unified_schema import UnifiedConfig, UnifiedCandidate, parse_proposal
from dm_discovery.f_grammar import Expression

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'benchmarks/assistant60_20261018'
SPINS = ('s0', 's05', 's1')


def const(v):
    return Expression(op='constant', value=float(v))


def poly(c=1., x=0., y=0.):
    parts = [const(c)]
    for key, value in [('x', x), ('y', y)]:
        if value:
            parts.append(Expression(op='multiply', args=(const(value), Expression(op=key))))
    return parts[0] if len(parts) == 1 else Expression(op='add', args=tuple(parts))


def coord(path, lower, upper, scale='linear'):
    return dict(path=path, lower=lower, upper=upper, scale=scale)


def regular(spin, specs, mass=1300., delta=350.):
    """Serialize explicitly supplied structures/couplings; no selection policy."""
    from dm_discovery.scalar_space import ScalarSpace, ScalarTerm
    from dm_discovery.fermion_space import FermionSpace, ComplexBlock
    from dm_discovery.spin_one import VectorSpace, VectorTerm
    from dm_discovery.f_matching import term
    common = dict(name='assistant_regular', mass_GeV=mass, delta_keV=delta,
                  reference_GeV=.25, coefficient_GeV_minus2=1e-6)
    if spin == 's05':
        blocks = []
        for label, p, n in specs:
            keyword = {'direction': int(label[1:])} if label.startswith('d') else {'contact': term(label)}
            blocks.append(ComplexBlock(**keyword, proton=p, neutron=n))
        return 'fermion_local', FermionSpace(**common, blocks=tuple(blocks))
    common['species'] = 'complex_transition' if delta else 'complex_elastic'
    if spin == 's0':
        return 'scalar', ScalarSpace(**common, terms=tuple(ScalarTerm(direction=l, proton=p, neutron=n) for l,p,n in specs))
    return 'vector', VectorSpace(**common, terms=tuple(VectorTerm(tensor=l.split(':')[0], direction=l.split(':')[1], proton=p, neutron=n) for l,p,n in specs))


def best_card(spin, by='reward'):
    from dm_discovery.unified_schema import FAMILIES
    rows = [json.loads(p.read_text()) for p in (BASE / spin / 'rounds').glob('*.json')]
    row = max((r for r in rows if r.get('best')), key=lambda r:r['best'][by])
    return row['proposal']['family'], FAMILIES[row['proposal']['family']].model_validate(row['best']['card']), row


def emit(spin, family, card, rationale, coordinates, normalization='profiled_amplitude'):
    out = BASE / spin
    contexts = sorted((out / 'contexts').glob('round_*.json'), key=lambda p: int(p.stem.split('_')[1]))
    ctx = json.loads(contexts[-1].read_text())
    n = ctx['round']
    item = UnifiedCandidate(id=f'{spin}_r{n:02}', family=family,
        amplitude_json=card.model_dump_json(), rationale=rationale,
        coordinates=coordinates, normalization=normalization)
    proposal = dict(round=n, memory_hash=ctx['memory_hash'], strategy=rationale,
                    candidates=[item.model_dump(mode='json')])
    text = json.dumps(proposal, indent=2, allow_nan=False)
    cfg = UnifiedConfig.model_validate_json((ROOT / f'configs/assistant60_{spin}_20261018.json').read_text())
    parse_proposal(text, ctx, cfg)
    path = BASE / 'proposals' / spin / f'round_{n}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ValueError('Never overwrite a proposal: ' + str(path))
    path.write_text(text + '\n')
    print(json.dumps(dict(spin=spin, round=n, proposal=str(path), rationale=rationale)))


def latest(spin):
    files = sorted((BASE / spin / 'rounds').glob('*.json'), key=lambda p: int(p.name.split('_')[0]))
    if not files:
        return None
    return json.loads(files[-1].read_text())


def show(spin):
    rows = []
    for p in sorted((BASE / spin / 'rounds').glob('*.json'), key=lambda p: int(p.name.split('_')[0])):
        r = json.loads(p.read_text()); b = r.get('best')
        rows.append(dict(round=int(p.name.split('_')[0]), evaluations=r['evaluations'], scored=r['scored'],
            q=b['q'] if b else None, reward=b['reward'] if b else None,
            mass=b['card']['mass_GeV'] if b else None, delta=b['card']['delta_keV'] if b else None,
            count=b['selected_signal_count'] if b else None,
            failures=sorted(set(x.get('reason', x['status']) for x in r['failures']))))
    summary = json.loads((BASE / spin / 'summary.json').read_text())
    valid = [r for r in rows if r['reward'] is not None]
    print(json.dumps(dict(spin=spin, rounds=len(rows), latest=rows[-1] if rows else None,
        best_reward=max(valid, key=lambda r:r['reward']) if valid else None,
        best_q=max(valid, key=lambda r:r['q']) if valid else None,
        status=summary.get('status'), counters=summary.get('counters')), allow_nan=False))


def run_one(spin, initialize):
    out = BASE / spin
    cmd = [str(ROOT / '.venv/bin/python'), '-m', 'dm_discovery', 'unified-agent',
           '--config', str(ROOT / f'configs/assistant60_{spin}_20261018.json'), '--output', str(out)]
    if not initialize:
        contexts = sorted((out / 'contexts').glob('round_*.json'), key=lambda p: int(p.stem.split('_')[1]))
        n = json.loads(contexts[-1].read_text())['round']
        proposal = BASE / 'proposals' / spin / f'round_{n}.json'
        if not proposal.exists():
            raise ValueError('Missing assistant-authored proposal')
        cmd += ['--resume', '--proposal', str(proposal)]
    else:
        n = 0
    log = BASE / 'logs' / f'{spin}_round_{n}.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    if log.exists():
        raise ValueError('Refuse to overwrite execution log')
    start = time.monotonic()
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    with log.open('w') as f:
        proc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT)
    print(json.dumps(dict(spin=spin, round=n, exit_code=proc.returncode,
                         seconds=time.monotonic()-start, log=str(log))), flush=True)
    if proc.returncode:
        print(log.read_text()[-4000:], flush=True)
        raise RuntimeError('Graph failed; inspect before resuming')
    if not initialize:
        show(spin)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--initialize', action='store_true')
    p.add_argument('--show', action='store_true')
    p.add_argument('--spins', nargs='+', default=list(SPINS), choices=SPINS)
    args = p.parse_args()
    if args.show:
        for spin in args.spins:
            show(spin)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(args.spins)) as pool:
            futures = [pool.submit(run_one, spin, args.initialize) for spin in args.spins]
            for future in concurrent.futures.as_completed(futures):
                future.result()

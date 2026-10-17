"""Re-fit only the refined four-band branch; retain unchanged comparisons."""
from pathlib import Path
import argparse, csv, json, shutil
import numpy as np
from lz_atmospheric_comparison_20261015 import Run, ROOT, write, sha


def main(out, bank, previous):
    prior_dirs = [ROOT/'benchmarks'/n for n in (
        'atmospheric_comparison_20261015', 'atmospheric_comparison_v2_20261015',
        'atmospheric_forced_20261015')]
    prior = sum(len(json.loads((p/'attempts.json').read_text())) for p in prior_dirs)

    class BudgetRun(Run):
        def fit(self, *args, **kwargs):
            # Reserve all four possible starts before entering the retry loop.
            if prior + len(self.attempts) + 4 > 80:
                raise RuntimeError('Global 80-start audit budget would be exceeded')
            return super().fit(*args, **kwargs)

    a = BudgetRun(out, bank)
    old = json.loads((previous/'contract.json').read_text())
    current = json.loads((out/'contract.json').read_text())
    for k in ('source_hash', 'event_hash', 'dataset_hash', 'evaluator_version'):
        if old[k] != current[k]:
            raise ValueError('Changed comparison context: '+k)
    old_bank = ROOT/'benchmarks/atmospheric_bank_v2_20261015'
    unchanged = {}
    for key in a.tensors:
        if key == 'band_0':
            continue
        if sha(old_bank/(key+'.npz')) != sha(bank/(key+'.npz')):
            raise ValueError('Unexpected second changed spectrum: '+key)
        unchanged[key] = sha(bank/(key+'.npz'))

    # Original fits are copied with explicit provenance, not counted as reruns.
    rows = list(csv.DictReader((previous/'comparison.csv').open()))
    for row in rows:
        if row['scenario'] != 'free_spectrum':
            dest = out/row['scenario']
            if not dest.exists():
                shutil.copytree(previous/row['scenario'], dest)
    reuse = dict(parent_run=str(previous), parent_contract_sha256=sha(previous/'contract.json'),
        unchanged_spectra=unchanged, changed_spectrum='band_0',
        reused_scenarios=sorted({r['scenario'] for r in rows if r['scenario'] != 'free_spectrum'}),
        reuse_reason='Only band_0 interpolation changed; these likelihood predictions are identical.')
    write(out/'reuse_manifest.json', reuse)
    null = a.pair('free_spectrum')
    for label in ('AA', 'A14_A2', 'A14_A8'):
        a.pair('free_spectrum', label, null)
    e, n, alt = a.endpoints[('free_spectrum', 'A14')]
    checks = []
    for isdm, ref in ((False,n), (True,alt)):
        warm = dict(ref['evaluation']['parameters'])
        for j in range(4):
            warm[f'atmo_band_{j}_count'] = .4
        repeat = a.fit(e, f'restarts/free_spectrum_{isdm}', isdm, warm)
        error = abs(repeat['evaluation']['nll']-ref['evaluation']['nll'])
        checks.append(dict(name='restart', dm=isdm, delta_nll=error, passed=error<1e-3))
    # Check the new high-order interpolant's derivatives at an interior point
    # with nonzero neutrino flux, not only at its zero-flux optimum.
    x = np.array([alt['evaluation']['parameters'][n] for n in e.names])
    for j in range(4):
        x[e.index[f'atmo_band_{j}_count']] = .2
    _, grad, *_ = e._compute(x)
    errors=[]
    for name in ['gain1_z','gain2_z']+[f'atmo_band_{j}_count' for j in range(4)]:
        j=e.index[name];h=1e-5;xp=x.copy();xm=x.copy();xp[j]+=h;xm[j]-=h
        num=(e._compute(xp)[0]-e._compute(xm)[0])/(2*h)
        errors.append(abs(num-grad[j])/max(1.,abs(num),abs(grad[j])))
    checks.append(dict(name='refined_gradient_nonzero_flux', maximum=max(errors),passed=max(errors)<2e-4))
    combined=[r for r in rows if r['scenario']!='free_spectrum']+a.rows
    with (out/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(combined[0]));w.writeheader();w.writerows(combined)
    write(out/'checks.json',checks)
    write(out/'summary.json',dict(status='passed' if all(c['passed'] for c in checks) else 'unresolved',
        new_profile_starts=len(a.attempts), prior_profile_starts=prior,
        total_profile_starts=prior+len(a.attempts), new_converged=sum(r['converged'] for r in a.attempts),
        new_objective_calls=sum(r['optimizer_evaluations'] for r in a.attempts),
        unique_paired_comparisons=len(combined),reused_comparisons=len(combined)-len(a.rows),
        source_hash=a.source,event_hash=a.event_hash,inference_tier='approximate_recast',
        local_pvalue=None,global_pvalue=None,
        scope='Fixed historical DM shapes; conditional DUNE-labeled flux; site unresolved; vector elastic only'))
    if not all(c['passed'] for c in checks):
        raise ArithmeticError('Final numerical review failed')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--bank',type=Path,required=True)
    p.add_argument('--previous',type=Path,required=True)
    a=p.parse_args();main(a.output,a.bank,a.previous)

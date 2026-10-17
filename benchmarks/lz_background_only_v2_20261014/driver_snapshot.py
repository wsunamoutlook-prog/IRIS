"""Finite paired background/DM profiles with frozen, verified signal tensors.

No particle or detector-response formula is changed by this driver. Conditions
reuse the previously audited measured-EC banks and control assumptions.
"""
from pathlib import Path
import argparse
import copy
import csv
import json
import time
import numpy as np
from scipy.special import gammaln, xlogy

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.f_lz_latest import latest_bank, KEY
from dm_discovery.f_nuclear import sha, write
from dm_discovery.lz_ec_measured import MeasuredLikelihood, LogTensor, line_ratio, line_log_kernel
from dm_discovery.lz_ec_background import _parameter, _component
from dm_discovery.experiment_likelihood import ExperimentSpec
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.lz_2d_approx import MomentResponse

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT/'benchmarks/f_de_metadata_verified_20261013'
BANK = ROOT/'benchmarks/lz_ec_measured_bank_v3_20261012'
VERSION = 'paired-fixed-amplitude-background-audit-1.0.1'
LABELS = {'candidate_01': 'C1_A14', 'candidate_02': 'C2_AA',
          'candidate_03': 'R3b_A14_A2', 'candidate_04': 'R3c_A14_A8'}
VARIANTS = [
    dict(name='reference', evidence='measured nuisances; conditional moment response'),
    dict(name='split_selection', split=True, evidence='unknown low/high selection diagnostic'),
    dict(name='correlated_errors', corr=1., gcorr=-.8, evidence='unknown covariance diagnostic'),
    dict(name='I125_other_high', other='high', evidence='physical residual-branch energy endpoint'),
    dict(name='high_charge_0p8', high=.8, evidence='uncalibrated high-energy mean-response diagnostic'),
    dict(name='high_charge_1p0', high=1., evidence='uncalibrated high-energy mean-response diagnostic'),
    dict(name='transfer_half', transfer=.5, evidence='uncalibrated MSSI control transfer diagnostic'),
    dict(name='transfer_double', transfer=2., evidence='uncalibrated MSSI control transfer diagnostic'),
    dict(name='control_contamination', contamination=True, evidence='nonnegative unknown MSSI-control contamination'),
]


class Analysis:
    def __init__(self, out):
        self.out = out
        self.source = source_fingerprint(ROOT)
        self.base_bank, self.inputs, self.cfg, self.spec, _ = latest_bank(ROOT)
        self.prepared = load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011', 'moment_baseline')
        self.response = MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
        self.candidates = {}
        self.files = {str(p.relative_to(ROOT)): sha(p) for p in [
            Path(__file__), ROOT/'docs/LZ_BACKGROUND_ONLY_GOALS_20261014.md',
            ROOT/'configs/lz_ec_measured_inputs_20261012.json',
            ROOT/'data/lz_ec_rare_sources_20261012/extracted_inputs.json',
            ROOT/'data/lz_release_network_20260922T212400Z/HEPData_182472_v1_yaml.tar.gz',
            ROOT/'benchmarks/lz_ec_rare_20261012/EC_q0p9/r1_constant_delta300/spec.json',
            BANK/'contract.json', BANK/'migration.json',
        ]}
        migration = json.loads((BANK/'migration.json').read_text())
        for name, expected in migration['arrays'].items():
            p = BANK/name
            if sha(p) != expected:
                raise ValueError('Changed historical response bank: '+name)
            self.files[str(p.relative_to(ROOT))] = expected
        for name, label in LABELS.items():
            path = ARCHIVE/name
            result = json.loads((path/'result.json').read_text())
            if result['status'] != 'scored' or result['source_hash'] != self.source:
                raise ValueError('Saved signal not verified under current physics source')
            with np.load(path/'signal.npz') as z:
                tensor = LogTensor.from_coefficients(z['coefficients'], 2)
            self.candidates[label] = dict(path=path, result=result, tensor=tensor,
                card=json.loads((path/'candidate.json').read_text()))
            for p in path.iterdir():
                if p.is_file():
                    self.files[str(p.relative_to(ROOT))] = sha(p)
        x, y = self.prepared['x_edges'], self.prepared['y_edges']
        xc, yc = (x[1:]+x[:-1])/2, (y[1:]+y[:-1])/2
        self.window = ((xc[:, None] >= 450) & (yc[None, :] <= 4)).ravel()
        self.cell = (np.searchsorted(x, 540.07916)-1)*(len(y)-1)+np.searchsorted(y, 3.966964)-1
        self.attempts = []
        previous = ROOT/'benchmarks/lz_background_only_20261014/attempts.json'
        self.prior_attempts = json.loads(previous.read_text()) if previous.exists() else []
        self.endpoints = {}
        self.rows = []
        self.checks = []

    def engine(self, variant, label='C1_A14', masked=False):
        bank = dict(self.base_bank)
        high, other = variant.get('high', .9), variant.get('other', 'low')
        bank['lines'] = {}
        used = {'ordinary': sha(BANK/'ordinary.npz')}
        for isotope in ('Xe124', 'I125'):
            bank['lines'][isotope] = []
            lines = list(self.inputs['ec_lines'][isotope])
            if isotope == 'I125':
                lines += [dict(mode='higher_'+other)]
            for line in lines:
                shell = ('M' if line['mode'] == 'MM' else 'L') if isotope == 'Xe124' and line['mode'] in ('LL', 'LM', 'LN', 'MM') else None
                p = BANK/f'{isotope}_{line["mode"]}_{high}.npz'
                used[p.name] = self.files[str(p.relative_to(ROOT))]
                with np.load(p) as z:
                    tensor = LogTensor.from_coefficients(z['coefficients'], 3 if shell else 2)
                bank['lines'][isotope].append(dict(tensor=tensor, shell=shell, mode=line['mode']))
        candidate = self.candidates[label]
        coeff = np.concatenate([bank['ordinary'].coefficients,
                                candidate['tensor'].coefficients[:, :, None]], axis=2)
        bank['ordinary'] = LogTensor.from_coefficients(coeff, 2)
        bank['ordinary_keys'] = list(bank['ordinary_keys'])+[KEY]
        bank['hash'] = digest(dict(background=used, signal=sha(candidate['path']/'signal.npz')))
        d = self.spec.model_dump(mode='json')
        transfer = variant.get('transfer', 1.)
        for c in d['components']:
            if c['name'] in ('MSSI_wall', 'MSSI_rfr'):
                for sample in ('science', 'prompt', 'delayed'):
                    c['expected_counts'][sample] = (np.asarray(c['expected_counts'][sample])*transfer).tolist()
        if variant.get('contamination'):
            for j in range(12):
                name = f'control_other_{j}'
                _parameter(d, name, .1, 30.)
                values = np.zeros(12)
                values[j] = 1.
                _component(d, name, name, {'MSSI_disjoint': values})
        spec = ExperimentSpec.model_validate(d)
        keep = None
        if masked:
            keep = np.ones(sum(len(s.counts) for s in spec.samples), bool)
            # Science is first in the frozen specification; assert rather than assume.
            assert spec.samples[0].name == 'science' and len(spec.samples[0].counts) == len(self.window)
            keep[:len(self.window)] = ~self.window
        e = MeasuredLikelihood(spec, bank, self.inputs, self.cfg, KEY,
            source_constraint=True, split_survival=variant.get('split', False),
            correlation=variant.get('corr', 0.), gain_correlation=variant.get('gcorr', 0.), keep=keep)
        e.upper[e.index['signal_strength']] = min(e.upper[e.index['signal_strength']],
            candidate['result']['signal_upper_from_unitarity'])
        e.likelihood_hash = digest(dict(base=e.likelihood_hash, variant=variant,
            signal_upper=float(e.upper[e.index['signal_strength']]), driver=VERSION))
        if e.dataset_hash != candidate['result']['dataset_hash']:
            raise ValueError('Observation/auxiliary data changed')
        return e

    @staticmethod
    def warm(e, values):
        result = dict(zip(e.names, map(float, e.initial)))
        result.update({k: v for k, v in (values or {}).items() if k in result})
        if 'low_survival' in result and 'low_survival' not in (values or {}):
            result['low_survival'] = result['extra_survival']
        return result

    def fit(self, e, path, fixed=None, warm=None, category='primary'):
        path.mkdir(parents=True, exist_ok=False)
        for number in range(1, 4):
            if len(self.attempts)+len(self.prior_attempts) >= 90:
                raise RuntimeError('Prespecified profile budget exhausted')
            start = time.monotonic()
            print(json.dumps(dict(stage='profile', endpoint=str(path.relative_to(self.out)), attempt=number)), flush=True)
            try:
                fit = e.profile(fixed, warm=self.warm(e, warm), max_evaluations=5000,
                                max_iterations=900, tolerance=5e-5)
            except Exception as exc:
                record = dict(status='exception', error=repr(exc), category=category,
                              endpoint=str(path.relative_to(self.out)), attempt=number)
                self.attempts.append(record)
                write(path/f'attempt_{number}.json', record)
                write(self.out/'attempts.json', self.attempts)
                raise
            record = dict(endpoint=str(path.relative_to(self.out)), attempt=number,
                category=category, converged=fit['converged'], kkt=fit['kkt'],
                optimizer_evaluations=fit['optimizer_evaluations'], seconds=time.monotonic()-start)
            self.attempts.append(record)
            write(path/f'attempt_{number}.json', fit)
            write(self.out/'attempts.json', self.attempts)
            warm = fit['evaluation']['parameters']
            if fit['converged']:
                write(path/'fit.json', fit)
                return fit
            if number == 2:
                # An objective-tolerance stop can leave a small KKT residual.
                # A finite convex displacement preserves the linear domain;
                # do not relax the convergence threshold or alter the objective.
                warm = {n: .99*warm[n]+.01*float(e.initial[i]) for i, n in enumerate(e.names)}
        raise ArithmeticError('Profile unresolved: '+str(path))

    def parts(self, e, values):
        x = np.array([values[n] for n in e.names])
        mu, _, components = e.prediction(x)
        n = e.counts
        terms = mu-xlogy(n, mu)+gammaln(n+1)
        b = e.base
        r = x[b.aux_indices]-b.aux_observation
        aux = .5*r@b.aux_precision@r+b.aux_constant
        r = b.linear_A@x[:e.n0]-b.linear_observation
        aux += .5*r@b.linear_precision@r+b.linear_constant
        z = x[e.cindices]
        aux += .5*z@np.linalg.solve(e.cov, z)+.5*(np.linalg.slogdet(e.cov)[1]+len(z)*np.log(2*np.pi))
        parts = {'auxiliary': float(aux)}
        for sample, sl in b.slices.items():
            if sample == 'science':
                parts['science_known_window'] = float(terms[sl][self.window & e.keep[sl]].sum())
                parts['science_other'] = float(terms[sl][~self.window & e.keep[sl]].sum())
            else:
                parts[sample] = float(terms[sl][e.keep[sl]].sum())
        total = sum(parts.values())
        delta = total-e.evaluate(x)['nll']
        if abs(delta) > 1e-8:
            raise ArithmeticError('Independent NLL mismatch')
        sl = b.slices['science']
        groups = {}
        for name, vector in components.items():
            group = 'ER' if name.startswith('er_') else name
            if group not in groups:
                groups[group] = np.zeros(len(self.window))
            groups[group] += vector[sl]
        return dict(nll=total, parts=parts, independent_nll_error=delta,
            known_window={k: float(v[self.window].sum()) for k, v in groups.items()},
            candidate_cell={k: float(v[self.cell]) for k, v in groups.items()},
            selected_science={k: float(v.sum()) for k, v in groups.items()},
            observed_window=int(n[sl][self.window].sum()), observed_cell=int(n[sl][self.cell]),
            parameters=values)

    def gradient_check(self, e, fit):
        x = .9*np.array([fit['evaluation']['parameters'][n] for n in e.names])+.1*e.initial
        analytic = e._compute(x)[1]
        rows = []
        for j, name in enumerate(e.names):
            h = 1e-5*max(1., abs(x[j]))
            xp, xm = x.copy(), x.copy()
            xp[j] += h
            xm[j] -= h
            fn = lambda a: self.parts(e, dict(zip(e.names, map(float, a))))['nll']
            num = (fn(xp)-fn(xm))/(2*h)
            error = abs(num-analytic[j])/max(1., abs(num), abs(analytic[j]))
            rows.append(dict(parameter=name, scaled_error=float(error)))
        return dict(kind='gradient', maximum_scaled_error=max(r['scaled_error'] for r in rows),
                    passed=all(r['scaled_error'] <= 2e-4 for r in rows), parameters=rows)

    def exact_ec_check(self, variant, e, fit):
        class Constant:
            def __init__(self, value, d):
                self.value, self.d = value, d
            def evaluate(self, z):
                return self.value, np.zeros((self.d,)+self.value.shape)
        x = np.array([fit['evaluation']['parameters'][n] for n in e.names])
        gain = [x[e.index[n]] for n in ('gain1_z', 'gain2_z')]
        oldbank = e.bank
        newbank = copy.deepcopy(oldbank)
        max_l1 = 0.
        for isotope in ('Xe124', 'I125'):
            lines = list(self.inputs['ec_lines'][isotope])
            if isotope == 'I125':
                lines += [dict(mode='higher_'+variant.get('other', 'low'),
                               energy_keV=36.5 if variant.get('other') == 'high' else 35.5)]
            for item, line in zip(newbank['lines'][isotope], lines):
                z = x[e.index[item['shell']+'_z']] if item['shell'] else 0.
                ratio = line_ratio(self.response, self.inputs, self.cfg, isotope, line,
                                   z, variant.get('high', .9))
                value = np.exp(line_log_kernel(self.response, line['energy_keV'], ratio,
                    self.prepared['x_edges'], self.prepared['y_edges'], gain, order=96))
                before, _ = item['tensor'].evaluate(gain+([z] if item['shell'] else []))
                max_l1 = max(max_l1, float(abs(before/before.sum()-value/value.sum()).sum()))
                item['tensor'] = Constant(value, 3 if item['shell'] else 2)
        before = self.parts(e, fit['evaluation']['parameters'])
        try:
            e.bank = newbank
            after = self.parts(e, fit['evaluation']['parameters'])
        finally:
            e.bank = oldbank
        ec = lambda d: sum(d['candidate_cell'][n] for n in ('Xe124', 'I125'))
        error = abs(ec(before)/ec(after)-1)
        dnll = after['nll']-before['nll']
        return dict(kind='direct_EC_quadrature', delta_nll=dnll, max_normalized_line_L1=max_l1,
            candidate_EC_relative_error=error, passed=bool(abs(dnll)<=1e-3 and max_l1<=1e-3 and error<=.01))

    def run(self):
        if self.out.exists():
            raise ValueError('Output already exists; historical runs are immutable')
        validation = json.loads((ROOT/'logs/validation_summary.json').read_text())
        if validation.get('status') != 'passed' or validation.get('source_hash') != self.source:
            raise ValueError('Run current validation first')
        self.out.mkdir(parents=True)
        (self.out/'driver_snapshot.py').write_text(Path(__file__).read_text())
        (self.out/'goals.md').write_text((ROOT/'docs/LZ_BACKGROUND_ONLY_GOALS_20261014.md').read_text())
        write(self.out/'input_contract.json', dict(files=self.files, source_hash=self.source,
            driver_version=VERSION, variants=VARIANTS, evaluator_version=EVALUATOR_VERSION,
            dataset_hash=next(iter(self.candidates.values()))['result']['dataset_hash']))
        write(self.out/'validation.json', validation)
        write(self.out/'prior_attempts.json', self.prior_attempts)
        warm_null = json.loads((ARCHIVE/'candidate_01/null.json').read_text())['evaluation']['parameters']
        for variant in VARIANTS:
            name = variant['name']
            e0 = self.engine(variant)
            null = self.fit(e0, self.out/name/'H0', {'signal_strength': 0.}, warm_null)
            self.endpoints[(name, 'H0')] = null
            if name == 'reference':
                warm_null = null['evaluation']['parameters']
            d0 = self.parts(e0, null['evaluation']['parameters'])
            write(self.out/name/'H0'/'diagnostics.json', d0)
            for label, candidate in self.candidates.items():
                e = self.engine(variant, label)
                p0 = self.warm(e, null['evaluation']['parameters'])
                if abs(self.parts(e, p0)['nll']-d0['nll']) > 1e-10:
                    raise ArithmeticError('H0 depends on the unused signal template')
                oldfit = json.loads((candidate['path']/'fits.json').read_text())[-1]
                warm = dict(p0, signal_strength=oldfit['evaluation']['parameters']['signal_strength'])
                best = self.fit(e, self.out/name/label, warm=warm)
                self.endpoints[(name, label)] = best
                d1 = self.parts(e, best['evaluation']['parameters'])
                write(self.out/name/label/'diagnostics.json', d1)
                q = 2*(d0['nll']-d1['nll'])
                if q < -1e-6:
                    raise ArithmeticError('Alternative worse than nested H0')
                pieces = {k: 2*(d0['parts'][k]-d1['parts'][k]) for k in d0['parts']}
                if abs(sum(pieces.values())-q) > 1e-8:
                    raise ArithmeticError('Likelihood decomposition failed')
                mu = best['evaluation']['parameters']['signal_strength']
                scale = np.sqrt(mu/candidate['result']['reference_selected_count'])
                row = dict(condition=name, evidence=variant['evidence'], candidate=label,
                    null_nll=d0['nll'], best_nll=d1['nll'], q_uncalibrated=max(0., q),
                    fitted_signal_count=mu, amplitude_scale=float(scale),
                    amplitude_scale_ratio_to_reference=float(scale/candidate['result']['amplitude_scale']),
                    reference_q=candidate['result']['likelihood_improvement'],
                    q_change=q-candidate['result']['likelihood_improvement'],
                    null_kkt=null['kkt'], best_kkt=best['kkt'], improvement_parts=pieces,
                    null_background_window=sum(d0['known_window'].values()),
                    null_background_cell=sum(d0['candidate_cell'].values()),
                    null_EC_window=sum(d0['known_window'][n] for n in ('Xe124', 'I125')),
                    local_pvalue=None, global_pvalue=None)
                if name == 'reference':
                    if abs(row['q_change']) > 1e-3 or abs(mu-candidate['result']['fitted_signal_count']) > 1e-3:
                        raise ArithmeticError('Reference reproduction failed')
                self.rows.append(row)
                write(self.out/'rows.json', self.rows)
            for label in ('H0', 'C1_A14') if name in ('reference', 'split_selection', 'high_charge_0p8') else ():
                e = self.engine(variant)
                original = self.endpoints[(name, label)]
                alternative_start = {n: .8*original['evaluation']['parameters'][n]+.2*float(e.initial[i])
                                     for i, n in enumerate(e.names)}
                repeat = self.fit(e, self.out/name/(label+'_restart'),
                    {'signal_strength': 0.} if label == 'H0' else None,
                    warm=alternative_start, category='restart')
                delta = repeat['evaluation']['nll']-original['evaluation']['nll']
                self.checks.append(dict(condition=name, endpoint=label, kind='alternate_start',
                    delta_nll=delta, passed=bool(abs(delta)<=1e-3)))
            if name in ('reference', 'split_selection', 'high_charge_0p8'):
                e = self.engine(variant, masked=True)
                masked = self.fit(e, self.out/name/'H0_leave_window_out', {'signal_strength': 0.},
                    null['evaluation']['parameters'], category='masked_diagnostic')
                write(self.out/name/'H0_leave_window_out'/'diagnostics.json',
                      self.parts(e, masked['evaluation']['parameters']))
                for label in ('H0', 'C1_A14'):
                    e = self.engine(variant)
                    result = self.exact_ec_check(variant, e, self.endpoints[(name, label)])
                    self.checks.append(result|dict(condition=name, endpoint=label))
                self.checks.append(self.gradient_check(e, self.endpoints[(name, 'C1_A14')])|dict(condition=name))
            write(self.out/'checks.json', self.checks)
        changed = [p for p, h in self.files.items() if sha(ROOT/p) != h]
        if changed or source_fingerprint(ROOT) != self.source:
            raise ArithmeticError('Historical inputs/source changed: '+str(changed))
        with (self.out/'comparison.csv').open('w', newline='') as f:
            fields = [k for k in self.rows[0] if k != 'improvement_parts']
            w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
            w.writeheader()
            w.writerows(self.rows)
        summary = dict(status='passed' if all(c['passed'] for c in self.checks) else 'validation_failed',
            evaluator_version=EVALUATOR_VERSION, driver_version=VERSION, source_hash=self.source,
            dataset_hash=next(iter(self.candidates.values()))['result']['dataset_hash'],
            inference_tier='approximate_recast', official_reproduction=False,
            local_pvalue=None, global_pvalue=None, fixed_amplitudes=4, conditions=len(VARIANTS),
            primary_endpoint_pairs=len(self.rows), profile_attempts=len(self.attempts),
            previous_run_attempts=len(self.prior_attempts),
            combined_profile_attempts=len(self.attempts)+len(self.prior_attempts),
            converged_attempts=sum(a.get('converged', False) for a in self.attempts),
            optimizer_evaluations=sum(a.get('optimizer_evaluations', 0) for a in self.attempts),
            theory_evaluations=0, API_calls=0, toys=0, broad_tail_components_added=0,
            old_inputs_unchanged=True, all_checks_passed=all(c['passed'] for c in self.checks),
            claims='Conditional fixed-endpoint comparison; not calibrated evidence or a complete background envelope.')
        write(self.out/'summary.json', summary)
        print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    Analysis(args.output.resolve()).run()

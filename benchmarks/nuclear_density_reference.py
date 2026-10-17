"""Bounded, offline nuclear-reference audit; never a production backend.

Run only the pinned, locally built dmscatter executables. Keep original input,
stdout and pointwise results. Different nuclear Hamiltonians are comparisons,
not an accuracy test against one another. No clipping or PSD projection.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
import math
import shutil
import subprocess
import tarfile

import numpy as np

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.nuclear_backend import amplitude_squared, prepare_archive, target_properties
from dm_discovery.schemas import Term, digest
from dm_discovery.search import source_fingerprint

ROOT = Path(__file__).resolve().parents[1]
COMMIT = 'd5c4046b4d4cd715af12f1251fac40b6e25b85d5'
ORIGINAL = ROOT / 'data/nuclear_reference_20260914/original' / ('dmscatter-' + COMMIT)
BINARIES = {name: ROOT / '.runtime' / folder / 'bin/dmscatter' for name, folder in (
    ('export6', 'dmscatter-reference-20260914'),
    ('export17', 'dmscatter-reference17-20260914'))}
TOLERANCES = {
    'dmformfactor_7decimal_rate_relative': 1e-3,
    'dmformfactor_rate_absolute': 1e-9,
    'near_zero_M_number_sum_rule_relative': 5e-5,
    'export_rounding_relative': 5e-14,
    'different_nuclear_models': None,
    'cancellation_physical_error_bound': None,
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run_reference(out, label, variant, density, mode, Z, N, energies, controls):
    run = out / 'runs' / label
    run.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(density, run / 'target.dres')
    (run / 'energies.dat').write_text(''.join(f'{x:.17e}\n' for x in energies))
    # Direct input avoids upstream Python wrapper's ten-decimal coupling output
    # and shell path handling. Energy-file mode avoids its interpolation, too.
    text = f'{mode}\n{Z}\n{N}\nrun\ntarget\nenergies.dat\n'
    (run / 'run.input').write_text(text)
    (run / 'run.control').write_text('useenergyfile 1\n' + controls)
    result = subprocess.run([str(BINARIES[variant])], input=text, cwd=run,
                            text=True, capture_output=True, timeout=30, check=False)
    (run / 'stdout.txt').write_text(result.stdout)
    (run / 'stderr.txt').write_text(result.stderr)
    output = run / ('nucresponse_spectra.dat' if mode == 'ws' else 'eventrate_spectra.dat')
    if result.returncode or not output.is_file():
        raise RuntimeError(f'dmscatter failed or produced no file: {label}')
    table = np.atleast_2d(np.loadtxt(output))
    if len(table) != len(energies) or not np.isfinite(table).all():
        raise RuntimeError(f'Invalid reference output: {label}')
    metadata = dict(label=label, mode=mode, executable=str(BINARIES[variant].relative_to(ROOT)),
                    binary_sha256=sha(BINARIES[variant]), density=str(density.relative_to(ROOT)),
                    density_sha256=sha(density), input_sha256=sha(run/'run.input'),
                    control_sha256=sha(run/'run.control'), points=len(table), exit_code=result.returncode)
    write_json(run / 'metadata.json', metadata)
    return table, metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    out = ROOT / args.output
    out.mkdir(parents=True, exist_ok=False)
    # Written before any numerical reference execution. Failures stay visible.
    write_json(out/'predeclared_tolerances.json', TOLERANCES)
    checks, comparisons, ledger = [], [], []
    data_archive = ORIGINAL / 'test/data.tar.gz'
    energies = np.array([1., 2., 5., 10., 20., 30.])
    with tarfile.open(data_archive) as tf:
        for digits, density_name in [(7, 'si29nb-iso'), (5, 'si29usd-iso')]:
            for op in [1, 4]:
                for pn in ['p', 'n']:
                    name = f'data/dmformfactor.vesc550.si29.{pn}.{op}.{op}.dat'
                    raw = tf.extractfile(name).read()
                    (out / Path(name).name).write_bytes(raw)
                    reference = np.loadtxt(io.BytesIO(raw))
                    controls = (f'coefnonrel {op} {pn} 1.00000000000000000e+00\n'
                                'wimpmass 150\nntscale 2500\nvearth 232\nmaxwellv0 220\n'
                                'vescape 550\nquadrelerr 1e-6\nprintdensities 1\n')
                    actual, metadata = run_reference(out, f'si29_{digits}digits_O{op}_{pn}', 'export17',
                        ORIGINAL/'test'/f'{density_name}.dres', 'er', 14, 15, energies, controls)
                    ledger.append(metadata)
                    for energy, value in actual:
                        match = reference[np.isclose(reference[:, 0], energy, rtol=0, atol=1e-12)]
                        assert len(match) == 1, 'Use a tabulated reference point, never interpolate'
                        ref = float(match[0, 1]); error = abs(value-ref)
                        status = ('pass' if error <= TOLERANCES['dmformfactor_rate_absolute'] +
                                  TOLERANCES['dmformfactor_7decimal_rate_relative'] * abs(ref) else 'fail')
                        row = dict(benchmark='DMFormFactor_v6_author_supplied_Si29_rate', density_digits=digits,
                            operator=f'O{op}', coupling=pn, energy_keV=energy, actual=value, reference=ref,
                            units='events/GeV; author benchmark normalization ntscale=2500',
                            absolute_error=error, relative_error=error/abs(ref),
                            relative_tolerance=TOLERANCES['dmformfactor_7decimal_rate_relative'] if digits==7 else None,
                            status=status if digits==7 else 'diagnostic_density_precision',
                            source_file=name, source_sha256=hashlib.sha256(raw).hexdigest())
                        comparisons.append(row)
                        if digits == 7:
                            checks.append(dict(check=f'Si29_O{op}_{pn}_{energy}', status=status))
    write_csv(out/'independent_rate_comparison.csv', comparisons)

    historical = json.loads((ROOT/'benchmarks/round5_physics_verified/cancellation_diagnostic.json').read_text())
    failed = next(r for r in historical['rows'] if r['case']=='historical_failure')
    momenta = np.array([1e-8, .01, .03, failed['q_GeV'], .06, .09])
    response_rows, normalization_rows, precision_rows = [], [], []
    for A, spin in [(129, .5), (131, 1.5)]:
        target = f'Xe{A}'
        # Match archived q and HO b exactly; keep nuclear input models distinct.
        b = math.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        dms_energy = momenta**2/(2*A*.938272*1e-6)
        project_energy = momenta**2/(2*target_properties(target)[0]*1e-6)
        archived = prepare_archive(ROOT, project_energy, target)
        for model in ['gcn', 'jj55']:
            Ws = {}
            for variant in BINARIES:
                control = f'femtometer {1/.197:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
                table, metadata = run_reference(out, f'{target}_{model}_{variant}', variant,
                    ORIGINAL/'targets/Xe'/f'xe{A}{model}.dres', 'ws', 54, A-54, dms_energy, control)
                ledger.append(metadata)
                # File order: response, tau_prime, tau. The selected responses are symmetric.
                Ws[variant] = table[:, 1:].reshape(len(momenta), 8, 2, 2).transpose(0, 1, 3, 2)
            rounded = np.array([float(f'{x:.5e}') for x in Ws['export17'].ravel()]).reshape(Ws['export6'].shape)
            rounding_error = float(np.max(np.abs(rounded-Ws['export6']) / np.maximum(np.abs(rounded),1e-300)))
            checks.append(dict(check=f'{target}_{model}_export_only_rounding',status='pass' if
                               rounding_error <= TOLERANCES['export_rounding_relative'] else 'fail'))
            expected = (2*spin+1)/(16*math.pi)*np.outer([A, 108-A], [A, 108-A])
            for i in range(2):
                for j in range(2):
                    actual = Ws['export17'][0,0,i,j]; ref = expected[i,j]
                    error = abs(actual-ref)/abs(ref)
                    row = dict(target=target,nuclear_model=model,tau=i,tau_prime=j,q_GeV=momenta[0],
                        actual=actual,reference=ref,relative_error=error,
                        relative_tolerance=TOLERANCES['near_zero_M_number_sum_rule_relative'],
                        status='pass' if error <= TOLERANCES['near_zero_M_number_sum_rule_relative'] else 'fail')
                    normalization_rows.append(row)
                    checks.append(dict(check=f'{target}_{model}_M_number_{i}{j}',status=row['status']))
            for k, q in enumerate(momenta):
                # Smallest-eigenvector residual diagnoses information loss; no repair is applied.
                eigenvalues, eigenvectors = np.linalg.eigh(Ws['export17'][k,0])
                direction = eigenvectors[:,0]
                precision_rows.append(dict(target=target,nuclear_model=model,q_GeV=q,
                    eig_min_export17=eigenvalues[0],eig_min_export6=float(np.linalg.eigvalsh(Ws['export6'][k,0])[0]),
                    same_direction_export17=float(direction@Ws['export17'][k,0]@direction),
                    same_direction_export6=float(direction@Ws['export6'][k,0]@direction),
                    export_rounding_max_relative_error=rounding_error,
                    status='numerical_diagnostic_not_physical_error_bound'))
                for op in ['O1','O4','O11']:
                    for coupling, cp, cn in [('ordinary',1e-7,1e-7),
                                            ('historical_cancellation',failed['cp'],failed['cn'])]:
                        terms = [Term(operator=op,proton=cp,neutron=cn)]
                        old = float(amplitude_squared(archived.W[k],q,spin,terms))
                        for variant, W in Ws.items():
                            new = float(amplitude_squared(W[k,[0,5,4]],q,spin,terms))
                            response_rows.append(dict(target=target,nuclear_model=model,export=variant,
                                operator=op,coupling=coupling,cp=cp,cn=cn,q_GeV=q,
                                archived_A0_GeV_minus4=old,density_A0_GeV_minus4=new,
                                fractional_change_from_archive=(new-old)/old if old else None,
                                status='different_nuclear_input_diagnostic',precision_inference_eligible=False))
    write_csv(out/'response_model_comparison.csv', response_rows)
    write_csv(out/'export_precision_diagnostic.csv', precision_rows)
    write_csv(out/'number_sum_rule.csv', normalization_rows)
    write_json(out/'validation_checks.json', checks)
    write_json(out/'reference_call_ledger.json', ledger)
    summary = dict(status='passed_declared_checks' if all(r['status']=='pass' for r in checks) else 'failed_declared_checks',
        inference_tier='synthetic_test', analysis_id='nuclear-density-reference-followup',
        evaluator_version=EVALUATOR_VERSION, source_hash=source_fingerprint(ROOT),
        reference_adapter_version='dmscatter-export17-audit-v1',reference_commit=COMMIT,
        reference_tar_sha256=sha(data_archive),dataset_hash=digest({'ledger':ledger,'tolerances':TOLERANCES}),
        reference_executable_calls=len(ledger),reference_computed_rows=sum(r['points'] for r in ledger),
        independent_reference_rate_points=sum(r['density_digits']==7 for r in comparisons),
        max_independent_rate_relative_error=max(r['relative_error'] for r in comparisons if r['density_digits']==7),
        max_M_number_sum_rule_relative_error=max(r['relative_error'] for r in normalization_rows),
        exported_response_comparisons=len(response_rows),new_fits=0,new_toys=0,llm_calls=0,global_pvalue=None,
        production_backend_changed=False,old_cancellation_fixed=False,precision_inference_eligible=False,
        limits=['DMFormFactor reference tables are author-supplied; Mathematica was not run locally.',
                'Xe GCN/JJ55 densities are different nuclear-model inputs from the archived polynomial.',
                'Five-decimal Xe densities and dmscatter dmepsilon=1e-5 have no certified physical error bound.',
                'Reference-only output precision correction; not integrated into production search.',
                'No detector or experimental likelihood validation in this follow-up.'])
    write_json(out/'summary.json', summary)
    print(json.dumps(summary, indent=2))
    if summary['status'] != 'passed_declared_checks':
        raise SystemExit(1)


if __name__ == '__main__':
    main()

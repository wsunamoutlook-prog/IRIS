"""One bounded warm-start retry and independent reference for the failed point."""
from pathlib import Path
import argparse
import json
import shutil
from dm_discovery.experiment_likelihood import ExperimentLikelihood, ExperimentSpec, EXPERIMENT_VERSION
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.storage import write_json
from lz_likelihood_reference import reference_profile

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',required=True); parser.add_argument('--output',required=True)
    args=parser.parse_args(); src=ROOT/args.input; out=ROOT/args.output
    sh=source_fingerprint(ROOT)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    original=json.loads((src/'summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=sh or original['source_hash']!=sh:
        raise ValueError('Source/validation changed')
    out.mkdir(parents=True,exist_ok=False); snapshot_sources(ROOT,out)
    shutil.copy2(__file__,out/Path(__file__).name)
    shutil.copy2(Path(__file__).with_name('lz_likelihood_reference.py'),out/'lz_likelihood_reference.py')
    write_json(out/'protocol.json',dict(maximum_production_retries=1,kkt_tolerance=2e-5,
        nll_absolute_tolerance=5e-6,reference='Independent Poisson-deviance least_squares with softmax neutron partition',
        purpose='Verify half-background-width scenario at zero signal; preserve original failed fit.'),True)
    d=json.loads((src/'half_background_widths/likelihood_spec.json').read_text())
    old=json.loads((src/'half_background_widths/fit_00.json').read_text())
    write_json(out/'original_failed_fit.json',old,True)
    point=old['evaluation']['parameter_values']
    for param in d['parameters']:
        param['initial']=point[param['name']]
    spec=ExperimentSpec.model_validate(d); engine=ExperimentLikelihood(spec)
    retry=engine.profile({'signal_strength':0.},max_evaluations=1600,max_iterations=500)
    write_json(out/'retry_spec.json',spec.model_dump(mode='json'),True)
    write_json(out/'retry_fit.json',retry,True)
    bg=json.loads((src/'prefit_inputs.json').read_text())
    for component in bg['components']:
        component['science_sigma']*=.5
    ref=reference_profile(bg,[1710,66,55],0.)
    write_json(out/'independent_reference.json',ref,True)
    error=abs(retry['evaluation']['nll']-ref['nll']) if retry.get('evaluation') else None
    best=json.loads((src/'half_background_widths/fit_06.json').read_text())
    ready=retry['converged'] and ref['success'] and error is not None and error<=5e-6
    summary=dict(status='passed' if ready else 'review_required',source_hash=sh,
        dataset_hash=engine.dataset_hash,evaluator_version=EXPERIMENT_VERSION,inference_tier='approximate_recast',
        original_run=str(src.relative_to(ROOT)),original_run_status_unchanged=original['status'],
        production_retries=1,independent_reference_fits=1,absolute_nll_error=error,
        nll_absolute_tolerance=5e-6,kkt_residual=retry.get('kkt_residual'),
        production_optimizer_evaluations=retry['optimizer_evaluations'],
        reference_solver_nfev=ref['evaluations'],
        recovered_zero_signal_delta_nll=retry['evaluation']['nll']-best['evaluation']['nll'] if ready else None,
        half_width_best_yield=best['evaluation']['parameter_values']['signal_strength'] if ready and best['converged'] else None,
        global_pvalue=None,local_pvalue=None,official_reproduction=False)
    write_json(out/'summary.json',summary,True); print(json.dumps(summary,indent=2))
    return 0 if ready else 2


if __name__=='__main__': raise SystemExit(main())

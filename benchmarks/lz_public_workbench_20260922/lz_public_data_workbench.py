"""Bounded public-data diagnostics; no detector PDFs or discovery claim.

Run from the project root after validation. Each output is immutable.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from dm_discovery.lz_experiment import load_observations, count_baseline, DEFAULT_ARCHIVE
from dm_discovery.lz_published_results import load_published_results, lookup_result
from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood, EXPERIMENT_VERSION
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.storage import write_json

ROOT = Path(__file__).resolve().parents[1]
GRID = [0., 1., 10., 100., 300., 600.]
# Deliberate stress scenarios, not measured errors or a probability distribution.
SCENARIOS = [('nominal', 1., 0.), ('half_background_widths', .5, 0.),
             ('double_background_widths', 2., 0.), ('background_correlation_0p5', 1., .5)]


def scenario_spec(base, name, width, correlation):
    data = base.model_dump(mode='json')
    cov = np.array(data['auxiliary']['covariance'])
    # Only beta nuisance parameters change; neutron tagging is held to baseline.
    indices = [i for i,n in enumerate(data['auxiliary']['names']) if n.startswith('beta_')]
    sigma = np.sqrt(np.diag(cov)[indices])*width
    corr = (1-correlation)*np.eye(len(indices))+correlation*np.ones((len(indices),len(indices)))
    cov[np.ix_(indices,indices)] = sigma[:,None]*corr*sigma[None,:]
    data['auxiliary']['covariance'] = cov.tolist()
    data['analysis_id'] += '-stress-'+name
    data['assumptions'] += [f'Stress test only: background auxiliary widths multiplied by {width}; common pair correlation {correlation}. This is not a measured uncertainty model.']
    return ExperimentSpec.model_validate(data)


def figures(out, observations, catalog, summaries):
    fig, axes = plt.subplots(1,3,figsize=(12,4),sharex=True,sharey=True,layout='constrained')
    for ax,(name,sample) in zip(axes,observations['samples'].items()):
        points=np.array(sample['events'])
        ax.scatter(points[:,0],points[:,1],s=8,alpha=.6,color='#28618c')
        ax.set(title=f'{name.capitalize()} ({len(points)} events)',xlabel='S1c [phd]',xlim=(0,610),ylim=(2.75,4.25))
        ax.grid(alpha=.15)
    # Coordinate match only, not an energy reconstruction or a new event label.
    point=np.array([540.07916,3.966964])
    matches=np.flatnonzero(np.all(np.isclose(np.array(observations['samples']['science']['events']),point,rtol=0,atol=1e-7),axis=1))
    if len(matches)!=1: raise ValueError('Candidate coordinate match is not unique')
    axes[0].scatter(*point,s=90,facecolors='none',edgecolors='#ce572d',linewidths=1.5)
    axes[0].annotate('Published candidate\ncoordinate match',point,xytext=(260,4.13),fontsize=8,
                     arrowprops=dict(arrowstyle='-',color='#ce572d'))
    axes[0].set_ylabel('log10(S2c [phd])')
    fig.suptitle('LZ HEPData v1: released observations (no fitted PDFs)',fontsize=13)
    fig.savefig(out/'observations.png',dpi=180); plt.close(fig)

    fig,ax=plt.subplots(figsize=(7,4.5),layout='constrained')
    for summary in summaries:
        if summary['status']!='completed': continue
        ax.plot(GRID,[r['delta_nll'] for r in summary['profiles']],marker='o',ms=3,label=summary['scenario'])
    ax.set(xlabel='Selected science signal yield',ylabel='Profile NLL minus scenario minimum',
           title='Total-count sensitivity to background assumptions')
    ax.legend(fontsize=8); ax.grid(alpha=.2)
    fig.text(.15,.01,'Stress scenarios, not confidence intervals; no candidate shape information.',fontsize=8)
    fig.savefig(out/'count_sensitivity.png',dpi=180); plt.close(fig)

    fig,axes=plt.subplots(1,3,figsize=(12,4),sharey=True,layout='constrained')
    for ax,table in zip(axes,['O01s','O01v','O04s']):
        for mass in [400.,1000.,4000.]:
            rows=[r['values'] for r in catalog['tables'][table]['rows'] if r['values']['Mass (GeV)']==mass]
            ax.scatter([r['Delta (keV)'] for r in rows],[r['Upper Limit'] for r in rows],s=24,label=f'{mass:g} GeV')
        ax.set(title=table,xlabel='Published delta [keV]',yscale='log')
        ax.grid(alpha=.2); ax.legend(fontsize=8)
    axes[0].set_ylabel('Published upper coupling limit (native convention)')
    fig.suptitle('Official table values only: no interpolation or likelihood reconstruction',fontsize=12)
    fig.savefig(out/'published_inelastic_limits.png',dpi=180); plt.close(fig)


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',required=True); args=parser.parse_args()
    source_hash=source_fingerprint(ROOT)
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation.get('status')!='passed' or validation.get('source_hash')!=source_hash:
        raise ValueError('Validate current source first')
    out=ROOT/args.output; out.mkdir(parents=True,exist_ok=False)
    snapshot_sources(ROOT,out)
    shutil.copy2(__file__,out/Path(__file__).name)
    write_json(out/'protocol.json',dict(grid=GRID,scenarios=SCENARIOS,maximum_fits=28,
        evaluations_per_fit=1600,max_iterations=500,kkt_tolerance=2e-5,
        comparison='Within each scenario only: Delta NLL relative to its own free fit.',
        inference_tier='approximate_recast',global_pvalue=None,
        prohibitions=['No significance from these stress profiles','No event-derived background calibration',
                      'No multiplying published LZ results by the LZ event likelihood',
                      'No extrapolation or missing-grid filling']),True)
    observations=load_observations(ROOT/DEFAULT_ARCHIVE)
    catalog=load_published_results(ROOT/DEFAULT_ARCHIVE)
    write_json(out/'published_results.json',catalog,True)
    write_json(out/'observations.json',observations,True)
    queries=[lookup_result(catalog,'O01s',1000,delta) for delta in [0,150,300,350,100]]
    queries += [lookup_result(catalog,'O01s',400,350),lookup_result(catalog,'O01s',549.6,343.5)]
    write_json(out/'fixed_model_reference_queries.json',queries,True)
    raw=(ROOT/'configs/lz_count_prefit_inputs.json').read_bytes()
    (out/'prefit_inputs.json').write_bytes(raw)
    base=count_baseline(observations,json.loads(raw))
    summaries=[]
    for name,width,corr in SCENARIOS:
        spec=scenario_spec(base,name,width,corr); engine=ExperimentLikelihood(spec)
        dest=out/name; dest.mkdir()
        write_json(dest/'likelihood_spec.json',spec.model_dump(mode='json'),True)
        fits=[]
        for i,strength in enumerate(GRID+[None]):
            fit=engine.profile({} if strength is None else {'signal_strength':strength},max_evaluations=1600,max_iterations=500)
            write_json(dest/f'fit_{i:02d}.json',fit,True); fits.append(fit)
        best=fits[-1]; best_nll=best['evaluation']['nll'] if best.get('evaluation') else None
        ready=all(f['converged'] for f in fits) and best_nll is not None
        if ready:
            ready=all(f['evaluation']['nll']>=best_nll-1e-7 for f in fits[:-1])
        summary=dict(scenario=name,status='completed' if ready else 'review_required',
            dataset_hash=engine.dataset_hash,likelihood_hash=engine.likelihood_hash,
            inference_tier='approximate_recast',evaluator_version=EXPERIMENT_VERSION,
            best_signal_yield=best['evaluation']['parameter_values']['signal_strength'] if ready else None,
            profiles=[dict(signal_strength=s,status=f['status'],
                delta_nll=f['evaluation']['nll']-best_nll if ready else None) for s,f in zip(GRID,fits)],
            optimizer_evaluations=sum(f['optimizer_evaluations'] for f in fits),
            fits=len(fits),global_pvalue=None,local_pvalue=None,confidence_intervals=None)
        write_json(dest/'summary.json',summary,True); summaries.append(summary)
        print(json.dumps(dict(scenario=name,status=summary['status'],best_signal_yield=summary['best_signal_yield'])),flush=True)
    figures(out,observations,catalog,summaries)
    summary=dict(status='completed' if all(s['status']=='completed' for s in summaries) else 'review_required',
        source_hash=source_hash,dataset_hash=observations['dataset_hash'],release_hash=catalog['dataset_hash'],
        prefit_input_hash=hashlib.sha256(raw).hexdigest(),evaluator_version=EXPERIMENT_VERSION,
        inference_tier='approximate_recast',purpose='public_reference_import_and_count_only_stress_test',
        published_tables=len(catalog['tables']),published_rows=sum(len(t['rows']) for t in catalog['tables'].values()),
        scenarios=summaries,fits=sum(s['fits'] for s in summaries),
        optimizer_evaluations=sum(s['optimizer_evaluations'] for s in summaries),
        physics_calls=0,llm_calls=0,toys=0,global_pvalue=None,local_pvalue=None,
        full_LZ_likelihood=False,official_reproduction=False,
        missing=['calibrated signal response','component background PDFs','complete transfer/auxiliary covariance'],
        theory_search_ready=False)
    write_json(out/'summary.json',summary,True)
    manifest={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file()}
    write_json(out/'artifact_hashes.json',manifest,True)
    print(json.dumps({k:v for k,v in summary.items() if k!='scenarios'},indent=2))
    return 0 if summary['status']=='completed' else 2


if __name__=='__main__': raise SystemExit(main())

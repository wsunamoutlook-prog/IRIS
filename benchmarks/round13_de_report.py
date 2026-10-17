"""Summarize saved optimizer runs; no new physics or likelihood calls."""
from pathlib import Path
import argparse,csv,hashlib,json,os
os.environ.setdefault('MPLBACKEND','Agg')
os.environ.setdefault('MPLCONFIGDIR','/tmp/dm-discovery-round13-mpl')
import matplotlib.pyplot as plt


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--primary',required=True);p.add_argument('--sensitivity',required=True)
    p.add_argument('--initial',required=True);p.add_argument('--output',required=True)
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    dirs=[Path(args.primary),Path(args.sensitivity)];rows=[];summaries=[];files={}
    for directory in dirs:
        summary=json.loads((directory/'summary.json').read_text());summaries.append(summary)
        cfg=json.loads((directory/'config.json').read_text())
        comparisons=json.loads((directory/'restart_comparison.json').read_text())
        for c in comparisons:
            r=c['best'];b=r['best']
            rows.append(dict(run=directory.name,model=c['model'],gmax_GeV_minus2=cfg['coupling_norm_bounds_GeV_minus2'][1],
                seed=r['seed'],mass_GeV=b['mass_GeV'],splitting_keV=b['splitting_keV'],coupling_norm_GeV_minus2=b['coupling_norm_GeV_minus2'],
                coupling_at_search_bound=b['coupling_at_search_bound'],expected_events=b['expected_events'],nll=b['nll'],
                nll_improvement_over_compatible_grid=r['improvement_over_grid_nll'],restart_nll_spread=c['nll_spread'],
                restart_score_agreement=c['score_agreement'],best_scipy_converged=r['optimizer_success'],
                final_quadrature_nll_difference=r['final_verification']['nll_difference'],
                solar_status=r['constraints'][0]['status'],xenon_status=r['constraints'][1]['status']))
        for name in ('summary.json','config.json','restart_comparison.json','generations.jsonl'):
            files[str(directory/name)]=hashlib.sha256((directory/name).read_bytes()).hexdigest()
    with (out/'best_points.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    generation=[json.loads(line) for line in (dirs[0]/'generations.jsonl').read_text().splitlines()]
    baseline=json.loads((dirs[0]/'baseline_inputs.json').read_text())['selected']
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':160})
    fig,axes=plt.subplots(1,3,figsize=(12,3.9),layout='constrained')
    models=['free_isoscalar','free_Z_ratio','fixed_higgsino_1080']
    labels=['Free isoscalar O1','Free Z-ratio O1','Fixed 1.08 TeV Higgsino']
    for ax,model,title in zip(axes,models,labels):
        for seed,color in [(1701,'#1765a4'),(2903,'#bf691a')]:
            rs=[r for r in generation if r['model']==model and r['seed']==seed and r['nll'] is not None]
            ax.plot([r['generation'] for r in rs],[r['nll'] for r in rs],label=f'Seed {seed}',color=color)
        if model in baseline:ax.axhline(baseline[model]['nll'],color='#666',ls='--',lw=1,label='Compatible old grid best')
        ax.set(title=title,xlabel='DE generation',ylabel='Conditional negative log-likelihood')
        ax.ticklabel_format(useOffset=False,axis='y')
        ax.legend(fontsize=7,loc='upper right')
    fig.suptitle('DE convergence | same approximate LZ objective | finite coupling bounds',fontsize=12)
    fig.savefig(out/'de_convergence.png');fig.savefig(out/'de_convergence.pdf');plt.close(fig)
    initial=json.loads((Path(args.initial)/'summary.json').read_text())
    summary=dict(status='completed',inference_tier='approximate_recast',
        evaluator_version=summaries[0]['evaluator_version'],search_version=summaries[0]['search_version'],
        source_hash=summaries[0]['source_hash'],dataset_hash=summaries[0]['dataset_hash'],
        primary_forward_calls=summaries[0]['forward_calls'],sensitivity_forward_calls=summaries[1]['forward_calls'],
        initial_archived_failed_run_forward_calls=initial['forward_calls'],
        optimizer_forward_calls_including_initial=sum(s['forward_calls'] for s in summaries)+initial['forward_calls'],
        independent_quadrature_benchmark_calls=4,
        production_optimizer_runs_including_initial=sum(s['optimizer_runs'] for s in summaries)+initial['optimizer_runs'],
        valid_final_optimizer_runs=sum(s['optimizer_runs'] for s in summaries),
        final_scipy_converged_runs=sum(s['scipy_converged_runs'] for s in summaries),
        final_numerical_failures=sum(s['numerical_failures'] for s in summaries),
        all_final_restarts_score_agree=all(s['all_restarts_score_agree'] for s in summaries),
        global_pvalue=None,toys=0,llm_calls=0,input_files_sha256=files,
        limitations='Finite-domain optimizer; population agreement is not parameter uncertainty or proof of a global optimum. Generic coupling optima hit the declared upper bounds. Literature constraints are annotations, not a combined likelihood.')
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='input_files_sha256'},indent=2))


if __name__=='__main__':main()

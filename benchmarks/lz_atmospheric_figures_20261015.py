"""Plot computed atmospheric comparisons; figures are diagnostics, not p-values."""
from pathlib import Path
import argparse, csv, json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from dm_discovery.amplitude_lz_evaluator import load_prepared
from dm_discovery.lz_ec_measured import normalized
from lz_atmospheric_comparison_20261015 import Run, ROOT, write

def main(run,bank,out):
    out.mkdir(parents=True,exist_ok=False)
    a=Run(out/'context',bank)
    fit=json.loads((run/'official_anchor/A14/fit.json').read_text())
    g=np.array([fit['evaluation']['parameters'][n] for n in ('gain1_z','gain2_z')])
    b=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline')
    x,y=b['x_edges'],b['y_edges']
    shapes={name: normalized(*t.evaluate(g))[0] for name,t in {
        'Atmospheric: tabulated flux':a.tensors['dune_with'],
        'Atmospheric: incident energy > 1 GeV':a.tensors['band_3'],
        'Frozen DM candidate A14':a.candidates['A14']['tensor']}.items()}
    colors=['#197278','#d08c25','#6a4c93']
    fig,axs=plt.subplots(1,2,figsize=(11.8,4.4),layout='constrained')
    for (label,p),c in zip(shapes.items(),colors):
        axs[0].stairs(p.sum(axis=1)/np.diff(x),x,label=label,color=c,lw=2)
        axs[1].stairs(p.sum(axis=0)/np.diff(y),y,label=label,color=c,lw=2)
    axs[0].set(xlabel='S1c [phd]',ylabel='Probability density per selected event',yscale='log',ylim=(1e-8,.3))
    axs[1].set(xlabel='log10(S2c / phd)',ylabel='Probability density per selected event',yscale='log',ylim=(1e-6,30))
    axs[0].axvline(540.07916,color='#333333',ls=':',lw=1.4)
    axs[1].axvline(3.966964,color='#333333',ls=':',lw=1.4,label='Observed high-S1 event')
    axs[0].legend(frameon=False,fontsize=8,loc='upper right')
    for ax in axs:ax.grid(alpha=.15);ax.spines[['top','right']].set_visible(False)
    fig.suptitle('Conditional NR response: unit-normalized shape comparison',fontsize=13)
    fig.savefig(out/'selected_shapes.png',dpi=180);fig.savefig(out/'selected_shapes.pdf');plt.close(fig)
    rows=list(csv.DictReader((run/'comparison.csv').open()))
    select=[r for r in rows if r['candidate']=='A14']
    names={'legacy':'Old power-law proxy','official_anchor':'Tabulated flux; official yield anchor',
        'without_muon':'Flux without stopped-muon contribution','raw_flux':'Absolute flux; 20% sensitivity prior',
        'free_normalization':'Free atmospheric normalization','free_spectrum':'Four independent flux-energy bands'}
    fig,ax=plt.subplots(figsize=(10.2,4.3),layout='constrained')
    yy=np.arange(len(select));q=[float(r['q']) for r in select]
    ax.barh(yy,q,color='#6a4c93',alpha=.85,height=.62)
    ax.set_yticks(yy,[names[r['scenario']] for r in select]);ax.invert_yaxis()
    ax.set(xlabel='2 log(L_max with DM / L_max without DM)',xlim=(0,10),
           title='Same backgrounds profiled on both sides; fixed historical DM shape')
    for i,v in enumerate(q):ax.text(v+.10,i,f'{v:.4f}',va='center',fontsize=9)
    ax.spines[['top','right']].set_visible(False);ax.grid(axis='x',alpha=.15)
    fig.savefig(out/'paired_comparison.png',dpi=180);fig.savefig(out/'paired_comparison.pdf');plt.close(fig)
    write(out/'figure_metadata.json',dict(gain_z=g.tolist(),
        normalized_shapes={k:dict(total=float(p.sum()),known_window_fraction=float(p.ravel()[a.window].sum()),
            observed_bin_fraction=float(p.ravel()[a.cell])) for k,p in shapes.items()},
        caveats=['Approximate response; DUNE-labeled flux site unresolved',
            'Marginals shown for illustration; fits use the full binned 2D distributions',
            'Unit normalization is not a rate comparison; no significance calibration'],
        source_hash=a.source,event_hash=a.event_hash,inference_tier='approximate_recast'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--bank',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.run,a.bank,a.output)

"""Explicit spin labels; fit gain and conditional toy diagnostic kept separate."""
from pathlib import Path
import argparse,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from dm_discovery.amplitude_lz_evaluator import load_prepared

ROOT=Path(__file__).resolve().parents[1]
def make(out,pilot_path):
    out=Path(out);review=out/'review';dest=out/'figures';dest.mkdir(exist_ok=False)
    best=json.loads((review/'best.json').read_text());rows=json.loads((out/'results.json').read_text())
    pilot=json.loads((Path(pilot_path)/'pilot_summary.json').read_text())
    base=load_prepared(ROOT/'benchmarks/amplitude_campaign_20261011','moment_baseline');edges=base['x_edges']
    fig,axes=plt.subplots(1,3,figsize=(15.5,4.7),layout='constrained')
    colors={'0':'#d76b22','0.5':'#2464b4'};names={'0':'Spin 0 DM','0.5':'Spin 1/2 DM'}
    for label in ('0','0.5'):
        with np.load(review/f'best_spin{label}.npz') as z:selected=z['selected'].sum(axis=1)
        axes[0].stairs(selected,edges,label=names[label],color=colors[label],linewidth=2,
            linestyle='-' if label=='0' else '--')
    axes[0].set(xlabel='S1c [phd]',ylabel='Expected signal events / S1 bin',title='Reward-selected signal predictions')
    axes[0].legend(frameon=False);axes[0].text(.02,.96,'Signal only; backgrounds fitted separately',transform=axes[0].transAxes,va='top',fontsize=9)
    families=['density','pseudoscalar','axial_current','mixed'];labels=['Density','Pseudoscalar','Axial current','Mixed']
    for j,spin in enumerate((0,.5)):
        values=[]
        for family in families:
            r=[x['best']['result']['q'] for x in rows if x['key'].startswith('observed/') and x['spin']==spin and x['family']==family and x['best']]
            values.append(max(r) if r else np.nan)
        axes[1].barh(np.arange(4)+(j-.5)*.34,values,height=.32,color=colors[str(spin)],label=names[str(spin)])
    paired=json.loads((out/'equivalence/summary.json').read_text())
    axes[1].scatter([paired['source_q'],paired['counterpart_q']],[2-.17,2+.17],
        marker='D',facecolors='none',edgecolors='black',s=45,zorder=5,label='Matched A countercheck')
    axes[1].set(yticks=np.arange(4),yticklabels=labels,xlabel='2 [log Lik(background + DM) - log Lik(background)]',title='Finite-search fit improvement')
    axes[1].invert_yaxis()
    axes[1].text(.02,-.22,'Colors as at left. Bars: DE runs; diamonds: matched A response.\nThese fit gains are not spin probabilities or significances.',transform=axes[1].transAxes,fontsize=9)
    values=[r['q'] for r in pilot['rows']]
    axes[2].scatter(np.arange(1,len(values)+1),values,color='#58636d',s=45,label='Background-only pseudo-data')
    axes[2].axhline(pilot['observed_q'],color='#96347d',linestyle='--',label='Real data, same pilot search')
    axes[2].set(xlabel='Pseudoexperiment',ylabel='Largest final fit improvement',title='Separate, smaller search policy',xticks=np.arange(1,len(values)+1),ylim=(0,max(values+[pilot['observed_q']])*1.16+.1))
    axes[2].legend(frameon=False,fontsize=8,loc='upper left')
    for ax in axes:
        ax.spines[['top','right']].set_visible(False);ax.grid(alpha=.15,axis='y');ax.set_axisbelow(True)
    fig.suptitle('Scalar vs fermion DM: same LZ observations and background model',fontsize=15)
    fig.savefig(dest/'spin_comparison.png',dpi=180);fig.savefig(dest/'spin_comparison.pdf');plt.close(fig)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--pilot',required=True,type=Path);a=p.parse_args();make(a.output,a.pilot)

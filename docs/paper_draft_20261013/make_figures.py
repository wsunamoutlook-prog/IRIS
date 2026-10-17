"""Draw paper figures from bundled, unmodified campaign exports; no refitting."""
from pathlib import Path
import csv
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
plt.rcParams.update({'font.family': 'serif', 'font.size': 9, 'axes.labelsize': 10,
                     'axes.titlesize': 10, 'pdf.fonttype': 42, 'ps.fonttype': 42,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'mathtext.fontset': 'stix', 'savefig.dpi': 220})

def draw():
    d=json.loads((HERE/'evidence/selected_results.json').read_text())
    labels=['AA, old fixed point','AA, DE control',r'$\mathcal{A}_{14}$, DE control',
            r'$\mathcal{A}_{14}+\mathcal{A}_{2}$',r'$\mathcal{A}_{14}+\mathcal{A}_{8}$',
            r'$\mathcal{A}_{8}+\mathcal{A}_{14}+\mathcal{A}_{2}$']
    rows=d['rows']; y=np.arange(len(rows))
    colors=['#89939e','#63788b','#006b52','#6a65c8','#8a87d7','#b0ade4']
    fig,axes=plt.subplots(1,2,figsize=(7.1,2.85),sharey=True,
                          gridspec_kw={'width_ratios':[1,1]})
    for ax,key,title in zip(axes,['likelihood_improvement','reward'],
                            [r'(a) Profile improvement $2\Delta\log\mathrm{Lik}$',r'(b) Search reward $\mathcal{R}$']):
        values=[r['result'][key] for r in rows]
        ax.barh(y,values,color=colors,height=.58)
        ax.set_xlim(0,9.45); ax.set_xticks([0,3,6,9]);ax.set_title(title,pad=12)
        ax.set_axisbelow(True);ax.grid(axis='x',alpha=.18)
        for yy,v in zip(y,values):ax.text(v+.11,yy,f'{v:.3f}',va='center',fontsize=8)
        ax.tick_params(axis='y',length=0)
    axes[0].set_yticks(y,labels);axes[0].invert_yaxis()
    fig.tight_layout(w_pad=2)
    for ext in ['pdf','png','svg']:fig.savefig(HERE/f'figures/results.{ext}',bbox_inches='tight')
    plt.close(fig)

    fig,ax=plt.subplots(figsize=(3.5,2.55))
    for key,label,col,style in [('A14',r'$\mathcal{A}_{14}$ control','#006b52','-'),
                               ('AA','AA control','#63788b','--')]:
        sp=json.loads((HERE/f'evidence/spectrum_{key}.json').read_text())
        e=np.asarray(sp['energy_keV']);r=np.asarray(sp['rate_per_kg_day_keV'])
        w=np.asarray(sp['integration_weights_keV']);norm=float(w@r)
        assert norm>0 and np.all(r>=0)
        ax.plot(e,r/norm,label=label,color=col,ls=style,lw=1.5)
    ax.axvline(248,color='#9a431a',lw=.85,alpha=.8)
    ax.text(251,.97,'248 keV',transform=ax.get_xaxis_transform(),ha='left',va='top',fontsize=8,color='#9a431a')
    ax.set_xlim(50,500);ax.set_ylim(bottom=0)
    ax.set_xlabel(r'True nuclear recoil energy $E_R$ [keV]')
    ax.set_ylabel(r'Normalized $dR/dE_R$ [keV$^{-1}$]')
    ax.legend(frameon=False,fontsize=8,loc='upper left')
    ax.grid(alpha=.16);fig.tight_layout()
    for ext in ['pdf','png','svg']:fig.savefig(HERE/f'figures/recoil_shapes.{ext}',bbox_inches='tight')
    plt.close(fig)

if __name__=='__main__':draw()

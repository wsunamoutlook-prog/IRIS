"""Scientific diagnostic figure; no new fit or tail model."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'benchmarks/lz_calibration_control_20261025'
def main():
    out=B/'figures_v1';out.mkdir(exist_ok=False)
    results=json.loads((B/'delivery_v1/summary.json').read_text())['results']
    bands=json.loads((B/'configuration_comparison_v1/comparisons.json').read_text())
    names=['moments','latent','moments_profiled','exec_beta']
    labels=['EFT moments\nfixed gains','Latent / LUX skew\nfixed gains','EFT moments\nprofiled gains','Latent / skew=0\nfixed gains']
    colors=['#377eb8','#e5832b','#199586','#8e61b5']
    fig,ax=plt.subplots(1,3,figsize=(15,4.7),layout='constrained')
    styles={'library_default':('LUX default','#e5832b'),'exec_beta':('execNEST ER skew=0','#8e61b5'),'volume':('LUX + volume','#199586'),'full_s1':('skew=0 + Full S1','#444444')}
    for case,(label,color) in styles.items():
        rr=[r for r in bands if r['case']==case and r['kind']=='ER' and r['halfwidth']==10]
        ax[0].plot([r['S1c'] for r in rr],[r['errors']['q10'] for r in rr],marker='o',ms=4,label=label,color=color)
    ax[0].axhspan(-.03,.03,color='#dddddd',alpha=.5,label='Declared plot tolerance')
    ax[0].axhline(0,color='black',lw=.6);ax[0].set(xlabel=r'$S1_c$ [phd]',ylabel=r'Simulated minus published $q_{10}$ [log$_{10} S2_c$]',title='ER band remains unresolved')
    ax[0].legend(fontsize=8,frameon=False,loc='lower left')
    low={r['branch']:r for r in results if r['scope']=='low_s1_science_plus_controls'}
    values=[low[n]['bin443_expected'] for n in names]
    ax[1].bar(np.arange(4),values,color=colors,width=.65)
    ax[1].axhline(7,color='black',ls='--',label='Observed: 7')
    for i,v in enumerate(values):ax[1].text(i,v+.12,f'{v:.2f}',ha='center',fontsize=9)
    ax[1].set_xticks(range(4),labels,fontsize=8);ax[1].set(ylabel='Expected counts in ordinary-ER bin',title='Response setting changes the residual')
    ax[1].legend(frameon=False,fontsize=9)
    vv=json.loads((B/'delivery_v1/ER_transfer_slices.json').read_text())
    for n,l,c in zip(names,labels,colors):
        rr=[r for r in vv if r['branch']==n and r['scope']=='low_s1_science_plus_controls']
        ax[2].plot([r['ER_events_in_S1_500_550'] for r in rr],[r['delta_nll'] for r in rr],color=c,label=l.replace('\n',' '))
    ax[2].set(xlabel=r'ER count in held-out $500<S1_c<550$',ylabel=r'$\Delta$ NLL (other nuisances fixed)',title='Controls give a weak constraint')
    ax[2].legend(fontsize=7,frameon=False)
    for a in ax:a.spines[['top','right']].set_visible(False);a.grid(axis='y',alpha=.15)
    fig.suptitle('Calibration/control diagnosis — approximate recast; no DM fit or significance',fontsize=13)
    fig.savefig(out/'calibration_control.png',dpi=180);fig.savefig(out/'calibration_control.pdf')
if __name__=='__main__':main()

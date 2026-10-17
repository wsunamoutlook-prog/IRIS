"""Plot rechecked conditional fits, keeping nuclear assumptions separate."""
import argparse,csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--delivery',type=Path,required=True);a=p.parse_args()
    rows=[r for r in csv.DictReader((a.delivery/'fit_comparison.csv').open()) if r['stage']=='recheck_v1']
    colors={0.:'#1674A5',.5:'#A64E18'}
    fig,axes=plt.subplots(1,2,figsize=(12,5.4),gridspec_kw={'width_ratios':[1.2,1]})
    for spin in (0.,.5):
        for j,branch in enumerate(('elastic','endothermic','exothermic')):
            r=next(x for x in rows if x['mode']=='legacy' and float(x['spin'])==spin and x['branch']==branch)
            xx=j+(-.10 if spin==0 else .10);q=float(r['q'])
            axes[0].plot(xx,q,'o',color=colors[spin],ms=8,label=('Spin 0' if spin==0 else 'Spin 1/2') if j==0 else None)
            axes[0].annotate(f'{q:.3f}',(xx,q),xytext=(0,9 if spin==0 else -17),textcoords='offset points',ha='center',fontsize=9,color=colors[spin])
    axes[0].set_xticks(range(3),['Elastic','Endothermic','Exothermic']);axes[0].set_xlim(-.4,2.4)
    axes[0].set_title('Previous nuclear response\nNatural Xe; restricted currents',fontsize=11)
    for spin in (0.,.5):
        pair=[next(x for x in rows if x['mode']=='extended' and float(x['spin'])==spin and x['nuclear']==n) for n in ('gcn','jj55')]
        vals=[float(r['q']) for r in pair];xx=np.array([0.,1.])+(-.06 if spin==0 else .06)
        axes[1].plot(xx,vals,'o-',color=colors[spin],ms=8,lw=1.3)
        for x,y in zip(xx,vals):axes[1].annotate(f'{y:.3f}',(x,y),xytext=(0,9 if spin==0 else -17),textcoords='offset points',ha='center',fontsize=9,color=colors[spin])
    axes[1].set_xticks([0,1],['GCN','JJ55']);axes[1].set_xlim(-.3,1.3)
    axes[1].set_title('Consistent current responses\nEndothermic window; fixed shapes across models',fontsize=11)
    for ax in axes:
        ax.set_ylabel(r'$q=2(\mathrm{NLL}_{0}-\mathrm{NLL}_{\mathrm{signal}})$');ax.grid(axis='y',alpha=.2)
        ax.spines[['top','right']].set_visible(False);ax.set_ylim(6.0,9.15)
    fig.suptitle('Two-spin nuclear-scattering comparison',fontsize=15)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,.92),ncol=2,frameon=False)
    fig.text(.5,.065,'Spin-1/2 elastic / exothermic points include shared-spectrum controls, not independent DE discoveries.',ha='center',fontsize=9,color='#555555')
    fig.text(.5,.025,'Frozen LZ data and background • Approximate recast • No calibrated spin preference or discovery significance',ha='center',fontsize=9,color='#555555')
    fig.tight_layout(rect=(0,.10,1,.86))
    fig.savefig(a.delivery/'comparison.png',dpi=190);fig.savefig(a.delivery/'comparison.svg')

"""Scientific figures from immutable comparison outputs, with no fitted curves invented."""
from pathlib import Path
import argparse,csv,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from dm_discovery.neutron_elastic import load_natural,recoil_spectrum,ABUNDANCE

ROOT=Path(__file__).resolve().parents[1]

def main(out,run,total):
    out.mkdir(parents=True,exist_ok=False)
    rows=list(csv.DictReader((run/'comparison.csv').open()))+list(csv.DictReader((total/'comparison.csv').open()))
    rows=[r for r in rows if r['candidate']=='A14']
    names={'reference':'Inherited neutron proxy','neutron_tagged':'Evaluated neutron mixture + tags',
        'neutron_untagged_stress':'Neutrons: remove ALL tags (stress)',
        'neutron_multiscatter_alternative':'Alternative multiple-scatter rate',
        'joint_SM':'Joint flexible SM backgrounds','joint_SM_EC08':'Joint + high-shell charge 0.8',
        'joint_SM_EC10':'Joint + high-shell charge 1.0','joint_SM_MSSI2':'Joint + MSSI transfer x2',
        'joint_SM_control_contamination':'Joint + control contamination',
        'published_total_tag':'Alternative total tag 92 +/- 4%'}
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(1,2,figsize=(13.6,5.4),gridspec_kw={'width_ratios':[1,1.4]},layout='constrained')
    es=load_natural(ROOT/'data/sm_alternatives_20261015');t=np.linspace(.01,660,2200)
    for k,color in [(8,'#7b4ab5'),(10,'#226fbb'),(14,'#148775'),(20,'#db7920')]:
        p=recoil_spectrum(es,k,t)/sum(ABUNDANCE[e.A]*e.sigma(k) for e in es)
        axes[0].plot(t,p,label=f'{k} MeV neutron',color=color,lw=1.7)
    axes[0].axvspan(225,271,color='#edc8c8',alpha=.45,label='248 +/- 23 keV (stat.)')
    axes[0].set(xlabel='True xenon recoil energy [keV]',ylabel='Elastic recoil probability density [1/keV]',
        xlim=(0,660),ylim=(1e-5,.12),yscale='log',title='Evaluated angular scattering: full recoil spectra')
    axes[0].legend(frameon=False,fontsize=9)
    values=[float(r['q']) for r in rows];labels=[names[r['scenario']] for r in rows]
    colors=['#cd783d' if 'untagged' in r['scenario'] else '#267e76' for r in rows]
    y=np.arange(len(rows));axes[1].barh(y,values,color=colors,height=.65)
    axes[1].set_yticks(y,labels);axes[1].invert_yaxis();axes[1].set_xlim(0,10.2)
    for i,v in enumerate(values):axes[1].text(v+.1,i,f'{v:.3f}',va='center',fontsize=9)
    axes[1].set(xlabel=r'$2[\log {\rm Lik}(B+DM)-\log {\rm Lik}(B)]$',title='Same background on both sides; frozen A14 DM shape')
    fig.suptitle('Conditional LZ SM challenge — approximate recast; no significance claim',fontsize=13,weight='bold')
    fig.savefig(out/'neutron_sm_comparison.png',dpi=160);fig.savefig(out/'neutron_sm_comparison.pdf');plt.close(fig)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--run',type=Path,required=True)
    p.add_argument('--total',type=Path,required=True);a=p.parse_args();main(a.output,a.run,a.total)

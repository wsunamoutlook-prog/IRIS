"""Plot saved fixed-model results without recomputing or changing inference."""
from pathlib import Path
import argparse,json,hashlib,shutil
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--input',required=True);p.add_argument('--predictions',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    src=ROOT/a.input;pred=ROOT/a.predictions;out=ROOT/a.output;out.mkdir(parents=True,exist_ok=False)
    rows=json.loads((src/'fixed_models.json').read_text()); projections=json.loads((pred/'predictions.json').read_text())
    fig,axes=plt.subplots(1,3,figsize=(12,4.3),layout='constrained',sharey=True)
    for ax,target,ceiling,title in zip(axes,['Xe','CF3I','CaWO4'],[70.125,100.,40.],['XENON1T response table','PICO CF3I analysis','CRESST-II public AR']):
        chosen=[r for r in rows if r.get('mass_GeV')==1000 and r.get('vlab_kms')==232]
        minima=[min(s['energy_interval_keV'][0] for s in r['target_support'][target] if s['energy_interval_keV'] is not None) for r in chosen]
        ax.axhspan(0,ceiling,alpha=.14,color='#327fa8',label='Published coverage ceiling')
        ax.axhline(ceiling,ls='--',lw=1,color='#327fa8')
        ax.plot([r['delta_keV'] for r in chosen],minima,'o-',color='#a54328',label='Minimum true recoil')
        ax.set(title=title,xlabel='DM mass splitting [keV]',ylim=(0,280))
        ax.grid(alpha=.15)
    axes[0].set_ylabel('Recoil energy [keV]')
    axes[0].legend(fontsize=8,loc='upper left')
    fig.suptitle('1 TeV O1 benchmark; maximum lab speed 776 km/s\nTrue-energy coverage diagnostic, not an exclusion or a migration model',fontsize=12)
    fig.savefig(out/'energy_coverage.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7.5,4.6),layout='constrained')
    for m,d,label in [(1000,350,'m = 1000 GeV, delta = 350 keV'),(550,343.5,'m = 550 GeV, delta = 343.5 keV')]:
        subset=[r for r in projections if r['mass_GeV']==m and r['delta_keV']==d]
        ax.plot([r['vlab_kms'] for r in subset],[r['prediction']['CaWO4_unselected_120_300_per_kg_day'] for r in subset],'o-',label=label)
    ax.set(yscale='log',xlabel='Assumed lab speed [km/s]',ylabel='Unselected CaWO4 rate [events / kg / day]',
           title='120-300 keV predictions after setting LZ proxy yield = 1\nCoupling refitted for each halo scenario; no detector acceptance')
    ax.legend(fontsize=9);ax.grid(alpha=.2)
    fig.savefig(out/'high_energy_predictions.png',dpi=180);plt.close(fig)
    shutil.copy2(__file__,out/Path(__file__).name)
    (out/'manifest.json').write_text(json.dumps(dict(input=str(src),predictions=str(pred),purpose='Plots of existing conditional predictions',files={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.iterdir() if f.is_file()}),indent=2))


if __name__=='__main__':main()

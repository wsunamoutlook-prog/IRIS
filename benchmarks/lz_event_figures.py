"""Standalone scientific figures from LZ-oriented diagnostic calculations."""
from pathlib import Path
import argparse
import csv
import os

import numpy as np
from dm_discovery.physics import vmin, XE_A, XE_NUCLEAR_GEV, C_KMS


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--nuclear',default='benchmarks/lz_round8_highq_20260914')
    p.add_argument('--output',required=True)
    args=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    out=root/args.output;out.mkdir(parents=True,exist_ok=True)
    if any((out/f'lz_event_diagnostics.{s}').exists() for s in ['png','pdf','csv']):
        raise ValueError('Refusing to overwrite existing figure artifacts')
    os.environ.setdefault('MPLCONFIGDIR','/private/tmp/dm-discovery-mpl')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11.7,4.4),layout='constrained')
    ma=float(XE_NUCLEAR_GEV[list(XE_A).index(131)])
    masses=np.geomspace(40,4500,450);points=[]
    for delta,color in [(0,'#2077a4'),(200,'#db8914'),(300,'#558741'),(350,'#904c9a')]:
        speeds=np.array([float(vmin(248,float(m),ma,delta))*C_KMS for m in masses])
        axes[0].plot(masses,speeds,label=f'delta = {delta} keV',color=color)
        points.extend(dict(mass_GeV=float(m),delta_keV=delta,vmin_kms=float(v),
                           scope='analytic_kinematics_not_fitted_data') for m,v in zip(masses,speeds))
    axes[0].axhline(794,color='#555555',ls='--',label='assumed speed cap: 794 km/s')
    portal=56.0516;speed=float(vmin(248,portal,ma))*C_KMS
    axes[0].scatter([portal],[speed],c='black',s=30,zorder=5)
    axes[0].annotate('current portal point',xy=(portal,speed),xytext=(85,1320),
        arrowprops=dict(arrowstyle='->',color='black'),fontsize=8)
    axes[0].set(xscale='log',ylim=(250,1600),xlabel='DM mass [GeV]',
        ylabel='Minimum incoming speed [km/s]',title='248 keV recoil on Xe-131: kinematics only')
    axes[0].legend(fontsize=7,loc='upper right');axes[0].grid(alpha=.2)
    with (root/args.nuclear/'event_energy_model_comparison.csv').open() as f:
        rows=list(csv.DictReader(f))
    ops=['O1','O4','O6','O10','O11'];x=np.arange(len(ops))
    for A,offset,color in [(129,-.17,'#2077a4'),(131,.17,'#db8914')]:
        ys=[float(next(r for r in rows if r['A']==str(A) and r['operator']==op)['jj55_over_gcn']) for op in ops]
        axes[1].bar(x+offset,ys,.32,label=f'Xe-{A}',color=color)
    axes[1].axhline(1,color='#555555',ls='--')
    axes[1].set(xticks=x,xticklabels=ops,ylabel='JJ55 / GCN response',ylim=(0,1.4),
                title='248 keV, equal p/n couplings: model comparison')
    axes[1].legend(fontsize=8)
    axes[1].text(.03,.03,'Model spread is not a confidence interval.\nNo detector convolution or LZ likelihood.',
                 transform=axes[1].transAxes,fontsize=8)
    fig.savefig(out/'lz_event_diagnostics.png',dpi=180)
    fig.savefig(out/'lz_event_diagnostics.pdf');plt.close(fig)
    with (out/'lz_event_diagnostics.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(points[0]));w.writeheader();w.writerows(points)
    print(out/'lz_event_diagnostics.png')


if __name__=='__main__':main()

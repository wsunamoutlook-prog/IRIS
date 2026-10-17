"""Read-only analysis of retained joint-fit artifacts; no forward calls."""
from pathlib import Path
import argparse
import json
import math

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import LogLocator, LogFormatterMathtext, NullFormatter

from dm_discovery.xenon_likelihood import Xenon1TLikelihood
from dm_discovery.storage import write_json

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser()
    for name in ('run','audit','check','output'):p.add_argument('--'+name,required=True)
    args=p.parse_args();run,audit,check,out=map(Path,(args.run,args.audit,args.check,args.output))
    summary=json.loads((run/'summary.json').read_text())
    physics=json.loads((check/'summary.json').read_text())
    strict=json.loads((audit/'fixed_points.json').read_text())
    if summary['source_hash'] != physics['source_hash']:
        raise ValueError('Fit and verification source identities differ')
    out.mkdir(parents=True,exist_ok=False)
    rows=[]
    for fit in summary['fits']:
        if fit['best'] is None:continue
        b=fit['best'];r=b['profiles'][fit['mode']]
        rows.append(dict(model=fit['model'],mode=fit['mode'],seed=fit['seed'],
            optimizer_converged=fit['optimizer_success'],mass_GeV=b['mass_GeV'],splitting_keV=b['splitting_keV'],
            nll=r['nll'],mu_lz=r['mu_lz'],mu_xenon_table=r['mu_xenon_table'],
            coupling_norm_GeV_minus2=r['coupling_norm_GeV_minus2'],coupling_at_bound=r['strength_at_search_bound'],
            full_response_joint_nll=r['full_response_joint_nll'],outside_true_count=r['outside_true_count'],
            missing_response_nll_bound=r['missing_response_nll_bound'],
            mu_lz_at_external_level=r['external_level']['mu_lz'],level_status=r['external_level']['status'],
            level_full_response_mu=r['external_level']['full_response_mu_lz_at_level']))
    spreads={mode:max(r['nll'] for r in rows if r['mode']==mode)-min(r['nll'] for r in rows if r['mode']==mode)
             for mode in {r['mode'] for r in rows}}
    write_json(out/'fit_overview.json',dict(source_hash=summary['source_hash'],dataset_hash=summary['dataset_hash'],
        inference_tier='approximate_recast',fits=rows,restart_nll_spread=spreads,
        physics=physics,global_pvalue=None),True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    events=[json.loads(line) for line in (run/'generations.jsonl').read_text().splitlines()]
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
    for ax,mode,title in zip(axes,['conditional_candidate','assumed_one_event_benchmark'],
                             ['Conditional candidate shape','Assumed one-event count + shape']):
        for seed in sorted({r['seed'] for r in events}):
            records=[r for r in events if r['mode']==mode and r['seed']==seed and r['nll'] is not None]
            ax.plot([r['generation'] for r in records],[r['nll'] for r in records],label=f'Seed {seed}')
        ax.set(title=title,xlabel='DE generation',ylabel='Joint NLL (table-support scenario)')
        ax.grid(alpha=.2);ax.legend()
    fig.suptitle('LZ + real XENON1T tables: bounded optimization, no significance calibration')
    fig.savefig(out/'convergence.png',dpi=180);plt.close(fig)

    release=Xenon1TLikelihood(ROOT)
    fixed=json.loads((run/'fixed_points.json').read_text())
    fig,axes=plt.subplots(1,3,figsize=(14,4.6),layout='constrained')
    for ax,(mass,delta) in zip(axes,[(50.,110.),(1000.,0.),(1080.,350.)]):
        pred=next(r for r in fixed if abs(r['mass_GeV']-mass)<1e-6 and r['splitting_keV']==delta)
        moments=pred['moments'];r=pred['profiles']['assumed_one_event_benchmark']
        s=np.array(moments['xenon_bins']);A=moments['lz_count'];h=moments['lz_intensity']
        norm=math.hypot(pred['reference_cp'],pred['reference_cn'])
        table_cap=math.inf if s.max()==0 else 3/s.max()
        center=r['strength']
        low=max(center/30,1e-30);high=min(center*30,(1e-3/norm)**2,table_cap)
        strength=np.geomspace(low,np.nextafter(high,0.),300)
        lz=strength*A-np.log(strength)-math.log(h)
        ext=np.array([release.nll(a*s) for a in strength]);joint=lz+ext
        g=norm*np.sqrt(strength)
        for curve,label,color in [(lz,'LZ assumed event','#2563eb'),(ext,'XENON1T table part','#c66b16'),(joint,'Joint','#111827')]:
            ax.plot(g,curve-curve.min(),label=label,color=color)
        ax.set_xscale('log');ax.set_ylim(-.1,8)
        ax.xaxis.set_major_locator(LogLocator(base=10, numticks=4))
        ax.xaxis.set_major_formatter(LogFormatterMathtext())
        ax.xaxis.set_minor_formatter(NullFormatter())
        valid=r['full_response_joint_nll'] is not None
        ax.set(title=f'm = {mass:g} GeV, delta = {delta:g} keV\n'+('X1T response covered' if valid else 'X1T full response unsupported'),
               xlabel='Common coupling norm [GeV^-2]',ylabel='NLL relative to each curve minimum')
        ax.grid(alpha=.2)
    axes[0].legend(fontsize=8)
    fig.suptitle('Common-strength profiles; unsupported response is not experimental acceptance')
    fig.savefig(out/'common_strength_profiles.png',dpi=180);plt.close(fig)

    source_files=[run/'summary.json',audit/'summary.json',check/'summary.json']
    import hashlib
    write_json(out/'manifest.json',dict(derived_from={str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files},
        files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()},
        added_physics_calls=0,added_fits=0,global_pvalue=None),True)
    print(json.dumps(dict(output=str(out.resolve()),fits=rows,restart_nll_spread=spreads),indent=2))


if __name__=='__main__':main()

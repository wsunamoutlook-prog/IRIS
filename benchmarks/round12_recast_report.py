"""Render frozen recast outputs and make a scope-aware constraint summary."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os

os.environ.setdefault('MPLBACKEND','Agg')
os.environ.setdefault('MPLCONFIGDIR','/tmp/dm-discovery-round12-mpl')
import matplotlib.pyplot as plt
import numpy as np


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--coarse',required=True);p.add_argument('--refined',required=True);p.add_argument('--output',required=True)
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    coarse,refined=Path(args.coarse),Path(args.refined)
    def read(path):return json.loads(path.read_text())
    grid=[]
    for directory in [coarse,refined]:
        for r in csv.DictReader((directory/'grid.csv').open()):
            for k in ['mass_GeV','splitting_keV','sigma_keV','assumed_acceptance','conditional_nll','fitted_strength','fitted_sigma_n_cm2','cp_over_cn']:
                r[k]=float(r[k]) if r[k] else None
            r['halo_index']=int(r['halo_index']);r['run']=directory.name
            grid.append(r)
    decisions=[]
    for hi in [0,1]:
        for sigma in sorted({r['sigma_keV'] for r in grid}):
            for acc in [.5,1.]:
                for family in ['phenomenological_O1','fixed_thermal_higgsino']:
                    group=[r for r in grid if r['halo_index']==hi and r['sigma_keV']==sigma and r['assumed_acceptance']==acc
                           and r['family']==family and r['conditional_nll'] is not None]
                    ranked=sorted(group,key=lambda r:r['conditional_nll'])
                    not_vetoed=[r for r in ranked if not r['excluded_by_applicable_bound']]
                    decisions.append(dict(halo_index=hi,sigma_keV=sigma,assumed_acceptance=acc,family=family,
                        best_LZ_conditional=ranked[0] if ranked else None,
                        best_without_evaluated_constraint_veto=not_vetoed[0] if not_vetoed else None,
                        interpretation='Not vetoed is NOT globally viable: uncalculated constraints remain unsupported',
                        all_constraints_satisfied=None))
    (out/'constraint_aware_best.json').write_text(json.dumps(decisions,indent=2)+'\n')
    hbest=[d['best_LZ_conditional'] for d in decisions if d['family']=='fixed_thermal_higgsino']
    with (out/'higgsino_best_by_assumption.csv').open('x',newline='') as f:
        fields=['run','point_id','halo_index','sigma_keV','assumed_acceptance','splitting_keV','expected_events','conditional_nll','solar_status']
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(hbest)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':170})
    fig,axes=plt.subplots(1,2,figsize=(12.2,4.7),layout='constrained')
    colors=['#155e9a','#c06c24']
    for hi,color in enumerate(colors):
        for acc,style in [(.5,'-'),(1.,'--')]:
            rs=sorted([r for r in grid if r['run']==refined.name and r['family']=='fixed_thermal_higgsino'
                       and r['halo_index']==hi and r['sigma_keV']==23. and r['assumed_acceptance']==acc
                       and r['conditional_nll'] is not None],key=lambda r:r['splitting_keV'])
            base=min(r['conditional_nll'] for r in rs)
            axes[0].plot([r['splitting_keV'] for r in rs],[2*(r['conditional_nll']-base) for r in rs],
                linestyle=style,color=color,label=f"v_lab={[232,276][hi]} km/s, acceptance={acc:g}")
    axes[0].set(xlim=(330,410),ylim=(0,20),xlabel='Neutral-state mass splitting (keV)',
                ylabel='Relative conditional score, 2 delta NLL',title='Fixed 1.08 TeV Higgsino: LZ-only surrogate')
    axes[0].legend(fontsize=8,loc='upper right')
    axes[0].text(.02,.96,'Gaussian width: 23 keV\nNo confidence-level interpretation',va='top',transform=axes[0].transAxes,fontsize=9)
    kin=list(csv.DictReader((coarse/'higgsino_kinematic_ceiling.csv').open()))
    for y,(k,color) in enumerate(zip(kin,colors)):
        ceiling=float(k['maximum_splitting_any_Xe_keV'])
        axes[1].plot([0,ceiling],[y,y],color=color,lw=9,solid_capstyle='butt')
        axes[1].text(ceiling+7,y,f'{ceiling:.1f}',va='center',fontsize=9)
    axes[1].axvspan(566,650,color='#44875d',alpha=.17,label='Not excluded by this solar bound alone')
    axes[1].axvline(566,color='#a22530',ls='--',lw=1.6)
    axes[1].text(562,1.5,'Published solar bound: delta > 566 keV',ha='right',color='#a22530',fontsize=9)
    axes[1].set(xlim=(0,650),ylim=(-.65,1.85),yticks=[0,1],yticklabels=['v_lab=232','v_lab=276'],
                xlabel='Neutral-state mass splitting (keV)',title='No overlap under these stated assumptions')
    axes[1].text(.03,.04,'Bars: any recoil kinematically possible in natural Xe\nSolar bound: published pure-Higgsino benchmark only',
                 transform=axes[1].transAxes,fontsize=9)
    fig.suptitle('LZ 248 keV candidate | approximate recast | no discovery significance',fontsize=13)
    fig.savefig(out/'lz_higgsino_constraint.png');fig.savefig(out/'lz_higgsino_constraint.pdf');plt.close(fig)
    summaries=[read(d/'summary.json') for d in [coarse,refined]]
    files={str(d.resolve()/name):hashlib.sha256((d/name).read_bytes()).hexdigest()
           for d in [coarse,refined] for name in ['summary.json','grid.csv','constraint_ledger.json']}
    summary=dict(inference_tier='approximate_recast',evaluator_version=summaries[0]['evaluator_version'],
        input_dataset_hashes=[s['dataset_hash'] for s in summaries],source_hash=summaries[0]['source_hash'],
        input_files_sha256=files,forward_calls=sum(s['forward_calls'] for s in summaries),
        analytic_normalization_fits=sum(s['analytic_normalization_fits'] for s in summaries),
        likelihood_evaluations=sum(s['likelihood_evaluations'] for s in summaries),
        total_grid_rows=sum(s['grid_rows'] for s in summaries),
        numerical_failures=sum(s['numerical_failures'] for s in summaries),
        independent_structures='One NR operator O1; elastic and endothermic branches. Coupling patterns, grid refinements and response scenarios are not new structures.',
        solar_vetoed_higgsino_best_points=len(hbest),all_finite_higgsino_points_solar_vetoed=all(
            r['solar_status']=='excluded_under_published_assumptions' for r in grid
            if r['family']=='fixed_thermal_higgsino' and r['conditional_nll'] is not None),
        toys=0,llm_calls=0,global_pvalue=None,
        global_statistical_calibration='None for either this finite grid or its targeted refinement')
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='input_files_sha256'},indent=2))


if __name__=='__main__':main()

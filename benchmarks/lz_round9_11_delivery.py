"""Summarize frozen round 9–11 outputs and render scientific diagnostic plots."""
from pathlib import Path
import argparse
import csv
import json
import subprocess

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from nuclear_density_reference import sha,write_csv,write_json
from lz_nest_response import parameters

ROOT=Path(__file__).resolve().parents[1]
NEST=ROOT/'benchmarks/lz_round9_nest_means_verified_20260914'
FORWARD=ROOT/'benchmarks/lz_round10_fixed_forward_verified_20260914'
READY=ROOT/'benchmarks/lz_round11_readiness_20260914'


def read_csv(path):return list(csv.DictReader(path.open()))


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    ns=json.loads((NEST/'summary.json').read_text());fs=json.loads((FORWARD/'summary.json').read_text())
    rs=json.loads((READY/'summary.json').read_text())
    if ns['status']!='passed_implementation_checks' or fs['status']!='passed_numerical_checks':
        raise ValueError('Cannot deliver a failed numerical run')
    prefix=' '.join(str(x) for group in parameters() for x in group)+'\n'
    guards=[]
    for label,line in [('ER_below_tested_scope','ER_tuned .5 129 2.9 97'),
                       ('NR_above_scope','NR_tuned 301 129 2.9 97'),
                       ('unknown_model','UV_model 248 129 2.9 97')]:
        r=subprocess.run([str(NEST/'nest_lz_means')],input=prefix+line+'\n',text=True,capture_output=True,timeout=5)
        guards.append(dict(case=label,returncode=r.returncode,stderr=r.stderr.strip(),
                           status='pass' if r.returncode==2 else 'fail'))
    write_json(out/'driver_guard_checks.json',guards)
    if any(r['status']!='pass' for r in guards):raise ValueError('NEST guard failure')
    inputs=[NEST/'summary.json',FORWARD/'summary.json',READY/'summary.json',NEST/'mean_observables.csv',
            FORWARD/'natural_Xe_coverage_grid.csv',FORWARD/'isotope_forward_grid.csv']
    rows=read_csv(NEST/'mean_observables.csv');spectra=read_csv(FORWARD/'natural_Xe_coverage_grid.csv')
    events=read_csv(FORWARD/'event_energy_predictions.csv')
    changes=[]
    for A in [129,131]:
        selected={r['kind']:r for r in rows if float(r['A'])==A and float(r['energy_keV'])==248 and float(r['density_g_cm3'])==2.9}
        tuned=selected['NR_tuned'];constant=selected['NR_constant_p']
        changes.append(dict(A=A,energy_keV=248.,p=float(tuned['p_exponent']),
            electrons_tuned=float(tuned['electrons']),electrons_constant_p=float(constant['electrons']),
            fractional_electron_change=float(tuned['electrons'])/float(constant['electrons'])-1.,
            S1c_mean_phd=float(tuned['S1c_mean_phd']),S2c_mean_phd=float(tuned['S2c_mean_phd'])))
    write_csv(out/'event_response_change.csv',changes)
    halo_rows=[]
    for model in ['O1_endo_m1000_d300','O4_elastic_m1000']:
        for nuc in ['gcn','jj55']:
            e={float(r['vlab_kms']):float(r['known_isotope_sum_per_kg_day_keV']) for r in spectra
               if r['model']==model and r['nuclear_model']==nuc and float(r['energy_keV'])==248}
            halo_rows.append(dict(model=model,nuclear_model=nuc,energy_keV=248.,
                rate_250_over_232=e[250.]/e[232.],rate_276_over_232=e[276.]/e[232.],
                status='conditional fixed sharp-SHM scenarios, not seasonal modulation prediction'))
    write_csv(out/'event_halo_sensitivity.csv',halo_rows)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axs=plt.subplots(2,2,figsize=(12,8.2),layout='constrained')
    for kind,label,color in [('NR_default','NEST default NR','#93989d'),
                             ('NR_constant_p','Paper NR, constant p=0.5','#c78627'),
                             ('NR_tuned','Paper NR + high-energy p(E)','#146983')]:
        rr=sorted([r for r in rows if r['kind']==kind and float(r['A'])==129 and float(r['density_g_cm3'])==2.9],key=lambda x:float(x['energy_keV']))
        axs[0,0].plot([float(r['energy_keV']) for r in rr],[float(r['S2c_mean_phd']) for r in rr],label=label,color=color,lw=2)
    axs[0,0].scatter([248],[9268],marker='*',s=90,c='#a13239',label='Published event coordinate',zorder=3)
    axs[0,0].set(title='Xe-129 mean S2c trajectory',xlabel='True NR energy [keV]',ylabel='Mean S2c [phd]')
    axs[0,0].legend(fontsize=8)
    for kind,label,color in [('NR_constant_p','Constant p=0.5','#c78627'),('NR_tuned','High-energy p(E)','#146983')]:
        rr=sorted([r for r in rows if r['kind']==kind and float(r['A'])==129 and float(r['density_g_cm3'])==2.9],key=lambda x:float(x['energy_keV']))
        axs[0,1].plot([float(r['S1c_mean_phd']) for r in rr],[np.log10(float(r['S2c_mean_phd'])) for r in rr],c=color,label=label,lw=2)
    axs[0,1].scatter([540.1],[np.log10(9268)],marker='*',s=90,c='#a13239',label='Published event',zorder=3)
    axs[0,1].set(title='Mean trajectory only: no band or event PDF',xlabel='Mean S1c [phd]',ylabel='log10(mean S2c / phd)',xlim=(0,650),ylim=(2.5,4.3))
    axs[0,1].legend(fontsize=8)
    for ax,model,title in [(axs[1,0],'O1_endo_m1000_d300','O1 endothermic: known-isotope sum only'),
                            (axs[1,1],'O4_elastic_m1000','O4 elastic: ground-state one-body natural Xe')]:
        for nuclear,color in [('gcn','#146983'),('jj55','#c78627')]:
            for velocity,style in [(232.,'-'),(276.,'--')]:
                rr=sorted([r for r in spectra if r['model']==model and r['nuclear_model']==nuclear and float(r['vlab_kms'])==velocity],key=lambda r:float(r['energy_keV']))
                ax.plot([float(r['energy_keV']) for r in rr],[float(r['known_isotope_sum_per_kg_day_keV']) for r in rr],
                        color=color,ls=style,label=f'{nuclear.upper()}, vlab={velocity:g} km/s')
        ax.axvline(248,color='#a13239',lw=1,alpha=.8)
        ax.set(title=title,xlabel='NR energy [keV]',ylabel='Unselected recoils / (kg day keV)',yscale='log',xlim=(2,300))
        ax.legend(fontsize=8)
    axs[1,0].set_ylim(1e-13,1e-8);axs[1,1].set_ylim(1e-12,1e-7)
    fig.suptitle('LZ-event diagnostics: paper-tuned yields and two fixed NR models',fontsize=15)
    fig.supxlabel('mχ = 1000 GeV; δ(O1) = 300 keV; cp = cn = 10⁻⁷ GeV⁻². No detector acceptance or LZ likelihood.',fontsize=10)
    fig.savefig(out/'lz_forward_diagnostics.png',dpi=175);fig.savefig(out/'lz_forward_diagnostics.pdf');plt.close(fig)
    # Count attempts from retained raw outputs, keeping failures and rows separate.
    run_roots=sorted(p for p in (ROOT/'benchmarks').glob('lz_round9_nest_means*') if p.is_dir())
    run_roots+=sorted(p for p in (ROOT/'benchmarks').glob('lz_round10_fixed_forward*') if p.is_dir())
    ledger=[]
    for path in run_roots:
        nest_files=list(path.glob('*.stdout.csv'))
        dms_dirs=list((path/'runs').glob('*')) if (path/'runs').is_dir() else []
        ledger.append(dict(directory=str(path.relative_to(ROOT)),
            nest_calls=len(nest_files),nest_mean_output_rows=sum(len(read_csv(p)) for p in nest_files),
            dmscatter_attempts=len(dms_dirs),dmscatter_missing_outputs=sum(not any(d.glob('*_spectra.dat')) for d in dms_dirs),
            terminal_summary=json.loads((path/'summary.json').read_text())['status'] if (path/'summary.json').exists() else 'failed_before_summary'))
    write_json(out/'retained_execution_ledger.json',ledger)
    s=dict(status='completed_available_work_real_likelihood_blocked',inference_tier='synthetic_test',
        analysis_id='LZ-rounds9-11-delivery',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        dataset_hash=digest({str(p.relative_to(ROOT)):sha(p) for p in inputs}),
        successful_deliveries={'NEST_mean_requests':ns['mean_requests'],'NEST_comparison_scalars':ns['comparison_scalars'],
             'fixed_structures':2,'forward_NEST_requests':fs['nest_mean_requests'],'forward_dmscatter_calls':18,
             'O4_external_rate_points':24,'three_sample_math_points':4,'rejection_checks':len(guards)},
        all_retained_attempts={'nest_mean_calls':sum(r['nest_calls'] for r in ledger),
            'nest_mean_rows':sum(r['nest_mean_output_rows'] for r in ledger),'nest_guard_calls':len(guards),
            'dmscatter_attempts':sum(r['dmscatter_attempts'] for r in ledger),
            'dmscatter_missing_outputs':sum(r['dmscatter_missing_outputs'] for r in ledger)},
        independent_experimental_NR_calibration=False,full_LZ_likelihood=False,
        fits=0,toys=0,llm_calls=0,global_pvalue=None)
    write_json(out/'summary.json',s);print(json.dumps(s,indent=2))


if __name__=='__main__':main()

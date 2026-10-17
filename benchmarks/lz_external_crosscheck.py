"""Fixed O1 models: target coverage, CRESST counts and XENON response audit.

LZ normalization uses the existing explicit one-event surrogate, not official
event inference. CRESST resolution variants are conditional approximations.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import shutil
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from dm_discovery.external_o1 import (VERSION,ELEMENTS,COMPOUNDS,CRESST_SHA,nuclei,support,
    rate_by_element,quadrature,load_cresst,poisson_signal_upper)
from dm_discovery.lz_recast import o1_research_rate,gaussian_window_probability,TONNE_YEAR_KG_DAY
from dm_discovery.xenon_likelihood import Xenon1TLikelihood,ResponseDomainError
from dm_discovery.physics import C_KMS,MN_GEV,GEV2_CM2
from dm_discovery.schemas import Halo,digest
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.storage import write_json
from round12_recast_physics import independent_eta
from lz_event_kinematics import exact_vmin_kms

ROOT=Path(__file__).resolve().parents[1]
CASES=[(1000.,200.),(1000.,250.),(1000.,300.),(1000.,350.),(550.,343.5)]
TOL=dict(rate_relative=2e-7,rate_absolute=1e-24,exact_vmin_relative=5e-5,
         count_relative=.003,count_absolute=1e-8)


def independent_rate(energy,target,mass,delta,coupling,halo):
    # Separate scalar formula and Galactic velocity quadrature; shared isotope inputs.
    formula=sum(count*sum(u*f for a,u,f in ELEMENTS[name][1]) for name,count in COMPOUNDS[target].items())
    total=0.
    for name,count in COMPOUNDS[target].items():
        z,isotopes=ELEMENTS[name]
        for a,atomic,fraction in isotopes:
            ma=atomic*.93149410242-z*.00051099895; mu=mass*ma/(mass+ma)
            q=math.sqrt(2*ma*energy*1e-6)
            speed=(ma*energy*1e-6/mu+delta*1e-6)/q
            inverse=independent_eta(speed,halo)
            if inverse==0:continue
            r=math.sqrt((1.23*a**(1/3)-.6)**2+7*math.pi**2*.52**2/3-5*.9**2)
            x=q*r/.1973269804
            form=(3*(math.sin(x)-x*math.cos(x))/x**3)**2*math.exp(-(q*.9/.1973269804)**2)
            atoms=count*fraction/(formula*.93149410242*1.7826619216279e-27)
            total+=atoms*halo.rho_GeV_cm3/mass*29979245800*86400*.3893793721e-27*1e-6*ma/(2*math.pi)*(a*coupling)**2*form*inverse
    return total


def cresst_count(det,mass,delta,coupling,halo,sigma,order):
    # Full official AR fixed in advance; no selection of an empty high-energy subwindow.
    edges=np.r_[det['threshold_keV'],np.arange(1.,40.,.2),40.]
    edges=np.unique(edges[edges>=det['threshold_keV']])
    x,w=np.polynomial.legendre.leggauss(order)
    lo,hi=edges[:-1],edges[1:]
    energy=(((hi+lo)[:,None]+(hi-lo)[:,None]*x)/2).ravel()
    weights=((hi-lo)[:,None]*w/2).ravel()
    if sigma==0:
        rates=rate_by_element(energy,'CaWO4',mass,delta,coupling,halo)
    else:
        h,hw=np.polynomial.hermite.hermgauss(2*order)
        shifted=energy[:,None]+math.sqrt(2)*sigma*h
        mask=shifted>0
        vals=rate_by_element(shifted[mask],'CaWO4',mass,delta,coupling,halo)
        rates={}
        for element,values in vals.items():
            array=np.zeros_like(shifted);array[mask]=values
            rates[element]=array@hw/math.sqrt(math.pi)
    return det['exposure_kg_day']*sum(np.dot(weights*rate,np.interp(energy,*det['efficiencies'][name].T)) for name,rate in rates.items())


def window_summary(rows,low,high):
    intervals=[r['energy_interval_keV'] for r in rows if r['energy_interval_keV'] is not None]
    overlap=any(max(low,a)<min(high,b) for a,b in intervals)
    return dict(any_true_energy_overlap=bool(overlap),window_keV=[low,high],
        support_min_keV=min(a for a,b in intervals) if intervals else None,
        support_max_keV=max(b for a,b in intervals) if intervals else None,
        status='overlap_requires_detector_response' if overlap else 'no_true_energy_overlap',
        constraint_decision=None)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    sh=source_fingerprint(ROOT);validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=sh:raise ValueError('Validate current source first')
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False);snapshot_sources(ROOT,out)
    for filename in [Path(__file__).name,'round12_recast_physics.py','lz_event_kinematics.py']:
        shutil.copy2(ROOT/'benchmarks'/filename,out/filename)
    protocol=dict(cases=CASES,halo_lab_speeds_kms=[232.,250.,276.],lz_acceptances=[.25,.5,.75],
        lz_normalization='Set expected LZ proxy count=1 separately in each scenario; identical resulting physical coupling used for every external target',
        cresst_regions='Full published acceptance regions only; TUM40 [.603,40], Lise [.307,40] keV',
        cresst_response='Published cut survival versus reconstructed E. Resolution scenarios: perfect energy, constant baseline Gaussian, Gaussian sigma=.5 and 1 keV. High-energy resolution not calibrated here.',
        poisson='Conservative separate 90% count bounds, all observed AR events counted as possible signal, background>=0; not combined intervals',
        tolerances=TOL,scan=False,toys=0,llm_calls=0,global_pvalue=None,
        inference_tier='approximate_recast',evaluator_version=VERSION)
    write_json(out/'protocol.json',protocol,True)
    data_dir=ROOT/'data/external_crosscheck_20260923'
    cresst=load_cresst(data_dir/'cresst_files.zip'); xenon=Xenon1TLikelihood(ROOT)
    dataset=dict(cresst_sha=CRESST_SHA,xenon_dataset_hash=xenon.dataset_hash,
        protocol=protocol,nuclear_inputs=ELEMENTS,assumed_lz_sigma_keV=math.sqrt(23**2+23**2),
        assumed_lz_roi_keV=[5.4,269.9],lz_exposure_kg_day=2.84*TONNE_YEAR_KG_DAY)
    dataset_hash=digest(dataset);write_json(out/'dataset.json',dataset,True)
    for name,d in cresst.items():
        write_json(out/(name+'_data.json'),dict(observed_count=len(d['events']),events_keV=d['events'].tolist(),
            exposure_kg_day=d['exposure_kg_day'],signal_upper_90=poisson_signal_upper(len(d['events'])),
            response_provenance='CRESST DataDescription_080217.pdf Eqs 1-2 / Tables 1-2',
            high_energy_resolution_validated=False),True)
    # Independent physical checks before any conclusions are computed.
    checks=[]
    for target in ['CF3I','CaWO4']:
        for mass,delta in CASES[:4]:
            for energy in [40.,100.,248.,400.]:
                h=Halo(); actual=sum(v[0] for v in rate_by_element([energy],target,mass,delta,1e-7,h).values())
                ref=independent_rate(energy,target,mass,delta,1e-7,h)
                error=abs(actual-ref)
                checks.append(dict(kind='rate',target=target,mass=mass,delta=delta,energy=energy,
                    actual=actual,reference=ref,absolute_error=error,relative_error=error/abs(ref) if ref else None,
                    passed=bool(error<=TOL['rate_absolute']+TOL['rate_relative']*abs(ref))))
    for target in ['CF3I','CaWO4']:
        for isotope in nuclei(target):
            if isotope['element'] not in ['I','W']:continue
            from dm_discovery.physics import vmin
            actual=float(vmin(248,1000,isotope['nuclear_mass_GeV'],350)*C_KMS)
            ref=exact_vmin_kms(248,1000,isotope['nuclear_mass_GeV'],350)
            error=abs(actual-ref)/ref
            checks.append(dict(kind='exact_kinematics',target=target,A=isotope['A'],relative_error=error,
                               passed=error<=TOL['exact_vmin_relative']))
    write_json(out/'independent_checks.json',checks,True)
    if not all(r['passed'] for r in checks):raise ValueError('Independent physics checks failed')
    results=[];convergence=[]
    for mass,delta in CASES:
        for lab in [232.,250.,276.]:
            halo=Halo(vlab_kms=lab); reference_c=1e-7
            target_support={target:support(target,mass,delta,halo) for target in COMPOUNDS}
            x,w=quadrature('Xe',mass,delta,halo,32,extra=xenon.true_edges)
            rates=o1_research_rate(x,mass,delta,reference_c,reference_c,halo)
            proxy=2.84*TONNE_YEAR_KG_DAY*.5*np.dot(w*rates,gaussian_window_probability(x,5.4,269.9,math.sqrt(23**2+23**2)))
            if proxy<=0:
                results.append(dict(mass_GeV=mass,delta_keV=delta,vlab_kms=lab,status='LZ_kinematically_inaccessible',global_pvalue=None));continue
            physical_c=reference_c/math.sqrt(proxy)
            # Uniform external normalization; no external re-fitting.
            bins=np.searchsorted(xenon.true_edges,x,side='right')-1
            inside=(bins>=0)&(bins<277)
            physical_weights=w*rates*TONNE_YEAR_KG_DAY/proxy
            true_counts=np.bincount(bins[inside],weights=physical_weights[inside],minlength=277)
            selected=xenon.fold(true_counts); outside=float(physical_weights[~inside].sum())
            try:
                table_nll=xenon.nll(selected); bound=xenon.missing_response_bound(selected,outside)
                xstatus='response_unsupported' if bound is None or bound>.01 else 'response_omission_bounded'
            except ResponseDomainError:
                table_nll=None;bound=None;xstatus='signal_exceeds_public_likelihood_grid'
            cresst_rows=[]
            for detector,det in cresst.items():
                countlimit=poisson_signal_upper(len(det['events']))
                for sigma in [0.,det['baseline_sigma_keV'],.5,1.]:
                    coarse=cresst_count(det,mass,delta,physical_c,halo,sigma,12)
                    fine=cresst_count(det,mass,delta,physical_c,halo,sigma,24)
                    err=abs(fine-coarse); ok=err<=TOL['count_absolute']+TOL['count_relative']*abs(fine)
                    convergence.append(dict(detector=detector,mass=mass,delta=delta,lab=lab,sigma=sigma,
                        coarse=coarse,fine=fine,absolute_error=err,relative_error=err/abs(fine) if fine else None,passed=bool(ok)))
                    cresst_rows.append(dict(detector=detector,sigma_keV=sigma,expected_counts=fine,
                        signal_upper_90=countlimit,predicted_to_upper_ratio=fine/countlimit,
                        count_bound_status=('exceeds_under_assumed_response' if fine>countlimit else 'not_excluded_by_this_count_bound') if ok else 'numerical_review_required',
                        full_constraint_decision=None,high_energy_resolution_validated=False))
            row=dict(mass_GeV=mass,delta_keV=delta,vlab_kms=lab,halo=halo.model_dump(mode='json'),
                cp_GeV_minus2=physical_c,cn_GeV_minus2=physical_c,
                sigma_n_cm2=(mass*MN_GEV/(mass+MN_GEV))**2*physical_c**2/math.pi*GEV2_CM2,
                lz_proxy_expected=1.,lz_acceptance=.5,normalization_is_assumed=True,
                target_support=target_support,
                pico_CF3I=window_summary(target_support['CF3I'],7,100),
                pico_C3F8=window_summary(target_support['C3F8'],2.45,100),
                pico_likelihood=None,pico_missing=['numerical nucleation efficiency and run-specific likelihood/limit inputs'],
                xenon=dict(status=xstatus,selected_events_table=float(selected.sum()),outside_true_events=outside,
                    table_only_nll=table_nll,omitted_nll_bound=bound,full_response_nll=table_nll if xstatus=='response_omission_bounded' else None,
                    true_energy_range_keV=[float(xenon.true_edges[0]),float(xenon.true_edges[-1])],constraint_decision=None),
                cresst=cresst_rows,global_pvalue=None,all_constraints_satisfied=None)
            # At fixed shape, changing LZ acceptance rescales the common c^2 in ALL experiments.
            row['lz_acceptance_sensitivity']=[dict(acceptance=a,coupling_multiplier=math.sqrt(.5/a),external_count_multiplier=.5/a) for a in [.25,.5,.75]]
            results.append(row)
            write_json(out/'fixed_models.json',results)
            print(json.dumps(dict(mass=mass,delta=delta,lab=lab,pico=row['pico_CF3I']['status'],xenon=xstatus,
                max_cresst_count_ratio=max(c['predicted_to_upper_ratio'] for c in cresst_rows))),flush=True)
    write_json(out/'count_convergence.json',convergence,True)
    summary=dict(status='completed' if all(r['passed'] for r in convergence) else 'numerical_review_required',
        source_hash=sh,dataset_hash=dataset_hash,evaluator_version=VERSION,inference_tier='approximate_recast',
        fixed_parameter_points=len(CASES),halo_scenarios=3,evaluated_scenarios=len(results),
        independent_checks=len(checks),max_independent_rate_relative_error=max(r['relative_error'] or 0 for r in checks if r['kind']=='rate'),
        count_convergence_checks=len(convergence),failed_count_checks=sum(not r['passed'] for r in convergence),
        scan_fits=0,llm_calls=0,toys=0,global_pvalue=None,official_reproduction=False,
        all_constraints_satisfied=None,scientific_scope='Conditional fixed-model cross-check; real CRESST counts/acceptance with assumed energy resolution. PICO window audit. XENON coverage-aware partial likelihood.')
    write_json(out/'summary.json',summary,True)
    write_json(out/'artifact_hashes.json',{str(f.relative_to(out)):hashlib.sha256(f.read_bytes()).hexdigest() for f in out.rglob('*') if f.is_file()},True)
    print(json.dumps(summary,indent=2));return 0 if summary['status']=='completed' else 2


if __name__=='__main__':raise SystemExit(main())

"""Finite high-energy theory diagnostic; not a production backend or LZ fit.

Two fixed NR models, author nuclear densities, conditional static halos, and
NEST mean observables. No detector selection, event PDF, or cross-section fit.
O1 natural-Xe total is null because Xe124/126 densities are unavailable.
"""
from pathlib import Path
import argparse
import json
import math

import numpy as np
from scipy.integrate import simpson,quad

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.physics import (XE_A,XE_NUCLEAR_GEV,XE_ATOMIC_U,XE_MASS_FRACTIONS,
    C_KMS,C_CMS,DAY_SECONDS,GEV2_CM2,KEV_GEV,AMU_GEV,GEV_KG,HBARC_GEV_FM,eta,vmin)
from dm_discovery.nuclear_backend import amplitude_squared
from dm_discovery.schemas import Term,Halo,digest
from dm_discovery.search import source_fingerprint
from nuclear_density_reference import ORIGINAL,run_reference,sha,write_csv,write_json
from lz_nest_response import build_driver,execute

ROOT=Path(__file__).resolve().parents[1]
ENERGIES=np.unique(np.r_[np.arange(2.,302.,2.),5.4,74.7,225.,269.9])
SPINS={128:0.,129:.5,130:0.,131:1.5,132:0.,134:0.,136:0.}
MODELS=[dict(name='O1_endo_m1000_d300',op='O1',mass=1000.,delta=300.),
        dict(name='O4_elastic_m1000',op='O4',mass=1000.,delta=0.)]
HALOS=[Halo(vlab_kms=v) for v in [232.,250.,276.]]
TOL={'external_elastic_rate_relative':1e-4,'external_elastic_rate_absolute':1e-16,
     'event_vmin_NR_relative':5e-5,'integration_relative':.01,'nuclear_physical_accuracy':None}


def smooth_halo_eta(vmin_c):
    """Independent Galactic-frame angular integral of dmscatter's lowered MB.

    This is a separate reference convention, not the production sharp SHM eta.
    The inner angular integral of 1/|u-vlab| is analytic. Remaining radial
    quadrature includes all support breakpoints and the lowered-MB normalization.
    """
    unit=3.33564e-6;v0=220.*unit;ve=232.*unit;vesc=544.*unit;z=vesc/v0
    norm=math.erf(z)-2*z/math.sqrt(math.pi)*math.exp(-z*z)*(1+2*z*z/3)
    result=[]
    for threshold in np.atleast_1d(vmin_c):
        def integrand(u):
            lower=max(abs(u-ve),threshold);upper=u+ve
            if lower>=upper:return 0.
            return u*(math.exp(-(u/v0)**2)-math.exp(-z*z))*(upper-lower)
        points=sorted(set(x for x in [ve,abs(threshold-ve),threshold+ve] if 0<x<vesc))
        value,error=quad(integrand,0,vesc,points=points,epsabs=1e-23,epsrel=1e-10)
        result.append(2*math.pi*value/(norm*math.pi**1.5*v0**3*ve))
    return np.asarray(result)


def rates(energy,ma,atom_kg,A0,mass,delta,halo):
    if np.any(A0<0) or not np.isfinite(A0).all():
        raise ValueError('Unreliable nuclear response: do not clip or take absolute value')
    r=(halo.rho_GeV_cm3/mass*C_CMS*DAY_SECONDS*GEV2_CM2*KEV_GEV/atom_kg
       *ma/(2*np.pi)*A0*eta(vmin(energy,mass,ma,delta),halo))
    if np.any(r<0) or not np.isfinite(r).all(): raise ValueError('Numerical rate failure')
    return r


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    write_json(out/'protocol.json',dict(models=MODELS,couplings_GeV_minus2={'cp':1e-7,'cn':1e-7},
        energies_keV=ENERGIES.tolist(),halo_scenarios=[h.model_dump() for h in HALOS],tolerances=TOL,
        endothermic_model='constant off-diagonal O1, LO NR, nucleus remains in ground state',
        halo_status='conditional static scenarios; not LZ seasonal/exposure weighting',
        nuclear_inputs='GCN and JJ55 one-body author densities; not LZ modified DMFormFactor',
        missing_O1_isotopes=[124,126],O1_total_policy='null, partial isotope sum separately labelled without renormalizing',
        spin_zero_policy='ground-state J=0 elastic Sigma exact selection-rule zero',
        external_rate_check_halo='dmscatter lowered Maxwellian; independent Galactic-frame radial/angular integral',
        previous_failed_comparison='v2 used sharp SHM against lowered Maxwellian; up to 1.9 percent discrepancy retained',
        observed_signal_counts=None,experimental_efficiency=None,global_pvalue=None))
    binary=build_driver(out)
    means=execute(binary,[('NR_tuned',e,a,2.9,97.) for a in SPINS for e in ENERGIES],out,'nest_forward_means')
    mean_map={(int(r['A']),r['energy_keV']):r for r in means}
    ledger=[];rows=[];comparisons=[];spectra={};checks=[]
    event_idx=int(np.flatnonzero(ENERGIES==248.)[0])
    # All source functions are executed on exact q points; no interpolation of archived W.
    for A,spin in SPINS.items():
        ix=int(np.flatnonzero(XE_A==A)[0]);ma=float(XE_NUCLEAR_GEV[ix])
        atom_kg=float(XE_ATOMIC_U[ix]*AMU_GEV*GEV_KG);weight=float(XE_MASS_FRACTIONS[ix])
        q=np.sqrt(2*ma*ENERGIES*1e-6)
        b=math.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        # O1/O4 do not contain q/mN. Matching mnucleon here sets the NIST recoil
        # mass in the external program; it is not a change to physical nucleon mass.
        controls=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\nmnucleon {ma/A:.17e}\npnresponse 0\n'
        for nuclear in ['gcn','jj55']:
            density=ORIGINAL/'targets/Xe'/f'xe{A}{nuclear}.dres'
            table,meta=run_reference(out,f'Xe{A}_{nuclear}_W','export17',density,'ws',54,A-54,ENERGIES,controls)
            ledger.append(meta)
            W=table[:,1:].reshape(len(ENERGIES),8,2,2).transpose(0,1,3,2)[:,[0,5,4]]
            if spin==0 and np.any(W[:,[1,2]]!=0): raise ValueError('J=0 Sigma selection-rule violation')
            for model in MODELS:
                A0=np.asarray(amplitude_squared(W,q,spin,[Term(operator=model['op'],proton=1e-7,neutron=1e-7)]))
                for h in HALOS:
                    rate=rates(ENERGIES,ma,atom_kg,A0,model['mass'],model['delta'],h)
                    spectra[(A,nuclear,model['name'],h.vlab_kms)]=rate
                    for k,e in enumerate(ENERGIES):
                        mean=mean_map[A,float(e)]
                        rows.append(dict(A=A,nuclear_model=nuclear,model=model['name'],energy_keV=float(e),
                            q_GeV=float(q[k]),vmin_kms=float(vmin(e,model['mass'],ma,model['delta']))*C_KMS,
                            vlab_kms=h.vlab_kms,rate_per_kg_isotope_day_keV=float(rate[k]),
                            contribution_per_kg_natural_Xe_day_keV=float(weight*rate[k]),
                            N_photons=mean['photons'],N_electrons=mean['electrons'],
                            S1c_mean_phd=.110*mean['photons'],S2c_mean_phd=34.5*mean['electrons'],
                            detector_selection_applied=False))
                if spin and model['op']=='O4':
                    # Full independent dmscatter event-rate path at preselected points.
                    idx=np.array([0,9,18,50,event_idx,len(ENERGIES)-1]);es=ENERGIES[idx]
                    ctl=controls+'wimpmass 1000\ndmdens 0.3\nvescape 544\nvearth 232\nmaxwellv0 220\nntscale 1\nquadrelerr 1e-8\nweakmscale 1\ncoefnonrel 4 p 1e-7\ncoefnonrel 4 n 1e-7\n'
                    tab,meta=run_reference(out,f'Xe{A}_{nuclear}_O4_rate','export17',density,'er',54,A-54,es,ctl)
                    ledger.append(meta)
                    # Use external program's own documented unit conventions for
                    # this verification only. Main spectra above use SI conversions.
                    ext_eta=smooth_halo_eta(vmin(es,1000.,ma))
                    # Upstream initializes Nt before reading mnucleon; preserve
                    # that documented implementation convention in this check.
                    reference_formula=(7.3634e55*(.3/1000)/(5.0677e13)**3
                        *ma/(A*.938272)/(2*np.pi)*A0[idx]*ext_eta*1e-6)
                    for k,e in enumerate(es):
                        actual=float(tab[k,1]*1e-6);ref=float(reference_formula[k]);error=abs(actual-ref)
                        comparisons.append(dict(A=A,nuclear_model=nuclear,operator='O4',energy_keV=float(e),
                            external_rate_per_kg_day_keV=actual,formula_external_units=ref,
                            absolute_error=error,relative_error=error/abs(ref),
                            status='pass' if error<=TOL['external_elastic_rate_absolute']+TOL['external_elastic_rate_relative']*abs(ref) else 'fail'))
    sums=[];integrals=[]
    for nuclear in ['gcn','jj55']:
        for model in MODELS:
            for h in HALOS:
                total=sum(float(XE_MASS_FRACTIONS[np.flatnonzero(XE_A==a)[0]])*spectra[a,nuclear,model['name'],h.vlab_kms] for a in SPINS)
                complete=model['op']=='O4'
                for e,r in zip(ENERGIES,total):
                    sums.append(dict(nuclear_model=nuclear,model=model['name'],vlab_kms=h.vlab_kms,
                        energy_keV=float(e),known_isotope_sum_per_kg_day_keV=float(r),
                        natural_Xe_rate_per_kg_day_keV=float(r) if complete else None,
                        isotope_coverage_complete=complete))
                integral=float(simpson(total,x=ENERGIES))
                coarse_idx=np.unique(np.r_[np.arange(0,len(ENERGIES),2),len(ENERGIES)-1])
                coarse=float(simpson(total[coarse_idx],x=ENERGIES[coarse_idx]))
                err=abs(coarse-integral)/integral
                checks.append(dict(check='coarse_fine_integral_stability_not_error_bound',model=model['name'],
                    nuclear_model=nuclear,vlab_kms=h.vlab_kms,relative_difference=err,
                    status='pass' if err<=TOL['integration_relative'] else 'fail'))
                integrals.append(dict(model=model['name'],nuclear_model=nuclear,vlab_kms=h.vlab_kms,
                    window_keV=[2.,300.],known_isotope_recoils_per_kg_day=integral,
                    natural_Xe_recoils_per_kg_day=integral if complete else None,
                    detected_events=None,normalization_fitted=False))
    write_csv(out/'isotope_forward_grid.csv',rows);write_csv(out/'natural_Xe_coverage_grid.csv',sums)
    write_csv(out/'independent_O4_rate_check.csv',comparisons)
    write_json(out/'integrated_unselected_recoils.json',integrals);write_json(out/'integration_checks.json',checks)
    write_json(out/'external_call_ledger.json',ledger)
    write_csv(out/'event_energy_predictions.csv',[r for r in rows if r['energy_keV']==248.])
    s=dict(status='passed_numerical_checks' if all(r['status']=='pass' for r in comparisons+checks) else 'failed_numerical_checks',
        inference_tier='synthetic_test',analysis_representation='conditional_high_energy_theory_forward',
        analysis_id='LZ-fixed-O1-O4-forward',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        dataset_hash=digest({'ledger':ledger,'protocol_sha256':sha(out/'protocol.json'),'nest_binary':sha(binary)}),
        fixed_structures=2,nuclear_models=2,conditional_halos=3,external_dmscatter_calls=len(ledger),
        nest_executable_calls=1,nest_mean_requests=len(means),isotope_model_halo_energy_rows=len(rows),
        independent_O4_rate_points=len(comparisons),max_O4_rate_relative_error=max(r['relative_error'] for r in comparisons),
        O1_natural_Xe_complete=False,O4_ground_state_one_body_isotope_coverage_complete=True,
        high_q_nuclear_accuracy_certified=False,detector_acceptance_included=False,full_LZ_likelihood=False,
        fits=0,toys=0,llm_calls=0,global_pvalue=None,production_evaluator_changed=False)
    write_json(out/'summary.json',s);print(json.dumps(s,indent=2))
    if s['status']=='failed_numerical_checks':raise SystemExit(1)


if __name__=='__main__':main()

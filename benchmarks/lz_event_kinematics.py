"""LZ event-anchored kinematics, NOT an event likelihood or high-q rate backend.

Checks the existing NR kinematics against independent relativistic energy and
momentum conservation. Halo endpoints are explicit conditional scenarios.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math

import numpy as np
from scipy.optimize import brentq

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.physics import (C_KMS, XE_A, XE_NUCLEAR_GEV, vmin,
                                 recoil_endpoints, recoil_rate, PhysicsError)
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery.sm_portal import HiggsPortalSpec, compile_portal
from nuclear_density_reference import write_csv, write_json

ROOT = Path(__file__).resolve().parents[1]
TOLERANCES = {'vmin_exact_NR_relative':5e-5,'vmin_exact_NR_absolute_kms':1e-3,
              'endpoint_energy_balance_absolute_GeV':1e-14,
              'paper_kinematic_dash_mismatches':0}


def exact_vmin_kms(er_keV, m, ma, delta_keV):
    er, delta = er_keV*1e-6, delta_keV*1e-6
    q = math.sqrt(er*(er+2*ma))
    # Outgoing DM on shell, target initially at rest; enforce |cos(theta)|=1.
    # (m+delta)^2-m^2 is evaluated without subtracting large squared masses.
    def boundary(beta):
        gamma = 1/math.sqrt(1-beta*beta)
        p = gamma*m*beta
        cosine = (2*m*delta+delta*delta+2*er*(gamma*m+ma))/(2*p*q)
        return abs(cosine)-1
    return brentq(boundary,1e-12,.02,xtol=1e-16,rtol=1e-14)*C_KMS


def extract_metadata(sources, out):
    paragraphs = json.loads((sources/'lz_paper_v1_paragraphs.json').read_text())
    target = next(x for x in paragraphs if x['id']=='S0.SS0.SSS0.Px4.p5.1')
    # Fail if the retained source no longer has the values being bound below.
    for token in ['248','540.1','9268','21:22:39','16 June 2023']:
        assert token in target['text'], f'Paper event anchor not verified: {token}'
    sha = hashlib.sha256((sources/'lz_paper_v1.html').read_bytes()).hexdigest()
    facts = dict(source_url='https://arxiv.org/html/2609.02823v1',source_sha256=sha,
        source_paragraph=target['id'],role='published_single_event_metadata_not_complete_dataset',
        recoil_interpretation='elastic nuclear-recoil energy reconstruction',
        nominal_recoil_keV=248.,statistical_uncertainty_keV=23.,systematic_uncertainty_keV=23.,
        S1c_phd=540.1,S2c_phd=9268.,log10_S2c=math.log10(9268.),
        utc_time='2023-06-16T21:22:39Z',
        use_limits=['No Gaussian energy likelihood constructed from the two quoted uncertainties.',
                    'No inference of empty neighboring energy bins.',
                    'No conversion of published local significances into a likelihood.'])
    write_json(out/'event_anchor.json',facts)
    tables = {x['id']:x['rows'] for x in json.loads((sources/'paper_tables.json').read_text())}
    nr = tables['Ax1.T5.2']
    assert len(nr)==16 and [c['text'] for c in nr[-3:][0]]==['a','NA','0.0230']
    parameter_rows=[]
    for name, table_id in [('ER_yield','Ax1.T3.2'),('ER_fluctuations','Ax1.T4.2'),('NR','Ax1.T5.2')]:
        for cells in tables[table_id][1:]:
            text=[c['text'] for c in cells]
            parameter_rows.append(dict(model=name,parameter_and_units_verbatim=text[0],
                nest_default=text[1] if len(text)==3 else None,value_in_analysis=float(text[-1]),
                source_table=table_id,source_sha256=sha,
                implementation_status='extracted_parameter_not_executed_detector_model'))
    write_csv(out/'nest_published_parameters.csv',parameter_rows)
    return facts, tables


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--sources',default='data/lz_round6_sources_20260914_network')
    p.add_argument('--output',required=True)
    args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    write_json(out/'predeclared_tolerances.json',TOLERANCES)
    anchor,tables=extract_metadata(ROOT/args.sources,out)
    _, portal_nr, matching=compile_portal(HiggsPortalSpec())
    masses=[50.,portal_nr.mass_GeV,75.,100.,400.,1000.,4000.]
    deltas=[-300.,-100.,0.,100.,200.,300.,350.]
    energies=[225.,248.,271.] # sensitivity anchors only, never a confidence interval
    endpoints=[776.,794.,820.] # explicitly chosen lab-frame speed caps, not LZ time averaging
    comparisons=[];envelopes=[];checks=[]
    for A,ma in zip(XE_A,XE_NUCLEAR_GEV):
        for energy in energies:
            q=math.sqrt(2*ma*energy*1e-6)
            for cap in endpoints:
                mu_min=q/(2*cap/C_KMS)
                minimum=mu_min*ma/(ma-mu_min) if mu_min<ma else None
                envelopes.append(dict(A=int(A),energy_keV=energy,q_GeV=q,vmax_kms=cap,
                    minimum_elastic_mass_GeV=minimum,statement='conditional_kinematic_boundary_not_exclusion'))
            for m in masses:
                for delta in deltas:
                    actual=float(vmin(energy,m,ma,delta))*C_KMS
                    exact=exact_vmin_kms(energy,m,float(ma),delta)
                    error=abs(actual-exact)
                    status='pass' if error<=TOLERANCES['vmin_exact_NR_absolute_kms']+TOLERANCES['vmin_exact_NR_relative']*exact else 'fail'
                    comparisons.append(dict(A=int(A),energy_keV=energy,mass_GeV=m,delta_keV=delta,
                        nr_vmin_kms=actual,exact_vmin_kms=exact,absolute_error_kms=error,
                        relative_error=error/exact,kinematically_allowed_at_794=actual<=794.,status=status))
        for m in [100.,400.,1000.]:
            for delta in [-100.,0.,100.,300.,350.]:
                beta=794./C_KMS
                interval=recoil_endpoints(m,ma,beta,delta)
                if interval is None:
                    continue
                for energy in interval:
                    if energy==0:
                        continue
                    q=math.sqrt(2*ma*energy*1e-6)
                    # Direct NR energy balance at parallel/antiparallel limiting kinematics.
                    balance=q*q/(2*ma)+q*q/(2*m)+delta*1e-6
                    residual=abs(abs(balance)-beta*q)
                    checks.append(dict(A=int(A),mass_GeV=m,delta_keV=delta,energy_keV=energy,
                        residual_GeV=residual,status='pass' if residual<=TOLERANCES['endpoint_energy_balance_absolute_GeV'] else 'fail'))
    write_csv(out/'relativistic_kinematics_comparison.csv',comparisons)
    write_csv(out/'elastic_mass_envelope.csv',envelopes)
    write_csv(out/'endpoint_energy_conservation.csv',checks)
    # S8 data are a limited published metadata comparison, not fitted significance.
    rows=tables['Ax1.T8.2'];splittings=[float(x['text']) for x in rows[1]]
    official=[];interaction=None
    for row in rows[2:]:
        cells=[x['text'] for x in row]
        if len(cells)==10:
            interaction=cells.pop(0)
        assert len(cells)==9
        m=float(cells[0])
        for delta,value in zip(splittings,cells[1:]):
            # Include all nine isotope masses in a kinematic existence check only.
            lowest=min(float(vmin(248.,m,ma,delta))*C_KMS for ma in XE_NUCLEAR_GEV)
            allowed=lowest<=794.
            marked=value!='-'
            official.append(dict(interaction=interaction,mass_GeV=m,delta_keV=delta,
                published_local_sigma=None if not marked else float(value),paper_kinematically_allowed=marked,
                minimum_vmin_kms=lowest,conditional_vmax_kms=794.,calculated_allowed=allowed,
                status='pass' if marked==allowed else 'fail',
                scope='S8 dash pattern only; local sigma copied as metadata, never recalculated'))
    write_csv(out/'paper_S8_kinematic_flags.csv',official)
    # A rejected high-energy production rate must remain rejected.
    try:
        recoil_rate([248.],portal_nr)
        guard=dict(status='failed',detail='High-energy rate unexpectedly accepted')
    except PhysicsError as error:
        guard=dict(status='passed' if error.status=='outside_validity' else 'failed',
                   production_error_status=error.status,message=str(error))
    emax=[float(recoil_endpoints(portal_nr.mass_GeV,ma,776./C_KMS,0)[1]) for ma in XE_NUCLEAR_GEV]
    portal=dict(mass_GeV=portal_nr.mass_GeV,source_model_hash=matching['source_model_hash'],
        nr_hash=portal_nr.model_hash,default_halo_max_speed_kms=776.,
        maximum_elastic_recoil_over_xe_isotopes_keV=max(emax),
        supports_nominal_248_keV_elastic_recoil_under_default_halo=max(emax)>=248.,
        production_high_energy_guard=guard,
        scope='Default benchmark point only; not exclusion of all Higgs portal parameters')
    write_json(out/'portal_event_feasibility.json',portal)
    s=dict(status='passed' if all(r['status']=='pass' for r in comparisons+checks+official) and guard['status']=='passed' else 'failed',
        inference_tier='synthetic_test',analysis_representation='paper_anchored_kinematics_not_likelihood',
        analysis_id='LZ-248keV-kinematic-preflight',evaluator_version=EVALUATOR_VERSION,
        source_hash=source_fingerprint(ROOT),dataset_hash=digest(anchor),
        exact_NR_comparison_points=len(comparisons),max_vmin_absolute_error_kms=max(r['absolute_error_kms'] for r in comparisons),
        max_vmin_relative_error=max(r['relative_error'] for r in comparisons),
        energy_balance_points=len(checks),paper_flag_entries=len(official),
        paper_unique_mass_splitting_pairs=len(set((r['mass_GeV'],r['delta_keV']) for r in official)),
        extracted_NEST_parameters=33,new_fits=0,toys=0,llm_calls=0,global_pvalue=None,
        event_likelihood_reconstructed=False,full_LZ_halo_time_dependence_verified=False,
        production_high_energy_scope_expanded=False,portal=portal)
    write_json(out/'summary.json',s);print(json.dumps(s,indent=2))
    if s['status']!='passed':raise SystemExit(1)


if __name__=='__main__':main()

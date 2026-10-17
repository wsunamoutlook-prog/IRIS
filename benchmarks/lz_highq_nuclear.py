"""Finite LZ-energy nuclear-model diagnostic using an external reference only.

No detector convolution, halo weighting, event fit or production scope change.
Missing M responses remain null; spin-zero elastic Sigma responses are recorded
as selection-rule zeros, distinct from downloaded/computed density matrices.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math

import numpy as np

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.nuclear_backend import amplitude_squared
from dm_discovery.physics import XE_A, XE_NUCLEAR_GEV, XE_ATOM_FRACTIONS, HBARC_GEV_FM, helm_squared
from dm_discovery.schemas import Term, digest
from dm_discovery.search import source_fingerprint
from nuclear_density_reference import ORIGINAL, run_reference, write_csv, write_json

ROOT=Path(__file__).resolve().parents[1]
SPINS={124:0.,126:0.,128:0.,129:.5,130:0.,131:1.5,132:0.,134:0.,136:0.}
ENERGIES=np.array([1e-6,5.4,20.,38.,75.,100.,150.,200.,225.,248.,269.9,300.])


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    write_json(out/'protocol.json',dict(energies_keV=ENERGIES.tolist(),
        models=['gcn','jj55'],channels=['O1','O4','O6','O10','O11'],
        density_precision='author five-decimal inputs; internal dmepsilon=1e-5',
        classification='external_one_body_ground_state_elastic_nuclear_diagnostic',
        reference_model_agreement_tolerance=None,
        internal_checks={'near_zero_M_charge_relative':5e-5,'spin_zero_Sigma_absolute':0.},
        forbidden=['high-q production override','missing M isotope zero-fill','LZ event likelihood claim']))
    rows=[];ledger=[];coverage=[];checks=[];shape=[]
    for A,ma,fraction in zip(XE_A,XE_NUCLEAR_GEV,XE_ATOM_FRACTIONS):
        A=int(A);spin=SPINS[A]
        present=(ORIGINAL/'targets/Xe'/f'xe{A}gcn.dres').is_file()
        coverage.append(dict(A=A,nuclear_spin=spin,atom_fraction=float(fraction),
            M_status='computed_external_density' if present else 'missing_density',
            M_missing_value=None,
            Sigma_status='computed_external_density' if spin else 'exact_zero_by_elastic_J0_selection_rule',
            interpretation='Ground-state parity-conserving one-body elastic responses only; not target excitations'))
        if not present:
            continue
        q=np.sqrt(2*ma*ENERGIES*1e-6)
        dms_energies=q*q/(2*A*.938272*1e-6)
        b=math.sqrt(41.467/(45*A**(-1/3)-25*A**(-2/3)))
        for model in ['gcn','jj55']:
            control=f'femtometer {1/HBARC_GEV_FM:.17e}\nhoparameter {b:.17e}\npnresponse 0\nprintdensities 1\n'
            table,metadata=run_reference(out,f'Xe{A}_{model}_LZ_energy','export17',
                ORIGINAL/'targets/Xe'/f'xe{A}{model}.dres','ws',54,A-54,dms_energies,control)
            ledger.append(metadata)
            W=table[:,1:].reshape(len(ENERGIES),8,2,2).transpose(0,1,3,2)
            expected=(2*spin+1)*A*A/(16*math.pi)
            charge_error=abs(W[0,0,0,0]-expected)/expected
            checks.append(dict(target=A,model=model,check='near_zero_M',value=charge_error,
                status='pass' if charge_error<=5e-5 else 'fail'))
            if spin==0:
                residual=float(np.max(np.abs(W[:,[4,5]])))
                checks.append(dict(target=A,model=model,check='elastic_J0_Sigma_zero',value=residual,
                    status='pass' if residual==0 else 'fail'))
            for k,energy in enumerate(ENERGIES):
                shape.append(dict(A=A,model=model,energy_keV=float(energy),q_GeV=float(q[k]),
                    isoscalar_M_normalized_to_number_sum=float(W[k,0,0,0]/expected),
                    phenomenological_Helm_F2=float(helm_squared(q[k],A)),
                    status='shape_diagnostic_no_highq_accuracy_certification'))
                for op in ['O1','O4','O6','O10','O11']:
                    for label,cn in [('same_sign',1e-7),('opposite_sign',-1e-7),('proton_only',0.)]:
                        value=float(amplitude_squared(W[k,[0,5,4]],q[k],spin,
                            [Term(operator=op,proton=1e-7,neutron=cn)]))
                        rows.append(dict(A=A,model=model,energy_keV=float(energy),q_GeV=float(q[k]),
                            operator=op,coupling=label,cp_GeV_minus2=1e-7,cn_GeV_minus2=cn,
                            A0_GeV_minus4=value,numerical_status='nonnegative' if value>=0 else 'negative_unreliable',
                            physics_accuracy='unverified_highq_nuclear_model',precision_inference_eligible=False))
    write_csv(out/'isotope_coverage.csv',coverage)
    write_csv(out/'nuclear_response_grid.csv',rows)
    write_csv(out/'coherent_shape_comparison.csv',shape)
    write_json(out/'reference_call_ledger.json',ledger)
    write_json(out/'internal_checks.json',checks)
    event=[]
    for A in [128,129,130,131,132,134,136]:
        for op in ['O1','O4','O6','O10','O11']:
            selected=[r for r in rows if r['A']==A and r['operator']==op and r['energy_keV']==248. and r['coupling']=='same_sign']
            values={r['model']:r['A0_GeV_minus4'] for r in selected}
            denominator=values['gcn']
            event.append(dict(A=A,operator=op,energy_keV=248.,gcn_A0=denominator,jj55_A0=values['jj55'],
                jj55_over_gcn=values['jj55']/denominator if denominator else None,
                status='both_exact_zero_by_selection' if denominator==values['jj55']==0 else 'model_comparison_not_uncertainty_interval'))
    write_csv(out/'event_energy_model_comparison.csv',event)
    s=dict(status='completed_internal_checks_passed' if all(r['status']=='pass' for r in checks) else 'internal_check_failed',
        inference_tier='synthetic_test',analysis_representation='LZ_energy_nuclear_theory_diagnostic',
        analysis_id='LZ-high-q-external-reference',evaluator_version=EVALUATOR_VERSION,
        source_hash=source_fingerprint(ROOT),dataset_hash=digest({'ledger':ledger,'energies':ENERGIES.tolist()}),
        external_reference_executable_calls=len(ledger),direct_response_rows=sum(r['points'] for r in ledger),
        amplitude_combinations=len(rows),negative_amplitudes=sum(r['A0_GeV_minus4']<0 for r in rows),
        internal_checks=len(checks),M_missing_isotopes=[r['A'] for r in coverage if r['M_status']=='missing_density'],
        M_missing_atom_fraction=sum(r['atom_fraction'] for r in coverage if r['M_status']=='missing_density'),
        natural_xenon_M_complete=False,
        natural_xenon_elastic_one_body_Sigma_isotope_coverage='odd isotopes computed; J=0 isotopes exact selection-rule zero',
        response_uncertainty_certified=False,matched_to_LZ_modified_density=False,
        LZ_event_likelihood_reconstructed=False,production_rate_domain_changed=False,
        fits=0,toys=0,llm_calls=0,global_pvalue=None)
    write_json(out/'summary.json',s);print(json.dumps(s,indent=2))
    if s['status']!='completed_internal_checks_passed':raise SystemExit(1)


if __name__=='__main__':main()

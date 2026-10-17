"""Audit actual LZ prerequisites and check composition of existing NLL helpers.

The mathematical fixture has invented events on a unit interval and is explicitly
synthetic. It is never a substitute for science/prompt/delayed observations.
Exit 2 means real LZ analysis remains blocked, even if all math checks pass.
"""
from pathlib import Path
import argparse
import json
import math

import numpy as np
from scipy.special import gammaln

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.likelihoods import extended_pdf_nll,poisson_nll
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from nuclear_density_reference import sha,write_csv,write_json

ROOT=Path(__file__).resolve().parents[1]


def composition_check():
    # Completely specified disjoint unit-interval samples; each f_s=1, f_b=2x
    # integrates to one. The empty third sample must still contribute its yield.
    sample_x=[np.array([.2,.7]),np.array([.8]),np.array([])]
    mu_s=[.5,0.,0.];base_b=[3.,1.,2.]
    rows=[]
    for beta in [0.,.7,1.,1.4]:
        aux=.5*((beta-1.)/.2)**2
        actual=aux;direct=aux
        for x,s,b in zip(sample_x,mu_s,base_b):
            b=beta*b
            actual+=extended_pdf_nll(s,b,np.ones(len(x)),2*x)
            # Direct Eq.(3) product in logs, including Pois(N|mu_tot).
            # Drop the event-count factorial to match the library convention.
            if len(x) and (s+b==0 or np.any(s+b*2*x==0)):
                direct=math.inf
            elif math.isfinite(direct):
                direct+=poisson_nll(np.array([len(x)]),np.array([s+b]))-float(gammaln(len(x)+1))
                if len(x):direct-=float(np.log((s+b*2*x)/(s+b)).sum())
        both_inf=math.isinf(actual) and math.isinf(direct)
        error=0. if both_inf else abs(actual-direct)
        rows.append(dict(beta=beta,actual_nll=None if math.isinf(actual) else actual,
            direct_eq3_nll=None if math.isinf(direct) else direct,
            outcome='zero_intensity_incompatible_data' if both_inf else 'finite',
            absolute_error=error,absolute_tolerance=1e-12,status='pass' if error<=1e-12 else 'fail'))
    empty=float(extended_pdf_nll(0.,2.,np.array([]),np.array([])))
    if empty!=2.:raise AssertionError('Empty sample lost its expected yield')
    return rows


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    p.add_argument('--nest',default='benchmarks/lz_round9_nest_means_verified_20260914')
    p.add_argument('--forward',default='benchmarks/lz_round10_fixed_forward_verified_20260914')
    args=p.parse_args();out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    write_json(out/'protocol.json',dict(math_absolute_tolerance=1e-12,
        real_data_policy='Missing, metadata-only, or unvalidated inputs cannot pass.',
        mathematical_fixture='three synthetic disjoint samples; x in [0,1]; f_s=1, f_b=2x; one shared beta and auxiliary',
        requested_action='audit readiness; do not fit or manufacture LZ event arrays'))
    source=ROOT/'data/lz_round9_nest_20260914/manifest.json'
    nest_path=ROOT/args.nest/'summary.json';forward_path=ROOT/args.forward/'summary.json'
    nest=json.loads(nest_path.read_text());forward=json.loads(forward_path.read_text())
    fetch=json.loads(source.read_text())
    access=[r for r in fetch['records'] if 'hepdata' in r['url'] or 'lz.lbl' in r['url']]
    payload_acquired=any(r.get('role')=='validated_experimental_data' for r in access)
    def item(name,status,evidence,remaining):
        return dict(item=name,status=status,evidence=evidence,remaining=remaining)
    rows=[
        item('Published one-event coordinates and 33 parameters','metadata_available',
             'benchmarks/lz_round7_kinematics_20260914','Does not define the full selected dataset or detector PDF'),
        item('Official release payload','verified_payload' if payload_acquired else 'blocked_unacquired',
             str(source.relative_to(ROOT)),'Acquire the actual public data archive; current payloads are access responses'),
        item('All three exclusive event samples','blocked_unacquired',str(source.relative_to(ROOT)),
             'Full coordinates or complete bins and ROI/selection; sample totals do not establish event densities'),
        item('NR response calibration','validated' if nest['NR_calibration_validated'] else 'blocked_unvalidated',
             str(nest_path.relative_to(ROOT)),'Measured NR calibration or an official numerical signal-response benchmark with uncertainty'),
        item('Full S1/S2 response and sample acceptances','validated' if nest['full_detector_PDF'] else 'blocked_partial_means_only',
             str(nest_path.relative_to(ROOT)),'Stochastic response, maps/selection, efficiencies and reproducible calibration'),
        item('Component PDFs on the selected ROI','blocked_unacquired',str(source.relative_to(ROOT)),
             'Normalized signal and background PDFs per sample; neutron/MSSI/ER handling'),
        item('Shared nuisance transfer and auxiliary model','blocked_not_integrated_for_LZ',
             'src/dm_discovery/joint_likelihood.py; src/dm_discovery/likelihoods.py',
             'Actual tagging transfer functions, constraints/correlations; neutron rate is unconstrained in the paper'),
        item('Nuclear input agreement with LZ','blocked_unvalidated',str(forward_path.relative_to(ROOT)),
             'LZ modified density files; O1 Xe124/126 M responses; high-q physical validation'),
        item('Time-weighted halo and livetime','blocked_unacquired',str(forward_path.relative_to(ROOT)),
             'Run/livetime weighting and exact halo conventions; static scenarios are not the official exposure integral')]
    comparisons=composition_check()
    write_csv(out/'input_gates.csv',rows);write_csv(out/'three_sample_math_check.csv',comparisons)
    write_json(out/'access_evidence.json',access)
    s=dict(status='blocked_real_LZ_likelihood',mathematical_check='passed' if all(x['status']=='pass' for x in comparisons) else 'failed',
        inference_tier='synthetic_test',analysis_representation='likelihood_readiness_and_synthetic_mathematical_composition',
        analysis_id='LZ-three-sample-readiness',evaluator_version=EVALUATOR_VERSION,source_hash=source_fingerprint(ROOT),
        dataset_hash=digest({'audit':sha(source),'nest':sha(nest_path),'forward':sha(forward_path),'gates':rows}),
        three_sample_math_parameter_points=len(comparisons),mathematical_helper_already_existed=True,
        LZ_transfer_model_implemented=False,observed_LZ_events_fit=0,
        fixed_model_fit_executed=False,fits=0,toys=0,llm_calls=0,global_pvalue=None,
        blocked_items=[r['item'] for r in rows if r['status'].startswith('blocked')])
    write_json(out/'summary.json',s);print(json.dumps(s,indent=2))
    raise SystemExit(2 if s['mathematical_check']=='passed' else 1)


if __name__=='__main__':main()

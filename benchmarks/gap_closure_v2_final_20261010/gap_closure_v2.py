#!/usr/bin/env python3
"""Fixed, bounded verification of the v0.6 amplitude and public-data extensions."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint, snapshot_sources, utc
from dm_discovery.schemas import digest
from dm_discovery.amplitude_space import ElasticPoint, ContactSpec, ContactTerm, contact_matrix, regular_term, aa_f, chart
from dm_discovery.analytic_chart import analytic_f
from dm_discovery.amplitude_extensions import majorana_contact_matrix, ScalarBubbleExchange, VectorPole, TransitionPoint
from dm_discovery.certified_contacts import CertifiedContacts
from dm_discovery.partial_waves import tree_elastic_check
from dm_discovery.cross_scale import DwarfSED, DwarfJointSED, PhotonYields, VectorBenchmark, UnsupportedInput, PINNED

CERTS = {'dirac': 'd4e0aa318ce12de76b94cef872c01752a1d75e8f7a79ab4cb201c57a8f501ca2',
         'majorana': 'eda49147a40c62efb7621ee6f587377662a1b71cca5728c5c589d42a5f6efee3'}


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def csv_dump(path, rows):
    with path.open('w') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--output', required=True)
    args = p.parse_args(); out = Path(args.output).resolve()
    source = source_fingerprint(ROOT)
    gate = json.loads((ROOT/'logs/validation_summary.json').read_text())
    if gate['status'] != 'passed' or gate['source_hash'] != source:
        raise SystemExit('Run current-source validate before this benchmark')
    out.mkdir(parents=True, exist_ok=False)
    snapshot_sources(ROOT, out); shutil.copy2(__file__, out/Path(__file__).name)
    for file in ('pytest.log', 'pytest.xml', 'validation_summary.json'):
        shutil.copy2(ROOT/'logs'/file, out/file)
    tolerance = dict(contact_recomposition_relative=3e-10, contact_recomposition_absolute=3e-10,
                     analytic_chart_relative=3e-11, scalar_trace_relative=3e-13,
                     loop_cut_absolute=2e-12, reference_delta_TS_absolute=.05,
                     reference_delta_TS_relative=.03)
    dump(out/'predeclared_tolerances.json', tolerance)
    rows, certificates, chart_rows, waves = [], {}, [], []
    for nature, checksum in CERTS.items():
        path = ROOT/f'data/theory_certificates_v2/{nature}_d8.json'
        cert = CertifiedContacts(path, checksum); shutil.copy2(path, out/path.name)
        evaluator = contact_matrix if nature == 'dirac' else majorana_contact_matrix
        certificates[nature] = dict(sha256=checksum, ranks=cert.certificate['rank_through_dimension'],
                                   algebraic_recompositions_zero=cert.certificate['all_polynomial_recompositions_zero'])
        for m,n,p0,z in ((3.,2.,2.,.2), (1.,1.,.7,-.6), (50.,.939,.01,.9)):
            point = ElasticPoint(m_chi=m,m_target=n,momentum=p0,cos_theta=z)
            for idx,t in enumerate(cert.generators):
                spec = ContactSpec(reference_GeV=7,terms=(t,))
                a,b = evaluator(spec,point),evaluator(cert.reduce(spec,m,n),point)
                absolute = float(np.max(abs(a-b)))
                size = float(np.max(abs(a)))
                ratio = absolute/(tolerance['contact_recomposition_absolute']+tolerance['contact_recomposition_relative']*size)
                assert ratio <= 1
                rows.append(dict(nature=nature,index=idx,m_chi=m,m_N=n,p=p0,cos_theta=z,
                                 max_absolute_error=absolute,reference_scale=size,tolerance_ratio=ratio))
        if nature == 'dirac':
            for idx,t in zip(cert.indices,cert.basis()):
                spec=ContactSpec(reference_GeV=10,terms=(t,))
                for p0,z in ((2.,.2),(1.,-.8),(3.,.9)):
                    point=ElasticPoint(m_chi=3,m_target=2,momentum=p0,cos_theta=z)
                    result=analytic_f(contact_matrix(spec,point),point)
                    assert result['relative_error']<tolerance['analytic_chart_relative']
                    chart_rows.append(dict(index=idx,p=p0,cos_theta=z,error=result['relative_error'],condition=result['condition']))
                wave=tree_elastic_check(lambda k:contact_matrix(spec,k),3,2,[.05,2.],j_max=4,quadrature=16)
                assert wave['status']=='within_tested_tree_bound', (idx,wave)
                waves.append(dict(raw_index=idx,**wave))
    csv_dump(out/'all_contact_recompositions.csv',rows)
    csv_dump(out/'analytic_chart_points.csv',chart_rows)
    dump(out/'partial_wave_points.json',waves)

    loop=ScalarBubbleExchange(mediator_GeV=20,intermediate_GeV=2,kappa_GeV=1,g_chi=.2,g_target=.3)
    loop_rows=[]
    for z in (-20.,-1e-12,0.,1.,15.,16.,25.,100.):
        result=loop.cut_check(z)
        error=abs(result['twice_imaginary_self_energy']-result['phase_space_cut'])
        assert error<tolerance['loop_cut_absolute']
        loop_rows.append(dict(z_GeV2=z,error=error,**result))
    dump(out/'loop_cut.json',loop_rows)
    transitions=[]
    for ma,mb,w in ((3,4,8),(4,3,8),(3,4,6),(4,3,6)):
        point=TransitionPoint(m_chi=ma,m_chi_out=mb,m_target=2,sqrt_s=w,cos_theta=.3)
        a=regular_term(ContactTerm(left='S',right='S'),point)
        reference=((ma+mb)**2-point.t)*(16-point.t)
        error=abs(np.sum(abs(a)**2)/4/reference-1)
        assert error<tolerance['scalar_trace_relative']
        transitions.append(dict(point=point.model_dump(),t=point.t,relative_scalar_trace_error=error))
    dump(out/'transition_trace.json',transitions)

    data=ROOT/'data/cross_scale_v1_20261009';yields=PhotonYields(data);sed=DwarfSED(data)
    with tarfile.open(data/'dSphs.tar.gz') as tar:
        raw=tar.extractfile('dSphs/TS_profiles/Draco_noprior_bb.npy').read()
    reference=np.load(io.BytesIO(raw),allow_pickle=False)
    assert reference.shape==(40,60)
    scans=[];axis_summary={}
    # Compare the two inconsistent published axis descriptions. No TS array is used to fit the new model.
    for endpoint in (3,4):
        compared,failed,outside=0,0,0;ratios=[];errors=[]
        for row in (15,20,25,30,35,39):
            mass=np.logspace(0,endpoint,40)[row];svs=np.logspace(-28,-22,60)
            # Author reference convention is self-conjugate (8pi), unlike our Dirac model's 16pi.
            flux=10**sed.log10j/(8*np.pi*mass**2)*yields.dnde(mass,sed.energy_GeV,'b')/1000
            baseline=sed.log_likelihood(flux*svs[0])
            for col,sv in enumerate(svs):
                ref=float(reference[row,col]-reference[row,0]);pred=None;error=None;ratio=None
                try:
                    pred=2*(sed.log_likelihood(flux*sv)-baseline)
                    error=abs(pred-ref);ratio=error/(.05+.03*abs(ref))
                    compared+=1;failed+=ratio>1;ratios.append(ratio);errors.append(error)
                    status='within_declared_comparison_tolerance' if ratio<=1 else 'comparison_failed'
                except UnsupportedInput:
                    outside+=1;status='outside_SED_support_not_compared'
                scans.append(dict(mass_endpoint_power=endpoint,row=row,column=col,mass_GeV=mass,sigma_v=sv,
                                  reference_delta_TS=ref,predicted_delta_TS=pred,absolute_error=error,tolerance_ratio=ratio,status=status))
        axis_summary[f'1_to_1e{endpoint}_GeV']=dict(compared=compared,failed=int(failed),outside=outside,
                                                max_tolerance_ratio=max(ratios),max_absolute_delta_TS_error=max(errors))
    csv_dump(out/'fermi_reference_axis_audit.csv',scans)
    dump(out/'fermi_reference_axis_summary.json',dict(
        hypotheses=axis_summary,reference_sha256=hashlib.sha256(raw).hexdigest(),
        conclusion='1--10000 GeV notebook axis agrees; webpage 1--1000 does not. This is empirical axis identification, not author confirmation.',
        inference_tier='approximate_recast',used_for_model_likelihood=False,
        reference='figshare 24058650.v2 Draco_noprior_bb; PPPC release 6 with documented interpolation'))
    assert axis_summary['1_to_1e4_GeV']['failed']==0
    joint=DwarfJointSED(data,['Draco','Sculptor'],accept_conditional_independence=True)
    cards=[VectorBenchmark(m_chi_GeV=1000,mediator_GeV=3000,g_chi=.2,g_quark=.05),
           VectorBenchmark(m_chi_GeV=1000,mediator_GeV=6000,g_chi=.4,g_quark=.1)]
    joint_results=[dict(card=c.model_dump(),sigma_p_cm2=c.sigma_p_cm2(),
                        sigma_v_total=sum(c.sigma_v_by_flavour().values()),joint=joint.evaluate(c,yields)) for c in cards]
    dump(out/'conditional_two_dwarf_results.json',joint_results)
    summary=dict(status='passed_with_explicit_scope_limits',evaluator_version=EVALUATOR_VERSION,
                 source_hash=source,dataset_hash=digest(dict(public_inputs=PINNED,certificates=CERTS)),created_at_utc=utc(),
                 inference_tiers=dict(amplitude_checks='synthetic_test',released_SED='approximate_recast'),
                 certificates=certificates,contact_pointwise_comparisons=len(rows),
                 max_contact_absolute_error=max(r['max_absolute_error'] for r in rows),
                 max_contact_tolerance_ratio=max(r['tolerance_ratio'] for r in rows),
                 max_analytic_chart_relative_error=max(r['error'] for r in chart_rows),
                 partial_wave_tested_contact_directions=len(waves),partial_wave_tested_energies=[.05,2.],
                 full_S_matrix_certificate=False,fermi_reference_axis_audit=axis_summary,
                 joint_fixed_cards=2,joint_dwarf_profiles=4,llm_calls=0,calibration_toys=0,global_pvalue=None,
                 unresolved=['general one-loop triangle/box grammar','coupled-channel/full-energy unitarity',
                             'general inelastic contact quotient and NR/nuclear matching',
                             'CMS validated signal acceptance','full LZ likelihood','generic gauge-complete model compiler'])
    dump(out/'summary.json',summary)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()

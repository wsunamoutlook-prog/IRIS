"""Read-only post-fit physical, data-support and provenance review.

No new proposal, profile likelihood, discovery p value or response assumption.
Output must be a new directory. Figures compare each background scenario to its
own null; the candidate-bin diagnostic is not an event attribution probability.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse
import csv
import json
import numpy as np

from amplitude_lz_campaign import ROOT, sha, write, validate_current
from dm_discovery.amplitude_observables import DensityAmplitude
from dm_discovery.amplitude_space import ContactSpec, ContactTerm, contact_matrix
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.certified_contacts import CertifiedContacts
from dm_discovery.lz_experiment import load_observations, DEFAULT_ARCHIVE


def algebra(card, certificate):
    rows = []
    for kinetic in [.0005, .02, .1]:
        for angle in [-1., .17, 1.]:
            p = TransitionPoint(m_chi=card.mass_GeV,
                m_chi_out=card.mass_GeV+card.delta_keV*1e-6,
                m_target=.939, sqrt_s=card.mass_GeV+.939+kinetic, cos_theta=angle)
            matrix = card.matrix(p)
            assert np.isfinite(matrix).all()
            # Exact inverse momenta in the SAME canonical spin convention;
            # do not compare rotated CM states without the spin rotation.
            reverse = SimpleNamespace(m_chi=p.m_chi_out, m_chi_out=p.m_chi,
                m_target=p.m_target, t=p.t, vectors=lambda: p.vectors()[[2,3,0,1]])
            inverse_error = float(np.linalg.norm(card.matrix(reverse)-matrix.conj().T)/
                                  max(np.linalg.norm(matrix), 1e-300))
            if inverse_error > 1e-10:
                raise ArithmeticError('Inverse amplitude Hermiticity failed')
            item = dict(kinetic_GeV=kinetic, cos_theta=angle,
                        inverse_amplitude_relative_error=inverse_error)
            if card.form == 'polynomial':
                ref = card.q_reference_GeV
                a, b = card.polynomial
                spec = ContactSpec(reference_GeV=ref, terms=(
                    ContactTerm(left='S', right='S', h=card.reference_coupling*a*ref**2),
                    ContactTerm(left='S', right='S', t_power=1,
                                h=-card.reference_coupling*b*ref**2)))
                error = float(np.linalg.norm(contact_matrix(spec,p)-matrix)/
                              max(np.linalg.norm(matrix),1e-300))
                item['local_contact_expression_relative_error'] = error
                if error > 1e-10: raise ArithmeticError('Contact expression differs from F')
                # The existing quotient certificate is ELASTIC only.
                if card.delta_keV == 0:
                    reduced = certificate.reduce(spec, card.mass_GeV, p.m_target)
                    error = float(np.linalg.norm(contact_matrix(reduced,p)-matrix)/
                                  max(np.linalg.norm(matrix),1e-300))
                    item['elastic_certificate_relative_error'] = error
                    if error > 1e-10: raise ArithmeticError('Certified coordinate conversion failed')
            rows.append(item)
    loop_square = None
    if card.form == 'scalar_loop':
        # The production spectrum squares the retained amplitude. Isolate the
        # formally higher-order |M_1|^2 piece; do NOT call it a complete two-loop rate.
        q2 = np.linspace(0, .2, 201)
        values = [card.loop().coefficients(-float(q)) for q in q2]
        frac = [float(abs(v['one_loop'])**2/abs(v['total'])**2) for v in values]
        loop_square = dict(max_fraction=float(max(frac)), q2_interval_GeV2=[0,.2],
            meaning='retained |one-loop|^2 rate term beyond the stated perturbative accuracy')
    return dict(points=rows, loop_squared_remainder=loop_square,
        certificate_scope='existing elastic d<=8 quotient only; transition expression is checked directly')


def review(campaign, output):
    validation = validate_current()
    memory = json.loads((campaign/'memory.json').read_text())
    if len(memory['rounds']) != 3: raise ValueError('Finish all three bounded rounds first')
    contract = json.loads((campaign/'input_contract.json').read_text())
    if sha(Path(__file__).with_name('amplitude_lz_campaign.py')) != contract['script_sha256']:
        raise ValueError('Runner changed')
    for file, expected in contract['files'].items():
        if sha(ROOT/file) != expected: raise ValueError('Input changed: '+file)
    for file, expected in contract['response_products'].items():
        if sha(campaign/file) != expected: raise ValueError('Response changed: '+file)
    if validation['source_hash'] != memory['source_hash']: raise ValueError('Source changed')
    for n in (1,2,3):
        d = campaign/f'round_{n:02d}'
        proposal = json.loads((d/'proposals.json').read_text())
        if n > 1:
            assert proposal['parent_memory_sha256'] == sha(d/'memory_before.json')
            assert sha(d/'memory_before.json') == sha(campaign/f'round_{n-1:02d}'/'memory_after.json')
        assert memory['rounds'][n-1]['proposal_sha256'] == sha(d/'proposals.json')
    assert sha(campaign/'memory.json') == sha(campaign/'round_03/memory_after.json')
    output.mkdir(parents=True, exist_ok=False)
    write(output/'protocol.json', dict(algebra_tolerance=1e-10,
        inverse_kinematics='swap actual four-vectors and conjugate transpose the full spin matrix',
        fitted_perturbativity_threshold=.5, scalar_NR_norm='16*m_in*m_out*m_N^2*|F|^2',
        no_new_fits=True, no_new_pvalues=True, candidate_bin='existing observed (540.07916,3.966964)',
        candidate_bin_interpretation='same predefined 2D bin; signal occupancy is NOT a posterior event attribution'))
    cert = CertifiedContacts(ROOT/'data/theory_certificates_v2/dirac_d8.json',
        'd4e0aa318ce12de76b94cef872c01752a1d75e8f7a79ab4cb201c57a8f501ca2')
    data = load_observations(ROOT/DEFAULT_ARCHIVE)
    candidate = np.array([540.07916,3.966964])
    observations = np.asarray(data['samples']['science']['events'])
    assert np.any(np.all(np.isclose(observations,candidate,rtol=0,atol=1e-5),axis=1))
    details, rows = [], []
    for r in memory['candidates']:
        card = DensityAmplitude.model_validate(r['card'])
        d = campaign/f"round_{r['round']:02d}"/r['id']
        checks = algebra(card,cert)
        audit = json.loads((d/'amplitude_audit.json').read_text())
        scaled = []
        for case in r['cases']:
            if case['status'] != 'conditional_fit_completed': continue
            cd = d/case['response_case']
            grid = json.loads((cd/'common_parameter_grid.json').read_text())
            scale = max(x['amplitude_scale_squared'] for x in grid)**.5
            scope = audit['tree_check']
            key = 'max_abs_eigenvalue' if card.elementary else 'partial_wave_norm_upper_bound'
            maximum = max(x[key] for x in scope['points'])*scale*max(1.,abs(card.neutron_ratio))
            passed = maximum <= .5
            if card.elementary:
                passed = passed and scope['status'] == 'within_tested_tree_bound'
            if not passed: raise ArithmeticError('Fitted parameter perturbativity check unresolved/failed')
            scaled.append(dict(response=case['response_case'], max_over_evaluated_strength_grid=maximum,
                threshold=.5, passed_in_stated_domain=passed, all_channels_unitarity=False))
            with np.load(cd/'signal.npz') as z:
                i = np.searchsorted(z['x_edges'],candidate[0],side='right')-1
                j = np.searchsorted(z['y_edges'],candidate[1],side='right')-1
                probability = float(z['signal'][i,j])
            best = case['conditional_joint_grid_best']
            row = dict(id=r['id'], round=r['round'], form=card.form,
                delta_keV=card.delta_keV, response=case['response_case'],
                q0_uncalibrated=case['q0_uncalibrated'],
                best_selected_signal=case['lz_best_selected_signal'],
                candidate_bin_probability=probability,
                expected_signal_in_candidate_bin=probability*case['lz_best_selected_signal'],
                conditional_joint_best_signal=best['selected_LZ_signal'] if best else None,
                full_X1T_response_status=best['xenon']['status'] if best else None,
                X1T_omitted_nll_bound=best['xenon'].get('omitted_nll_absolute_bound') if best else None,
                fermi_delta_nll=best['fermi']['delta_nll_vs_null'] if best and best['fermi'] else None,
                inference_tier='approximate_recast', global_pvalue=None)
            rows.append(row)
        details.append(dict(id=r['id'], algebra=checks, scaled_perturbativity=scaled))
    fits = []
    for p in campaign.glob('round_*/*/*/*/attempt_*.json'):
        f = json.loads(p.read_text())
        fits.append(f)
    forward = [json.loads(p.read_text()) for p in campaign.glob('round_*/*/*/forward_checks.json')]
    outside = [json.loads(p.read_text()) for p in campaign.glob('round_*/*/xenon_reference_prediction.json')]
    # Count distinct forms at multiple granularities; these are NOT a basis rank.
    grammar_forms = {r['card']['form'] for r in memory['candidates']}
    spin_tensors = {'VV' if r['card']['form']=='vector_quark' else 'SS' for r in memory['candidates']}
    scout_calls = 0
    scout_link = campaign/'scout_reference.json'
    if scout_link.exists():
        link = json.loads(scout_link.read_text())
        if sha(ROOT/link['summary_path']) != link['summary_sha256']:
            raise ValueError('Scout summary changed')
        scout_calls = json.loads((ROOT/link['summary_path']).read_text())['objective_evaluations']
    summary = dict(status='passed_with_scope_limits', rounds=3,
        candidate_parameter_cards=len(memory['candidates']), F_form_labels=sorted(grammar_forms),
        distinct_spin_tensors=sorted(spin_tensors), certified_elastic_contact_dimensions={str(d):len(cert.basis(d)) for d in [6,7,8]},
        completed_response_case_fits=len(rows), profile_attempts=len(fits),
        converged_attempts=sum(bool(f['converged']) for f in fits),
        rejected_attempts=sum(not f['converged'] for f in fits),
        optimizer_objective_calls=sum(f['optimizer_evaluations'] for f in fits),
        spectral_forward_template_calls=2*len(forward),
        xenon_forward_calls=2*len(outside),
        scout_spectral_objective_calls=scout_calls,
        call_count_scope='forward spectra and optimizer objectives are separate counters; no retroactive count of inner isotope/spin/eta calls',
        provider_API_calls=0, proposal_author='assistant in this conversation', toys=0,
        max_energy_shape_L1=max(x['shape_L1'] for x in forward),
        max_energy_count_relative_error=max(x['count_relative_error'] for x in forward),
        max_X1T_quadrature_relative_L1=max(x['quadrature_relative_L1'] for x in outside),
        max_inverse_matrix_relative_error=max(p['inverse_amplitude_relative_error'] for d in details for p in d['algebra']['points']),
        source_hash=memory['source_hash'], dataset_hash=memory['dataset_hash'],
        validation=validation, global_pvalue=None, local_pvalue=None,
        inference_tier='approximate_recast', official_reproduction=False)
    write(output/'summary.json',summary);write(output/'algebra_and_fitted_checks.json',details)
    write(output/'candidate_comparison.json',rows)
    with (output/'candidate_comparison.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    # Size of ONE known subleading free-nucleon scalar trace correction. This
    # is not an error budget for nuclear many-body matching or the detector.
    nr = []
    for energy in [5,70,150,248,350,500]:
        q2 = 2*(131*.9315)*energy*1e-6
        ratio=(1+q2/(4*1000.**2))*(1+q2/(4*.939**2))
        nr.append(dict(recoil_keV=energy, Xe131_q_GeV=float(np.sqrt(q2)),
                       free_nucleon_scalar_trace_relative_correction=ratio-1))
    write(output/'NR_approximation_diagnostic.json',dict(rows=nr,
        scope='elastic free-nucleon trace at the same q; not a complete nuclear correction'))
    figure(rows,output/'conditional_results.png')
    write(output/'artifact_manifest.json',{str(p.relative_to(output)):sha(p) for p in output.rglob('*') if p.is_file()})
    print(json.dumps(summary,indent=2))


def figure(rows,path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    ids = list(dict.fromkeys(x['id'] for x in rows))
    labels = [x.replace('r1_','1: ').replace('r2_','2: ').replace('r3_','3: ').replace('_',' ') for x in ids]
    fig,axes=plt.subplots(1,2,figsize=(14,7.5),sharey=True,layout='constrained')
    colors=['#186d94','#ca6d2d']
    for j,case in enumerate(['moment_baseline','latent_both']):
        subset={x['id']:x for x in rows if x['response']==case}
        yy=np.arange(len(ids))+(j-.5)*.18
        axes[0].plot([subset[i]['q0_uncalibrated'] for i in ids], yy,'o',color=colors[j],label=case.replace('_',' '))
        axes[1].plot([subset[i]['candidate_bin_probability'] for i in ids],yy,'o',color=colors[j])
    axes[0].set_yticks(np.arange(len(ids)),labels);axes[0].invert_yaxis()
    axes[0].set_xlabel(r'$2(\mathrm{NLL}_{0}-\mathrm{NLL}_{\rm best})$ (uncalibrated)')
    axes[1].set_xscale('log');axes[1].set_xlabel('Fraction of selected signal in the candidate bin')
    axes[0].set_title('Conditional fit improvement within each scenario')
    axes[1].set_title('Where the predicted signal actually goes')
    axes[0].legend(loc='lower right',fontsize=9)
    for a in axes:a.grid(axis='x',alpha=.22);a.spines[['top','right']].set_visible(False)
    fig.suptitle('Amplitude-first bounded campaign | real events, approximate responses',fontsize=14)
    fig.savefig(path,dpi=170);plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--campaign',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();review(ROOT/a.campaign,ROOT/a.output)

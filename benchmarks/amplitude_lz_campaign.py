"""Bounded, resumable in-session amplitude-first proposal/feedback campaign.

No paid API, discovery significance, arbitrary expression evaluation or hidden
Lagrangian compiler. Proposal files are authored after inspecting prior memory.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import time
import numpy as np

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_observables import (DensityAmplitude, recoil_rate,
    xenon_prediction, xenon_score, VERSION)
from dm_discovery.amplitude_space import ElasticPoint, chart
from dm_discovery.amplitude_extensions import TransitionPoint
from dm_discovery.partial_waves import tree_elastic_check
from dm_discovery.lz_2d_approx import (MomentResponse, apply_anchor_efficiency,
    make_spec, normalize_template, anchor_efficiency)
from dm_discovery.lz_response_latent import LatentResponse
from dm_discovery.lz_experiment import load_observations, DEFAULT_ARCHIVE
from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood
from dm_discovery.external_o1 import quadrature, nuclei
from dm_discovery.cross_scale import (DwarfJointSED, PhotonYields, VectorBenchmark,
    PINNED, cms_readiness)
from dm_discovery.xenon_likelihood import Xenon1TLikelihood
from dm_discovery.search import source_fingerprint, snapshot_sources
from dm_discovery.schemas import digest

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT/'benchmarks/lz_response_refinement_20261010'
BEFORE = ROOT/'benchmarks/amplitude_campaign_before_20261011'
PROTOCOL = dict(
    task='amplitude-first -> supported density matching -> conditional LZ 2D -> external predictions -> feedback',
    inference_tier='approximate_recast', proposal_source='assistant_in_current_conversation',
    max_candidates=12, max_rounds=3, provider_calls=0, api_budget_usd=0, statistical_toys=0,
    response_cases=['moment_baseline', 'latent_both'],
    signal_yield_grid=[0., .25, 1., 4.], signal_yield_upper=100.,
    full_response_X1T_nll_tolerance=.01, energy_quadrature_L1_tolerance=.003,
    kernel_interpolation_L1_tolerance=.015, kkt_tolerance=5e-5,
    fit_attempts=3, fit_evaluation_budget=1800, max_iterations=600,
    background='same existing 42-parameter joint science/prompt/delayed nuisance construction',
    comparison='same observations and response scenario; report two scenarios separately',
    joint_grid='LZ + X1T released-table component, explicitly ignoring reported unknown response; not a complete joint likelihood',
    high_energy='Draco+Sculptor only for a declared common elementary vector/quark card; J auxiliaries once',
    mu1='one EXPECTED selected LZ science signal: a diagnostic hypothesis, not a measured count',
    local_pvalue=None, global_pvalue=None, official_reproduction=False,
)


def write(path, value):
    def default(x):
        if isinstance(x, np.ndarray): return x.tolist()
        if isinstance(x, np.generic): return x.item()
        raise TypeError(type(x).__name__)
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False, default=default)+'\n')


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_current():
    v = json.loads((ROOT/'logs/validation_summary.json').read_text())
    if v['status'] != 'passed' or v['source_hash'] != source_fingerprint(ROOT):
        raise ValueError('Run full validate for the current source before this campaign')
    return v


def prepare(out):
    validation = validate_current()
    out.mkdir(parents=True, exist_ok=False)
    write(out/'protocol.json', PROTOCOL | dict(source_hash=source_fingerprint(ROOT), evaluator_version=EVALUATOR_VERSION))
    snapshot_sources(ROOT, out)
    shutil.copy2(__file__, out/Path(__file__).name)
    shutil.copy2(ROOT/'AMPLITUDE_FIRST_EXECUTION_GOALS_20261011.md', out/'goals.md')
    # Reuse exported response integrals ONLY if their generating implementation
    # is unchanged. The new campaign's caches/results get a new full source ID.
    previous = json.loads((BEFORE/'source_snapshot_manifest.json').read_text())['files']
    dependencies = ['lz_2d_approx.py', 'lz_response_latent.py', 'physics.py', 'lz_recast.py']
    for name in dependencies:
        relative = 'src/dm_discovery/'+name
        if sha(ROOT/relative) != previous[relative]:
            raise ValueError('Historical response dependency changed: '+relative)
    data = load_observations(ROOT/DEFAULT_ARCHIVE)
    Xenon1TLikelihood(ROOT)  # pinned real response and likelihood, not projection
    inputs = [ROOT/DEFAULT_ARCHIVE, ROOT/'configs/lz_count_prefit_inputs.json',
              ROOT/'benchmarks/lz_latent_response_v1_20261010/latents.csv',
              ROOT/'benchmarks/lz_2d_response_v1_20261010/moments.csv',
              HISTORY/'kernel_NR_9.npz']
    response_checks = []
    for name in PROTOCOL['response_cases']:
        inputs += [HISTORY/name/'templates.npz', HISTORY/name/'summary.json']
        with np.load(HISTORY/name/'templates.npz') as z:
            t = {key: z[key] for key in z.files}
        e, x, y = t['nr_energy'], t['x_edges'], t['y_edges']
        if name == 'moment_baseline':
            response = MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
            log_kernel = response.kernel('NR', e, x, y, order=24, logarithmic=True)
        else:
            response = LatentResponse(ROOT/'benchmarks/lz_latent_response_v1_20261010', panel_width=.5)
            with np.load(HISTORY/'kernel_NR_9.npz') as z:
                if z['response_hash'].item() != response.sha256 or not np.array_equal(z['energy'], e):
                    raise ValueError('Exported latent kernel identity mismatch')
                if not np.array_equal(z['x_edges'], x) or not np.array_equal(z['y_edges'], y):
                    raise ValueError('Exported response binning differs')
                log_kernel = z['log_kernel']
        kernel, _ = apply_anchor_efficiency(log_kernel, e, logarithmic=True)
        # New midpoint checks directly integrate the response; linear interpolation
        # is used only between already declared response energy nodes.
        mid = np.array([100.5, 180.5, 220.5, 248.5, 269.5, 300.5])
        exact, _ = apply_anchor_efficiency(response.kernel('NR', mid, x, y, order=24,
                                                           logarithmic=True), mid, logarithmic=True)
        interp = interpolate_kernel(e, kernel, mid)
        errors = np.abs(exact-interp).sum((1, 2))/exact.sum((1, 2))
        response_checks.append(dict(case=name, midpoint_energy_keV=mid,
                                    kernel_relative_L1=errors, passed=bool(np.all(errors<=.015))))
        if not response_checks[-1]['passed']:
            write(out/'response_checks.json', response_checks)
            raise ArithmeticError('Kernel energy interpolation failed before fit')
        s = json.loads((HISTORY/name/'summary.json').read_text())
        t.update(scenario='nominal', settings={}, efficiency_model='published_anchors', high_efficiency_width=10.,
                 response_hash=response.sha256, response_assumptions=getattr(response, 'assumptions', ()),
                 selected_signal_at_lambda_0p01=s['selected_signal_at_c1s_vH2_0p1'])
        reference_card=DensityAmplitude(form='polynomial',delta_keV=300,
                                       coefficient_GeV_minus2=.1/246.**2)
        reference=signal_template(reference_card,t|dict(kernel=kernel),1.)
        shape_error=float(abs(reference['signal']-t['signal']).sum())
        count_error=abs(reference['reference_selected_count']/t['selected_signal_at_lambda_0p01']-1)
        response_checks[-1].update(historical_forward_shape_L1=shape_error,
                                   historical_forward_count_relative_error=count_error)
        if max(shape_error,count_error)>1e-10:
            raise ArithmeticError('Amplitude bridge failed the prior fixed-O1 full-forward reference')
        arrays = {k: v for k, v in t.items() if isinstance(v, np.ndarray)}
        np.savez_compressed(out/(name+'.npz'), **arrays, kernel=kernel)
        write(out/(name+'.json'), {k: v for k, v in t.items() if not isinstance(v, np.ndarray)})
    write(out/'response_checks.json', response_checks)
    for name in PINNED: inputs.append(ROOT/'data/cross_scale_v1_20261009'/name)
    contract = dict(files={str(p.relative_to(ROOT)): sha(p) for p in inputs},
                    response_dependencies={name: previous['src/dm_discovery/'+name] for name in dependencies},
                    dataset_hash=data['archive_sha256'], script_sha256=sha(__file__),
                    response_products={p.name: sha(p) for p in out.glob('*.npz')})
    write(out/'input_contract.json', contract)
    write(out/'memory.json', dict(rounds=[], candidates=[], source_hash=source_fingerprint(ROOT),
                                dataset_hash=data['archive_sha256'], provider_calls=0, global_pvalue=None))
    write(out/'preparation.json', dict(status='ready_for_bounded_rounds', validation=validation,
        dataset_hash=data['archive_sha256'], evaluator_version=EVALUATOR_VERSION,
        inference_tier='approximate_recast', response_checks=response_checks,
        warning='All detector/background products remain explicit surrogates; official reproduction has not passed.'))
    print(json.dumps(dict(status='prepared', output=str(out))), flush=True)


def interpolate_kernel(energy, kernel, points):
    if min(points)<energy[0] or max(points)>energy[-1]:
        raise ValueError('No response extrapolation')
    indices = np.searchsorted(energy, points, side='right')-1
    indices = np.minimum(indices, len(energy)-2)
    weight = (points-energy[indices])/(energy[indices+1]-energy[indices])
    return kernel[indices]*(1-weight[:,None,None])+kernel[indices+1]*weight[:,None,None]


def load_prepared(out, name):
    d = json.loads((out/(name+'.json')).read_text())
    with np.load(out/(name+'.npz')) as z: d.update({k:z[k] for k in z.files})
    return d


def signal_template(card, base, step):
    energy = np.arange(1., 700.+step/2, step)
    kernel = interpolate_kernel(base['nr_energy'], base['kernel'], energy)
    weights = np.full(len(energy), step); weights[[0,-1]] *= .5
    rates = recoil_rate(card, energy)
    raw = np.einsum('e,eij->ij', weights*rates, kernel)*(220*4710)
    total = float(raw.sum())
    if total<=0: raise ArithmeticError('No resolved selected signal; cannot fabricate a normalized template')
    t = {k:v for k,v in base.items() if k!='kernel'}
    t.update(signal=raw/total, reference_selected_count=total, response_hash=base['response_hash'])
    t['extrapolated_above330_fraction'] = float(np.dot(weights*rates*(energy>330), kernel.sum((1,2)))*(220*4710)/total)
    # Bounds outside the tabulated response use only the explicitly assumed
    # monotonic anchor efficiency, not an assertion about the real experiment.
    e, w = quadrature('Xe', card.mass_GeV, card.delta_keV, card.halo, 32, extra=[1,700])
    r = recoil_rate(card,e); mask=(e<1)|(e>700)
    eps = np.where(e<1, anchor_efficiency([1.])[0], anchor_efficiency([700.])[0])
    t['omitted_count_bound_at_reference'] = float(np.dot(w[mask]*r[mask],eps[mask])*(220*4710))
    return t


def amplitude_audit(card):
    mn=.939
    if card.delta_keV:
        point = TransitionPoint(m_chi=card.mass_GeV, m_chi_out=card.mass_GeV+card.delta_keV*1e-6,
                                m_target=mn, sqrt_s=card.mass_GeV+mn+.02, cos_theta=.21)
    else: point=ElasticPoint(m_chi=card.mass_GeV,m_target=mn,momentum=.1,cos_theta=.21)
    matrix=card.matrix(point); f=card.f_vector(point)
    trace_error=None
    if not card.elementary:
        mb=getattr(point,'m_chi_out',point.m_chi)
        exact=card.f(point.t)**2*((point.m_chi+mb)**2-point.t)*(4*mn**2-point.t)
        trace_error=float(abs(np.sum(abs(matrix)**2)/4-exact)/max(abs(exact),1e-300))
        if trace_error>1e-10: raise ArithmeticError('Independent Lorentz trace disagrees')
    reconstruction=None
    if f['F'] is not None:
        reconstruction=float(np.linalg.norm(chart(point)@f['F']-matrix.ravel())/np.linalg.norm(matrix))
        if reconstruction>1e-8: raise ArithmeticError('Full-spin F reconstruction failed')
    # Conservative partial-wave norm envelope for scalar currents. For every J,
    # |d^J_mm'|<=1 and ||a_J|| <= sqrt(beta_i beta_f)/(16pi)*sup||M||_F.
    # It is finite-energy, fixed external-channel perturbativity only.
    envelopes=[]
    if not card.elementary:
        for kinetic in [.001,.01,.1]:
            w=card.mass_GeV+mn+kinetic; mb=card.mass_GeV+card.delta_keV*1e-6
            k=TransitionPoint(m_chi=card.mass_GeV,m_chi_out=mb,m_target=mn,sqrt_s=w,cos_theta=-1)
            qmax2=-k.t
            fmax=(max(abs(card.f(0)),abs(card.f(-qmax2))) if card.form=='polynomial'
                  else card.coefficient_GeV_minus2*(1.1 if card.form=='scalar_loop' else 1))
            bound=np.sqrt(4*k.momentum*k.momentum_out/w**2)/(16*np.pi)*2*fmax*np.sqrt(
                ((card.mass_GeV+mb)**2+qmax2)*(4*mn**2+qmax2))
            envelopes.append(dict(sqrt_s_GeV=w, partial_wave_norm_upper_bound=float(bound)))
        tree=dict(status='finite_energy_scalar_norm_envelope', points=envelopes,
                  all_channels_unitarity=False, includes_declared_inverse_transition=True)
    else:
        tree=tree_elastic_check(lambda p:card.matrix(p),card.mass_GeV,mn,[.01,.1],j_max=3,quadrature=24)
    cuts=[]
    if card.form=='scalar_loop':
        for t in [0,3*card.intermediate_GeV**2,5*card.intermediate_GeV**2]:
            row=card.loop().cut_check(t)
            if abs(row['twice_imaginary_self_energy']-row['phase_space_cut'])>1e-12:
                raise ArithmeticError('Loop discontinuity check failed')
            cuts.append(dict(t_GeV2=t,**row))
    return dict(metadata=card.metadata(), independent_trace_relative_error=trace_error,
                coordinate_status=f['status'], reconstruction_relative_error=reconstruction,
                regular_matrix_finite=bool(np.isfinite(matrix).all()), tree_check=tree, loop_cuts=cuts,
                scope='Finite-channel algebra/perturbativity checks, not an arbitrary UV/unitarity certificate')


def fitted_elementary(card, amplitude_scale_squared):
    if not card.elementary: return None
    d=card.elementary.model_dump();d['g_chi']*=np.sqrt(amplitude_scale_squared)
    return VectorBenchmark.model_validate(d)


def profile(spec, fixed, directory, warm=None):
    allfits=[];initial=warm
    for attempt in range(PROTOCOL['fit_attempts']):
        d=spec.model_dump(mode='python')
        if initial:
            for p in d['parameters']:p['initial']=min(p['upper'],max(p['lower'],initial[p['name']]))
        e=ExperimentLikelihood(ExperimentSpec.model_validate(d))
        f=e.profile(fixed,max_evaluations=PROTOCOL['fit_evaluation_budget'],
                    max_iterations=PROTOCOL['max_iterations'],gradient_tolerance=PROTOCOL['kkt_tolerance'])
        allfits.append(f);write(directory/f'attempt_{attempt+1}.json',f)
        if f['converged']: return f,allfits
        if f.get('evaluation'):initial=f['evaluation']['parameter_values']
    raise ArithmeticError(f"Profile failed after bounded polish: {f['status']}, KKT={f.get('kkt_residual')}")


def run_case(card,case,base,data,bg,xenon,external,joint_dwarfs,yields,directory):
    directory.mkdir()
    coarse=signal_template(card,base,1.);fine=signal_template(card,base,.5)
    shape_error=float(abs(coarse['signal']-fine['signal']).sum())
    count_error=abs(coarse['reference_selected_count']/fine['reference_selected_count']-1)
    if max(shape_error,count_error)>.003:
        raise ArithmeticError('Energy integration failed before profiling')
    t=fine;sref=t['reference_selected_count']
    spec=make_spec(data,t,bg);d=spec.model_dump(mode='python')
    max_mu=100.
    if card.elementary:
        max_mu=min(max_mu,sref/card.elementary.g_chi**2)
    else: max_mu=min(max_mu,sref*(1e-3/card.coefficient_GeV_minus2)**2)
    for p in d['parameters']:
        if p['name']=='signal_strength':p.update(upper=max_mu,initial=min(1.,max_mu/2))
    d['assumptions']+=('Amplitude card '+card.identity+'; leading density-response bridge '+VERSION,)
    spec=ExperimentSpec.model_validate(d);write(directory/'likelihood_spec.json',spec.model_dump(mode='json'))
    write(directory/'forward_checks.json',dict(shape_L1=shape_error,count_relative_error=count_error,
        reference_selected_count=sref,extrapolated_above330_fraction=t['extrapolated_above330_fraction'],
        omitted_count_bound_at_reference=t['omitted_count_bound_at_reference'],amplitude_hash=card.identity))
    np.savez_compressed(directory/'signal.npz',signal=t['signal'],x_edges=t['x_edges'],y_edges=t['y_edges'])
    records=[];paths=[]
    for name,fixed in [('null',{'signal_strength':0.}),('free',{})]:
        path=directory/name;path.mkdir()
        warm=records[-1]['evaluation']['parameter_values'] if records else None
        f,attempts=profile(spec,fixed,path,warm);records.append(f);paths+=attempts
    null,best=records
    if best['evaluation']['nll']>null['evaluation']['nll']+1e-6:
        raise ArithmeticError('Free fit worse than a feasible null fit')
    if null['evaluation']['nll']<best['evaluation']['nll']:best=null
    selected=best['evaluation']['parameter_values']['signal_strength']
    scan={0.:null,float(selected):best}
    for mu in PROTOCOL['signal_yield_grid'][1:]:
        if mu>max_mu or mu in scan:continue
        path=directory/f'fixed_mu_{mu:g}';path.mkdir()
        f,attempts=profile(spec,{'signal_strength':mu},path,best['evaluation']['parameter_values'])
        scan[mu]=f;paths+=attempts
    grid=[]
    for mu,fit in sorted(scan.items()):
        scale=mu/sref;xs=xenon_score(external,xenon,scale)
        gamma=None;physical_status='within_declared_card_domain'
        if card.elementary:
            try:gamma=joint_dwarfs.evaluate(fitted_elementary(card,scale),yields)
            except ValueError as exc:physical_status='elementary_or_SED_domain_unsupported: '+str(exc)
        additive=xs.get('nll')
        gamma_nll=gamma['delta_nll_vs_null'] if gamma else 0.
        joint_nll=fit['evaluation']['nll']+additive+gamma_nll if additive is not None and physical_status=='within_declared_card_domain' else None
        grid.append(dict(selected_LZ_signal=mu,amplitude_scale_squared=scale,
            nucleon_reference_coefficient=card.reference_coupling*np.sqrt(scale),
            lz_nll=fit['evaluation']['nll'],xenon=xs,fermi=gamma,physical_status=physical_status,
            conditional_table_support_joint_nll=joint_nll,
            bounded_response_joint_nll=joint_nll if xs.get('full_response_nll') is not None else None,
            lz_missing_selected_count_bound=scale*t['omitted_count_bound_at_reference'],global_pvalue=None))
    write(directory/'common_parameter_grid.json',grid)
    valid=[r for r in grid if r['conditional_table_support_joint_nll'] is not None]
    conditional=min(valid,key=lambda r:r['conditional_table_support_joint_nll']) if valid else None
    summary=dict(status='conditional_fit_completed',response_case=case,amplitude_hash=card.identity,
        data_hash=ExperimentLikelihood(spec).dataset_hash,likelihood_hash=ExperimentLikelihood(spec).likelihood_hash,
        lz_best_nll=best['evaluation']['nll'],lz_null_nll=null['evaluation']['nll'],
        q0_uncalibrated=2*(null['evaluation']['nll']-best['evaluation']['nll']),lz_best_selected_signal=selected,
        reference_selected_count=sref,conditional_joint_grid_best=conditional,
        joint_fit_kind='finite common-strength grid with profiled LZ nuisances; not a continuous/global joint optimum',
        fits=len(paths),rejected_fit_attempts=sum(not r['converged'] for r in paths),
        optimizer_evaluations=sum(r['optimizer_evaluations'] for r in paths),
        all_constraints_satisfied=None,local_pvalue=None,global_pvalue=None,official_reproduction=False,
        evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast')
    write(directory/'summary.json',summary)
    return summary


def run_round(out,proposals):
    validate_current();memory_path=out/'memory.json';memory=json.loads(memory_path.read_text())
    if memory['source_hash']!=source_fingerprint(ROOT):raise ValueError('Changed evaluator: start a new campaign')
    contract=json.loads((out/'input_contract.json').read_text())
    if sha(__file__)!=contract['script_sha256']:raise ValueError('Changed runner: start a new campaign')
    for file,expected in contract['files'].items():
        if sha(ROOT/file)!=expected:raise ValueError('Changed input '+file)
    for file,expected in contract['response_products'].items():
        if sha(out/file)!=expected:raise ValueError('Changed response product '+file)
    proposal=json.loads(Path(proposals).read_text());number=len(memory['rounds'])+1
    if proposal['round']!=number or number>3 or len(memory['candidates'])+len(proposal['candidates'])>12:
        raise ValueError('Round/candidate budget exceeded')
    if number>1 and proposal.get('parent_memory_sha256')!=sha(memory_path):
        raise ValueError('Feedback proposals must identify the exact prior memory they respond to')
    ids={r['id'] for r in memory['candidates']}
    for row in proposal['candidates']:
        if row['id'] in ids or not row['id'].replace('_','').isalnum():raise ValueError('Duplicate/unsafe ID')
        ids.add(row['id']);DensityAmplitude.model_validate(row['card'])
    directory=out/f'round_{number:02d}';directory.mkdir()
    write(directory/'proposals.json',proposal);shutil.copy2(memory_path,directory/'memory_before.json')
    data=load_observations(ROOT/DEFAULT_ARCHIVE);bg=json.loads((ROOT/'configs/lz_count_prefit_inputs.json').read_text())
    xenon=Xenon1TLikelihood(ROOT);gamma_data=ROOT/'data/cross_scale_v1_20261009'
    dwarfs=DwarfJointSED(gamma_data,['Draco','Sculptor'],accept_conditional_independence=True)
    yields=PhotonYields(gamma_data);started=time.time();results=[]
    for row in proposal['candidates']:
        card=DensityAmplitude.model_validate(row['card']);p=directory/row['id'];p.mkdir()
        write(p/'amplitude_card.json',card.model_dump(mode='json'))
        result=dict(id=row['id'],round=number,rationale=row['rationale'],card=card.model_dump(mode='json'),cases=[])
        try:
            audit=amplitude_audit(card);write(p/'amplitude_audit.json',audit)
            xlo=xenon_prediction(card,xenon,32);xhi=xenon_prediction(card,xenon,64)
            den=max(xhi['inside_true_count']+xhi['outside_true_count'],1e-300)
            error=(np.abs(xlo['selected_bins']-xhi['selected_bins']).sum()+abs(xlo['outside_true_count']-xhi['outside_true_count']))/den
            if error>.001:raise ArithmeticError('External quadrature unresolved')
            write(p/'xenon_reference_prediction.json',xhi|dict(quadrature_relative_L1=error))
            for case in PROTOCOL['response_cases']:
                print(json.dumps(dict(stage='fit',round=number,id=row['id'],response=case)),flush=True)
                try:
                    s=run_case(card,case,load_prepared(out,case),data,bg,xenon,xhi,dwarfs,yields,p/case)
                    result['cases'].append(s)
                except (ValueError,ArithmeticError) as exc:
                    failure=dict(status='numerical_or_input_failure',reason=str(exc),response_case=case,nll=None,global_pvalue=None)
                    write(p/(case+'_failure.json'),failure);result['cases'].append(failure)
            result['status']=('evaluated_with_scope_limits' if any(s['status']=='conditional_fit_completed'
                              for s in result['cases']) else 'all_case_evaluations_failed')
        except (ValueError,ArithmeticError) as exc:
            result.update(status='unsupported_or_numerical_failure',reason=str(exc),nll=None)
        write(p/'result.json',result);results.append(result)
    memory['candidates']+=results
    memory['rounds'].append(dict(number=number,proposal_sha256=sha(directory/'proposals.json'),
        feedback_basis=proposal.get('feedback_basis','initial bounded reference batch'),
        parent_memory_sha256=proposal.get('parent_memory_sha256'),wall_seconds=time.time()-started))
    write(directory/'memory_after.json',memory);write(memory_path,memory)
    write(directory/'summary.json',dict(round=number,results=results,source_hash=source_fingerprint(ROOT),
        dataset_hash=data['archive_sha256'],evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',
        global_pvalue=None,provider_calls=0,wall_seconds=time.time()-started))
    print(json.dumps(dict(status='round_completed',round=number,candidates=len(results),wall_seconds=time.time()-started)),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--output',required=True)
    p=sub.add_parser('run');p.add_argument('--campaign',required=True);p.add_argument('--proposals',required=True)
    args=parser.parse_args()
    if args.command=='prepare':prepare(ROOT/args.output)
    else:run_round(ROOT/args.campaign,ROOT/args.proposals)


if __name__=='__main__':main()

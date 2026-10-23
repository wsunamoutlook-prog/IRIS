"""Finite paired LZ-only/LZ+Fermi comparisons with preserved inputs and attempts."""
from pathlib import Path
from typing import Literal
import json
import numpy as np
from pydantic import Field, model_validator
from . import EVALUATOR_VERSION
from .schemas import Strict, digest
from .search import source_fingerprint, snapshot_sources
from .storage import run_lock
from .amplitude_agent import AgentConfig, Ledger, immutable, BudgetExceeded, IncompleteWork
from .amplitude_observables import DensityAmplitude, xenon_prediction, xenon_score
from .amplitude_lz_evaluator import (ConditionalLZEvaluator, CONDITIONS, signal_template,
                                   amplitude_audit, mssi_shape, sha)
from .lz_2d_approx import make_spec, exponential_bins
from .lz_conditional import constrain_er_total, component_bin_counts
from .experiment_likelihood import ExperimentSpec
from .cross_scale import DwarfJointSED, PhotonYields, PINNED, UnsupportedInput
from .lz_fermi_joint import SharedVectorGamma, LZFermiJoint, VERSION


class JointCandidate(Strict):
    id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    card: DensityAmplitude


class FermiComparisonConfig(Strict):
    analysis_id: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,79}$')
    candidates: tuple[JointCandidate, ...] = Field(min_length=1, max_length=12)
    conditions: tuple[Literal['public_rates', 'ER_broad_tail_1pct', 'rare_shapes_broad'], ...] = (
        'public_rates', 'ER_broad_tail_1pct', 'rare_shapes_broad')
    dwarfs: tuple[str, ...] = ('Draco', 'Sculptor')
    accept_conditional_independence: bool = False
    max_selected_signal: float = Field(default=100., gt=0, le=100)
    max_profile_calls: int = Field(default=100, ge=1, le=200, strict=True)
    max_profile_evaluations: int = Field(default=2400, ge=3, le=10000, strict=True)
    max_total_reserved_evaluations: int = Field(default=240000, ge=3, le=1000000, strict=True)
    max_physics_calls: int = Field(default=120, ge=1, le=200, strict=True)
    rank_resolution_delta_nll: float = Field(default=1e-3, ge=1e-4, le=.1)

    @model_validator(mode='after')
    def finite_menu(self):
        if len({c.id for c in self.candidates}) != len(self.candidates) or len(set(self.conditions)) != len(self.conditions):
            raise ValueError('Duplicate candidate or background condition')
        if not self.conditions or not self.accept_conditional_independence:
            raise ValueError('Explicit conditional-independence assumption required')
        return self


def work_budget(config):
    return AgentConfig(analysis_id=config.analysis_id, conditions=config.conditions,
        max_profile_calls=config.max_profile_calls,
        max_profile_evaluations=config.max_profile_evaluations,
        max_total_reserved_evaluations=config.max_total_reserved_evaluations,
        max_physics_calls=config.max_physics_calls, max_profile_iterations=700)


def forward_card(card, helper):
    audit = amplitude_audit(card)
    if audit['tree_check']['status']!='within_tested_tree_bound':
        raise ArithmeticError('Finite-channel partial-wave check unresolved or outside bound; not exclusion')
    a, b = signal_template(card, helper.base, 1.), signal_template(card, helper.base, .5)
    shape, count = float(abs(a['signal']-b['signal']).sum()), abs(a['reference_selected_count']/b['reference_selected_count']-1)
    if max(shape, count) > .003: raise ArithmeticError('Forward energy integration failed')
    xp=xenon_prediction(card, helper.xenon)
    return dict(shape=b['signal'].tolist(), reference_selected_count=b['reference_selected_count'],
        shape_L1_error=shape, count_relative_error=count, amplitude_audit=audit,
        omitted_count_bound_at_reference=b['omitted_count_bound_at_reference'],
        xenon_prediction={k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in xp.items()})


def run_comparison(root, config, out, *, resume=False):
    root, out = Path(root), Path(out)
    if out.exists() and not resume:
        raise ValueError('Existing outputs are immutable; use a fresh directory or --resume')
    out.mkdir(parents=True, exist_ok=True)
    source = source_fingerprint(root)
    validation = json.loads((root/'logs/validation_summary.json').read_text())
    if validation['status'] != 'passed' or validation['source_hash'] != source:
        raise ValueError('Run full validation on the current source before this comparison')
    ac = work_budget(config)
    helper = ConditionalLZEvaluator(root, ac)
    data = root/'data/cross_scale_v1_20261009'
    dwarfs = DwarfJointSED(data, list(config.dwarfs),
                          accept_conditional_independence=config.accept_conditional_independence)
    yields = PhotonYields(data)
    files = dict(helper.contract['files'])
    for name in ('dSphs.tar.gz', 'dSphs.csv', 'PPPC_AtProduction_gammas.zip',
                 'figshare_24058650_v2_metadata.json', 'basic_data_usage.ipynb'):
        files[str((data/name).relative_to(root))] = sha(data/name)
    contract = dict(config=config.model_dump(mode='json'), source_hash=source,
        evaluator_version=EVALUATOR_VERSION, likelihood_version=VERSION,
        files=files, lz_dataset_hash=helper.contract['dataset_hash'],
        combined_input_hash=digest(files), per_dwarf_sed_hash={s.name:s.sed_sha256 for s in dwarfs.seds},
        inference_tier='approximate_recast', official_reproduction=False,
        local_pvalue=None, global_pvalue=None,
        interpretation='finite fixed-mass/pole/quark-coupling menu; continuous common g_chi/background/J fits',
        omitted_correlations='dwarf diffuse/instrument/J cross-correlations and PPPC errors omitted',
        fermi_reference='McDaniel et al. public 14-year SED products, figshare 24058650 v2')
    with run_lock(out):
        immutable(out/'input_contract.json', contract)
        snapshot_sources(root, out)
        ledger = Ledger(out, ac)
        rows = []
        for candidate in config.candidates:
            cd = out/candidate.id; cd.mkdir(exist_ok=True)
            card = candidate.card
            immutable(cd/'amplitude_card.json', card.model_dump(mode='json'))
            if card.elementary is None:
                row = dict(candidate=candidate.id, status='unsupported_for_joint', ranking_eligible=False,
                    reason='Nucleon F does not define elementary annihilation; no zero/pass Fermi score',
                    fermi_nll=None, global_pvalue=None)
                immutable(cd/'unsupported.json', row); rows.append(row); continue
            print(json.dumps({'stage':'forward', 'candidate':candidate.id}), flush=True)
            r = ledger.perform('physics', dict(work='joint_forward', card=card.identity), lambda:forward_card(card,helper))
            if r['status'] != 'returned':
                row = dict(candidate=candidate.id,status='forward_failure',ranking_eligible=False,
                           reason='Inspect preserved job; not physical exclusion')
                immutable(cd/'failure.json', row); rows.append(row); continue
            f = r['value']; immutable(cd/'forward.json', f)
            try: gamma = SharedVectorGamma(card, f['reference_selected_count'], dwarfs, yields, config.max_selected_signal)
            except UnsupportedInput as exc:
                row = dict(candidate=candidate.id,status='joint_domain_unsupported',ranking_eligible=False,reason=str(exc))
                immutable(cd/'failure.json', row); rows.append(row); continue
            immutable(cd/'gamma_domain.json', dict(strength_bounds=[0,gamma.upper],
                J_shift_bounds=[[-5*s,5*s] for s in gamma.sigmas],
                maximum_scan_fractions=gamma.scan_max_fractions, separations=gamma.separations,
                independent_gamma_strength=False))
            for condition in config.conditions:
                rd = cd/condition; rd.mkdir(exist_ok=True)
                if (rd/'comparison.json').exists():
                    rows.append(json.loads((rd/'comparison.json').read_text())); continue
                print(json.dumps({'stage':'paired_profiles','candidate':candidate.id,'condition':condition}),flush=True)
                try:
                    t = {k:v for k,v in helper.base.items() if k!='kernel'}
                    t['settings'] = dict(t['settings']); t['signal'] = np.array(f['shape']); t['scenario'] = condition
                    change = CONDITIONS[condition]
                    if 'er_tail_fraction' in change:
                        fraction = change['er_tail_fraction']; t['er'] = (1-fraction)*t['er']+fraction*helper.broad_er(ledger)
                        t['mssi'] = mssi_shape(t['er'], t['x_edges'], 150.)
                    if 'ac_scale' in change:
                        t['ac'] = np.outer(exponential_bins(t['x_edges'],change['ac_scale']), exponential_bins(t['y_edges'],.25))
                    if 'mssi_scale' in change: t['mssi'] = mssi_shape(t['er'], t['x_edges'], change['mssi_scale'])
                    spec = constrain_er_total(make_spec(helper.observations,t,helper.background),helper.background)
                    d = spec.model_dump(mode='json'); d['analysis_id'] = 'lz-fermi-'+condition
                    for p in d['parameters']:
                        if p['name']=='signal_strength': p.update(upper=gamma.upper,initial=min(1.,gamma.upper/2))
                    spec = ExperimentSpec.model_validate(d)
                    nd = spec.model_dump(mode='json'); nd['analysis_id'] = 'lz-fermi-shared-null-'+condition
                    for p in nd['parameters']:
                        if p['name']=='signal_strength':p['upper']=100.
                    for c in nd['components']:
                        if c['normalization']=='signal_strength':c['expected_counts']={k:[0.]*len(v) for k,v in c['expected_counts'].items()}
                    null = helper.profile(ExperimentSpec.model_validate(nd),{'signal_strength':0.},ledger)
                    lz = helper.profile(spec,{},ledger,null['evaluation']['parameter_values'])
                    immutable(rd/'likelihood_spec.json',spec.model_dump(mode='json'))
                    immutable(rd/'null_fit.json',null); immutable(rd/'lz_only_fit.json',lz)
                    engine = LZFermiJoint(spec,gamma)
                    warm = np.r_[[lz['evaluation']['parameter_values'][n] for n in engine.lz.names],np.zeros(len(gamma.seds))]
                    joint = None
                    for attempt in range(1,4):
                        jr = ledger.perform('profile',dict(work='continuous_joint', spec_hash=digest(d),
                            card=card.identity, attempt=attempt),
                            lambda:engine.profile(warm=warm,max_evaluations=ac.max_profile_evaluations,
                                max_iterations=ac.max_profile_iterations,tolerance=ac.kkt_tolerance),
                            units=ac.max_profile_evaluations)
                        if jr['status']!='returned':raise ArithmeticError('Joint profiler raised; inspect job')
                        joint = jr['value']
                        if joint['converged']:break
                        if joint.get('evaluation'):warm=np.array([joint['evaluation']['parameter_values'][n] for n in engine.names])
                    if not joint['converged']:
                        immutable(rd/'joint_fit.json',joint)
                        raise ArithmeticError('Joint fit did not converge within finite attempts')
                    n0 = null['evaluation']['nll']; nv = np.r_[[null['evaluation']['parameter_values'][n] for n in engine.lz.names],np.zeros(len(gamma.seds))]
                    if joint['evaluation']['nll'] > n0+1e-6:raise ArithmeticError('Joint solution worse than feasible shared null')
                    if joint['evaluation']['nll'] > n0:
                        joint = dict(joint,evaluation=engine.evaluate(nv),selected_feasible_null=True)
                    immutable(rd/'joint_fit.json',joint)
                    lj = joint['evaluation']; mu_lz=lz['evaluation']['parameter_values']['signal_strength']; mu_joint=lj['parameter_values']['signal_strength']
                    before = gamma.fitted_card(mu_lz)
                    # Check the actual jointly fitted physical amplitude, including width.
                    fitted = DensityAmplitude(form='vector_quark',mass_GeV=card.mass_GeV,
                        elementary=gamma.fitted_card(mu_joint),halo=card.halo)
                    def final_audit():
                        a=amplitude_audit(fitted)
                        if a['tree_check']['status']!='within_tested_tree_bound':
                            raise ArithmeticError('Fitted finite-channel partial-wave check unresolved; not exclusion')
                        return a
                    audit = ledger.perform('physics',dict(work='joint_fitted_audit',card=fitted.identity),final_audit)
                    if audit['status']!='returned':raise ValueError('Joint amplitude audit failed')
                    immutable(rd/'joint_amplitude_audit.json',audit['value'])
                    row = dict(candidate=candidate.id,condition=condition,status='paired_fit_completed',ranking_eligible=True,
                        lz_q0_uncalibrated=2*(n0-lz['evaluation']['nll']),joint_q0_uncalibrated=2*(n0-lj['nll']),
                        lz_nll=lz['evaluation']['nll'],joint_nll=lj['nll'],joint_lz_nll=lj['lz_nll'],
                        joint_fermi_delta_nll=lj['fermi_delta_nll_vs_null'],selected_signal_before=mu_lz,selected_signal_after=mu_joint,
                        particle_before=before.model_dump(),particle_after=lj['fitted_particle_card'],
                        sigma_v_before=sum(before.sigma_v_by_flavour().values()),sigma_v_after=sum(gamma.fitted_card(mu_joint).sigma_v_by_flavour().values()),
                        fitted_J={n:p['log10J'] for n,p in lj['per_dwarf'].items()},
                        candidate_cell_signal_before=component_bin_counts(spec,lz['evaluation']['parameter_values'],'science',helper.candidate_bin)['signal'],
                        candidate_cell_signal_after=component_bin_counts(spec,lj['lz_evaluation']['parameter_values'],'science',helper.candidate_bin)['signal'],
                        xenon_diagnostic=xenon_score(f['xenon_prediction'],helper.xenon,mu_joint/f['reference_selected_count']),
                        lz_missing_selected_count_bound=mu_joint/f['reference_selected_count']*f['omitted_count_bound_at_reference'],
                        all_constraints_satisfied=None,global_pvalue=None,local_pvalue=None,
                        official_reproduction=False,inference_tier='approximate_recast',
                        source_hash=source,dataset_hash=contract['combined_input_hash'],evaluator_version=EVALUATOR_VERSION)
                except (BudgetExceeded,IncompleteWork):raise
                except (ArithmeticError,ValueError) as exc:
                    row=dict(candidate=candidate.id,condition=condition,status='numerical_or_domain_failure',
                        reason=str(exc),ranking_eligible=False,global_pvalue=None)
                immutable(rd/'comparison.json',row);rows.append(row)
        groups = {}
        for condition in config.conditions:
            eligible = [r for r in rows if r.get('condition')==condition and r['ranking_eligible']]
            if eligible:
                before = min(eligible,key=lambda r:r['lz_nll']); after=min(eligible,key=lambda r:r['joint_nll'])
                groups[condition] = dict(lz_numeric_best=before['candidate'],joint_numeric_best=after['candidate'],
                    lz_equivalent_at_declared_resolution=[r['candidate'] for r in eligible if r['lz_nll']-before['lz_nll']<=config.rank_resolution_delta_nll],
                    joint_equivalent_at_declared_resolution=[r['candidate'] for r in eligible if r['joint_nll']-after['joint_nll']<=config.rank_resolution_delta_nll],
                    rank_resolution_delta_nll=config.rank_resolution_delta_nll)
        summary=dict(status='completed' if all(r['status'] in ('paired_fit_completed','unsupported_for_joint') for r in rows) else 'completed_with_failures',
            comparisons=rows,rankings=groups,counters=ledger.counters(),**{k:v for k,v in contract.items() if k!='files'},
            independent_spin_structures_scored=1,external_api_calls=0,toys=0,
            free_particle_parameter='g_chi reparameterized by selected LZ yield; fixed discrete mass/pole/g_quark menu',
            global_optimum_certified=False)
        immutable(out/'summary.json',summary)
        return summary

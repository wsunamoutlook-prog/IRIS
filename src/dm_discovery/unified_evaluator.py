"""One frozen experimental evaluator for all supported amplitude families."""
import json
import math
from pathlib import Path
import numpy as np
from .schemas import digest
from .incoming_population import population_audit
from .spin_comparison import FrozenExperiment,SharedForward
from .scalar_search import ScalarForward
from .vector_search import VectorForward
from .lz_ec_measured import LogTensor, MeasuredLikelihood
from .profile_refinement import refined_profile
from .f_grammar import candidate_audit
from .f_matching import compile_nr,matching_audit
from .fermion_space import compile_space
from .unified_schema import SPINS
from .unitarity_gate import audit as unitarity_audit, enforce, GateFailure
from .fit_feedback import build_feedback, grid_metadata, VERSION as FEEDBACK_VERSION
from .splitting_domain import kinematic_screen, splitting_search_policy
from .search_semantics import structural_cost, REWARD_VERSION
from .response_capability import MissingNuclearResponse


PROFILE_POLICY='kkt-preserving-terminal-tie-2'
PROFILE_FTOLS=(1e-10,1e-12,1e-13)


class ProfileUnresolved(ArithmeticError):
    """Known numerical outcome; no likelihood score or physical exclusion."""
    def __init__(self,attempts):
        self.diagnostics=dict(policy=PROFILE_POLICY,kkt_tolerance=5e-5,attempts=attempts)
        super().__init__('Profile did not converge after three budgeted precision refinements')


def audits(family,card,policy=None):
    if family=='scalar':
        from .scalar_space import matching_check,unitarity_check
        matching=matching_check(card);wave=unitarity_check(card)
    elif family=='vector':
        from .spin_one import matching_check,unitarity_check
        matching=matching_check(card);wave=unitarity_check(card)
    else:
        matching=matching_audit(card,(compile_space(card) if family=='fermion_local' else compile_nr(card))[0])
        wave=candidate_audit(card)
        if wave['status']=='numerical_unresolved':raise ArithmeticError('Unresolved partial waves')
        wave['largest']=max(r['max_abs_eigenvalue'] for v in wave['partial_waves'].values() for r in v['points'])
    if family in ('scalar','vector'):
        checks=[]
        for exchange in card.exchanges:
            if exchange.kind!='scalar_pair_loop_t':continue
            loop=exchange.loop()
            for z in (0.,.8*loop.threshold,1.2*loop.threshold,3*loop.threshold):
                check=loop.cut_check(z)
                if not np.isclose(check['twice_imaginary_self_energy'],check['phase_space_cut'],rtol=1e-10,atol=1e-12):
                    raise ValueError('Registered loop cut failed')
                checks.append(check)
        wave['cut_checks']=checks
    if policy is not None:
        # Retain the existing matching/chart and registered loop checks. The
        # shared gate replaces the normalization envelope, not those checks.
        extended=unitarity_audit(card,family,policy)
        extended['cut_checks']=wave.get('cut_checks',[])
        wave=extended
    return matching,wave


def complexity(item,card=None):
    return structural_cost(item,card)


class UnifiedEvaluator:
    def __init__(self,root,config,ledger):
        self.root=Path(root);self.config=config;self.ledger=ledger
        self.exp=FrozenExperiment(root);self.forwards={};self.null=None
        with np.load(self.root/'benchmarks/amplitude_campaign_20261011/moment_baseline.npz') as z:
            self.feedback_grid=grid_metadata(z['x_edges'],z['y_edges'])
        with np.load(self.root/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:
            self.dummy=LogTensor.from_coefficients(z['coefficients'],2)
        kernel=json.loads((self.root/'benchmarks/f_signal_kernels_20261013/manifest.json').read_text())
        nuclear=json.loads((self.root/'benchmarks/f_spin_bank_20261013/manifest.json').read_text())
        self.contract=dict(dataset_hash=self.exp.make(self.dummy,config.background).dataset_hash,
            spec_data_source_hash=self.exp.spec.data_source_hash,kernel_hash=digest(kernel),nuclear_manifest_hash=digest(nuclear),event_hash=self.exp.event_hash,
            background_hash=self.exp.background_hash,background_scenario=config.background,
            auxiliary_and_template_hash=digest(dict(manifests=self.exp.manifests,spec=self.exp.spec.model_dump(mode='json'),cfg=self.exp.cfg)),
            unitarity_policy=config.unitarity.model_dump(mode='json'),
            profile_policy=PROFILE_POLICY,
            reward_version=REWARD_VERSION,
            feedback_version=FEEDBACK_VERSION,
            splitting_search=splitting_search_policy(),
            inference_tier='approximate_recast',official_reproduction=False,global_pvalue=None,
            background_scope='latest EC measurement/efficiency bank + tagged neutron constraint + DUNE atmospheric template; no invented tail broadening')
        from .search_nuclear import contract as nuclear_contract
        self.contract['nuclear_response_policy']=config.nuclear_response
        self.contract['contact_nuclear_response']=(nuclear_contract(self.root)
            if config.nuclear_response=='consistent_gcn_contacts' else {'version':'legacy_hybrid'})
    def load_forward(self):
        if not self.forwards:
            first=ScalarForward(self.root);self.forwards['scalar']=first
            for family,cls in (('fermion',SharedForward),('fermion_local',SharedForward),('vector',VectorForward)):
                obj=object.__new__(cls);obj.__dict__.update(first.__dict__);self.forwards[family]=obj
            from .search_nuclear import install
            install(self)
    def profile(self,engine,fixed,warm,label):
        attempts=[]
        for attempt,ftol in enumerate(PROFILE_FTOLS):
            key=dict(likelihood=engine.likelihood_hash,fixed=fixed,warm=warm,attempt=attempt,label=label,
                     policy=PROFILE_POLICY,objective_tolerance=ftol)
            solver=(lambda *args,**kwargs:refined_profile(engine,*args,**kwargs)) if isinstance(engine,MeasuredLikelihood) else engine.profile
            r=self.ledger.perform('profile',key,lambda:solver(fixed,warm=warm,
                max_evaluations=self.config.max_profile_evaluations,tolerance=5e-5,
                objective_tolerance=ftol),units=self.config.max_profile_evaluations)
            if r['status']!='returned':raise ArithmeticError('Profile failed: '+r.get('reason',r['error_type']))
            fit=r['value']
            attempts.append(dict(attempt=attempt+1,objective_tolerance=ftol,converged=fit['converged'],
                kkt=fit.get('kkt'),message=fit.get('message'),optimizer_evaluations=fit.get('optimizer_evaluations'),
                nll=fit['evaluation']['nll']))
            if fit['converged']:
                return dict(fit,profile_diagnostics=dict(policy=PROFILE_POLICY,kkt_tolerance=5e-5,attempts=attempts))
            warm=fit['evaluation']['parameters']
        raise ProfileUnresolved(attempts)
    def ensure_null(self):
        if self.null is None:
            with np.load(self.root/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:
                dummy=LogTensor.from_coefficients(z['coefficients'],2)
            engine=self.exp.make(dummy,self.config.background)
            warm=json.loads((self.root/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json').read_text())['evaluation']['parameters']
            self.null=self.profile(engine,{'signal_strength':0.},warm,'shared_null')
        return self.null
    def evaluate(self,item,card):
        scenario=getattr(item,'sm_scenario',None)
        if scenario is not None and self.contract.get('active_sm_scenario')!=scenario:
            raise ValueError('SM candidate requires its scenario-bound evaluator')
        # Numeric repairs must not reuse cached failures from earlier engines.
        # The inherited work journal remains immutable and fully budgeted.
        from . import EVALUATOR_VERSION
        identity=dict(evaluator_version=EVALUATOR_VERSION,
            family=item.family,card=card.identity,normalization=item.normalization,
            detector_contract={k:self.contract.get(k) for k in ('detector_response','kernel_hash','background_hash','auxiliary_and_template_hash')},
            nuclear_response_contract={k:self.contract.get(k) for k in ('nuclear_response_policy','contact_nuclear_response')},
            unitarity_policy=self.config.unitarity.model_dump(mode='json'),feedback_version=FEEDBACK_VERSION,
            splitting_search=splitting_search_policy(),profile_policy=PROFILE_POLICY)
        def calculate():
            try:return self._evaluate(item,card)
            except GateFailure as e:
                return dict(status=e.status,failure_class=e.status,failure=e.feedback,reason=str(e),reward=None,q=None,
                    card=card.model_dump(mode='json'),family=item.family,spin=SPINS[item.family],optimizer_action='reject_parameter_point')
            except MissingNuclearResponse as e:
                return dict(status='unsupported_physics',failure_class='missing_nuclear_response',
                    failure=e.feedback,reason=str(e),reward=None,q=None,
                    card=card.model_dump(mode='json'),family=item.family,spin=SPINS[item.family],
                    optimizer_action='Record missing nuclear input; no physical-family penalty or physical exclusion.')
            except NotImplementedError as e:
                return dict(status='unsupported_physics',failure_class='unsupported_physics',reward=None,q=None,reason=str(e),
                    failure=dict(stage='physics',code='unsupported_physics',reason=str(e)),card=card.model_dump(mode='json'),family=item.family)
            except ProfileUnresolved as e:
                return dict(status='numerical_unresolved',failure_class='numerical_unresolved',reward=None,q=None,reason=str(e),
                    failure=dict(stage='profile',code='profile_kkt_not_converged',reason=str(e),witness=e.diagnostics),
                    optimizer_action='Unscored numerical failure; retain diagnostics and continue other points/proposals. Not a physical exclusion.',
                    card=card.model_dump(mode='json'),family=item.family,spin=SPINS[item.family])
            except (ArithmeticError,np.linalg.LinAlgError) as e:
                return dict(status='numerical_unresolved',failure_class='numerical_unresolved',reward=None,q=None,reason=str(e),
                    failure=dict(stage='physics_or_profile',code='numerical_unresolved',reason=str(e)),card=card.model_dump(mode='json'),family=item.family)
            except ValueError as e:
                # An untyped domain/schema/physics exception is NOT evidence of
                # physical exclusion. Known resolved violations use GateFailure.
                return dict(status='unsupported_physics',failure_class='unsupported_physics',reward=None,q=None,reason=str(e),
                    failure=dict(stage='physics',code='unclassified_domain_error',reason=str(e)),card=card.model_dump(mode='json'),family=item.family)
        result=self.ledger.perform('physics',identity,calculate)
        if result['status']!='returned':
            return dict(status='unresolved',reward=None,q=None,reason=result.get('reason',result['error_type']),card=card.model_dump(mode='json'),family=item.family)
        row=dict(result['value']);cost=complexity(item,card);row['complexity']=cost
        row['reward']=row['q']-self.config.complexity_weight*cost['score'] if row['status']=='scored' else None
        if 'fit_feedback' in row:
            feedback=row.pop('fit_feedback')
            row['fit_feedback_summary']=feedback['summary']
            row['fit_feedback_ref']=dict(path=str(self.ledger.result_path('physics',digest(identity)).relative_to(self.ledger.out)),hash=digest(feedback))
        return row
    def feedback(self,engine,null,fit):
        return build_feedback(engine,null['evaluation'],fit['evaluation'],self.feedback_grid)
    def _evaluate(self,item,card):
        kinematics=kinematic_screen(card)
        if kinematics['status']!='passed_necessary_screen':
            return dict(status='unsupported_physics',failure_class='unsupported_physics',q=None,reward=None,
                card=card.model_dump(mode='json'),family=item.family,spin=SPINS[item.family],
                reason=kinematics['reason'],failure=dict(stage='kinematic_screen',code=kinematics['code'],witness=kinematics),
                optimizer_action='Retain as unsupported; select a covered point or extend validated physics/response. Not a physical exclusion.')
        population=population_audit(card)
        common=dict(card=card.model_dump(mode='json'),family=item.family,spin=SPINS[item.family],population=population,normalization=item.normalization,kinematics=kinematics)
        if population['status'] in ('below_float_range','exact_zero_population'):
            return dict(common,status='population_unavailable',q=None,reward=None,
                reason='No representable incoming flux under declared population; preserve log survival. No compensating fit normalization or physical exclusion.')
        matching,wave=audits(item.family,card,self.config.unitarity)
        fixed=item.normalization=='fixed_particle'
        if fixed:enforce(wave,1.,self.config.unitarity)
        null=self.ensure_null();self.load_forward()
        tensor,audit,_=self.forwards[item.family](card)
        count=audit['reference_selected_count'];bound=wave['largest']
        if count<=0 or not math.isfinite(count):raise ArithmeticError('Unresolved selected count')
        cap=count*(.5/bound)**2 if bound else 1e100
        upper=max(count*1.001,1.) if fixed else min(100.,cap)
        if not math.isfinite(upper) or upper<=0:raise ArithmeticError('Invalid signal bound')
        engine=self.exp.make(tensor,self.config.background);engine.upper[engine.index['signal_strength']]=upper
        engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,upper=upper,normalization=item.normalization))
        warm=dict(null['evaluation']['parameters'],signal_strength=count if fixed else min(.8,upper))
        fit=self.profile(engine,{'signal_strength':count} if fixed else None,warm,card.identity)
        selected=fit['evaluation']['parameters']['signal_strength'];factor=1. if fixed else math.sqrt(selected/count)
        gate=enforce(wave,factor,self.config.unitarity)
        q=2*(null['evaluation']['nll']-fit['evaluation']['nll'])
        try:feedback=self.feedback(engine,null,fit)
        except (ValueError,ArithmeticError) as e:
            return dict(common,status='numerical_unresolved',reward=None,q=None,
                reason=str(e),failure_class='numerical_unresolved',
                failure=dict(stage='fit_feedback',code='likelihood_reconstruction_failed',reason=str(e)),
                optimizer_action='inspect_diagnostics_not_physical_exclusion')
        return dict(common,status='scored',q=q,reward=None,selected_signal_count=selected,amplitude_scale=factor,
            fit_feedback=feedback,
            reference_selected_count=count,matching=matching,unitarity=wave,forward=audit,
            fitted_partial_wave=bound*factor,fit=dict(nll=fit['evaluation']['nll'],parameters=fit['evaluation']['parameters'],converged=fit['converged'],
                profile_diagnostics=fit.get('profile_diagnostics')),
            unitarity_summary=gate,normalization_cap=dict(selected_count=cap,profile_upper=upper,
                active=(not fixed and cap<=100 and selected>=cap*(1-1e-6)),
                maximum_amplitude_scale=.5/bound if bound else None,
                meaning='Hard feasible interval, not a penalty or repair of fixed-particle normalization'),
            global_pvalue=None,local_pvalue=None,inference_tier='approximate_recast',full_s_matrix_certificate=False,
            profile_limit_active=selected>=upper*(1-1e-6))

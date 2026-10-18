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
from .lz_ec_measured import LogTensor
from .f_grammar import candidate_audit
from .f_matching import compile_nr,matching_audit
from .fermion_space import compile_space
from .unified_schema import SPINS


def audits(family,card):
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
    return matching,wave


def complexity(item):
    c=item.card();blocks=getattr(c,'terms',getattr(c,'blocks',()))
    slots=sum(len(getattr(b,n).polynomial()) for b in blocks for n in ('proton','neutron','proton_imag','neutron_imag') if getattr(b,n,None) is not None)
    # Explicit search prior; p/n coefficients and correlated blocks are not
    # experimentally identifiable parameter counts. This is NOT AIC/BIC.
    score=len(blocks)+.5*slots+4*len(getattr(c,'exchanges',()))+len(item.coordinates)
    return dict(score=score,coordinate_dependent=True,definition='blocks + 0.5 polynomial slots + 4 exchange blocks + DE coordinates; not statistical evidence')


class UnifiedEvaluator:
    def __init__(self,root,config,ledger):
        self.root=Path(root);self.config=config;self.ledger=ledger
        self.exp=FrozenExperiment(root);self.forwards={};self.null=None
        with np.load(self.root/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:
            self.dummy=LogTensor.from_coefficients(z['coefficients'],2)
        kernel=json.loads((self.root/'benchmarks/f_signal_kernels_20261013/manifest.json').read_text())
        nuclear=json.loads((self.root/'benchmarks/f_spin_bank_20261013/manifest.json').read_text())
        self.contract=dict(dataset_hash=self.exp.make(self.dummy,config.background).dataset_hash,
            spec_data_source_hash=self.exp.spec.data_source_hash,kernel_hash=digest(kernel),nuclear_manifest_hash=digest(nuclear),event_hash=self.exp.event_hash,
            background_hash=self.exp.background_hash,background_scenario=config.background,
            auxiliary_and_template_hash=digest(dict(manifests=self.exp.manifests,spec=self.exp.spec.model_dump(mode='json'),cfg=self.exp.cfg)),
            inference_tier='approximate_recast',official_reproduction=False,global_pvalue=None,
            background_scope='latest EC measurement/efficiency bank + tagged neutron constraint + DUNE atmospheric template; no invented tail broadening')
    def load_forward(self):
        if not self.forwards:
            first=ScalarForward(self.root);self.forwards['scalar']=first
            for family,cls in (('fermion',SharedForward),('fermion_local',SharedForward),('vector',VectorForward)):
                obj=object.__new__(cls);obj.__dict__.update(first.__dict__);self.forwards[family]=obj
    def profile(self,engine,fixed,warm,label):
        for attempt in range(3):
            key=dict(likelihood=engine.likelihood_hash,fixed=fixed,warm=warm,attempt=attempt,label=label)
            r=self.ledger.perform('profile',key,lambda:engine.profile(fixed,warm=warm,
                max_evaluations=self.config.max_profile_evaluations,tolerance=5e-5),units=self.config.max_profile_evaluations)
            if r['status']!='returned':raise ArithmeticError('Profile failed: '+r.get('reason',r['error_type']))
            fit=r['value']
            if fit['converged']:return fit
            warm=fit['evaluation']['parameters']
        raise ArithmeticError('Profile did not converge after three budgeted starts')
    def ensure_null(self):
        if self.null is None:
            with np.load(self.root/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:
                dummy=LogTensor.from_coefficients(z['coefficients'],2)
            engine=self.exp.make(dummy,self.config.background)
            warm=json.loads((self.root/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json').read_text())['evaluation']['parameters']
            self.null=self.profile(engine,{'signal_strength':0.},warm,'shared_null')
        return self.null
    def evaluate(self,item,card):
        identity=dict(family=item.family,card=card.identity,normalization=item.normalization)
        result=self.ledger.perform('physics',identity,lambda:self._evaluate(item,card))
        if result['status']!='returned':
            return dict(status='unresolved',reward=None,q=None,reason=result.get('reason',result['error_type']),card=card.model_dump(mode='json'),family=item.family)
        row=dict(result['value']);cost=complexity(item);row['complexity']=cost
        row['reward']=row['q']-self.config.complexity_weight*cost['score'] if row['status']=='scored' else None
        return row
    def _evaluate(self,item,card):
        population=population_audit(card)
        common=dict(card=card.model_dump(mode='json'),family=item.family,spin=SPINS[item.family],population=population,normalization=item.normalization)
        if population['status'] in ('below_float_range','exact_zero_population'):
            return dict(common,status='population_unavailable',q=None,reward=None,
                reason='No representable incoming flux under declared population; preserve log survival. No compensating fit normalization or physical exclusion.')
        matching,wave=audits(item.family,card)
        null=self.ensure_null();self.load_forward()
        tensor,audit,_=self.forwards[item.family](card)
        count=audit['reference_selected_count'];bound=wave['largest']
        if count<=0 or not math.isfinite(count):raise ArithmeticError('Unresolved selected count')
        cap=count*(.5/bound)**2 if bound else 1e100
        fixed=item.normalization=='fixed_particle'
        if fixed and bound>.5:raise ValueError('Fixed particle violates tested finite-energy partial-wave bound')
        upper=max(count*1.001,1.) if fixed else min(100.,cap)
        if not math.isfinite(upper) or upper<=0:raise ArithmeticError('Invalid signal bound')
        engine=self.exp.make(tensor,self.config.background);engine.upper[engine.index['signal_strength']]=upper
        engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,upper=upper,normalization=item.normalization))
        warm=dict(null['evaluation']['parameters'],signal_strength=count if fixed else min(.8,upper))
        fit=self.profile(engine,{'signal_strength':count} if fixed else None,warm,card.identity)
        selected=fit['evaluation']['parameters']['signal_strength'];factor=1. if fixed else math.sqrt(selected/count)
        if bound*factor>.5*(1+1e-10):raise ArithmeticError('Fitted amplitude violates tested bound')
        q=2*(null['evaluation']['nll']-fit['evaluation']['nll'])
        return dict(common,status='scored',q=q,reward=None,selected_signal_count=selected,amplitude_scale=factor,
            reference_selected_count=count,matching=matching,unitarity=wave,forward=audit,
            fitted_partial_wave=bound*factor,fit=dict(nll=fit['evaluation']['nll'],parameters=fit['evaluation']['parameters'],converged=fit['converged']),
            global_pvalue=None,local_pvalue=None,inference_tier='approximate_recast',full_s_matrix_certificate=False,
            profile_limit_active=selected>=upper*(1-1e-6))

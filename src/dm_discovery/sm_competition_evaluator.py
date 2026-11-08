"""Same-background H0/H1 fits using the current three-spin forward model."""
import copy
import json
import numpy as np
from scipy.special import gammaln, xlogy
from .schemas import digest
from .experiment_likelihood import ExperimentSpec
from .lz_ec_background import _drop_aux
from .f_lz_latest import KEY
from .sm_alternatives import SMAlternativesLikelihood
from .three_spin_evaluator import ThreeSpinEvaluator
from .sm_competition import VERSION,SCENARIOS,FAMILIES
from .sm_processes import CAPABILITIES,ProcessCompiler,input_contract
from . import EVALUATOR_VERSION


def process_engine(exp,dummy,card,tensor):
    """Replace one existing SM component; never add it a second time."""
    ref=exp.make(dummy,'neutron_tagged')
    if card.channel=='neutron_xe_elastic':
        nt,labels=[tensor],['process']
        at=[exp.at['dune_with']]
    elif card.channel=='neutrino_xe_vector':
        nt,labels=[t for _,t in exp.nt],[n for n,_ in exp.nt]
        at=[tensor]
    else:raise NotImplementedError('No selected ER response for this microscopic process')
    engine=SMAlternativesLikelihood(ref.spec,ref.bank,exp.inputs,exp.cfg,KEY,
        source_constraint=True,split_survival=False,atmospheric_tensors=at,
        free_bands=False,raw_science_yields=[.11],neutron_tensors=nt,neutron_labels=labels)
    if engine.dataset_hash!=ref.dataset_hash or not np.array_equal(engine.counts,ref.counts):
        raise ValueError('SM process changed observations')
    engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,version=EVALUATOR_VERSION,
        process=card.model_dump(mode='json')))
    return engine


def engine_for(exp,tensor,scenario):
    settings=SCENARIOS[scenario]
    reference=exp.make(tensor,'neutron_tagged')
    if scenario=='reference':return reference
    d=reference.spec.model_dump(mode='json')
    free=settings['free']
    if free:_drop_aux(d,{'atmospheric_NR'})
    for c in d['components']:
        if c['name'] in ('MSSI_wall','MSSI_rfr'):
            for sample in ('science','prompt','delayed'):
                c['expected_counts'][sample]=(np.asarray(c['expected_counts'][sample])*settings['transfer']).tolist()
    keys=[f'band_{i}' for i in range(4)] if free else ['dune_with']
    engine=SMAlternativesLikelihood(ExperimentSpec.model_validate(d),reference.bank,exp.inputs,exp.cfg,KEY,
        source_constraint=True,split_survival=settings['split'],
        atmospheric_tensors=[exp.at[k] for k in keys],free_bands=free,
        raw_science_yields=[exp.manifests['atmospheric']['audit'][k]['raw_selected_count'] for k in keys] if free else [.11],
        neutron_tensors=[t for _,t in exp.nt],neutron_labels=[n for n,_ in exp.nt])
    if engine.dataset_hash!=reference.dataset_hash or not np.array_equal(engine.counts,reference.counts):
        raise ValueError('SM scenario changed observations')
    engine.likelihood_hash=digest(dict(parent=engine.likelihood_hash,competition=VERSION,scenario=scenario,settings=settings))
    return engine


def diagnostics(engine,fit):
    e=fit['evaluation'];x=np.array([e['parameters'][n] for n in engine.names])
    mu,_,components=engine.prediction(x)
    if not np.isfinite(mu).all() or any(np.any(v<0) for v in components.values()):
        raise ArithmeticError('Invalid SM component prediction')
    rows={}
    for sample in engine.spec.samples:
        sl=engine.base.slices[sample.name];keep=engine.keep[sl];n=engine.counts[sl][keep];m=mu[sl][keep]
        val=float(np.sum(m-xlogy(n,m)+gammaln(n+1)))
        rows[sample.name]=dict(poisson_nll=val,observed=int(sum(n)),expected=float(sum(m)))
    total=sum(r['poisson_nll'] for r in rows.values())+e['auxiliary_nll']
    if not np.isclose(total,e['nll'],rtol=0,atol=1e-8):raise ArithmeticError('Independent SM likelihood reconstruction failed')
    return dict(samples=rows,auxiliary_nll=e['auxiliary_nll'],nll=e['nll'],
        independent_nll_error=abs(total-e['nll']),
        component_selected_counts={name:{s.name:float(sum(v[engine.base.slices[s.name]])) for s in engine.spec.samples}
                                   for name,v in components.items()})


class ScenarioExperiment:
    def __init__(self,exp,scenario):self.exp,self.scenario=exp,scenario
    def make(self,tensor,_scenario):return engine_for(self.exp,tensor,self.scenario)


class SMCompetitionEvaluator(ThreeSpinEvaluator):
    def __init__(self,root,config,ledger):
        super().__init__(root,config,ledger)
        self.null=None
        self.contract['sm_competition']=dict(version=VERSION,scenarios=SCENARIOS,families=FAMILIES,
            scoring='Same-scenario DM q only; cross-scenario NLL/rank is not an evidence ratio',
            registry_hash=digest(dict(scenarios=SCENARIOS,families=FAMILIES)))
        self.contract['sm_processes']=input_contract(self.root)

    def process(self,choice):
        card=choice.process
        common=dict(process=card.model_dump(mode='json'),q=None,reward=None,
            evaluator_version=EVALUATOR_VERSION,dataset_hash=self.contract['dataset_hash'],
            contract_hash=digest(self.contract),inference_tier='approximate_recast',
            global_pvalue=None,local_pvalue=None,physical_exclusion=False,
            cross_hypothesis_rank=False,selected_DM_count=0.,
            q_definition='No calibrated cross-hypothesis statistic; sample and auxiliary likelihood diagnostics only')
        def calculate():
            if CAPABILITIES[card.channel]['status']!='conditional_NR':
                return dict(common,status='not_evaluable',capability_gap=CAPABILITIES[card.channel]['limits'])
            try:
                self.load_forward()
                if not hasattr(self,'_sm_compiler'):
                    self._sm_compiler=ProcessCompiler(self.root,self.forwards['scalar'])
                tensor,audit,_=self._sm_compiler.compile(card)
                engine=process_engine(self.exp,self.dummy,card,tensor)
                warm=dict(zip(engine.names,map(float,engine.initial)))
                fit=self.profile(engine,{'signal_strength':0.},warm,'SM_process_'+digest(card.model_dump(mode='json')))
                return dict(common,status='scored',kernel_audit=audit,diagnostics=diagnostics(engine,fit),
                    fit_parameters=fit['evaluation']['parameters'],fit_hash=digest(fit),
                    profile_diagnostics=fit['profile_diagnostics'])
            except NotImplementedError as exc:
                return dict(common,status='not_evaluable',capability_gap=str(exc))
            except ArithmeticError as exc:
                return dict(common,status='numerical_unresolved',reason=str(exc))
        result=self.ledger.perform('physics',dict(evaluator_version=EVALUATOR_VERSION,
            contract=digest(self.contract),sm_process=card.model_dump(mode='json')),calculate)
        if result['status']!='returned':
            raise RuntimeError('SM process implementation failure: '+str(result))
        return result['value']

    def ensure_null(self):
        # Coordinator fits each H0 once, before spawning workers. The inherited
        # pool ships this complete cache as `null`; no racing worker profiles.
        if self.null is None:self.null={}
        for scenario in SCENARIOS:
            if scenario in self.null:continue
            engine=engine_for(self.exp,self.dummy,scenario)
            warm=dict(zip(engine.names,map(float,engine.initial)))
            if scenario=='reference':
                # Exactly the established reference initialization, not a new
                # optimization basin or a historical fit accepted without refit.
                warm=json.loads((self.root/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json').read_text())['evaluation']['parameters']
            if 'reference' in self.null and self.null['reference']['status']=='scored':
                old=self.null['reference']['fit']['evaluation']['parameters']
                warm.update({k:v for k,v in old.items() if k in warm})
                if 'low_survival' in warm:warm['low_survival']=warm['extra_survival']
            try:
                fit=self.profile(engine,{'signal_strength':0.},warm,'SM_H0_'+scenario)
                diag=diagnostics(engine,fit)
                self.null[scenario]=dict(status='scored',fit=fit,diagnostics=diag)
            except ArithmeticError as exc:
                self.null[scenario]=dict(status='numerical_unresolved',reason=str(exc),q=None,reward=None)
        return self.null

    def background(self,choice):
        row=self.ensure_null()[choice.scenario]
        common=dict(scenario=choice.scenario,focus=choice.focus,
            scenario_tier=SCENARIOS[choice.scenario]['tier'],inference_tier='approximate_recast',
            dataset_hash=self.contract['dataset_hash'],global_pvalue=None,local_pvalue=None,
            q_definition='DM increment against this same H0; zero by definition for background-only',
            physical_exclusion=False)
        if row['status']!='scored':return dict(row,**common)
        # Fits and full parameter vectors remain in the immutable profile ledger.
        diag=copy.deepcopy(row['diagnostics'])
        ref=self.null['reference']
        if ref['status']=='scored':
            rd=ref['diagnostics']
            diag['vs_reference']=dict(
                sample_delta_q={n:2*(rd['samples'][n]['poisson_nll']-v['poisson_nll']) for n,v in diag['samples'].items()},
                auxiliary_delta_q=2*(rd['auxiliary_nll']-diag['auxiliary_nll']),
                interpretation='Descriptive decomposition only. Constraints and their normalization may differ; not a cross-model evidence ranking.')
        return dict(common,status='scored',q=0.,reward=0.,selected_signal_count=0.,diagnostics=diag,
            fit_hash=digest(row['fit']),reward_kind='zero_same_background_dm_increment_not_model_selection')

    def evaluate(self,item,card):
        scenario=item.sm_scenario
        if scenario not in SCENARIOS:raise ValueError('SM evaluator requires an explicit registered scenario')
        null=self.ensure_null()[scenario]
        if null['status']!='scored':return dict(null,scenario=scenario,card=card.model_dump(mode='json'),family=item.family)
        # Each delegate retains the original physics and gates. Only its declared
        # experiment factory and same-scenario null differ. No mutable shared fit.
        delegate=object.__new__(ThreeSpinEvaluator);delegate.__dict__.update(self.__dict__)
        delegate.exp=ScenarioExperiment(self.exp,scenario);delegate.null=null['fit']
        delegate.contract=dict(self.contract,active_sm_scenario=scenario,
            background_hash=digest(dict(reference=self.contract['background_hash'],scenario=scenario)),
            auxiliary_and_template_hash=digest(dict(reference=self.contract['auxiliary_and_template_hash'],scenario=scenario,settings=SCENARIOS[scenario])))
        row=delegate.evaluate(item,card)
        self.forwards=delegate.forwards
        row.update(background_scenario=scenario,scenario_tier=SCENARIOS[scenario]['tier'],
            paired_null_hash=digest(null['fit']),paired_null_nll=null['fit']['evaluation']['nll'],
            q_definition='2*(NLL_H0_same_background - NLL_H1_same_background)',
            cross_background_model_rank=False)
        return row

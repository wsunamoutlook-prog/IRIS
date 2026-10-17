"""Competing LZ explanations using frozen observations and existing physics."""
from pathlib import Path
import json
import numpy as np
from scipy.special import gammaln, xlogy
from . import EVALUATOR_VERSION
from .schemas import digest
from .search import source_fingerprint
from .amplitude_agent import immutable
from .f_lz_latest import LatestFEvaluator, KEY, BASE, BANK
from .f_nuclear import sha
from .f_grammar import FCandidate
from .lz_ec_measured import LogTensor, MeasuredLikelihood
from .lz_ec_background import _parameter, _component
from .experiment_likelihood import ExperimentSpec
from .amplitude_lz_evaluator import load_prepared
from .xenon_likelihood import Xenon1TLikelihood, FILES
from .explanation_grammar import SCENARIOS, BLOCKERS, reward_terms
from .explanation_xenon import crosscheck

VERSION = 'lz-explanation-evaluator-1.0.0'

class ExplanationEvaluator:
    def __init__(self, root, out):
        self.root, self.out = Path(root), Path(out)
        self.f = LatestFEvaluator(self.root, self.root/'benchmarks/f_signal_kernels_20261013',
                                 self.root/'benchmarks/f_spin_bank_20261013')
        self.xenon = Xenon1TLikelihood(self.root)
        migration=json.loads((self.root/BANK/'migration.json').read_text())
        for name,expected in migration['arrays'].items():
            if sha(self.root/BANK/name)!=expected:raise ValueError('Changed historical response bank: '+name)
        self.nulls = {}; self.dm = {}
        prepared = load_prepared(self.root/'benchmarks/amplitude_campaign_20261011', 'moment_baseline')
        xe, ye = prepared['x_edges'], prepared['y_edges']
        x, y = (xe[1:]+xe[:-1])/2, (ye[1:]+ye[:-1])/2
        self.window = ((x[:,None] >= 450) & (y[None,:] <= 4)).ravel()
        paths = [self.root/'configs/lz_ec_measured_inputs_20261012.json',
            self.root/'data/lz_ec_rare_sources_20261012/extracted_inputs.json',
            self.root/f'benchmarks/lz_ec_rare_20261012/EC_q0p9/{BASE}/spec.json',
            self.root/'data/lz_release_network_20260922T212400Z/HEPData_182472_v1_yaml.tar.gz',
            self.root/'benchmarks/lz_ec_measured_final_v2_20261012/activity_selection/null.json']
        paths += list((self.root/BANK).glob('*.npz')) + [self.root/BANK/'contract.json',self.root/BANK/'migration.json']
        paths += [self.xenon.directory/n for n in FILES]
        for directory in ('f_signal_kernels_20261013', 'f_spin_bank_20261013'):
            paths += [p for p in (self.root/'benchmarks'/directory).iterdir() if p.is_file()]
        self.files = {str(p.relative_to(self.root)):sha(p) for p in paths}
        self.contract = dict(version=VERSION, source_hash=source_fingerprint(self.root),
            evaluator_version=EVALUATOR_VERSION, dataset_hash=self.f.contract['dataset_hash'],
            inference_tier='approximate_recast', input_hashes=self.files,
            external_data_hash=self.xenon.dataset_hash, registry=SCENARIOS,
            external_policy='XENON endpoint diagnostic; incomplete coverage never passes',
            observation_counts={s.name:int(sum(s.counts)) for s in self.f.spec.samples},
            local_pvalue=None, global_pvalue=None, official_reproduction=False)

    def verify_inputs(self):
        if any(sha(self.root/p) != h for p,h in self.files.items()):
            raise ValueError('Pinned inputs changed during run')

    def engine(self, scenario, dm=None):
        settings = SCENARIOS[scenario]; bank = dict(self.f.bank)
        high = settings.get('high')
        if high is not None:
            bank['lines'] = {}
            for iso, lines in self.f.bank['lines'].items():
                bank['lines'][iso] = []
                for item in lines:
                    p = self.root/BANK/f'{iso}_{item["mode"]}_{high}.npz'
                    with np.load(p) as z:tensor=LogTensor.from_coefficients(z['coefficients'],3 if item['shell'] else 2)
                    bank['lines'][iso].append(dict(item,tensor=tensor))
        candidate = BASE
        if dm:
            bank['ordinary'] = LogTensor.from_coefficients(np.concatenate([
                bank['ordinary'].coefficients,dm['tensor'].coefficients[:,:,None]],axis=2),2)
            bank['ordinary_keys'] = list(bank['ordinary_keys'])+[KEY]; candidate=KEY
        bank['hash'] = digest(dict(old=bank['hash'],scenario=scenario,
            inputs=digest(self.files),signal=dm['identity'] if dm else None))
        d = self.f.spec.model_dump(mode='json')
        transfer = settings.get('transfer',1.)
        for component in d['components']:
            if component['name'] in ('MSSI_wall','MSSI_rfr'):
                for sample in ('science','prompt','delayed'):
                    component['expected_counts'][sample]=(np.asarray(component['expected_counts'][sample])*transfer).tolist()
        if settings.get('contamination'):
            for j in range(12):
                n=f'control_other_{j}';_parameter(d,n,.1,30.)
                v=np.zeros(12);v[j]=1.;_component(d,n,n,{'MSSI_disjoint':v})
        e=MeasuredLikelihood(ExperimentSpec.model_validate(d),bank,self.f.inputs,self.f.config,candidate,
            source_constraint=True,split_survival=settings.get('split',False))
        if dm:e.upper[e.index['signal_strength']]=min(e.upper[e.index['signal_strength']],dm['result']['signal_upper_from_unitarity'])
        e.likelihood_hash=digest(dict(base=e.likelihood_hash,version=VERSION,
            upper=float(e.upper[e.index['signal_strength']]),source=self.contract['source_hash']))
        if e.dataset_hash != self.contract['dataset_hash']:raise ValueError('Hypothesis changed observation data')
        return e

    def fit(self,e,folder,ledger,fixed=None,warm=None):
        folder.mkdir(parents=True,exist_ok=True)
        start=dict(zip(e.names,map(float,e.initial)))
        start.update({k:v for k,v in (warm or {}).items() if k in start})
        if 'low_survival' in start and 'low_survival' not in (warm or {}):start['low_survival']=start['extra_survival']
        for attempt in range(3):
            identity=dict(likelihood=e.likelihood_hash,fixed=fixed,warm=start,
                max_evaluations=5000,max_iterations=900,tolerance=5e-5)
            job=ledger.perform('profile',identity,lambda:e.profile(fixed,warm=start,
                max_evaluations=5000,max_iterations=900,tolerance=5e-5),units=5000)
            if job['status']!='returned':raise ArithmeticError('Profile failure: '+job.get('reason','unknown'))
            result=job['value'];immutable(folder/f'attempt_{attempt+1}.json',result)
            if result['converged']:
                immutable(folder/'fit.json',result);return result
            start=result['evaluation']['parameters']
            if attempt==1:start={n:.99*start[n]+.01*float(e.initial[i]) for i,n in enumerate(e.names)}
        raise ArithmeticError('Profile not converged; no physical exclusion or reward')

    def null(self,scenario,ledger):
        if scenario in self.nulls:return self.nulls[scenario]
        historical=json.loads((self.root/'benchmarks/lz_ec_measured_final_v2_20261012/activity_selection/null.json').read_text())
        warm=historical['evaluation']['parameters'] if scenario=='reference' else self.null('reference',ledger)['evaluation']['parameters']
        e=self.engine(scenario)
        r=self.fit(e,self.out/'shared'/('null_'+scenario),ledger,{'signal_strength':0.},warm)
        self.nulls[scenario]=r;return r

    def dm_forward(self,card,ledger):
        if card.identity in self.dm:return self.dm[card.identity]
        folder=self.out/'shared'/'dm'/card.identity
        manifest=folder/'verified_files.json'
        if manifest.exists():
            hashes=json.loads(manifest.read_text())
            if any(sha(folder/p)!=h for p,h in hashes.items()):raise ValueError('Changed amplitude forward artifact')
            result=json.loads((folder/'result.json').read_text())
            if result['source_hash']!=self.contract['source_hash']:raise ValueError('Stale amplitude physics')
            if FCandidate.model_validate_json((folder/'candidate.json').read_text()).identity!=card.identity:raise ValueError('Changed amplitude card')
        else:
            folder.parent.mkdir(parents=True,exist_ok=True)
            self.f.null=self.null('reference',ledger)
            result=self.f.evaluate(card,folder,ledger=ledger)
            if result['status']!='scored':raise ArithmeticError('Amplitude checks failed: '+result['status'])
            immutable(manifest,{p.name:sha(p) for p in folder.iterdir() if p.is_file()})
        with np.load(folder/'signal.npz') as z:tensor=LogTensor.from_coefficients(z['coefficients'],2)
        entry=dict(identity=card.identity,tensor=tensor,result=result,folder=folder)
        self.dm[card.identity]=entry;return entry

    def diagnostics(self,e,values):
        x=np.array([values[n] for n in e.names]);mu,_,components=e.prediction(x)
        terms=mu-xlogy(e.counts,mu)+gammaln(e.counts+1);b=e.base
        r=x[b.aux_indices]-b.aux_observation
        auxiliary=.5*r@b.aux_precision@r+b.aux_constant
        r=b.linear_A@x[:e.n0]-b.linear_observation
        auxiliary+=.5*r@b.linear_precision@r+b.linear_constant
        z=x[e.cindices];auxiliary+=.5*z@np.linalg.solve(e.cov,z)+e.aux_constant
        parts={'auxiliary':float(auxiliary)}
        for sample,sl in b.slices.items():
            if sample=='science':
                parts['science_known_window']=float(terms[sl][self.window].sum())
                parts['science_other']=float(terms[sl][~self.window].sum())
            else:parts[sample]=float(terms[sl].sum())
        error=sum(parts.values())-e.evaluate(x)['nll']
        if abs(error)>1e-8:raise ArithmeticError('Independent Poisson/Gaussian NLL mismatch')
        sl=b.slices['science'];groups={}
        for name,vector in components.items():
            n='ER' if name.startswith('er_') else name
            groups[n]=groups.get(n,0.)+float(vector[sl][self.window].sum())
        return dict(parts=parts,independent_nll_error=float(error),known_window_counts=groups,
            known_window_is_post_selection=True,parameters=values)

    def evaluate(self,hypothesis,folder,config,*,ledger):
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
        immutable(folder/'hypothesis.json',hypothesis.model_dump(mode='json'))
        common=dict(mechanism=hypothesis.mechanism,scenario=hypothesis.scenario,
            source_hash=self.contract['source_hash'],evaluator_version=EVALUATOR_VERSION,
            dataset_hash=self.contract['dataset_hash'],inference_tier='approximate_recast',
            all_constraints_satisfied=None,local_pvalue=None,global_pvalue=None,
            official_reproduction=False,joint_score=None)
        if hypothesis.mechanism in BLOCKERS:
            return dict(common,status='not_evaluable',reward=None,
                blockers=BLOCKERS[hypothesis.mechanism]+list(hypothesis.research.required_inputs),
                feedback='Research proposal retained. No registered complete evaluator; no background/DM score borrowed.',
                external_checks={'status':'not_evaluable','reason':'No validated process prediction'})
        baseline=self.null('reference',ledger);paired=self.null(hypothesis.scenario,ledger)
        dm=self.dm_forward(hypothesis.amplitude,ledger) if hypothesis.amplitude else None
        e=self.engine(hypothesis.scenario,dm)
        if dm:
            warm=dict(paired['evaluation']['parameters']);warm['signal_strength']=dm['result']['fitted_signal_count']
            fit=self.fit(e,folder/'profile',ledger,warm=warm)
            qpaired=2*(paired['evaluation']['nll']-fit['evaluation']['nll'])
            if qpaired < -1e-6:raise ArithmeticError('Nested DM fit worse than same-background H0')
            scale2=fit['evaluation']['parameters']['signal_strength']/dm['result']['reference_selected_count']
            ratio=np.sqrt(scale2)/dm['result']['amplitude_scale'] if dm['result']['amplitude_scale'] else 0.
            fitted_wave=dm['result']['fitted_max_partial_wave']*ratio
            if fitted_wave > .5+1e-12:raise ArithmeticError('Fitted finite-domain unitarity bound failed')
            try:xenon=crosscheck(hypothesis.amplitude,self.xenon,self.f.spinbank,scale2)
            except (NotImplementedError,ArithmeticError,ValueError) as exc:
                xenon=dict(status='not_evaluable',nll=None,full_response_nll=None,reason=str(exc))
            external=dict(XENON1T=xenon,Fermi_LAT=dict(status='not_evaluable',nll=None,
                reason='Nucleon F does not specify elementary annihilation channels, yields or populations'),
                CMS=dict(status='not_evaluable',nll=None,reason='No elementary production and validated acceptance'),
                IceCube_HESS=dict(status='not_evaluable',nll=None,reason='No capture/annihilation prediction'))
            physics=dict(amplitude_identity=hypothesis.amplitude.identity,
                active_chart_directions=dm['result']['active_chart_directions'],
                nr_operators=dm['result']['nr_operators'],amplitude_scale=float(np.sqrt(scale2)),
                fitted_max_partial_wave=float(fitted_wave),unitarity_scope='existing finite-domain necessary check',
                mass_GeV=hypothesis.amplitude.mass_GeV,delta_keV=hypothesis.amplitude.delta_keV)
        else:
            fit=paired;qpaired=None;physics=dict(amplitude_audit='not_applicable_known_detector/background_process')
            external=dict(status='not_applicable_to_detector_only_change',
                reason='No new extraterrestrial source or scattering amplitude; not an external pass')
        diag=self.diagnostics(e,fit['evaluation']['parameters'])
        base_diag=self.diagnostics(self.engine('reference'),baseline['evaluation']['parameters'])
        decomposition={k:2*(base_diag['parts'][k]-v) for k,v in diag['parts'].items()}
        terms=reward_terms(hypothesis,fit['evaluation']['nll'],baseline['evaluation']['nll'],
                           config.complexity_weight,config.extra_parameter_weight)
        if abs(sum(decomposition.values())-terms['likelihood_improvement'])>1e-8:raise ArithmeticError('Decomposition failed')
        result=dict(common,**terms,status='lz_conditional_scored',
            best_nll=fit['evaluation']['nll'],reference_nll=baseline['evaluation']['nll'],
            paired_background_nll=paired['evaluation']['nll'],paired_dm_improvement=qpaired,
            fitted_signal_count=fit['evaluation']['parameters']['signal_strength'],
            diagnostics=diag,improvement_by_sample=decomposition,external_checks=external,
            physics=physics,kkt=fit['kkt'],scenario_evidence=SCENARIOS[hypothesis.scenario]['evidence'],
            feedback='Compare science/window and controls separately; same conditional tail family remains uncalibrated.')
        immutable(folder/'fit.json',fit);immutable(folder/'result.json',result)
        self.verify_inputs();return result

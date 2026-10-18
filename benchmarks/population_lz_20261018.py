"""Bounded, frozen-data population check; no new interaction or data search.

Reprofiles ten retained three-spin amplitudes. Two 32-call DE rounds scan the
fixed-coupling Higgsino endothermic mass/splitting. Exothermic primordial Higgsino
is audited in log population, not granted a compensating free coupling.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,csv,time
import numpy as np
from scipy.optimize import differential_evolution
from scipy.special import logsumexp
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.f_nuclear import write,sha
from dm_discovery.scalar_search import ScalarForward
from dm_discovery.vector_search import VectorForward
from dm_discovery.spin_comparison import SharedForward,FrozenExperiment,replace_signal
from dm_discovery.lz_ec_measured import LogTensor
from dm_discovery.incoming_population import IncomingPopulation,population_audit
from dm_discovery.known_models import higgsino_transition
from dm_discovery.f_grammar import FCandidate,FBlock,candidate_audit
from dm_discovery.f_matching import term,compile_nr,matching_audit
from dm_discovery.physics import MN_GEV,GEV2_CM2
from three_spin_search_20261017 import parse,match,waves

ROOT=Path(__file__).resolve().parents[1]
def append(p,d):
    with p.open('a') as f:f.write(json.dumps(d,allow_nan=False)+'\n')

class Study:
    def __init__(self,out,continue_from=None):
        self.out=out;out.mkdir(parents=True,exist_ok=False)
        v=json.loads((ROOT/'logs/validation_summary.json').read_text());source=source_fingerprint(ROOT)
        if v['status']!='passed' or v['source_hash']!=source:raise ValueError('Validate current source before any scan')
        self.parent=continue_from
        self.forward=ScalarForward(ROOT);self.fw={0:self.forward}
        for spin,cls in ((.5,SharedForward),(1,VectorForward)):
            f=object.__new__(cls);f.__dict__.update(self.forward.__dict__);self.fw[spin]=f
        self.exp=FrozenExperiment(ROOT)
        with np.load(ROOT/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:dummy=LogTensor.from_coefficients(z['coefficients'],2)
        self.engine=self.exp.make(dummy);self.final_profiles=0;self.objective_profiles=0;self.calls=0
        cursor=self.parent;seen=set()
        while cursor:
            if str(cursor.resolve()) in seen:raise ValueError('Cyclic continuation')
            seen.add(str(cursor.resolve()))
            records=[json.loads(x) for x in (cursor/'profile_reservations.jsonl').read_text().splitlines()]
            self.final_profiles+=sum(not r['screen'] for r in records);self.objective_profiles+=sum(r['screen'] for r in records)
            path=cursor/'DE_reservations.jsonl'
            if path.exists():self.calls+=len(path.read_text().splitlines())
            parent=json.loads((cursor/'contract.json').read_text()).get('continue_from')
            cursor=Path(parent) if parent else None
        self.contract=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',
            dataset_hash=self.engine.dataset_hash,event_hash=self.exp.event_hash,background_hash=self.exp.background_hash,
            kernel_hash=self.forward.hash,nuclear_hash=self.forward.bank.hash,official_reproduction=False,global_pvalue=None,
            real_API_calls=0,toys=0,DE_budget=240,final_profile_budget=24,
            search='two fixed-particle 32-call DE rounds; no proof of global optimum',runner_sha256=sha(Path(__file__)),continue_from=str(self.parent) if self.parent else None)
        assert self.contract['dataset_hash']=='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e'
        assert self.exp.background_hash=='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d'
        write(out/'contract.json',self.contract);snapshot_sources(ROOT,out);write(out/'validation.json',v)
        warm=json.loads((ROOT/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json').read_text())['evaluation']['parameters']
        self.null=self.profile('null',0.,warm);write(out/'null.json',self.null)

    def profile(self,key,mu=None,warm=None,screen=False):
        start=dict(zip(self.engine.names,map(float,self.engine.initial)))
        if warm:start.update({k:v for k,v in warm.items() if k in start})
        j=self.engine.index['signal_strength'];start['signal_strength']=min(self.engine.upper[j],max(0.,start['signal_strength']))
        for retry in range(3):
            if screen:self.objective_profiles+=1
            else:
                if self.final_profiles>=24:raise RuntimeError('Final profile budget reached')
                self.final_profiles+=1
            append(self.out/'profile_reservations.jsonl',dict(key=key,retry=retry,screen=screen))
            fit=self.engine.profile(None if mu is None else {'signal_strength':mu},warm=start,max_evaluations=5000,tolerance=5e-5)
            append(self.out/'profile_records.jsonl',dict(key=key,retry=retry,screen=screen,converged=fit['converged'],kkt=fit['kkt'],nll=fit['evaluation']['nll'],evaluations=fit['optimizer_evaluations']))
            if fit['converged']:return fit
            start=fit['evaluation']['parameters']
        raise ArithmeticError('Nuisance fit unresolved')

    def replace(self,tensor,count=None):
        replace_signal(self.engine,tensor)
        if count is not None:self.engine.upper[self.engine.index['signal_strength']]=max(100.,1.01*count)

    def retained(self):
        cards=json.loads((ROOT/'benchmarks/three_spin_extension_delivery_final_20261017/amplitudes.json').read_text())
        rows=[];folder=self.out/'retained';folder.mkdir()
        for i,row in enumerate(cards):
            spin=row['spin'];c=parse(spin,row['candidate']);t,a,w=self.fw[spin](c)
            matching=match(c);wave=waves(c)
            with np.load(ROOT/f'benchmarks/population_forward_before_20261018/card_{i}.npz') as z:
                delta=float(abs(z['coefficients']-t.coefficients).max());rel=float(np.sum(abs(w-z['weights']))/np.sum(z['weights']))
            np.savez_compressed(folder/f'card_{i}.npz',coefficients=t.coefficients,weights=w)
            prior_path=ROOT/row['source']
            historic=json.loads((prior_path/('result.json' if (prior_path/'result.json').exists() else 'summary.json')).read_text())
            oldfit=(historic['best'] if 'best' in historic else historic)['fit']
            self.replace(t);fit=self.profile(f'retained_{i}',warm=oldfit['evaluation']['parameters'])
            q=2*(self.null['evaluation']['nll']-fit['evaluation']['nll']);mu=fit['evaluation']['parameters']['signal_strength']
            h=c.coefficient_GeV_minus2*np.sqrt(mu/a['reference_selected_count']);pw=wave['largest']*h/c.coefficient_GeV_minus2
            # Independent population rescaling through the full detector fold.
            small=c.model_copy(update={'population':IncomingPopulation(incoming_mass_fraction=.1)})
            st,sa,sw=self.fw[spin](small)
            item=dict(spin=spin,branch=row['branch'],mass_GeV=c.mass_GeV,delta_keV=c.delta_keV,
                previous_q=float(row['q']),q=q,delta_q=q-float(row['q']),
                previous_coefficient=float(row['fitted_coefficient_GeV_minus2']),coefficient_GeV_minus2=float(h),
                fit_kind='fixed retained mass/splitting/F shape, normalization and nuisance reprofiled',
                count=mu,forward_count=a['reference_selected_count'],old_new_log_tensor_error=delta,old_new_weight_l1=rel,
                fraction_point_one_count_ratio=sa['reference_selected_count']/a['reference_selected_count'],
                fraction_point_one_log_shape_error=float(abs(st.coefficients-t.coefficients).max()),
                same_signal_coefficient_at_fraction_point_one=float(h/np.sqrt(.1)),
                necessary_minimum_fraction_at_same_signal=(pw/.5)**2,
                partial_wave_at_fraction_one=pw,nr_error=matching['maximum_relative_error'])
            write(folder/f'card_{i}.json',dict(summary=item,fit=fit,matching=matching,unitarity=wave,forward=a,candidate=c.model_dump(mode='json')))
            rows.append(item);print(json.dumps(item),flush=True)
        write(self.out/'retained_comparison.json',rows);return rows

    def higgsino(self):
        pop=IncomingPopulation(mode='source_free_two_state',incoming_mass_fraction=None,age_seconds=4.35e17,decay_model='pure_higgsino_W_loop')
        trials=[];bestx=None;bestfit=None;rounds=[]
        if self.parent:
            old=[json.loads(x) for x in (self.parent/'DE_trials.jsonl').read_text().splitlines()]
            valid=[x for x in old if x['status']=='profiled']
            if valid:bestx=np.array(min(valid,key=lambda x:x['nll'])['x'])
        for round_index in range(2):
            rng=np.random.default_rng(20261018+round_index);bounds=np.array([[np.log10(500.001),np.log10(5000.)],[250.,399.]])
            initial=rng.uniform(bounds[:,0],bounds[:,1],(8,2))
            initial[0]=[np.log10(1080.),350.] if bestx is None else bestx
            warm=dict(self.null['evaluation']['parameters'])
            def objective(x):
                nonlocal warm,bestx,bestfit
                if self.calls>=240:raise RuntimeError('DE objective budget exceeded')
                self.calls+=1;row=dict(call=self.calls,round=round_index+1,x=np.asarray(x).tolist())
                append(self.out/'DE_reservations.jsonl',row)
                try:
                    c=higgsino_transition(mass_GeV=float(10**x[0]),delta_keV=float(x[1])).model_copy(update={'population':pop})
                    t,a,_=self.fw[.5](c);count=a['reference_selected_count'];self.replace(t,count)
                    fit=self.profile(f'DE_{self.calls}',count,warm,screen=True);warm=fit['evaluation']['parameters'];value=fit['evaluation']['nll']
                    row.update(status='profiled',nll=value,count=count,q=2*(self.null['evaluation']['nll']-value),population=population_audit(c))
                    if bestfit is None or value<bestfit['evaluation']['nll']:bestx=np.array(x);bestfit=fit
                except (ValueError,ArithmeticError,NotImplementedError) as ex:
                    value=1e100;row.update(status='unresolved',reason=str(ex),q=None)
                trials.append(row);append(self.out/'DE_trials.jsonl',row);return value
            differential_evolution(objective,bounds,init=initial,rng=rng,maxiter=3,polish=False,tol=0,atol=0,workers=1)
            if bestx is None:raise ArithmeticError('No resolved Higgsino profile')
            c=higgsino_transition(mass_GeV=float(10**bestx[0]),delta_keV=float(bestx[1])).model_copy(update={'population':pop})
            t,a,_=self.fw[.5](c);self.replace(t,a['reference_selected_count']);fit=self.profile(f'Higgsino_final_{round_index}',a['reference_selected_count'],bestfit['evaluation']['parameters'])
            nr=matching_audit(c,compile_nr(c)[0]);theory=candidate_audit(c)
            if theory['status']!='passed_finite_domain':raise ArithmeticError('Final Higgsino amplitude audit did not pass')
            # Ground population becomes one: prove same physical prediction as
            # prior conditional f=1, without reusing a historical likelihood.
            before=c.model_copy(update={'population':IncomingPopulation()});bt,ba,_=self.fw[.5](before)
            item=dict(round=round_index+1,mass_GeV=c.mass_GeV,delta_keV=c.delta_keV,count=a['reference_selected_count'],
                q=2*(self.null['evaluation']['nll']-fit['evaluation']['nll']),fit=fit,matching=nr,theory=theory,
                population=population_audit(c),before_after_count_relative_error=abs(ba['reference_selected_count']/a['reference_selected_count']-1),
                before_after_log_tensor_error=float(abs(bt.coefficients-t.coefficients).max()),candidate=c.model_dump(mode='json'))
            rounds.append(item);write(self.out/f'higgsino_round_{round_index+1}.json',item)
            print('HIGGSINO',round_index+1,c.mass_GeV,c.delta_keV,item['q'],flush=True)
        # Exothermic counterfactual at the standard 1080/-350 point. The old
        # population assumption is recorded, without claiming a converged fit
        # for a grossly excessive fixed expected count.
        ex=higgsino_transition(delta_keV=-350);et,ea,_=self.fw[.5](ex)
        ep=population_audit(ex.model_copy(update={'population':pop}))
        logcount=np.log(ea['reference_selected_count'])+ep['log_incoming_mass_fraction']
        write(self.out/'higgsino_exothermic.json',dict(conditional_f1_count=ea['reference_selected_count'],
            population=ep,log_selected_count=logcount,source_free_likelihood='null up to an exponentially negligible fixed-rate contribution',
            q=0.,mass_splitting_identifiable_from_this_signal=False,exact_zero_claim=False,
            note='No DE of an empty signal, and no arbitrary normalization to replace decayed heavy states. Regeneration unsupported.'))
        return rounds[-1],trials

    def loop_sensitivity(self,best):
        c=FCandidate.model_validate(best['candidate']);t,a,_=self.fw[.5](c);m=c.mass_GeV
        # Literature upper benchmark, not a new loop calculation or a prior:
        # Hill/Solon 1309.4092 Eq.5, pure heavy doublet SI <=1e-48 cm^2.
        # Use p=n O1 and report its response assumptions explicitly.
        sigma=1e-48;reduced=m*MN_GEV/(m+MN_GEV);h=np.sqrt(np.pi*sigma/(reduced**2*GEV2_CM2))
        elastic=FCandidate(name='loop_SI_response_diagnostic',mass_GeV=m,species='Dirac',coefficient_GeV_minus2=float(h),blocks=(FBlock(contact=term('SS')),))
        coef,_=compile_nr(elastic);actual=abs(coef(-np.array([1e-12]))[0,0,0]);elastic=elastic.model_copy(update={'coefficient_GeV_minus2':float(h*h/actual)})
        lt,la,_=self.fw[.5](elastic)
        from dm_discovery.incoherent_signal import IncoherentSignalBank
        from dm_discovery.schemas import digest
        total=a['reference_selected_count']+la['reference_selected_count']
        self.replace(t,total)
        self.engine.bank['ordinary']=IncoherentSignalBank(self.engine.bank['ordinary'],-1,[t,lt],[a['reference_selected_count'],la['reference_selected_count']])
        self.engine.likelihood_hash=digest(dict(parent=self.engine.likelihood_hash,elastic=lt.coefficients.tolist(),counts=[a['reference_selected_count'],la['reference_selected_count']],mixture='exact incoherent at each nuisance point'))
        fit=self.profile('elastic_loop_SI_envelope',total,best['fit']['evaluation']['parameters'])
        result=dict(sigma_SI_cm2=sigma,source='https://arxiv.org/pdf/1309.4092 Eq.5',
            interpretation='fixed p=n leading O1 response sensitivity using a normalized Dirac SS proxy; nuclear O1 response independent of that external label; not full EW or Majorana matching',
            inelastic_count=a['reference_selected_count'],elastic_count=la['reference_selected_count'],combined_count=total,
            q_without=best['q'],q_with=2*(self.null['evaluation']['nll']-fit['evaluation']['nll']),fit=fit,
            combination='incoherent event rates: distinct final dark states; no amplitude interference',
            mass_splitting_reoptimized=False,full_loop_prediction=False)
        write(self.out/'elastic_loop_sensitivity.json',result);return result

    def run(self,finish_only=False):
        if self.parent:
            retained=json.loads((self.parent/'retained_comparison.json').read_text())
            write(self.out/'retained_comparison.json',retained)
            write(self.out/'retained_provenance.json',dict(source_run=str(self.parent),source_contract=json.loads((self.parent/'contract.json').read_text()),reprofiled_again=False))
        else:retained=self.retained()
        if finish_only:
            best=json.loads((self.parent/'higgsino_round_2.json').read_text());trials=[]
            write(self.out/'higgsino_provenance.json',dict(source_run=str(self.parent),reoptimized=False,best=best))
        else:best,trials=self.higgsino()
        loops=self.loop_sensitivity(best)
        completed=[];profiles=[];cursor=self.out;seen=set()
        while cursor:
            if str(cursor.resolve()) in seen:raise ValueError('Cyclic run provenance')
            seen.add(str(cursor.resolve()))
            for name,rows in (('DE_trials.jsonl',completed),('profile_records.jsonl',profiles)):
                path=cursor/name
                if path.exists():rows.extend(json.loads(x) for x in path.read_text().splitlines())
            parent=json.loads((cursor/'contract.json').read_text()).get('continue_from')
            cursor=Path(parent) if parent else None
        write(self.out/'summary.json',dict(**self.contract,status='completed',retained_cards=len(retained),DE_objective_calls=self.calls,
            completed_DE_calls=len(completed),interrupted_DE_reservations=self.calls-len(completed),
            distinct_DE_parameter_points=len({tuple(x['x']) for x in completed}),
            completed_profile_attempts=len(profiles),optimizer_evaluations=sum(x['evaluations'] for x in profiles),
            DE_profiles=self.objective_profiles,final_profiles=self.final_profiles,
            unresolved_DE_calls=sum(r['status']!='profiled' for r in completed),
            maximum_retained_delta_q=max(abs(r['delta_q']) for r in retained),
            maximum_old_new_weight_l1=max(r['old_new_weight_l1'] for r in retained),
            higgsino_best={k:best[k] for k in ('mass_GeV','delta_keV','q','count')},loop_q_shift=loops['q_with']-loops['q_without']))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--continue-from',type=Path);p.add_argument('--finish-only',action='store_true');args=p.parse_args();Study(args.output,args.continue_from).run(args.finish_only)

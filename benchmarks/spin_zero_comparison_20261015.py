"""Bounded spin comparison and separately defined conditional null pilot."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,time
import numpy as np
from scipy.optimize import differential_evolution
from scipy.special import xlogy,gammaln
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.spin_zero import ScalarCandidate,scalar_matching_audit,scalar_unitarity
from dm_discovery.spin_comparison import (SharedForward,FrozenExperiment,make_candidate,
    replace_signal,BASE_BOUNDS,FAMILIES,PARAMETERS,complexity_cost)
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_matching import compile_nr,matching_audit
from dm_discovery.f_transitions import transition_check
from dm_discovery.physics import MN_GEV
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.f_nuclear import sha,write
from dm_discovery.schemas import digest
from dm_discovery.lz_ec_measured import LogTensor

ROOT=Path(__file__).resolve().parents[1]
VERSION='spin-zero-study-1.0.1'

def append(path,row):
    with Path(path).open('a') as f:f.write(json.dumps(row,allow_nan=False)+'\n');f.flush()

def match(card):
    return scalar_matching_audit(card) if isinstance(card,ScalarCandidate) else matching_audit(card,compile_nr(card)[0])

def unitarity(card):
    if isinstance(card,ScalarCandidate):return scalar_unitarity(card)
    rows=[]
    for nucleon in ('proton','neutron'):
        for J in (8,12,16):
            r=transition_check(lambda p:card.matrix(p,nucleon),card.mass_GeV,
                card.mass_GeV+card.delta_keV*1e-6,MN_GEV,j_max=J)
            if all(p['status']!='numerical_unresolved' for p in r['points']):break
        if any(p['status']=='numerical_unresolved' for p in r['points']):raise ArithmeticError('Fermion partial-wave convergence failed')
        rows.extend(dict(p,nucleon=nucleon) for p in r['points'])
    return dict(points=rows,largest=max(p['max_abs_eigenvalue'] for p in rows),full_s_matrix_certificate=False,
                domain='same kinetic energies .001/.01/.1 GeV, necessary tree block bound')

class Study:
    def __init__(self,out,*,existing=False):
        self.out=Path(out)
        if not existing:self.out.mkdir(parents=True,exist_ok=False)
        self.source=source_fingerprint(ROOT)
        validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
        if validation['status']!='passed' or validation['source_hash']!=self.source:raise ValueError('Run full validation before scan')
        previous=json.loads((ROOT/'logs/spin_zero_before_20261015/preservation.json').read_text())
        for p,h in previous.items():
            if p in ('src/dm_discovery/__init__.py','logs/validation_summary.json'):continue
            if sha(ROOT/p)!=h:raise ValueError('Frozen pre-existing dependency changed: '+p)
        self.forward=SharedForward(ROOT);self.experiment=FrozenExperiment(ROOT)
        self.profiles=[];self.audits=[];self.results=[];self.de_calls=0
        if existing:
            self.profiles=json.loads((self.out/'profiles.json').read_text())
            self.audits=json.loads((self.out/'audits.json').read_text())
            self.results=json.loads((self.out/'results.json').read_text())
            self.de_calls=sum(1 for p in self.out.rglob('reservations.jsonl') for _ in p.open())
        contract=dict(version=VERSION,evaluator_version=EVALUATOR_VERSION,source_hash=self.source,
            runner_sha256=sha(Path(__file__)),event_hash=self.experiment.event_hash,
            background_hash=self.experiment.background_hash,kernel_hash=self.forward.hash,nuclear_hash=self.forward.bank.hash,
            background='neutron_tagged; joint_SM for finalists',families=list(FAMILIES),bounds=BASE_BOUNDS,
            mixed_extra_bounds=[-2,2],mixed_scaling={'scalar_P':.02,'fermion_AA':1e-4},population=8,generations=1,
            main_seeds=[20261015,20261016],pilot_seed=20261101,toy_seed=20261102,toys=8,
            pilot_families=['mixed'],pilot_finalists_per_spin=2,main_finalists_per_family=2,
            maxima=dict(DE=1600,profiles=4000,full_audits=80),
            expected_DE_calls=544,main_search_global_calibrated=False,local_pvalue=None,global_pvalue=None,
            inference_tier='approximate_recast',toy_tier='synthetic_test',real_API_calls=0,
            independent_parameter_names=list(PARAMETERS)+['relative_secondary_if_mixed','profiled_signal_strength'],
            penalty='0.15*(number of structures + number of F shape coefficients); common m/delta/pn cost omitted',
            pilot_statistic='max final q across two spins after the identical finite mixed-family search; null q=0 included',
            toy_conditioning='all five samples Poisson fluctuated; calibration auxiliaries fixed; plugin background-only generator',
            historical_selection='families/ranges informed by prior real data; pilot does not calibrate historical/adaptive selection',
            reused_banks='every old source/test dependency preserved except version; input and output hashes checked; no old scores reused')
        if existing:
            # JSON normalizes tuples to lists. Compare serialized contracts,
            # keeping every scientific input and budget check intact.
            saved=json.loads((self.out/'contract.json').read_text())
            expected=json.loads(json.dumps(contract))
            original_sha='b6b59d9f072e9952c82084ffa81b6c67cbbdd5705d505dc026ec290420dc926b'
            if saved.get('version')=='spin-zero-study-1.0.0' and saved.get('runner_sha256')==original_sha:
                original=ROOT/'benchmarks/spin_zero_comparison_original_20261015.py'
                if sha(original)!=original_sha:raise ValueError('Original runner archive changed')
                expected['version']=saved['version'];expected['runner_sha256']=original_sha
            if saved!=expected:raise ValueError('Study contract changed; do not reset budgets')
            append(self.out/'resume_contract_checks.jsonl',dict(original_runner=saved['runner_sha256'],
                current_runner=contract['runner_sha256'],source_hash=self.source,scientific_contract_unchanged=True,
                preserved_DE_calls=self.de_calls,preserved_profile_starts=len(self.profiles),
                reason='JSON list/tuple comparison repair; old contract and runner retained'))
        else:
            write(self.out/'contract.json',contract);snapshot_sources(ROOT,self.out)
            write(self.out/'validation.json',validation);write(self.out/'dependency_revalidation.json',previous)
        self.contract=contract
        with np.load(ROOT/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:self.dummy=LogTensor.from_coefficients(z['coefficients'],2)

    def profile(self,e,key,fixed=None,warm=None):
        start=dict(zip(e.names,map(float,e.initial)))
        if warm:start.update({k:v for k,v in warm.items() if k in start})
        j=e.index['signal_strength'];start['signal_strength']=min(max(start['signal_strength'],e.lower[j]),e.upper[j])
        for attempt in range(3):
            if len(self.profiles)>=4000:raise RuntimeError('Profile-start budget exhausted')
            reservation=dict(key=key,attempt=attempt+1,start_id=len(self.profiles)+1)
            append(self.out/'profile_reservations.jsonl',reservation);t=time.monotonic()
            fit=e.profile(fixed,warm=start,max_evaluations=5000,tolerance=5e-5)
            record=dict(reservation,seconds=time.monotonic()-t,converged=fit['converged'],kkt=fit['kkt'],calls=fit['optimizer_evaluations'])
            self.profiles.append(record);write(self.out/'profiles.json',self.profiles)
            path=self.out/'profile_attempts';path.mkdir(exist_ok=True);write(path/f'{len(self.profiles):04d}.json',fit)
            if fit['converged']:
                x=np.array([fit['evaluation']['parameters'][n] for n in e.names]);mu=e.prediction(x)[0]
                independent=float(np.sum(mu-xlogy(e.counts,mu)+gammaln(e.counts+1))+e._compute(x)[3])
                err=abs(independent-fit['evaluation']['nll'])
                if err>1e-8:raise ArithmeticError('Independent NLL disagreement')
                fit['independent_nll_error']=err;return fit
            start=fit['evaluation']['parameters']
        raise ArithmeticError('Unresolved nuisance profile after three recorded starts')

    def final(self,e,card,key,null,family,warm):
        if len(self.audits)>=80:raise RuntimeError('Full physics-audit ceiling exhausted')
        path=self.out/key;path.mkdir(parents=True,exist_ok=False)
        write(path/'candidate.json',card.model_dump(mode='json'))
        self.audits.append(dict(key=key,status='reserved'));write(self.out/'audits.json',self.audits)
        try:
            nr=match(card);wave=unitarity(card);write(path/'matching.json',nr);write(path/'unitarity.json',wave)
            signal,forward,weights=self.forward(card);direct,_,_=self.forward(card,direct=True)
            err=float(np.max(abs(signal.coefficients-direct.coefficients)))
            if err>1e-8:raise ArithmeticError('Fast/direct logarithmic response mismatch')
            count=forward['reference_selected_count'];largest=wave['largest'];upper=(.5/largest)**2*count if largest else 100.
            replace_signal(e,signal,upper);fit=self.profile(e,key,warm=warm)
            q=2*(null['evaluation']['nll']-fit['evaluation']['nll'])
            if q < -1e-6:raise ArithmeticError('Nested alternative worse than null')
            mu=fit['evaluation']['parameters']['signal_strength'];scale=float(np.sqrt(mu/count))
            if largest*scale>.5*(1+1e-10):raise ArithmeticError('Final normalization violates tested bound')
            result=dict(status='scored',q=max(0.,q),reward=max(0.,q)-complexity_cost(family),penalty=complexity_cost(family),
                selected_signal_count=mu,coefficient_GeV_minus2=card.coefficient_GeV_minus2*scale,
                fitted_partial_wave=largest*scale,signal_upper_from_unitarity=upper,forward=forward,
                matching_error=nr['maximum_relative_error'],response_log_coefficient_error=err,
                fit=fit,candidate=card.model_dump(mode='json'),source_hash=self.source,evaluator_version=EVALUATOR_VERSION,
                dataset_hash=e.dataset_hash,inference_tier=e.spec.inference_tier,local_pvalue=None,global_pvalue=None)
            np.savez_compressed(path/'signal.npz',coefficients=signal.coefficients,energy_weights=weights)
        except (ValueError,ArithmeticError,NotImplementedError) as exc:result=dict(status='unresolved',reward=None,q=None,reason=str(exc))
        write(path/'result.json',result);self.audits[-1].update(status=result['status']);write(self.out/'audits.json',self.audits)
        print(json.dumps(dict(stage='final',key=key,q=result.get('q'),reward=result.get('reward'),reason=result.get('reason'))),flush=True)
        return result

    def dataset(self,name,counts=None):
        path=self.out/name;path.mkdir(parents=True,exist_ok=False);e=self.experiment.make(self.dummy,counts=counts)
        warm=json.loads((ROOT/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json').read_text())['evaluation']['parameters']
        null=self.profile(e,name+'/null',{'signal_strength':0.},warm)
        write(path/'null.json',null);write(path/'counts.json',dict(counts=e.counts.tolist(),dataset_hash=e.dataset_hash,event_hash=self.experiment.event_hash))
        return e,null

    def search(self,e,null,name,families,seed):
        output=[]
        for spin in (0,.5):
            for family in families:
                key=f'{name}/spin{spin}/{family}';path=self.out/key;path.mkdir(parents=True,exist_ok=False)
                bounds=list(BASE_BOUNDS)+([(-2.,2.)] if family=='mixed' else [])
                # Identical seeds/populations across spins. Deliberately broad
                # delta coverage plus one shared endothermic start, not the
                # historical best-fit parameter vector.
                rng=np.random.default_rng(seed+FAMILIES.index(family));bb=np.array(bounds)
                pop=rng.uniform(bb[:,0],bb[:,1],(8,len(bounds)));pop[0]=[3.,350.,1.,0.]+([0.] if family=='mixed' else [])
                pop[1]=[3.,0.,1.,0.]+([.5] if family=='mixed' else [])
                write(path/'policy.json',dict(spin=spin,family=family,bounds=bounds,population=pop.tolist(),seed=seed+FAMILIES.index(family),generations=1,finalists=2))
                rows=[];warm=dict(null['evaluation']['parameters']);warm['signal_strength']=.8
                def objective(x):
                    nonlocal warm
                    if self.de_calls>=1600 or len(rows)>=16:raise RuntimeError('DE budget exhausted')
                    self.de_calls+=1;row=dict(call=len(rows)+1,x=np.asarray(x).tolist());append(path/'reservations.jsonl',row);t=time.monotonic()
                    try:
                        c=make_candidate(spin,family,x);nr=match(c);signal,fwd,_=self.forward(c);replace_signal(e,signal)
                        fit=self.profile(e,key+f'/trial{row["call"]}',warm=warm);warm=fit['evaluation']['parameters']
                        q=2*(null['evaluation']['nll']-fit['evaluation']['nll'])
                        if q < -1e-6:raise ArithmeticError('Screening alternative worse than null')
                        score=max(0.,q)-complexity_cost(family)
                        row.update(status='screening_only',score=score,q=q,parameters=warm,candidate=c.model_dump(mode='json'),nr_error=nr['maximum_relative_error'],forward=fwd)
                        value=-score
                    except (ArithmeticError,NotImplementedError,ValueError) as exc:
                        row.update(status='unscored',score=None,reason=str(exc));value=1e6
                    row['seconds']=time.monotonic()-t;rows.append(row);append(path/'trials.jsonl',row)
                    print(json.dumps(dict(stage='DE',key=key,call=row['call'],score=row['score'],reason=row.get('reason'))),flush=True)
                    return value
                de=differential_evolution(objective,bounds,init=pop,rng=rng,maxiter=1,polish=False,tol=0,atol=0,workers=1,updating='immediate')
                valid=sorted([r for r in rows if r['score'] is not None],key=lambda r:r['score'],reverse=True);finals=[];seen=set()
                for r in valid:
                    h=digest(r['candidate'])
                    if h in seen:continue
                    seen.add(h);idx=len(finals)+1
                    c=(ScalarCandidate if spin==0 else FCandidate).model_validate(r['candidate'])
                    result=self.final(e,c,key+f'/final{idx}',null,family,r['parameters'])
                    finals.append(dict(x=r['x'],trial=r['call'],result=result,path=key+f'/final{idx}'))
                    if len(finals)>=2:break
                scored=[f for f in finals if f['result']['reward'] is not None]
                summary=dict(key=key,spin=spin,family=family,seed=seed,DE_calls=len(rows),
                    valid_screens=len(valid),DE_success=bool(de.success),global_optimum_certified=False,
                    finalists=finals,best=max(scored,key=lambda f:f['result']['reward']) if scored else None)
                write(path/'summary.json',summary);output.append(summary);self.results.append(summary);write(self.out/'results.json',self.results)
        return output

    def main(self):
        e,null=self.dataset('observed')
        for i,seed in enumerate(self.contract['main_seeds']):self.search(e,null,f'observed/round{i+1}',FAMILIES,seed)
        write(self.out/'main_complete.json',dict(DE_calls=self.de_calls,profile_starts=len(self.profiles),audits=len(self.audits)))

    def pilot(self):
        e,null=self.dataset('pilot_observed');observed=self.search(e,null,'pilot_observed/search',['mixed'],self.contract['pilot_seed'])
        statistic=lambda rows:max([0.]+[f['result']['q'] for r in rows for f in r['finalists'] if f['result']['q'] is not None])
        qobs=statistic(observed);generating=np.array(null['evaluation']['expected']);rng=np.random.default_rng(self.contract['toy_seed']);rows=[]
        write(self.out/'pilot_generator.json',dict(expected=generating.tolist(),parameters=null['evaluation']['parameters'],seed=self.contract['toy_seed'],conditional_auxiliaries=True))
        for i in range(self.contract['toys']):
            name=f'toy_{i+1:02d}';counts=rng.poisson(generating);te,tn=self.dataset(name,counts)
            r=self.search(te,tn,name+'/search',['mixed'],self.contract['pilot_seed']);q=statistic(r)
            good=[(f['result']['q'],rr['spin'],f) for rr in r for f in rr['finalists'] if f['result']['q'] is not None]
            best=max(good,key=lambda x:x[0]) if good else None
            rows.append(dict(toy=i+1,q=q,exceeds_observed=q>=qobs,selected_spin=best[1] if best else None,
                all_spins_have_scored_finalists=all(rr['best'] is not None for rr in r),sample_counts={s.name:sum(s.counts) for s in te.spec.samples}))
            write(self.out/'pilot_progress.json',dict(observed_q=qobs,rows=rows))
        write(self.out/'pilot_summary.json',dict(observed_q=qobs,toys=len(rows),exceedances=sum(r['exceeds_observed'] for r in rows),
            rows=rows,local_pvalue=None,global_pvalue=None,inference_tier='synthetic_test',
            interpretation='8 conditional plugin toys are diagnostic only; no small-p estimate or calibration of broader/historical search'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',choices=['main','pilot'],required=True);p.add_argument('--existing',action='store_true');a=p.parse_args()
    s=Study(a.output,existing=a.existing)
    getattr(s,a.stage)()

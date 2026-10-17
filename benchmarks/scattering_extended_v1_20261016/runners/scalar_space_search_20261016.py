"""Finite 45-cell scalar search. No claim of exhaustive continuous inference."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,time
import numpy as np
from scipy.optimize import differential_evolution
from scipy.special import xlogy,gammaln
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.scalar_space import ScalarSpace,supports,matching_check,unitarity_check
from dm_discovery.scalar_search import ScalarForward,make,bounds,penalty,BRANCHES,parameter_count
from dm_discovery.spin_comparison import FrozenExperiment,replace_signal
from dm_discovery.lz_ec_measured import LogTensor
from dm_discovery.search import source_fingerprint,snapshot_sources
from dm_discovery.f_nuclear import sha,write
ROOT=Path(__file__).resolve().parents[1]

def append(path,data):
    with Path(path).open('a') as f:f.write(json.dumps(data,allow_nan=False)+'\n');f.flush()

class Run:
    def __init__(self,out):
        self.out=Path(out);self.out.mkdir(parents=True,exist_ok=False);self.source=source_fingerprint(ROOT)
        v=json.loads((ROOT/'logs/validation_summary.json').read_text())
        if v['status']!='passed' or v['source_hash']!=self.source:raise ValueError('Validate exact current source before scan')
        self.forward=ScalarForward(ROOT);self.exp=FrozenExperiment(ROOT);self.profiles=0;self.objectives=0;self.audits=0;self.results=[];self.nested_repairs=0
        with np.load(ROOT/'benchmarks/f_de_metadata_verified_20261013/candidate_01/signal.npz') as z:self.dummy=LogTensor.from_coefficients(z['coefficients'],2)
        self.engine=self.exp.make(self.dummy);self.metadata=dict(source_hash=self.source,evaluator_version=EVALUATOR_VERSION,
            event_hash=self.exp.event_hash,dataset_hash=self.engine.dataset_hash,background_hash=self.exp.background_hash,
            kernel_hash=self.forward.hash,nuclear_hash=self.forward.bank.hash,inference_tier='approximate_recast',local_pvalue=None,global_pvalue=None)
        contract=dict(self.metadata,runner_sha256=sha(Path(__file__)),supports=[list(s) for s in supports()],branches=BRANCHES,
            max_DE_calls=1000,max_final_audits=60,baseline_expected_calls=720,population=8,generations=1,seed=20261016,
            F='independent (a+b*x) for each p/n direction; complex transition coefficients; coefficient vector normalized',
            nuclear_scope='only validated leading O1/O7/O10; all four SPVA supports, not all d<=8 amplitudes',
            reward='q-0.05*grammar_parameter_count; not AIC/BIC/evidence; also report raw q',
            complete_continuous_search=False,complete_scalar_search=False,real_API_calls=0,
            preserved_inputs='same observations, background, detector and nuclear banks; new amplitude source only')
        write(self.out/'contract.json',contract);snapshot_sources(ROOT,self.out);write(self.out/'validation.json',v)
        warm=json.loads((ROOT/'benchmarks/sm_comparison_v1_20261015/neutron_tagged/null/fit.json').read_text())['evaluation']['parameters']
        self.null=self.profile(self.engine,'null',fixed={'signal_strength':0.},warm=warm);write(self.out/'null.json',self.null)

    def profile(self,e,key,fixed=None,warm=None):
        start=dict(zip(e.names,map(float,e.initial)))
        if warm:start.update({k:v for k,v in warm.items() if k in start})
        j=e.index['signal_strength'];start['signal_strength']=min(max(start['signal_strength'],e.lower[j]),e.upper[j])
        for attempt in range(3):
            if self.profiles>=3000:raise RuntimeError('Profile budget exhausted')
            self.profiles+=1;append(self.out/'profile_reservations.jsonl',dict(id=self.profiles,key=key,attempt=attempt+1))
            fit=e.profile(fixed,warm=start,max_evaluations=5000,tolerance=5e-5)
            if fit['converged']:
                x=np.array([fit['evaluation']['parameters'][n] for n in e.names]);mu=e.prediction(x)[0]
                independent=float(np.sum(mu-xlogy(e.counts,mu)+gammaln(e.counts+1))+e._compute(x)[3]);err=abs(independent-fit['evaluation']['nll'])
                if err>1e-8:raise ArithmeticError('Independent NLL check failed')
                fit['independent_nll_error']=err
            append(self.out/'profiles.jsonl',dict(id=self.profiles,key=key,attempt=attempt+1,converged=fit['converged'],kkt=fit['kkt'],calls=fit['optimizer_evaluations'],nll=fit['evaluation']['nll']))
            if fit['converged']:return fit
            path=self.out/'failed_profiles';path.mkdir(exist_ok=True);write(path/f'{self.profiles:04}.json',fit);start=fit['evaluation']['parameters']
        raise ArithmeticError('Unresolved nuisance profile')

    def alternative(self,e,key,warm,null):
        fit=self.profile(e,key,warm=warm)
        if fit['evaluation']['nll']>null['evaluation']['nll']+1e-6:
            self.nested_repairs+=1
            restart=dict(null['evaluation']['parameters']);restart['signal_strength']=min(.1,e.upper[e.index['signal_strength']])
            fit=self.profile(e,key+'/null_restart',warm=restart)
        if fit['evaluation']['nll']>null['evaluation']['nll']+1e-6:raise ArithmeticError('Nested alternative remains worse than null; unresolved')
        return fit

    def final(self,c,key,support,branch,warm):
        if self.audits>=60:raise RuntimeError('Final physics audit budget exhausted')
        self.audits+=1;path=self.out/key;path.mkdir(parents=True,exist_ok=False);write(path/'candidate.json',c.model_dump(mode='json'))
        try:
            match=matching_check(c);wave=unitarity_check(c);signal,fwd,w=self.forward(c);direct,_,_=self.forward(c,direct=True)
            err=float(np.max(abs(signal.coefficients-direct.coefficients)))
            if err>1e-8:raise ArithmeticError('Independent detector folding mismatch')
            count=fwd['reference_selected_count'];upper=(.5/wave['largest'])**2*count if wave['largest'] else 100.
            replace_signal(self.engine,signal,upper);fit=self.alternative(self.engine,key,warm,self.null);mu=fit['evaluation']['parameters']['signal_strength']
            q=max(0.,2*(self.null['evaluation']['nll']-fit['evaluation']['nll']));scale=float(np.sqrt(mu/count))
            if wave['largest']*scale>.5*(1+1e-10):raise ArithmeticError('Fitted normalization fails necessary bound')
            result=dict(self.metadata,status='scored',q=q,reward=q-penalty(support,branch),penalty=penalty(support,branch),
                support=list(support),branch=branch,candidate=c.model_dump(mode='json'),selected_signal_count=mu,
                coefficient_GeV_minus2=c.coefficient_GeV_minus2*scale,fitted_partial_wave=wave['largest']*scale,
                nr_error=match['maximum_relative_error'],forward=fwd,fold_error=err,fit=fit)
            write(path/'matching.json',match);write(path/'unitarity.json',wave);np.savez_compressed(path/'signal.npz',coefficients=signal.coefficients,weights=w)
        except (ValueError,ArithmeticError,NotImplementedError) as exc:result=dict(self.metadata,status='unresolved',q=None,reward=None,reason=str(exc),support=list(support),branch=branch)
        write(path/'result.json',result);return result

    def cell(self,support,branch,seed,label,popsize=8,generations=1):
        key=label+'/'+branch+'/'+'_'.join(support);path=self.out/key;path.mkdir(parents=True,exist_ok=False)
        bb=np.array(bounds(support,branch));rng=np.random.default_rng(seed);pop=rng.uniform(bb[:,0],bb[:,1],(popsize,len(bb)))
        # One simple shared start. No copied historical best-fit parameter vector.
        pop[0,0]=3.;offset=1 if branch=='elastic' else 2
        if branch!='elastic':pop[0,1]=350. if branch=='endothermic' else -100.
        pop[0,offset:]=0.;stride=4 if branch=='elastic' else 8
        for i in range(len(support)):pop[0,offset+stride*i]=pop[0,offset+stride*i+2]=1.
        write(path/'policy.json',dict(support=support,branch=branch,seed=seed,bounds=bb.tolist(),initial=pop.tolist(),generations=generations,parameter_count=parameter_count(support,branch)))
        rows=[];warm=dict(self.null['evaluation']['parameters']);warm['signal_strength']=.8
        def objective(x):
            nonlocal warm
            if self.objectives>=1000:raise RuntimeError('DE budget exhausted')
            self.objectives+=1;row=dict(global_call=self.objectives,call=len(rows)+1,x=np.asarray(x).tolist());append(path/'reservations.jsonl',row);start=time.monotonic()
            try:
                c=make(support,branch,x);match=matching_check(c);signal,fwd,_=self.forward(c);replace_signal(self.engine,signal)
                fit=self.alternative(self.engine,key+f'/trial{row["call"]}',warm,self.null);warm=fit['evaluation']['parameters']
                q=max(0.,2*(self.null['evaluation']['nll']-fit['evaluation']['nll']));score=q-penalty(support,branch)
                row.update(status='screening_only',q=q,reward=score,parameters=warm,candidate=c.model_dump(mode='json'),nr_error=match['maximum_relative_error'])
                value=-score
            except (ValueError,ArithmeticError,NotImplementedError) as exc:
                row.update(status='unscored',q=None,reward=None,reason=str(exc));value=1e6
            row['seconds']=time.monotonic()-start;rows.append(row);append(path/'trials.jsonl',row);return value
        fit=differential_evolution(objective,bb,init=pop,rng=rng,maxiter=generations,polish=False,tol=0,atol=0,workers=1,updating='immediate')
        valid=sorted([r for r in rows if r['q'] is not None],key=lambda r:r['q'],reverse=True);final=None
        if valid:
            r=valid[0];final=self.final(ScalarSpace.model_validate(r['candidate']),key+'/final',support,branch,r['parameters'])
        result=dict(key=key,support=list(support),branch=branch,DE_calls=len(rows),valid_screens=len(valid),DE_converged=bool(fit.success),global_optimum_certified=False,best=final)
        write(path/'summary.json',result);self.results.append(result);write(self.out/'results.json',self.results)
        print(json.dumps(dict(key=key,calls=self.objectives,valid=len(valid),q=final.get('q') if final else None,reason=final.get('reason') if final else 'no scored proposal')),flush=True)
        return result

    def run(self):
        for bi,branch in enumerate(BRANCHES):
            for i,support in enumerate(supports()):self.cell(support,branch,20261016+100*bi+i,'round1')
        # A second seed for all four structures in every kinematic branch.
        for i,branch in enumerate(BRANCHES):self.cell(('S','P','V','A'),branch,20262016+i,'round2',popsize=8,generations=2)
        # Refine best q in each branch with a fresh finite DE run.
        for i,branch in enumerate(BRANCHES):
            choices=[r for r in self.results if r['branch']==branch and r['best'] and r['best']['status']=='scored']
            if choices:
                best=max(choices,key=lambda r:r['best']['q']);self.cell(tuple(best['support']),branch,20263016+i,'round3',popsize=12,generations=3)
        summary=dict(self.metadata,DE_calls=self.objectives,profile_starts=self.profiles,full_audits=self.audits,nested_restarts=self.nested_repairs,
            first_round_cells=45,completed_cells=len(self.results),real_API_calls=0,complete_continuous_search=False,complete_scalar_nuclear_search=False,
            best_raw_q=max((r['best'] for r in self.results if r['best'] and r['best']['status']=='scored'),key=lambda x:x['q']))
        write(self.out/'summary.json',summary);print(json.dumps({k:v for k,v in summary.items() if k!='best_raw_q'},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();Run(a.output).run()

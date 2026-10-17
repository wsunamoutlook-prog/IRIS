"""Two bounded DA/O3 searches, only where every unavailable isotope is closed."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,time
import numpy as np
from scipy.optimize import differential_evolution
from scalar_space_search_20261016 import Run,ROOT,append
from scalar_space_finish_20261016 import fixed_gcn
from scalar_closed_xe_20261016 import Forward,closure
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm,matching_check
from dm_discovery.f_grammar import Expression
from dm_discovery.spin_comparison import replace_signal
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import C_KMS
from dm_discovery.schemas import Halo
from dm_discovery.f_nuclear import write,sha

def make(x):
    m=10**x[0];halo=Halo();v=(halo.vesc_kms+halo.vlab_kms)/C_KMS
    gm=v*v/(np.sqrt(1-v*v)*(1+np.sqrt(1-v*v)));d={}
    for iso in nuclei('Xe'):
        n=iso['nuclear_mass_GeV'];d[iso['A']]=2*m*n*gm/(np.sqrt((m+n)**2+2*m*n*gm)+m+n)*1e6
    lo=d[126]+.1;hi=min(400.,d[136]-.1);delta=lo+x[1]*(hi-lo)
    if hi<=lo:raise ValueError('No closed-light/open-heavy window')
    cp=np.cos(x[2]);cn=np.sin(x[2])*np.exp(1j*x[3]);C=lambda value:Expression(op='constant',value=float(value))
    c=ScalarSpace(name='DA_closed_Xe',mass_GeV=m,delta_keV=delta,species='complex_transition',
        terms=(ScalarTerm(direction='DA',proton=C(cp),neutron=C(cn.real),neutron_imag=C(cn.imag)),))
    closure(c);return c

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run=Run(a.output)
    forward=Forward(ROOT,ROOT/'benchmarks/scalar_closed_xe_bank_v1_20261016');run.forward=forward
    bounds=[(np.log10(500),np.log10(5000)),(0,1),(0,np.pi/2),(-np.pi,np.pi)]
    write(run.out/'pilot_contract.json',dict(runner_sha256=sha(Path(__file__)),response_runner_sha256=sha(Path(__file__).with_name('scalar_closed_xe_20261016.py')),
       max_DE_calls=64,max_final_audits=2,primary_scan_expected_calls=936,aggregate_DE_limit=1000,
       coordinate_names=['log10_mass_GeV','fraction_of_closed124126_open136_delta_window','pn_mixing_angle','relative_pn_phase'],bounds=bounds,
       coefficient_function='constant DA coefficient, d_op=8, no additional t dressing',
       interpretation='separate consistent-GCN restricted pilot, not part of unchanged Helm main ranking',
       nuclear_hash=forward.bank.hash,event_hash=run.exp.event_hash,global_pvalue=None))
    results=[]
    for i,seed in enumerate((20264016,20264017)):
        rng=np.random.default_rng(seed);bb=np.array(bounds);pop=rng.uniform(bb[:,0],bb[:,1],(8,len(bb)))
        pop[:4]=[[3,.5,np.pi/4,0],[3,.5,0,0],[3,.5,np.pi/2,0],[3,.5,np.pi/4,np.pi]]
        label=f'round{i+1}';rows=[];warm=dict(run.null['evaluation']['parameters'],signal_strength=.8)
        write(run.out/(label+'_policy.json'),dict(seed=seed,population=pop.tolist(),generations=3,bounds=bounds))
        def objective(x):
            nonlocal warm
            if run.objectives>=64:raise RuntimeError('Pilot budget exhausted')
            run.objectives+=1;row=dict(global_call=run.objectives,x=np.asarray(x).tolist());start=time.monotonic()
            append(run.out/'reservations.jsonl',row)
            try:
                c=make(x);match=matching_check(c);signal,audit,_=forward(c);replace_signal(run.engine,signal)
                fit=run.alternative(run.engine,label+f'/trial{len(rows)+1}',warm,run.null);warm=fit['evaluation']['parameters']
                q=max(0.,2*(run.null['evaluation']['nll']-fit['evaluation']['nll']))
                row.update(status='screening_only',q=q,candidate=c.model_dump(mode='json'),parameters=warm,nr_error=match['maximum_relative_error']);value=-q
            except (ValueError,ArithmeticError,NotImplementedError) as exc:
                row.update(status='unscored',q=None,reason=str(exc));value=1e6
            row['seconds']=time.monotonic()-start;rows.append(row);append(run.out/(label+'_trials.jsonl'),row);return value
        de=differential_evolution(objective,bb,init=pop,rng=rng,maxiter=3,polish=False,tol=0,atol=0,workers=1,updating='immediate')
        eligible=[r for r in rows if r['q'] is not None];result=None
        if eligible:
            c=ScalarSpace.model_validate(max(eligible,key=lambda r:r['q'])['candidate'])
            result=fixed_gcn(run,forward,c,label+'/final')
        item=dict(round=label,DE_calls=len(rows),valid_screens=len(eligible),DE_converged=bool(de.success),global_optimum_certified=False,best=result)
        results.append(item);write(run.out/'results.json',results)
        print(json.dumps(dict(round=label,DE_calls=len(rows),q=result.get('q') if result else None)),flush=True)
    summary=dict(run.metadata,nuclear_hash=forward.bank.hash,DE_calls=run.objectives,profile_starts=run.profiles,full_audits=run.audits,
        complete_scalar_search=False,complete_continuous_optimization=False,real_API_calls=0,nuclear_model='consistent GCN only in closed-light-isotope region')
    write(run.out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()

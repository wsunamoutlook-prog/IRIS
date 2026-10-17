"""Equal-budget feedback refinement; outside the separately fixed null pilot."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,time
import numpy as np
from scipy.optimize import differential_evolution
from dm_discovery.spin_comparison import make_candidate,replace_signal,BASE_BOUNDS,FAMILIES,complexity_cost
from dm_discovery.spin_zero import ScalarCandidate
from dm_discovery.f_grammar import FCandidate
from dm_discovery.f_nuclear import write,sha
from dm_discovery.schemas import digest
from spin_zero_comparison_20261015 import Study,append,match,ROOT

def refine(out):
    s=Study(out,existing=True)
    if not (s.out/'main_complete.json').exists():raise ValueError('Complete both broad rounds first')
    target=s.out/'observed/refinement';target.mkdir(parents=True,exist_ok=False)
    parent=digest(s.results);policies=[]
    for spin in (0,.5):
        best=max((r for r in s.results if r['key'].startswith('observed/round') and r['spin']==spin and r['best']),key=lambda r:r['best']['result']['reward'])
        family=best['family'];center=np.array(best['best']['x']);bounds=list(BASE_BOUNDS)+([(-2.,2.)] if family=='mixed' else [])
        bb=np.array(bounds);rng=np.random.default_rng(20261201)
        jitter=rng.normal(size=(12,5))[:,:len(bounds)]*np.array([.12,15.,.4,.5,.5])[:len(bounds)]
        pop=np.clip(center+jitter,bb[:,0],bb[:,1]);pop[0]=center
        for i,row in enumerate(([3.,350.,1.,0.],[np.log10(1296.5184541844508),362.1514346566812,-.994734,0.],[3.4,370.,-1.,0.]),1):
            pop[i]=row+([0.] if family=='mixed' else [])
        policies.append(dict(spin=spin,family=family,parent_key=best['key'],bounds=bounds,population=pop.tolist(),seed=20261201,generations=3,maximum_calls=48))
    write(target/'protocol.json',dict(parent_results_hash=parent,script_sha256=sha(Path(__file__)),policies=policies,
        expected_total_study_calls=640,pilot_calibration_applies=False,local_pvalue=None,global_pvalue=None))
    null=json.loads((s.out/'observed/null.json').read_text());e=s.experiment.make(s.dummy)
    for policy in policies:
        spin,family=policy['spin'],policy['family'];key=f'observed/refinement/spin{spin}/{family}';path=s.out/key;path.mkdir(parents=True,exist_ok=False)
        rows=[];warm=dict(null['evaluation']['parameters']);warm['signal_strength']=.8
        def objective(x):
            nonlocal warm
            if len(rows)>=48 or s.de_calls>=1600:raise RuntimeError('Declared refinement budget exhausted')
            s.de_calls+=1;row=dict(call=len(rows)+1,x=np.asarray(x).tolist());append(path/'reservations.jsonl',row);t=time.monotonic()
            try:
                c=make_candidate(spin,family,x);nr=match(c);signal,fw,_=s.forward(c);replace_signal(e,signal)
                fit=s.profile(e,key+f'/trial{row["call"]}',warm=warm);warm=fit['evaluation']['parameters'];q=2*(null['evaluation']['nll']-fit['evaluation']['nll'])
                if q < -1e-6:raise ArithmeticError('Nested fit unresolved')
                score=max(0.,q)-complexity_cost(family);value=-score
                row.update(status='screening_only',score=score,q=q,parameters=warm,candidate=c.model_dump(mode='json'),nr_error=nr['maximum_relative_error'],forward=fw)
            except (ArithmeticError,ValueError,NotImplementedError) as exc:row.update(status='unscored',score=None,reason=str(exc));value=1e6
            row['seconds']=time.monotonic()-t;rows.append(row);append(path/'trials.jsonl',row)
            print(json.dumps(dict(stage='refinement',spin=spin,family=family,call=row['call'],score=row['score'],reason=row.get('reason'))),flush=True)
            return value
        de=differential_evolution(objective,policy['bounds'],init=np.array(policy['population']),rng=np.random.default_rng(policy['seed']),
            maxiter=3,polish=False,tol=0,atol=0,workers=1,updating='immediate')
        valid=sorted([r for r in rows if r['score'] is not None],key=lambda r:r['score'],reverse=True);finals=[];seen=set()
        for r in valid:
            h=digest(r['candidate'])
            if h in seen:continue
            seen.add(h);j=len(finals)+1;c=(ScalarCandidate if spin==0 else FCandidate).model_validate(r['candidate'])
            result=s.final(e,c,key+f'/final{j}',null,family,r['parameters'])
            finals.append(dict(x=r['x'],trial=r['call'],result=result,path=key+f'/final{j}'))
            if len(finals)==2:break
        good=[f for f in finals if f['result']['reward'] is not None]
        summary=dict(key=key,spin=spin,family=family,seed=policy['seed'],DE_calls=len(rows),valid_screens=len(valid),
            DE_success=bool(de.success),global_optimum_certified=False,finalists=finals,best=max(good,key=lambda f:f['result']['reward']) if good else None)
        write(path/'summary.json',summary);s.results.append(summary);write(s.out/'results.json',s.results)
    write(target/'completion.json',dict(DE_calls=s.de_calls,profile_starts=len(s.profiles),full_audits=len(s.audits)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args();refine(a.output)

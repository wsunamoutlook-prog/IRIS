"""Bounded incumbent-seeded fermion refinement; immutable v1 runs are inputs."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import argparse,json,time
from pathlib import Path
import numpy as np
from scipy.optimize import differential_evolution
from scattering_search_20261016 import Search,Coordinates,match,ROOT,append
from dm_discovery.fermion_space import FermionSpace,ComplexBlock,compile_space as fermion_coefficients
from dm_discovery.scalar_space import ScalarSpace,compile_space as scalar_coefficients
from dm_discovery.spin_comparison import replace_signal
from dm_discovery.f_nuclear import write,sha
from shared_kernel_buffers_20261016 import share_kernel_buffers


def run(output,mode):
    parents=[ROOT/'benchmarks/scattering_legacy_resume_v2_20261016',ROOT/'benchmarks/scattering_extended_v1_20261016']
    parent=parents[0 if mode=='legacy' else 1]
    if not (parent/'summary.json').exists():raise ValueError('This mode initial run must complete before refinement')
    # Charge an unfinished other run its full enforced ceiling. Refinements
    # cannot spend its unused budget speculatively. Two modes, two cells each:
    # 12*(2+1) DE calls plus at most 2/3 retained anchors => 77 per mode.
    used=sum(json.loads((p/'summary.json').read_text())['DE_calls'] if (p/'summary.json').exists()
             else json.loads((p/'contract.json').read_text())['max_DE_calls'] for p in parents)
    interrupted=ROOT/'benchmarks/scattering_extended_refine_v1_20261016'
    interrupted_calls=sum(len(f.read_text().splitlines()) for f in interrupted.glob('*/reservations.jsonl'))
    if used+154+interrupted_calls>1500:raise ValueError('Combined predeclared 1500-call ceiling would be exceeded')
    r=Search(output,mode);share_kernel_buffers(r);co=Coordinates(.5,'endothermic',mode=='extended')
    historical=ROOT/'benchmarks/spin_zero_study_v1_20261015/review/summary.json'
    old=FermionSpace.model_validate(json.loads(historical.read_text())['historical_A14']['candidate'])
    cells=[x for x in json.loads((parent/'results.json').read_text()) if x['spin']==.5 and x['branch']=='endothermic' and x['best_x'] is not None]
    seeds=[co.encode(old)]
    if cells:seeds.append(np.array(max(cells,key=lambda x:x['best']['q'])['best_x']))
    contract=json.loads((r.out/'contract.json').read_text())
    contract.update(runner_sha256=sha(Path(__file__)),initial_parent_calls_or_reserved_ceiling=used,max_DE_calls=77,
        population=12,initial_population=12,generations=2,seeds=[20266016,20266017],historical_candidate_file=str(historical),
        historical_candidate_hash=sha(historical),parent_results_hash=sha(parent/'results.json'),
        combined_ceiling=1500,interrupted_prior_calls=interrupted_calls,scope='Endothermic Dirac contact refinement retaining historical A14 and current best')
    write(r.out/'contract.json',contract)
    import shutil
    runnerdir=r.out/'runners';runnerdir.mkdir(exist_ok=True)
    for name in ('scattering_refine_20261016.py','scattering_search_20261016.py','scalar_space_search_20261016.py','shared_kernel_buffers_20261016.py'):
        shutil.copy2(ROOT/'benchmarks'/name,runnerdir/name)
    write(runnerdir/'hashes.json',{p.name:sha(p) for p in runnerdir.glob('*.py')})
    old_result=r.final_checked(old,.5,'historical_A14')
    write(r.out/'historical_comparison.json',dict(old_q=json.loads(historical.read_text())['historical_A14']['q'],current=old_result))
    if mode=='legacy':
        # Compare an overlapping leading-NR subspace, without increasing D8.
        # Scalar V/A slopes can exceed the fermion derivative cutoff; record
        # these as outside this lift, never silently raise max_dimension.
        scalar_rows=[z for z in json.loads((parent/'results.json').read_text()) if z['spin']==0 and z.get('best') and z['best']['status']=='scored']
        scalar_parent=ROOT/'benchmarks/scalar_space_search_v1_20261016'
        sc_contract=json.loads((scalar_parent/'contract.json').read_text())
        for field in ('dataset_hash','event_hash','background_hash'):
            if sc_contract[field]!=r.metadata[field]:raise ValueError('Historical scalar control has changed inputs')
        scalar_rows += [z for z in json.loads((scalar_parent/'results.json').read_text()) if z.get('best') and z['best']['status']=='scored']
        write(r.out/'shared_NR_protocol.json',dict(parent_results_sha256=sha(scalar_parent/'results.json'),parent_contract_sha256=sha(scalar_parent/'contract.json'),
            maximum_fermion_dimension=8,coefficient_tolerance=1e-8,selection='Highest previously scored scalar per branch which admits this D8 lift; refit and full-audit as a fixed control, not new DE discovery'))
        lift=[]
        for branch in ('elastic','endothermic','exothermic'):
            choices=sorted((z for z in scalar_rows if z['branch']==branch),key=lambda z:z['best']['q'],reverse=True)
            for source in choices:
                sc=ScalarSpace.model_validate(source['best']['candidate']);key='shared_NR_control_'+branch
                try:
                    cc=FermionSpace(name=key,mass_GeV=sc.mass_GeV,delta_keV=sc.delta_keV,reference_GeV=sc.reference_GeV,
                        coefficient_GeV_minus2=sc.coefficient_GeV_minus2,halo=sc.halo,
                        blocks=tuple(ComplexBlock(direction={'S':0,'P':1,'V':2,'A':3}[t.direction],proton=t.proton,neutron=t.neutron,
                            proton_imag=t.proton_imag,neutron_imag=t.neutron_imag) for t in sc.terms))
                    t=-np.array([.005,.05,.15,.30,.45])**2;a=scalar_coefficients(sc)(t);b=fermion_coefficients(cc)[0](t)
                    error=float(np.max(np.linalg.norm((a-b).reshape(len(t),-1),axis=1)/np.maximum(np.linalg.norm(a.reshape(len(t),-1),axis=1),1e-100)))
                    if error>1e-8:raise ValueError('No matched leading-NR coefficient equality')
                    encoded=Coordinates(.5,branch,False).encode(cc).tolist()
                except (ValueError,ArithmeticError,NotImplementedError) as exc:
                    lift.append(dict(branch=branch,source_key=source['key'],status='outside_verified_lift',reason=str(exc)));continue
                result=r.final_checked(cc,.5,key);row=dict(key=key,spin=.5,branch=branch,evaluations=0,valid_screens=0,
                    best=result,best_x=encoded,DE_converged=None,
                    control_only=True,scalar_parent_key=source['key'],coefficient_check_error=error,continuous_optimum_certified=False)
                r.results.append(row);write(r.out/'results.json',r.results);lift.append(dict(branch=branch,source_key=source['key'],status=result['status'],coefficient_error=error))
                break
        write(r.out/'shared_NR_controls.json',lift)
    for seed in (20266016,20266017):
        key=f'fermion_endothermic_{seed}';path=r.out/key;path.mkdir()
        rng=np.random.default_rng(seed);bb=np.array(co.bounds)
        pop=np.array([co.seed(i%len(co.labels)) for i in range(12)])
        for i,x in enumerate(seeds):pop[i]=x
        # Deterministic local variations complement the broad sparse v1 run.
        for i in range(len(seeds),12):
            x=seeds[(i-len(seeds))%len(seeds)].copy()
            x+=rng.normal(0,.035,len(x))*(bb[:,1]-bb[:,0])
            pop[i]=np.clip(x,bb[:,0],bb[:,1])
        write(path/'policy.json',dict(seed=seed,bounds=bb.tolist(),initial_population=pop.tolist(),retained_anchors=[x.tolist() for x in seeds],generations=2))
        rows=[];warm=dict(r.null['evaluation']['parameters'],signal_strength=.8);forward=r.forward_for(.5)
        def objective(x):
            nonlocal warm
            if r.objectives>=77:raise RuntimeError('Refinement ceiling reached')
            r.objectives+=1;row=dict(call=r.objectives,x=np.asarray(x).tolist());append(path/'reservations.jsonl',row);t=time.monotonic()
            try:
                card=co.make(x);m=match(card);signal,_,_=forward(card);replace_signal(r.engine,signal)
                fit=r.alternative(r.engine,key+str(r.objectives),warm,r.null);warm=fit['evaluation']['parameters']
                q=max(0.,2*(r.null['evaluation']['nll']-fit['evaluation']['nll']))
                row.update(status='screening_only',q=q,nr_error=m['maximum_relative_error']);value=-q
            except (ValueError,ArithmeticError,NotImplementedError) as e:
                row.update(status='unscored',q=None,reason=str(e));value=1e6
            row['seconds']=time.monotonic()-t;rows.append(row);append(path/'trials.jsonl',row);return value
        for x in seeds:objective(x)
        opt=differential_evolution(objective,bb,init=pop,rng=rng,maxiter=2,tol=0,atol=0,polish=False)
        valid=sorted([x for x in rows if x['q'] is not None],key=lambda x:x['q'],reverse=True)
        final=None;chosen=None
        for j,x in enumerate(valid[:3]):
            final=r.final_checked(co.make(x['x']),.5,key+f'/final{j}')
            if final['status']=='scored':chosen=x['x'];break
        item=dict(key=key,spin=.5,branch='endothermic',evaluations=len(rows),valid_screens=len(valid),best=final,best_x=chosen,
            best_screen_q=valid[0]['q'] if valid else None,DE_converged=bool(opt.success),continuous_optimum_certified=False)
        r.results.append(item);write(r.out/'results.json',r.results)
        if chosen is not None:seeds=(seeds[:2]+[np.array(chosen)])[:3]
        print(json.dumps(dict(key=key,evaluations=len(rows),q=final.get('q') if final else None)),flush=True)
    write(r.out/'summary.json',dict(r.metadata,DE_calls=r.objectives,profile_starts=r.profiles,full_audits=r.audits,cells=len(r.results),
        real_API_calls=0,toys=0,global_optimum_certified=False,mode=mode))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--mode',choices=['legacy','extended'],required=True)
    a=p.parse_args();run(a.output,a.mode)

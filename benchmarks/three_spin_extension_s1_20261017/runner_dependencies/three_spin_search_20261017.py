"""Three finite assistant-directed DE rounds, no external LLM and no spin claim."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,time,shutil
import numpy as np
from scipy.optimize import differential_evolution
from scalar_space_search_20261016 import Run,ROOT,append
from scattering_search_20261016 import Coordinates as OldCoordinates,match as old_match,waves as old_waves
from dm_discovery.scalar_space import ScalarSpace
from dm_discovery.fermion_space import FermionSpace
from dm_discovery.spin_one import VectorSpace,VectorTerm,matching_check,unitarity_check
from dm_discovery.vector_search import Coordinates as VectorCoordinates,VectorForward
from dm_discovery.spin_comparison import SharedForward,replace_signal
from dm_discovery.f_nuclear import write,sha

BRANCHES=('elastic','endothermic','exothermic')

def parse(spin,data):return {0:ScalarSpace,.5:FermionSpace,1:VectorSpace}[spin].model_validate(data)
def match(card):return matching_check(card) if isinstance(card,VectorSpace) else old_match(card)
def waves(card):return unitarity_check(card) if isinstance(card,VectorSpace) else old_waves(card)


class Study(Run):
    campaign_rounds=3
    round_indices=(0,1,2)
    objective_budget=432
    audit_budget=54
    def __init__(self,out):
        super().__init__(out)
        self.forwards={0:self.forward}
        # Reuse already hash-checked immutable arrays, not three RAM copies.
        for spin,cls in ((.5,SharedForward),(1,VectorForward)):
            obj=object.__new__(cls);obj.__dict__.update(self.forward.__dict__);self.forwards[spin]=obj
        self.history={};self.results=[];self.anchors={}
        for spin in (0,.5):
            for branch in BRANCHES:
                p=ROOT/f'benchmarks/scattering_legacy_recheck_v1_20261016/spin{spin}_{branch}_legacy/candidate.json'
                self.anchors[spin,branch]=parse(spin,json.loads(p.read_text()))
        for branch in BRANCHES:
            s=self.anchors[0,branch]
            self.anchors[1,branch]=VectorSpace(**s.model_dump(exclude={'terms','exchanges'}),
                terms=tuple(VectorTerm(**t.model_dump(),tensor='I') for t in s.terms))
        expected=dict(dataset_hash='7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e',
            event_hash='77ee32d20a94dae39bb97e89ea7791acf0f45734a02383f5e50351ee1e4e0429',
            background_hash='bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d')
        if any(self.metadata[k]!=v for k,v in expected.items()):raise ValueError('Frozen experiment changed')
        # The inherited helper writes scalar-only defaults before the subclass
        # takes over. Preserve them as provenance, never as this run's policy.
        (self.out/'contract.json').rename(self.out/'scalar_helper_defaults_not_run_policy.json')
        contract=dict(self.metadata,rounds=self.campaign_rounds,spins=[0,.5,1],branches=BRANCHES,
            population=8,generations=1,DE_objective_budget=self.objective_budget,full_audit_budget=self.audit_budget,profile_budget=3000,
            round_seed_bases=[20261017+1000*i for i in self.round_indices],seed_offsets='100*branch_index + 10*spin',reward='raw profiled q after validity gates; not spin evidence',
            vector_scope='I/R/Q x S/P/V/A plus JA/JV; I/JA/JV linear x; R/Q constant at d<=8; p/n and transition phases independent',
            prior='S=1 P=10 V=1 A=1000; JA=1 JV=1000; regular Dirac AA=.5 AV=500 in follow-up',
            full_36_vector_scoring=False,global_optimum_certified=False,real_API_calls=0,toys=0,
            agent_mode='assistant-designed finite policy; DE uses prior-round best; not LLM/RL training',
            runner_sha256=sha(Path(__file__)))
        write(self.out/'contract.json',contract);write(self.out/'three_spin_contract.json',contract)
        dep=self.out/'runner_dependencies';dep.mkdir()
        hashes={}
        for name in ('scalar_space_search_20261016.py','scattering_search_20261016.py','three_spin_search_20261017.py'):
            p=ROOT/'benchmarks'/name;shutil.copyfile(p,dep/name);hashes[name]=sha(p)
        write(dep/'hashes.json',hashes)
        shutil.copyfile(__file__,self.out/Path(__file__).name)

    def final_checked(self,c,spin,key):
        if self.audits>=self.audit_budget:raise RuntimeError('Full-audit budget exhausted')
        self.audits+=1;p=self.out/key;p.mkdir(parents=True,exist_ok=False)
        write(p/'candidate.json',c.model_dump(mode='json'))
        try:
            matching=match(c);wave=waves(c);f=self.forwards[spin]
            tensor,audit,weights=f(c);direct,_,_=f(c,direct=True)
            error=float(np.max(abs(tensor.coefficients-direct.coefficients)))
            if error>1e-8:raise ArithmeticError('Independent detector-folding mismatch')
            count=audit['reference_selected_count'];upper=min(100.,(.5/wave['largest'])**2*count) if wave['largest'] else 100.
            replace_signal(self.engine,tensor,upper)
            fit=self.alternative(self.engine,key,dict(self.null['evaluation']['parameters'],signal_strength=min(.8,upper)),self.null)
            mu=fit['evaluation']['parameters']['signal_strength'];factor=float(np.sqrt(mu/count))
            q=max(0.,2*(self.null['evaluation']['nll']-fit['evaluation']['nll']))
            if wave['largest']*factor>.5*(1+1e-10):raise ArithmeticError('Fitted coupling violates finite-energy bound')
            result=dict(self.metadata,status='scored',spin=spin,q=q,candidate=c.model_dump(mode='json'),fit=fit,
                forward=audit,selected_signal_count=mu,coefficient_GeV_minus2=c.coefficient_GeV_minus2*factor,
                reference_partial_wave=wave['largest'],fitted_partial_wave=wave['largest']*factor,nr_error=matching['maximum_relative_error'],fold_error=error)
            write(p/'matching.json',matching);write(p/'unitarity.json',wave)
            np.savez_compressed(p/'signal.npz',coefficients=tensor.coefficients,weights=weights)
        except (ValueError,ArithmeticError,NotImplementedError) as exc:
            result=dict(self.metadata,status='unresolved',spin=spin,q=None,reason=str(exc))
        write(p/'result.json',result);return result

    def anchor_x(self,co,spin,branch):
        c=self.anchors[spin,branch]
        if spin!=1:return co.encode(c)
        # I-tensor embedding preserves all scalar coefficients exactly.
        old=OldCoordinates(0,branch,False);x=co.seed();v=old.encode(self.anchors[0,branch]);x[:len(v)]=v
        return x

    def cell(self,spin,branch,round_index):
        co=self.coordinates(spin,branch) if hasattr(self,'coordinates') else (VectorCoordinates(branch) if spin==1 else OldCoordinates(spin,branch,False))
        seed=20261017+1000*round_index+100*BRANCHES.index(branch)+int(10*spin)
        rng=np.random.default_rng(seed);bb=np.array(co.bounds);key=f'round{round_index+1}/spin{spin}_{branch}';path=self.out/key;path.mkdir(parents=True)
        pop=[]
        for i in range(8):
            x=co.seed((i+5*round_index)%len(co.labels));x[0]=rng.uniform(*bb[0])
            if co.offset==2:x[1]=rng.uniform(*bb[1])
            if i%3==1:
                # Several active spin structures, not just one named seed.
                for k in rng.choice(len(co.labels),size=3,replace=False):
                    sl=co.slices[k];x[sl]=rng.uniform(-1,1,sl.stop-sl.start)
            pop.append(x)
        pop=np.array(pop);pop[0]=self.history.get((spin,branch),self.anchor_x(co,spin,branch))
        pop[1]=co.seed((round_index+2)%len(co.labels))
        if spin==1 and getattr(self,'priority_current_seeds',False):
            anchor=co.make(pop[0])
            first,second=self.priority_indices(spin,round_index) if hasattr(self,'priority_indices') else (12,13)
            pop[1]=co.seed(first,m=anchor.mass_GeV,delta=anchor.delta_keV)
            pop[2]=co.seed(second,m=anchor.mass_GeV,delta=anchor.delta_keV)
            pop[3]=pop[0].copy()
            for sl in (co.slices[first],co.slices[second]):pop[3,sl]=rng.uniform(-.4,.4,sl.stop-sl.start)
        if spin==.5 and getattr(self,'priority_current_seeds',False):
            anchor=co.make(pop[0])
            first,second=self.priority_indices(spin,round_index) if hasattr(self,'priority_indices') else (15,16)
            pop[1]=co.seed(first,m=anchor.mass_GeV,delta=anchor.delta_keV)
            pop[2]=co.seed(second,m=anchor.mass_GeV,delta=anchor.delta_keV)
            pop[3]=pop[0].copy()
            for sl in (co.slices[first],co.slices[second]):pop[3,sl]=rng.uniform(-.4,.4,sl.stop-sl.start)
        if getattr(self,'full_space_probe',False):
            # Without a nonzero population member, DE cannot activate a
            # coefficient that is zero in every initial member. Keep a dense
            # probe so sparsity is an initial preference, not a hidden lock.
            pop[7,:co.offset]=pop[0,:co.offset]
            pop[7,co.offset:]=rng.uniform(-1,1,len(bb)-co.offset)
        write(path/'policy.json',dict(spin=spin,branch=branch,round=round_index+1,seed=seed,bounds=co.bounds,
            labels=co.labels,initial_population=pop.tolist(),generations=1,dimension=len(bb),previous_best_used=(spin,branch) in self.history,
            initial_varying_coordinates=int(np.count_nonzero(np.ptp(pop,axis=0))),dense_probe=getattr(self,'full_space_probe',False)))
        rows=[];warm=dict(self.null['evaluation']['parameters'],signal_strength=.8)
        def objective(x):
            nonlocal warm
            if self.objectives>=self.objective_budget:raise RuntimeError('DE objective budget exhausted')
            self.objectives+=1;row=dict(global_call=self.objectives,x=np.asarray(x).tolist());append(path/'reservations.jsonl',row);start=time.monotonic()
            try:
                c=co.make(x);m=match(c);tensor,audit,_=self.forwards[spin](c);replace_signal(self.engine,tensor)
                fit=self.alternative(self.engine,key+str(self.objectives),warm,self.null);warm=fit['evaluation']['parameters']
                q=max(0.,2*(self.null['evaluation']['nll']-fit['evaluation']['nll']))
                row.update(status='screening_only',q=q,nr_error=m['maximum_relative_error']);value=-q
            except (ValueError,ArithmeticError,NotImplementedError) as exc:row.update(status='unscored',q=None,reason=str(exc));value=1e6
            row['seconds']=time.monotonic()-start;rows.append(row);append(path/'trials.jsonl',row);return value
        de=differential_evolution(objective,bb,init=pop,rng=rng,maxiter=1,polish=False,tol=0,atol=0,workers=1,updating='immediate')
        valid=sorted([r for r in rows if r['q'] is not None],key=lambda r:r['q'],reverse=True)
        audited=[];seen=set()
        for row in valid:
            c=co.make(row['x'])
            if c.identity in seen:continue
            seen.add(c.identity);result=self.final_checked(c,spin,key+f'/final{len(audited)}');audited.append((row,result))
            if len(audited)==getattr(self,'finalist_counts',{}).get(spin,2):break
        passed=[(r,a) for r,a in audited if a['status']=='scored']
        chosen,best=max(passed,key=lambda x:x[1]['q']) if passed else (None,None)
        if chosen:self.history[spin,branch]=chosen['x']
        item=dict(key=key,spin=spin,branch=branch,round=round_index+1,evaluations=len(rows),valid_screens=len(valid),
            dimension=len(bb),DE_converged=bool(de.success),global_optimum_certified=False,best=best,
            best_x=chosen['x'] if chosen else None,unscored_reasons=sorted({r['reason'] for r in rows if r['q'] is None}))
        self.results.append(item);write(path/'summary.json',item);write(self.out/'results.json',self.results)
        print(json.dumps(dict(key=key,calls=self.objectives,valid=len(valid),q=best['q'] if best else None,mass=best['candidate']['mass_GeV'] if best else None,delta=best['candidate']['delta_keV'] if best else None)),flush=True)

    def run(self):
        for round_index in range(3):
            for branch in BRANCHES:
                for spin in (0,.5,1):self.cell(spin,branch,round_index)
        write(self.out/'summary.json',dict(self.metadata,status='completed',rounds=3,cells=len(self.results),
            DE_objective_calls=self.objectives,nuisance_profile_starts=self.profiles,full_audits=self.audits,
            real_API_calls=0,toys=0,complete_nuclear_space=False,global_optimum_certified=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();Study(a.output).run()

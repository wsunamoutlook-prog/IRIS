"""Independent spin workers; identical finite policy with preserved completed cells."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['VECLIB_MAXIMUM_THREADS']='1'
from three_spin_extension_20261017 import *

class Worker(Extension):
    objective_budget=96
    def __init__(self,out,spin,parent):
        spin=int(spin) if spin in (0.,1.) else spin
        self.spin=spin;self.audit_budget={0:20,.5:15,1:25}[spin]
        super().__init__(out)
        parent=Path(parent);old=json.loads((parent/'contract.json').read_text())
        if old['source_hash']!=self.source:raise ValueError('Different parent source')
        self.baseline=[r for r in json.loads((parent/'baseline.json').read_text()) if r['spin']==spin]
        write(self.out/'baseline.json',self.baseline)
        self.reused=0
        for r in json.loads((parent/'results.json').read_text()):
            if r['spin']!=spin:continue
            self.results.append(r);self.objectives+=r['evaluations'];self.reused+=r['evaluations']
            if r['best_x']:self.history[spin,r['branch']]=r['best_x']
            target=self.out/r['key'];target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(parent/r['key'],target)
        write(self.out/'results.json',self.results)
        write(self.out/'worker_contract.json',dict(self.metadata,spin=spin,parent=str(parent),objective_budget=96,reused_completed_objectives=self.reused,audit_budget=self.audit_budget,profile_start_budget=1000,policy_changed=False,random_seeds_changed=False,reason='Independent spin execution; interrupted incomplete cell kept as diagnostic and retried with same seed',real_API_calls=0))
        shutil.copyfile(__file__,self.out/'runner_dependencies'/Path(__file__).name)
    def profile(self,*args,**kwargs):
        if self.profiles>994:raise RuntimeError('Worker nuisance-start budget exhausted')
        return super().profile(*args,**kwargs)
    def run(self):
        for rnd in self.round_indices:
            for branch in BRANCHES:
                for spin in (self.spin,):
                    key=f'round{rnd+1}/spin{spin}_{branch}'
                    if not any(r['key']==key for r in self.results):self.cell(spin,branch,rnd)
        controls=[]
        for spin in (self.spin,):
            for branch in BRANCHES if spin!=.5 else ('elastic',):
                delta=dict(elastic=0,endothermic=350,exothermic=-100)[branch];m=1000
                if spin==.5:c=FermionSpace(name='majorana_SS',mass_GeV=m,species='Majorana',blocks=(ComplexBlock(contact=term('SS')),))
                else:
                    cls,t=(ScalarSpace,ScalarTerm) if spin==0 else (VectorSpace,VectorTerm)
                    c=cls(name='real_scalar_current',mass_GeV=m,delta_keV=delta,species='real_transition' if delta else 'real_elastic',terms=(t(direction='S'),))
                b=self.final_checked(c,spin,f'controls/real_spin{spin}_{branch}');controls.append(dict(kind='restricted_real_species',spin=spin,branch=branch,best=b));write(self.out/'controls.json',controls)
        for spin in ((self.spin,) if self.spin in (0,1) else ()):
            cls,e=(ScalarSpace,ScalarExchange) if spin==0 else (VectorSpace,VectorExchange)
            for branch in BRANCHES:
                delta=dict(elastic=0,endothermic=350,exothermic=-100)[branch]
                for kind in ('scalar_t','scalar_pair_loop_t'):
                    kw=dict(kind=kind,mass_GeV=2.,proton=(1.,0.),neutron=(1.,0.))
                    if 'loop' in kind:kw.update(intermediate_GeV=(.2,.3),kappa_GeV=.8)
                    c=cls(name=kind,mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',exchanges=(e(**kw),))
                    b=self.final_checked(c,spin,f'controls/{kind}_spin{spin}_{branch}');controls.append(dict(kind=kind,spin=spin,branch=branch,best=b));write(self.out/'controls.json',controls)
        checks=[]
        for spin in (self.spin,):
            for branch in BRANCHES:
                options=[r for r in self.results if r['spin']==spin and r['branch']==branch and r['best']]
                if not options:continue
                row=max(options,key=lambda r:r['best']['q']);b=row['best'];c=parse(spin,b['candidate']);tensor,audit,_=self.forwards[spin](c)
                wave=b['reference_partial_wave'];upper=min(100.,(.5/wave)**2*audit['reference_selected_count']) if wave else 100.;replace_signal(self.engine,tensor,upper)
                starts=[b['fit']['evaluation']['parameters'],dict(self.null['evaluation']['parameters'],signal_strength=min(.05,upper)),dict(self.null['evaluation']['parameters'],signal_strength=min(4.,upper))]
                fits=[self.alternative(self.engine,row['key']+f'/recheck{i}',w,self.null) for i,w in enumerate(starts)]
                q=[max(0.,2*(self.null['evaluation']['nll']-r['evaluation']['nll'])) for r in fits]+[b['q']]
                checks.append(dict(spin=spin,branch=branch,q=q,spread=max(q)-min(q),passed=max(q)-min(q)<=.001,fits=fits));write(self.out/'rechecks.json',checks)
        summary=dict(self.metadata,status='completed' if all(r['passed'] for r in checks) else 'nuisance_recheck_unresolved',rounds=2,cells=len(self.results),DE_objective_calls=self.objectives,nuisance_profile_starts=self.profiles,full_audits=self.audits,controls=len(controls),reused_completed_objectives=self.reused,real_API_calls=0,toys=0,complete_nuclear_space=False,global_optimum_certified=False,maximum_recheck_q_spread=max(r['spread'] for r in checks))
        write(self.out/'summary.json',summary);print(summary,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--spin',type=float,required=True);p.add_argument('--parent',type=Path,required=True);a=p.parse_args();Worker(a.output,a.spin,a.parent).run()

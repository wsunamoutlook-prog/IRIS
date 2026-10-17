"""Two bounded DE rounds in enlarged validated three-spin subspaces."""
from pathlib import Path
import argparse,json,shutil
import numpy as np
from three_spin_search_20261017 import Study,ROOT,BRANCHES,write,sha,parse,replace_signal
from three_spin_followup_20261017 import FermionCoordinates as PriorFermion
from three_spin_profile_polish_20261017 import ProfilePolishMixin
from scattering_search_20261016 import Coordinates as OldCoordinates,polynomial
from dm_discovery.vector_search import Coordinates as PriorVector
from dm_discovery.spin_one import VectorSpace,VectorTerm,VectorContact,VectorExchange
from dm_discovery.fermion_space import FermionSpace,ComplexBlock
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm,ScalarExchange
from dm_discovery.f_matching import term

class FermionCoordinates:
    def __init__(self,branch):
        self.old=PriorFermion(branch);self.branch=branch;self.offset=self.old.offset
        self.labels=self.old.labels+[('regular','TT'),('regular','VA')]
        self.bounds=list(self.old.bounds);self.slices=list(self.old.slices)
        for _ in range(2):
            start=len(self.bounds);n=4 if branch=='elastic' else 8
            self.slices.append(slice(start,start+n));self.bounds += [(-1,1)]*n
    def make(self,x):
        if len(x)!=len(self.bounds) or not np.isfinite(x).all() or any(not lo<=v<=hi for v,(lo,hi) in zip(x,self.bounds)):raise ValueError('Outside declared finite search prior')
        old=np.asarray(x[:len(self.old.bounds)]);blocks=[]
        if np.any(old[self.offset:]):blocks.extend(self.old.make(old).blocks)
        for label,sl,scale in zip(('TT','VA'),self.slices[-2:],(.25,500.)):
            a=np.asarray(x[sl])*scale
            if not np.any(a):continue
            kw=dict(proton=polynomial(*a[:2]),neutron=polynomial(*a[2:4]))
            if self.offset==2:kw.update(proton_imag=polynomial(*a[4:6]),neutron_imag=polynomial(*a[6:8]))
            blocks.append(ComplexBlock(contact=term(label),**kw))
        return FermionSpace(name='extended_dirac',mass_GeV=float(10**x[0]),delta_keV=0 if self.offset==1 else float(x[1]),reference_GeV=.25,coefficient_GeV_minus2=1e-6,blocks=tuple(blocks))
    def seed(self,label_index=0,m=1000,delta=None,pn=(1,1)):
        x=np.r_[self.old.seed(min(label_index,16),m,delta,pn),np.zeros(len(self.bounds)-len(self.old.bounds))]
        if label_index>=17:
            x[self.offset:]=0;sl=self.slices[label_index];x[sl.start]=pn[0];x[sl.start+2]=pn[1]
        return x
    def encode(self,c):return np.r_[self.old.encode(c),np.zeros(len(self.bounds)-len(self.old.bounds))]

class VectorCoordinates:
    def __init__(self,branch):
        self.old=PriorVector(branch);self.branch=branch;self.offset=self.old.offset
        self.labels=self.old.labels+[('regular','V_k_cross')];self.bounds=list(self.old.bounds);self.slices=list(self.old.slices)
        n=4 if branch=='elastic' else 8;start=len(self.bounds);self.slices.append(slice(start,start+n));self.bounds += [(-1,1)]*n
    def make(self,x):
        if len(x)!=len(self.bounds) or not np.isfinite(x).all() or any(not lo<=v<=hi for v,(lo,hi) in zip(x,self.bounds)):raise ValueError('Outside declared finite search prior')
        old=np.asarray(x[:len(self.old.bounds)]);terms=[]
        if np.any(old[self.offset:]):terms.extend(self.old.make(old).terms)
        a=np.asarray(x[self.slices[-1]])*.5
        if np.any(a):
            kw=dict(proton=polynomial(*a[:2]),neutron=polynomial(*a[2:4]))
            if self.offset==2:kw.update(proton_imag=polynomial(*a[4:6]),neutron_imag=polynomial(*a[6:8]))
            t=VectorContact(nucleon='V',momenta=('k',),pairs=((0,2),(1,3)),component='hermitian')
            terms.append(VectorTerm(contact=t,**kw))
        return VectorSpace(name='extended_vector',mass_GeV=float(10**x[0]),delta_keV=0 if self.offset==1 else float(x[1]),species='complex_elastic' if self.offset==1 else 'complex_transition',terms=tuple(terms))
    def seed(self,label_index=0,m=1000,delta=None,pn=(1,1)):
        x=np.r_[self.old.seed(min(label_index,15),m,delta,pn),np.zeros(len(self.bounds)-len(self.old.bounds))]
        if label_index>=16:
            x[self.offset:]=0;sl=self.slices[-1];x[sl.start]=pn[0];x[sl.start+2]=pn[1]
        return x

class Extension(ProfilePolishMixin,Study):
    campaign_rounds=2;round_indices=(4,5);objective_budget=288;audit_budget=70
    def __init__(self,out):
        super().__init__(out)
        reference=ROOT/'benchmarks/irreducible_reference_final_20261017/summary.json';r=json.loads(reference.read_text())
        if r['status']!='passed' or r['source_hash']!=self.source:raise ValueError('Current independent reference missing')
        self.priority_current_seeds=True;self.full_space_probe=True;self.finalist_counts={0:1,.5:2,1:2}
        parent=ROOT/'benchmarks/three_spin_followup_v1_20261017';rows=json.loads((parent/'results.json').read_text());self.baseline=[]
        for r in rows:
            co=self.coordinates(r['spin'],r['branch']);v=np.asarray(r['best_x']);self.history[r['spin'],r['branch']]=np.r_[v,np.zeros(len(co.bounds)-len(v))]
        old=json.loads((self.out/'contract.json').read_text());(self.out/'contract.json').rename(self.out/'inherited_contract_superseded.json')
        contract=dict(old,round_seed_bases=[20265017,20266017],DE_objective_budget=288,full_audit_budget=70,
            vector_scope='I/R/Q x SPVA, JA/JV/TA/TV and one regular V-k contraction; d<=8 t dressing; p/n, transition phases',
            fermion_scope='previous 15 scorable chart directions, regular AA/AV/TT/VA with d<=8 t dressing; correlated generic F vectors',
            scalar_scope='all SPVA supports with independent a+b*x per p/n and transition phases; unchanged validated scope',
            prior='previous priors; TA=10 TV=100 V-k=.5 TT=.25 VA=500; not physical evidence or a uniform amplitude-space measure',
            source_reference_sha256=sha(reference),parent_results_sha256=sha(parent/'results.json'),baseline_rechecks=9,
            controls='real scalar/vector 3 branches and Majorana elastic; fixed 2 GeV scalar pole and scalar-pair bubble for scalar/vector 3 branches; profile normalization/nuisance only',
            no_complete_continuous_search=True,nuisance_recheck_starts=3,nuisance_recheck_q_spread_tolerance=.001)
        write(self.out/'contract.json',contract);write(self.out/'three_spin_contract.json',contract)
        for name in ('three_spin_followup_20261017.py','three_spin_profile_polish_20261017.py',Path(__file__).name):shutil.copyfile(ROOT/'benchmarks'/name,self.out/'runner_dependencies'/name)
    def coordinates(self,spin,branch):return VectorCoordinates(branch) if spin==1 else FermionCoordinates(branch) if spin==.5 else OldCoordinates(0,branch,False)
    def priority_indices(self,spin,round_index):return ((14,15) if round_index==4 else (16,14)) if spin==1 else ((17,18) if round_index==4 else (15,17))
    def run(self):
        for branch in BRANCHES:
            for spin in (0,.5,1):
                c=self.coordinates(spin,branch).make(self.history[spin,branch]);b=self.final_checked(c,spin,f'baseline/spin{spin}_{branch}')
                self.baseline.append(dict(spin=spin,branch=branch,best=b));write(self.out/'baseline.json',self.baseline)
                if b['status']!='scored':raise ArithmeticError('Historical baseline no longer passes; resolve before DE')
        for rnd in self.round_indices:
            for branch in BRANCHES:
                for spin in (0,.5,1):self.cell(spin,branch,rnd)
        controls=[]
        for spin in (0,.5,1):
            for branch in BRANCHES if spin!=.5 else ('elastic',):
                delta=dict(elastic=0,endothermic=350,exothermic=-100)[branch];m=1000
                if spin==.5:c=FermionSpace(name='majorana_SS',mass_GeV=m,species='Majorana',blocks=(ComplexBlock(contact=term('SS')),))
                else:
                    cls,t=(ScalarSpace,ScalarTerm) if spin==0 else (VectorSpace,VectorTerm)
                    c=cls(name='real_scalar_current',mass_GeV=m,delta_keV=delta,species='real_transition' if delta else 'real_elastic',terms=(t(direction='S'),))
                b=self.final_checked(c,spin,f'controls/real_spin{spin}_{branch}');controls.append(dict(kind='restricted_real_species',spin=spin,branch=branch,best=b));write(self.out/'controls.json',controls)
        for spin in (0,1):
            cls,e=(ScalarSpace,ScalarExchange) if spin==0 else (VectorSpace,VectorExchange)
            for branch in BRANCHES:
                delta=dict(elastic=0,endothermic=350,exothermic=-100)[branch]
                for kind in ('scalar_t','scalar_pair_loop_t'):
                    kw=dict(kind=kind,mass_GeV=2.,proton=(1.,0.),neutron=(1.,0.))
                    if 'loop' in kind:kw.update(intermediate_GeV=(.2,.3),kappa_GeV=.8)
                    c=cls(name=kind,mass_GeV=1000,delta_keV=delta,species='complex_transition' if delta else 'complex_elastic',exchanges=(e(**kw),))
                    b=self.final_checked(c,spin,f'controls/{kind}_spin{spin}_{branch}');controls.append(dict(kind=kind,spin=spin,branch=branch,best=b));write(self.out/'controls.json',controls)
        checks=[]
        for spin in (0,.5,1):
            for branch in BRANCHES:
                options=[r for r in self.results if r['spin']==spin and r['branch']==branch and r['best']]
                if not options:continue
                row=max(options,key=lambda r:r['best']['q']);b=row['best'];c=parse(spin,b['candidate']);tensor,audit,_=self.forwards[spin](c)
                wave=b['reference_partial_wave'];upper=min(100.,(.5/wave)**2*audit['reference_selected_count']) if wave else 100.;replace_signal(self.engine,tensor,upper)
                starts=[b['fit']['evaluation']['parameters'],dict(self.null['evaluation']['parameters'],signal_strength=min(.05,upper)),dict(self.null['evaluation']['parameters'],signal_strength=min(4.,upper))]
                fits=[self.alternative(self.engine,row['key']+f'/recheck{i}',w,self.null) for i,w in enumerate(starts)]
                q=[max(0.,2*(self.null['evaluation']['nll']-r['evaluation']['nll'])) for r in fits]+[b['q']]
                checks.append(dict(spin=spin,branch=branch,q=q,spread=max(q)-min(q),passed=max(q)-min(q)<=.001,fits=fits));write(self.out/'rechecks.json',checks)
        summary=dict(self.metadata,status='completed' if all(r['passed'] for r in checks) else 'nuisance_recheck_unresolved',rounds=2,cells=len(self.results),DE_objective_calls=self.objectives,nuisance_profile_starts=self.profiles,full_audits=self.audits,controls=len(controls),real_API_calls=0,toys=0,complete_nuclear_space=False,global_optimum_certified=False,maximum_recheck_q_spread=max(r['spread'] for r in checks))
        write(self.out/'summary.json',summary);print(summary,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();Extension(a.output).run()

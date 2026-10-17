"""Bounded paired-spin DE in declared scorable spaces; no global-optimum claim."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json,time
import numpy as np
from scipy.optimize import differential_evolution
from scalar_space_search_20261016 import Run,ROOT,append
from dm_discovery.fermion_space import FermionSpace,ComplexBlock,compile_space as fc,local_slots
from dm_discovery.scalar_space import ScalarSpace,ScalarTerm,matching_check,unitarity_check
from dm_discovery.scalar_search import ScalarForward
from dm_discovery.f_grammar import Expression,candidate_audit
from dm_discovery.f_matching import matching_audit
from dm_discovery.complete_nuclear import Forward,Bank
from dm_discovery.spin_comparison import SharedForward,replace_signal
from dm_discovery.external_o1 import nuclei
from dm_discovery.physics import C_KMS
from dm_discovery.schemas import Halo
from dm_discovery.f_nuclear import write,sha

C=lambda x:Expression(op='constant',value=float(x))
def polynomial(a,b):return Expression(op='add',args=(C(a),Expression(op='multiply',args=(C(b),Expression(op='x')))))

def blocks(spin,extended):
    if spin==0:return [('scalar',s) for s in (('S','P','V','A','DA') if extended else ('S','P','V','A'))]
    return [('chart',i) for i in range(15)]+([('slot',i) for i in (42,289,111)] if extended else [])

def prototype(spin,label):
    if spin==0:return ScalarTerm(direction=label[1])
    if label[0]=='chart':return ComplexBlock(direction=label[1])
    t=local_slots()[label[1]].model_copy(update={'s_power':0,'t_power':0,'h':1.})
    return ComplexBlock(contact=t)

def degree(spin,label):
    if spin==0:return 0 if label[1]=='DA' else 1
    return (8-6-prototype(spin,label).derivative_grade)//2

def scale(spin,label):
    # Coordinate prior only, archived and fixed before fitting. All amplitude
    # normalization is subsequently profiled; not a physical coupling prior.
    if spin==0:return dict(S=1,P=10,V=1,A=1000,DA=1)[label[1]]
    if label[0]=='slot':return {42:1,289:1,111:1}[label[1]]
    return [1,10,1,1000,10,100,10,10000,1,10,1,1000,1000,10000,1000][label[1]]

def window(m):
    h=Halo();v=(h.vesc_kms+h.vlab_kms)/C_KMS;g=v*v/(np.sqrt(1-v*v)*(1+np.sqrt(1-v*v)));d={}
    for iso in nuclei('Xe'):
        n=iso['nuclear_mass_GeV'];d[iso['A']]=2*m*n*g/(np.sqrt((m+n)**2+2*m*n*g)+m+n)*1e6
    return d[126]+.1,min(400.,d[136]-.1)

class Coordinates:
    def __init__(self,spin,branch,extended):
        self.spin=spin;self.branch=branch;self.extended=extended;self.labels=blocks(spin,extended)
        self.offset=1 if branch=='elastic' else 2;self.slices=[];i=self.offset
        for label in self.labels:
            count=2*(degree(spin,label)+1)*(1 if branch=='elastic' else 2)
            self.slices.append(slice(i,i+count));i+=count
        self.bounds=[(np.log10(500.),np.log10(5000.))]
        if branch!='elastic':self.bounds.append((0,1) if extended else ((0,400) if branch=='endothermic' else (-400,0)))
        self.bounds +=[(-1,1)]*(i-self.offset)
    def make(self,x):
        m=float(10**x[0]);delta=0 if self.branch=='elastic' else float(x[1])
        if self.extended:
            lo,hi=window(m);delta=lo+x[1]*(hi-lo)
        terms=[]
        for label,sl in zip(self.labels,self.slices):
            a=np.asarray(x[sl])*scale(self.spin,label);d=degree(self.spin,label)+1
            if not np.any(a):continue
            expr=lambda v:C(v[0]) if len(v)==1 else polynomial(*v)
            kw=dict(proton=expr(a[:d]),neutron=expr(a[d:2*d]))
            if self.branch!='elastic':kw.update(proton_imag=expr(a[2*d:3*d]),neutron_imag=expr(a[3*d:4*d]))
            terms.append(prototype(self.spin,label).model_copy(update=kw))
        if not terms:raise ValueError('Zero amplitude is the separately fitted null')
        common=dict(name='finite_scatter',mass_GeV=m,delta_keV=delta,reference_GeV=.25,coefficient_GeV_minus2=1e-6)
        if self.spin==0:return ScalarSpace(**common,species='complex_elastic' if not delta else 'complex_transition',terms=tuple(terms))
        return FermionSpace(**common,blocks=tuple(terms))
    def seed(self,label_index=0,m=1000,delta=None,pn=(1,1)):
        x=np.zeros(len(self.bounds));x[0]=np.log10(m)
        if self.offset==2:x[1]=.5 if self.extended else (350 if self.branch=='endothermic' else -100) if delta is None else delta
        sl=self.slices[label_index];d=degree(self.spin,self.labels[label_index])+1;x[sl.start]=pn[0];x[sl.start+d]=pn[1]
        return x
    def encode(self,c):
        x=np.zeros(len(self.bounds));x[0]=np.log10(c.mass_GeV)
        if self.offset==2:
            x[1]=c.delta_keV
            if self.extended:
                lo,hi=window(c.mass_GeV);x[1]=(c.delta_keV-lo)/(hi-lo)
        source=c.terms if self.spin==0 else c.blocks
        for term in source:
            label=('scalar',term.direction) if self.spin==0 else ('chart',term.direction)
            if label not in self.labels:raise ValueError('Historical coordinate not in this finite family')
            j=self.labels.index(label);sl=self.slices[j];d=degree(self.spin,label)+1
            for a,n in enumerate(('proton','neutron','proton_imag','neutron_imag')[:2 if self.branch=='elastic' else 4]):
                e=getattr(term,n,C(0));poly=e.polynomial()
                if any(b or k>=d for k,b in poly):raise ValueError('Historical F outside declared D8 family')
                for (k,b),v in poly.items():x[sl.start+a*d+k]+=v*(.25/c.reference_GeV)**(2*k)/scale(self.spin,label)
        size=max(abs(x[self.offset:]),default=0)
        if size>1:x[self.offset:]/=size
        if any(v<lo or v>hi for v,(lo,hi) in zip(x,self.bounds)):raise ValueError('Historical mass/splitting outside branch')
        return x

def match(c):return matching_check(c) if isinstance(c,ScalarSpace) else matching_audit(c,fc(c)[0])
def waves(c):
    if isinstance(c,ScalarSpace):return unitarity_check(c)
    a=candidate_audit(c)
    if a['status']=='numerical_unresolved':raise ArithmeticError('Unresolved partial waves')
    a['largest']=max(r['max_abs_eigenvalue'] for v in a['partial_waves'].values() for r in v['points']);return a

class Search(Run):
    def __init__(self,out,mode):
        super().__init__(out);self.mode=mode;self.scalar_forward=self.forward
        self.fermion_forward=SharedForward(ROOT)
        self.complete_forward=Forward(ROOT,ROOT/'benchmarks/complete_nuclear_gcn_v3_20261016') if mode=='extended' else None
        self.results=[];self.controls=[];self.maxcalls=1000
        write(self.out/'contract.json',dict(self.metadata,mode=mode,runner_sha256=sha(Path(__file__)),
            max_DE_calls=1000,initial_population=16,generations=3 if mode=='legacy' else 4,seeds=[20265016,20265017],
            scope='Finite D8 correlated amplitude coordinates; missing direction16/Uvv remains generatable but unscored',
            new_response='consistent GCN all currents only where missing isotopes closed' if mode=='extended' else 'unchanged Helm/odd-Xe current subset',
            reward='raw q for optimization; descriptive coordinate-slot cost separately, no statistical meaning',
            pvalues=None,real_API_calls=0,toys=0,global_optimum_certified=False))
    def forward_for(self,spin):return self.complete_forward if self.mode=='extended' else (self.scalar_forward if spin==0 else self.fermion_forward)
    def final_checked(self,c,spin,key):
        self.audits+=1;path=self.out/key;path.mkdir(parents=True,exist_ok=False);write(path/'candidate.json',c.model_dump(mode='json'))
        try:
            m=match(c);wave=waves(c);f=self.forward_for(spin);sig,audit,w=f(c);direct,_,_=f(c,direct=True)
            err=float(np.max(abs(sig.coefficients-direct.coefficients)))
            if err>1e-8:raise ArithmeticError('Independent detector contraction failed')
            count=audit['reference_selected_count'];upper=min(100.,(.5/wave['largest'])**2*count) if wave['largest'] else 100.
            replace_signal(self.engine,sig,upper);fit=self.alternative(self.engine,key,dict(self.null['evaluation']['parameters'],signal_strength=min(.8,upper)),self.null)
            mu=fit['evaluation']['parameters']['signal_strength'];factor=float(np.sqrt(mu/count));q=max(0.,2*(self.null['evaluation']['nll']-fit['evaluation']['nll']))
            result=dict(self.metadata,status='scored',q=q,spin=spin,candidate=c.model_dump(mode='json'),fit=fit,forward=audit,
                nuclear_hash=f.bank.hash,coefficient_GeV_minus2=c.coefficient_GeV_minus2*factor,selected_signal_count=mu,fitted_partial_wave=wave['largest']*factor,fold_error=err)
            write(path/'matching.json',m);write(path/'unitarity.json',wave);np.savez_compressed(path/'signal.npz',coefficients=sig.coefficients,weights=w)
        except (ValueError,ArithmeticError,NotImplementedError) as e:result=dict(self.metadata,status='unresolved',q=None,spin=spin,reason=str(e))
        write(path/'result.json',result);return result
    def cell(self,spin,branch,seed,previous=None):
        co=Coordinates(spin,branch,self.mode=='extended');bb=np.array(co.bounds);rng=np.random.default_rng(seed);key=f'spin{spin}_{branch}_{seed}';path=self.out/key;path.mkdir()
        # Sparse starts plus full-space mutations. Incumbents are evaluated and
        # retained; this never promotes a worse subset optimum to a new bound.
        pop=np.array([co.seed(i%len(co.labels)) for i in range(16)])
        pop[1::2,self.offset if hasattr(self,'offset') else co.offset:]*=-1
        if self.mode=='extended':
            pop[0]=co.seed(len(co.labels)-1,pn=(1,-1));pop[1]=co.seed(len(co.labels)-1)
        anchors=[]
        if previous is not None:anchors.append(np.asarray(previous))
        if spin==0:
            old=json.loads((ROOT/'benchmarks/scalar_space_search_v1_20261016/results.json').read_text())
            for item in old:
                r=item['best']
                if item['branch']==branch and r and r['status']=='scored':
                    try:anchors.append(co.encode(ScalarSpace.model_validate(r['candidate'])))
                    except ValueError:pass
            for name in ('old_P','old_A'):
                r=json.loads((ROOT/f'benchmarks/scalar_space_controls_v1_20261016/{name}/result.json').read_text())
                if branch=='endothermic':
                    try:anchors.append(co.encode(ScalarSpace.model_validate(r['candidate'])))
                    except ValueError:pass
        # Prior O3 finalist is a feasible scalar anchor in the expanded space.
        if spin==0 and self.mode=='extended':
            r=json.loads((ROOT/'benchmarks/scalar_O3_search_v1_20261016/round2/final/result.json').read_text());c=ScalarSpace.model_validate(r['candidate'])
            try:anchors.insert(0,co.encode(c))
            except ValueError:pass
        for i,x in enumerate(anchors[:8]):pop[i]=x
        generations=3 if self.mode=='legacy' else 4
        write(path/'policy.json',dict(spin=spin,branch=branch,labels=co.labels,bounds=co.bounds,initial_population=pop.tolist(),generations=generations,seed=seed,dimension=len(bb),retained_anchors=[x.tolist() for x in anchors]))
        rows=[];warm=dict(self.null['evaluation']['parameters'],signal_strength=.8);f=self.forward_for(spin)
        def objective(x):
            nonlocal warm
            if self.objectives>=self.maxcalls:raise RuntimeError('Bounded DE budget exhausted')
            self.objectives+=1;row=dict(call=self.objectives,x=np.asarray(x).tolist());append(path/'reservations.jsonl',row);start=time.monotonic()
            try:
                c=co.make(x);m=match(c);sig,audit,_=f(c);replace_signal(self.engine,sig)
                fit=self.alternative(self.engine,key+str(self.objectives),warm,self.null);warm=fit['evaluation']['parameters'];q=max(0.,2*(self.null['evaluation']['nll']-fit['evaluation']['nll']))
                row.update(status='screening_only',q=q,nr_error=m['maximum_relative_error']);val=-q
            except (ValueError,ArithmeticError,NotImplementedError) as e:row.update(status='unscored',q=None,reason=str(e));val=1e6
            row['seconds']=time.monotonic()-start;rows.append(row);append(path/'trials.jsonl',row);return val
        # Evaluate every feasible historical anchor, even if more than the
        # population can hold; retain its best value as a certified feasible point.
        for x in anchors:objective(x)
        de=differential_evolution(objective,bb,init=pop,rng=rng,maxiter=generations,polish=False,tol=0,atol=0,workers=1,updating='immediate')
        valid=sorted([r for r in rows if r['q'] is not None],key=lambda r:r['q'],reverse=True);final=None;chosen=None
        for r in valid[:3]:
            final=self.final_checked(co.make(r['x']),spin,key+'/final'+str(valid.index(r)))
            if final['status']=='scored':chosen=r['x'];break
        item=dict(key=key,spin=spin,branch=branch,dimension=len(bb),evaluations=len(rows),valid_screens=len(valid),DE_converged=bool(de.success),best_x=chosen,best=final,
                  best_screen_q=valid[0]['q'] if valid else None,continuous_optimum_certified=False)
        self.results.append(item);write(self.out/'results.json',self.results);print(json.dumps({k:item[k] for k in ('key','evaluations','valid_screens','best_screen_q')}),flush=True)
        return chosen
    def run(self):
        for spin in (0,.5):
            for branch in (('endothermic',) if self.mode=='extended' else ('elastic','endothermic','exothermic')):
                x=None
                for seed in (20265016,20265017):x=self.cell(spin,branch,seed,x)
        write(self.out/'summary.json',dict(self.metadata,mode=self.mode,DE_calls=self.objectives,profile_starts=self.profiles,full_audits=self.audits,
            cells=len(self.results),real_API_calls=0,toys=0,complete_nuclear_space=False,global_optimum_certified=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--mode',choices=['legacy','extended'],required=True);a=p.parse_args();Search(a.output,a.mode).run()

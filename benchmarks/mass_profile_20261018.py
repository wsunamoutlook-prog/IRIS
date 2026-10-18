"""Fixed-mass DE profiles, using the frozen native all-spin evaluator.

No API or agent policy. A mass cell runs all three kinematic branches, then
refines its best branch. Native physics/likelihood failures remain unscored.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from scipy.optimize import differential_evolution

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.amplitude_agent import immutable
from dm_discovery.external_o1 import nuclei
from dm_discovery.f_grammar import Expression
from dm_discovery.f_matching import term
from dm_discovery.fermion_space import FermionSpace, ComplexBlock
from dm_discovery.scalar_space import ScalarSpace, ScalarTerm
from dm_discovery.spin_one import VectorSpace, VectorTerm
from dm_discovery.schemas import digest
from dm_discovery.search import source_fingerprint
from dm_discovery.storage import run_lock
from dm_discovery.unified_agent import compact
from dm_discovery.unified_evaluator import UnifiedEvaluator
from dm_discovery.unified_ledger import WorkLedger
from dm_discovery.unified_schema import UnifiedCandidate, UnifiedConfig, FAMILIES
from dm_discovery.spin_comparison import replace_signal

# Benchmark-local optimizer; the core likelihood and its native solver remain
# unchanged for independent-start verification.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mass_profile_optimizer_20261018 import scaled_profile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'benchmarks/mass_profile_20261018'
MASSES = (50.,100.,200.,300.,400.,500.,750.,1000.,1244.7492554605692,2000.,3000.,5000.)
SPINS = ('s0','s05','s1')
BRANCHES = ('elastic','endothermic','exothermic')
SHAPE = np.array([-.7,-1.5473044118666353,1.4247440580842126,-.002032328916546844])


def polynomial(a, b):
    const=lambda x:Expression(op='constant',value=float(x))
    return Expression(op='add',args=(const(a),Expression(op='multiply',args=(const(b),Expression(op='x')))))


def mass_key(mass):
    return format(mass,'.12g').replace('.','p')


def delta_limit(mass):
    # All Xe isotopes must have closed phase space before clipping is justified.
    vmax=776./299792.458
    return min(400.,max(.5*(mass*a['nuclear_mass_GeV']/(mass+a['nuclear_mass_GeV']))*vmax**2*1e6 for a in nuclei('Xe'))*(1-1e-8))


def bounds(mass, branch):
    shape=[(-3.,3.),(-5.,5.),(-5.,5.)]
    if branch=='elastic':return shape
    if branch=='endothermic':return [(.01,delta_limit(mass))]+shape+[(-2.,2.)]
    if branch=='exothermic':return [(-400.,-.01)]+shape+[(-2.,2.)]
    raise ValueError('Unknown branch')


def make_card(spin, mass, branch, values):
    values=np.asarray(values,float);bb=bounds(mass,branch)
    if len(values)!=len(bb) or not np.isfinite(values).all() or any(not a<=v<=b for v,(a,b) in zip(values,bb)):
        raise ValueError('Outside fixed-mass scan coordinates')
    if branch=='elastic':delta=0.;bp,an,bn=values;cn=0.
    else:delta,bp,an,bn,cn=values
    zero=Expression(op='constant',value=0.)
    kw=dict(proton=polynomial(1,bp),neutron=polynomial(an,bn),proton_imag=zero,
            neutron_imag=Expression(op='constant',value=float(cn)))
    common=dict(name='mass_profile',mass_GeV=float(mass),delta_keV=float(delta),reference_GeV=.25,coefficient_GeV_minus2=1e-6)
    if spin=='s05':return 'fermion_local',FermionSpace(**common,blocks=(ComplexBlock(contact=term('SP'),**kw),))
    common['species']='complex_elastic' if branch=='elastic' else 'complex_transition'
    if spin=='s0':return 'scalar',ScalarSpace(**common,terms=(ScalarTerm(direction='P',**kw),))
    if spin=='s1':return 'vector',VectorSpace(**common,terms=(VectorTerm(tensor='I',direction='P',**kw),))
    raise ValueError('Unknown spin')


def initial(mass,branch):
    if branch=='elastic':return SHAPE[:3].copy()
    delta=min(362.8,.9*delta_limit(mass)) if branch=='endothermic' else -350.
    return np.r_[delta,SHAPE]


def make_population(mass,branch,count,seed,anchor=None):
    rng=np.random.default_rng(seed);bb=np.array(bounds(mass,branch));pop=rng.uniform(bb[:,0],bb[:,1],size=(count,len(bb)))
    start=initial(mass,branch) if anchor is None else np.asarray(anchor,float)
    pop[0]=start
    # Shared bounded local starts and genuinely broad starts. No old score reuse.
    for j in range(1,count//2):
        scale=(bb[:,1]-bb[:,0])*.08
        pop[j]=np.clip(start+rng.normal(size=len(bb))*scale,bb[:,0],bb[:,1])
    if branch=='endothermic':
        # Start near each mass's high-recoil threshold without fixing its optimum.
        pop[1]=initial(mass,branch);pop[1,0]=min(362.8,.96*delta_limit(mass))
    if branch!='elastic':
        # Preserve v_min at 248 keV relative to the old best point. This is an
        # analytic starting guess, never a fixed splitting or a fitted score.
        linked=362.8+122.*248.*(1/1244.7492554605692-1/mass)
        pop[2]=initial(mass,branch);pop[2,0]=np.clip(linked,bb[0,0],bb[0,1])
    return pop


class WarmEvaluator(UnifiedEvaluator):
    """Same objective/constraints; carry converged background nuisance starts.

    Update also after immutable result replay, making interrupted DE deterministic.
    Selected optima are independently reprofiled from the original null start.
    """
    def __init__(self,*args):
        super().__init__(*args);self.last_nuisance=None
        original_make=self.exp.make;self._engine=None
        def reuse(tensor,scenario='neutron_tagged',counts=None):
            if counts is not None or scenario!='neutron_tagged':raise ValueError('Only the frozen experiment is allowed')
            if self._engine is None:self._engine=original_make(tensor,scenario)
            else:replace_signal(self._engine,tensor)
            return self._engine
        self.exp.make=reuse
    def profile(self,engine,fixed,warm,label):
        if label!='shared_null' and self.last_nuisance is not None:
            warm=dict(self.last_nuisance,signal_strength=warm['signal_strength'])
        for attempt in range(3):
            key=dict(likelihood=engine.likelihood_hash,fixed=fixed,warm=warm,attempt=attempt,label=label,optimizer='scaled-SLSQP-v1' if attempt<2 else 'native-fallback')
            fn=(lambda:scaled_profile(engine,fixed,warm=warm,max_evaluations=self.config.max_profile_evaluations)) if attempt<2 else (lambda:engine.profile(fixed,warm=warm,max_evaluations=self.config.max_profile_evaluations))
            r=self.ledger.perform('profile',key,fn,units=self.config.max_profile_evaluations)
            if r['status']!='returned':raise ArithmeticError('Profile failed: '+r.get('reason',r['error_type']))
            fit=r['value']
            if fit['converged']:return fit
            warm=fit['evaluation']['parameters']
        raise ArithmeticError('Profile did not converge after three budgeted starts')
    def evaluate(self,item,card):
        result=super().evaluate(item,card)
        if result['status']=='scored':self.last_nuisance=dict(result['fit']['parameters'])
        return result


def de_stage(spin,mass,branch,stage,evaluator,ledger,out,*,anchor=None):
    path=out/f'{stage}_{branch}.json'
    # Replay completed stages only for their final nuisance warm state.
    if path.exists():
        saved=json.loads(path.read_text())
        if saved['best'] is not None:evaluator.last_nuisance=saved['best']['fit']['parameters']
        return saved
    seed=20261018+MASSES.index(mass)*100+BRANCHES.index(branch)*7+(10000 if stage=='refine' else 0)
    count,generations=(12,7) if stage=='refine' else (8,3)
    pop=make_population(mass,branch,count,seed,anchor);rows=[]
    def objective(x):
        x=np.asarray(x,float).tolist();identity=dict(stage=stage,branch=branch,index=len(rows),x=x)
        def calculate():
            family,card=make_card(spin,mass,branch,x)
            item=UnifiedCandidate(id=f'{spin}_{branch}',family=family,amplitude_json=card.model_dump_json(),
                rationale='Fixed-mass profile of historical winning covariant; frozen data/background.',coordinates=())
            return evaluator.evaluate(item,card)
        r=ledger.perform('de',identity,calculate)
        row=r['value'] if r['status']=='returned' else dict(status='unresolved',q=None,reason=r.get('reason',r['error_type']))
        if row['status']=='scored':evaluator.last_nuisance=dict(row['fit']['parameters'])
        rows.append(dict(x=x,**row))
        if len(rows)%count==0:
            valid=[v['q'] for v in rows if v.get('q') is not None]
            print(json.dumps(dict(spin=spin,mass=mass,branch=branch,stage=stage,calls=len(rows),best_q=max(valid) if valid else None)),flush=True)
        return -row['q'] if row.get('q') is not None else 1e100
    de=differential_evolution(objective,bounds(mass,branch),init=pop,rng=np.random.default_rng(seed),
        maxiter=generations,polish=False,tol=1e-5,atol=1e-5,updating='immediate',workers=1)
    valid=[r for r in rows if r.get('q') is not None]
    best=max(valid,key=lambda r:r['q']) if valid else None
    result=dict(spin=spin,mass_GeV=mass,branch=branch,stage=stage,bounds=[list(b) for b in bounds(mass,branch)],seed=seed,
        calls=len(rows),scored=len(valid),DE_converged=bool(de.success),DE_message=str(de.message),best=best,
        failures=[dict(x=r['x'],status=r['status'],reason=r.get('reason')) for r in rows if r.get('q') is None],
        point_hashes=[digest(r) for r in rows],inference_tier='approximate_recast',global_pvalue=None)
    immutable(path,result)
    return result


def run_cell(spin,mass):
    out=BASE/spin/mass_key(mass);out.mkdir(parents=True,exist_ok=True)
    with run_lock(out):
        cfg=UnifiedConfig(analysis_id=f'mass-profile-{spin}-{mass_key(mass)}',complexity_weight=0,
            max_de_calls=400,max_physics_calls=420,max_profile_calls=1300,max_total_reserved_evaluations=6500000)
        ledger=WorkLedger(out,cfg);evaluator=WarmEvaluator(ROOT,cfg,ledger)
        old=json.loads((ROOT/'benchmarks/assistant60_20261018/s0/contract.json').read_text())
        if evaluator.contract!=old['experiment']:raise ValueError('Frozen experiment differs from historical campaign')
        source=source_fingerprint(ROOT)
        validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
        if validation['status']!='passed' or validation['source_hash']!=source:raise ValueError('Run full validation first')
        contract=dict(source_hash=source,evaluator_version=EVALUATOR_VERSION,experiment=evaluator.contract,
            driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),config=cfg.model_dump(mode='json'),
            optimizer_sha256=hashlib.sha256((Path(__file__).parent/'mass_profile_optimizer_20261018.py').read_bytes()).hexdigest(),
            fixed_mass_GeV=mass,spin=spin,protocol_sha256=hashlib.sha256((ROOT/'docs/MASS_PROFILE_GOALS_20261018.md').read_bytes()).hexdigest())
        immutable(out/'contract.json',contract)
        if (out/'summary.json').exists():return json.loads((out/'summary.json').read_text())
        stages=[de_stage(spin,mass,b,'coarse',evaluator,ledger,out) for b in BRANCHES]
        valid=[r for r in stages if r['best'] is not None]
        if valid:
            coarse=max(valid,key=lambda r:r['best']['q'])
            stages.append(de_stage(spin,mass,coarse['branch'],'refine',evaluator,ledger,out,anchor=coarse['best']['x']))
        winners={b:max([s['best'] for s in stages if s['branch']==b and s['best']],key=lambda r:r['q'],default=None) for b in BRANCHES}
        best=max((w for w in winners.values() if w),key=lambda r:r['q'],default=None)
        result=dict(spin=spin,mass_GeV=mass,contract=contract,branches=winners,best=best,
            stages=[{k:v for k,v in s.items() if k not in ('best','point_hashes','failures')} for s in stages],
            counters=ledger.counters(),inference_tier='approximate_recast',global_pvalue=None,official_reproduction=False)
        immutable(out/'summary.json',result)
        return result


def launch(spin,mass):
    logs=BASE/'logs';logs.mkdir(parents=True,exist_ok=True)
    path=logs/f'{spin}_{mass_key(mass)}.log';start=time.monotonic()
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
    with path.open('a') as f:
        p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--cell',spin,str(mass)],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT)
    print(json.dumps(dict(spin=spin,mass=mass,exit_code=p.returncode,seconds=time.monotonic()-start,log=str(path))),flush=True)
    return p.returncode


def main():
    p=argparse.ArgumentParser();p.add_argument('--cell',nargs=2);p.add_argument('--workers',type=int,default=3)
    p.add_argument('--masses',type=float,nargs='+',default=list(MASSES));p.add_argument('--spins',nargs='+',default=list(SPINS),choices=SPINS)
    a=p.parse_args()
    if a.cell:
        result=run_cell(a.cell[0],float(a.cell[1]));print(json.dumps(dict(status='completed',spin=result['spin'],mass=result['mass_GeV'],best_q=result['best']['q'] if result['best'] else None)),flush=True)
    else:
        tasks=[(s,m) for m in a.masses for s in a.spins]
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
            codes=list(pool.map(lambda x:launch(*x),tasks))
        if any(codes):raise SystemExit('Some cells failed; inspect immutable logs before resuming')


if __name__=='__main__':main()

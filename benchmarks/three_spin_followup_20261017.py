"""One explicit enlarged-current round after the frozen 0.16.0 pilot."""
from pathlib import Path
import argparse,json,numpy as np,shutil
from three_spin_search_20261017 import Study,ROOT,BRANCHES,write,sha,parse,replace_signal
from scattering_search_20261016 import Coordinates as OldCoordinates,polynomial
from dm_discovery.vector_search import Coordinates as VectorCoordinates
from dm_discovery.fermion_space import FermionSpace,ComplexBlock
from dm_discovery.f_matching import term
from three_spin_profile_polish_20261017 import ProfilePolishMixin


class FermionCoordinates:
    """Keep all previous chart coordinates; add regular AA/AV counterparts.

    These two covariants need correlated generic F functions. Adding them is
    an explicitly enlarged search space, not a seventeenth independent spin
    direction. The priors .5 and 500 match vector JA/JV leading normalization.
    """
    def __init__(self,branch):
        self.old=OldCoordinates(.5,branch,False);self.branch=branch;self.offset=self.old.offset
        self.labels=self.old.labels+[('regular','AA'),('regular','AV')]
        self.slices=list(self.old.slices);self.bounds=list(self.old.bounds)
        for label in ('AA','AV'):
            start=len(self.bounds);count=4 if branch=='elastic' else 8
            self.slices.append(slice(start,start+count));self.bounds += [(-1,1)]*count
    def make(self,x):
        if len(x)!=len(self.bounds) or not np.isfinite(x).all() or any(not lo<=v<=hi for v,(lo,hi) in zip(x,self.bounds)):
            raise ValueError('Outside extended fermion coordinates')
        old=x[:len(self.old.bounds)];blocks=[]
        if np.any(old[self.offset:]):blocks.extend(self.old.make(old).blocks)
        for label,sl,scale in zip(('AA','AV'),self.slices[-2:],(.5,500.)):
            a=np.asarray(x[sl])*scale
            if not np.any(a):continue
            kw=dict(proton=polynomial(*a[:2]),neutron=polynomial(*a[2:4]))
            if self.offset==2:kw.update(proton_imag=polynomial(*a[4:6]),neutron_imag=polynomial(*a[6:8]))
            blocks.append(ComplexBlock(contact=term(label),**kw))
        return FermionSpace(name='dirac_with_regular_currents',mass_GeV=float(10**x[0]),delta_keV=0 if self.offset==1 else float(x[1]),
            reference_GeV=.25,coefficient_GeV_minus2=1e-6,blocks=tuple(blocks))
    def seed(self,label_index=0,m=1000,delta=None,pn=(1,1)):
        if label_index<15:return np.r_[self.old.seed(label_index,m,delta,pn),np.zeros(len(self.bounds)-len(self.old.bounds))]
        x=np.zeros(len(self.bounds));x[:self.offset]=self.old.seed(0,m,delta,pn)[:self.offset]
        sl=self.slices[label_index];x[sl.start]=pn[0];x[sl.start+2]=pn[1];return x
    def encode(self,c):return np.r_[self.old.encode(c),np.zeros(len(self.bounds)-len(self.old.bounds))]

class Followup(ProfilePolishMixin,Study):
    campaign_rounds=1
    round_indices=(3,)
    objective_budget=144
    audit_budget=12
    def __init__(self,out,parent):
        super().__init__(out);parent=Path(parent)
        summary=json.loads((parent/'summary.json').read_text())
        if summary['status']!='completed' or summary['DE_objective_calls']>432 or summary['full_audits']>54:
            raise ValueError('Unexpected parent campaign or exhausted combined budget')
        reference=json.loads((ROOT/'benchmarks/vector_current_reference_v2_20261017/manifest.json').read_text())
        if reference['status']!='passed' or reference['source_hash']!=self.source:
            raise ValueError('Independent spin-one nuclear reference must pass for current source')
        self.parent=parent;self.parent_summary=summary;self.priority_current_seeds=True;self.full_space_probe=True;self.finalist_counts={0:1,.5:1,1:2}
        rows=json.loads((parent/'results.json').read_text())
        for spin in (0,.5,1):
            for branch in BRANCHES:
                best=max((r for r in rows if r['spin']==spin and r['branch']==branch and r['best']),key=lambda r:r['best']['q'])
                v=np.asarray(best['best_x']);extra=(8 if branch=='elastic' else 16) if spin in (.5,1) else 0
                self.history[spin,branch]=np.r_[v,np.zeros(extra)]
        write(self.out/'followup_contract.json',dict(self.metadata,parent=str(parent),parent_summary_sha256=sha(parent/'summary.json'),
            new_currents=['vector JA','vector JV','Dirac regular AA','Dirac regular AV'],new_interference='R with JA/JV before spin trace',DE_objectives=144,full_audits=12,
            combined_DE_budget=576,combined_full_audit_budget=66,reference_sha256=sha(ROOT/'benchmarks/vector_current_reference_v2_20261017/manifest.json'),
            mode='one more finite three-spin round, source versions kept distinct',priority_starts='pure JA/AA, pure JV/AV, mixed prior-best plus new currents',
            dense_probe=True,nuisance_recheck_starts=3,nuisance_recheck_q_spread_tolerance=.001,
            real_API_calls=0,toys=0))
        shutil.copyfile(__file__,self.out/Path(__file__).name)
        helper=ROOT/'benchmarks/three_spin_profile_polish_20261017.py'
        shutil.copyfile(helper,self.out/'runner_dependencies'/helper.name)
    def coordinates(self,spin,branch):
        return VectorCoordinates(branch) if spin==1 else FermionCoordinates(branch) if spin==.5 else OldCoordinates(0,branch,False)
    def run(self):
        for branch in BRANCHES:
            for spin in (0,.5,1):self.cell(spin,branch,3)
        # Same candidates, fresh nuisance starts: this checks optimization,
        # not independent data or additional theory hypotheses.
        checks=[]
        write(self.out/'recheck_protocol.json',dict(profile_q_spread_tolerance=.001,starts=['stored_best','null_small_signal','null_large_signal'],
            source_hash=self.source,new_theory_proposals=0,new_data=False))
        for row in self.results:
            b=row['best'];card=parse(row['spin'],b['candidate']);tensor,audit,_=self.forwards[row['spin']](card)
            wave=b['reference_partial_wave'];upper=min(100.,(.5/wave)**2*audit['reference_selected_count']) if wave else 100.
            replace_signal(self.engine,tensor,upper);fits=[]
            starts=[b['fit']['evaluation']['parameters'],dict(self.null['evaluation']['parameters'],signal_strength=min(.05,upper)),
                    dict(self.null['evaluation']['parameters'],signal_strength=min(4.,upper))]
            for i,start in enumerate(starts):fits.append(self.alternative(self.engine,row['key']+f'/recheck{i}',start,self.null))
            q=[max(0.,2*(self.null['evaluation']['nll']-r['evaluation']['nll'])) for r in fits]+[b['q']]
            checks.append(dict(spin=row['spin'],branch=row['branch'],q=q,spread=max(q)-min(q),passed=max(q)-min(q)<=.001,fits=fits))
            write(self.out/'rechecks.json',checks)
        if not all(r['passed'] for r in checks):raise ArithmeticError('Finalist nuisance-start stability unresolved; do not finalize ranking')
        write(self.out/'summary.json',dict(self.metadata,status='completed',rounds=1,cells=len(self.results),
            DE_objective_calls=self.objectives,nuisance_profile_starts=self.profiles,full_audits=self.audits,
            real_API_calls=0,toys=0,complete_nuclear_space=False,global_optimum_certified=False,
            combined_DE_objectives=self.objectives+self.parent_summary['DE_objective_calls'],
            combined_full_audits=self.audits+self.parent_summary['full_audits'],maximum_recheck_q_spread=max(r['spread'] for r in checks)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--parent',type=Path,required=True)
    a=p.parse_args();Followup(a.output,a.parent).run()

"""Finish stopped nuisance checks without rerunning or altering the search."""
from pathlib import Path
import argparse,json,shutil
from scalar_space_search_20261016 import Run,ROOT,write,sha
from three_spin_search_20261017 import parse
from three_spin_profile_polish_20261017 import ProfilePolishMixin
from dm_discovery.spin_comparison import SharedForward,replace_signal
from dm_discovery.vector_search import VectorForward

class Recovery(ProfilePolishMixin,Run):
    def run_checks(self,parent):
        parent=Path(parent);rows=json.loads((parent/'results.json').read_text())
        if len(rows)!=9 or (parent/'summary.json').exists():raise ValueError('Expected exactly nine completed cells and no completed summary')
        if any(r['best']['source_hash']!=self.source for r in rows):raise ValueError('Physics source changed')
        for key in ('dataset_hash','event_hash','background_hash','kernel_hash','nuclear_hash'):
            if any(r['best'][key]!=self.metadata[key] for r in rows):raise ValueError('Inputs changed')
        old_profiles=len((parent/'profile_reservations.jsonl').read_text().splitlines())
        controls={0:self.forward}
        for spin,cls in ((.5,SharedForward),(1,VectorForward)):
            obj=object.__new__(cls);obj.__dict__.update(self.forward.__dict__);controls[spin]=obj
        contract=dict(self.metadata,parent=str(parent),parent_results_hash=sha(parent/'results.json'),
            maximum_profile_starts=100,q_spread_tolerance=.001,KKT_tolerance=5e-5,
            DE_objectives=0,new_theory_proposals=0,original_failure_preserved=True,
            correction='bounded diagonal Newton restart of an interior parameter, then unchanged core profile acceptance',
            starts=['stored_best','null_small_signal','null_large_signal'])
        (self.out/'contract.json').rename(self.out/'unused_scalar_helper_defaults.json')
        write(self.out/'contract.json',contract)
        shutil.copyfile(__file__,self.out/Path(__file__).name)
        helper=ROOT/'benchmarks/three_spin_profile_polish_20261017.py';shutil.copyfile(helper,self.out/helper.name)
        checks=[]
        for row in rows:
            if self.profiles>85:raise RuntimeError('Recovery profile budget nearly exhausted')
            b=row['best'];card=parse(row['spin'],b['candidate']);tensor,audit,_=controls[row['spin']](card)
            wave=b['reference_partial_wave'];upper=min(100.,(.5/wave)**2*audit['reference_selected_count']) if wave else 100.
            replace_signal(self.engine,tensor,upper)
            starts=[b['fit']['evaluation']['parameters'],dict(self.null['evaluation']['parameters'],signal_strength=min(.05,upper)),
                    dict(self.null['evaluation']['parameters'],signal_strength=min(4.,upper))]
            fits=[self.alternative(self.engine,row['key']+f'/recheck{i}',start,self.null) for i,start in enumerate(starts)]
            q=[max(0.,2*(self.null['evaluation']['nll']-f['evaluation']['nll'])) for f in fits]+[b['q']]
            checks.append(dict(spin=row['spin'],branch=row['branch'],q=q,spread=max(q)-min(q),passed=max(q)-min(q)<=.001,fits=fits))
            write(self.out/'rechecks.json',checks)
            print(row['key'],checks[-1]['spread'],checks[-1]['passed'],flush=True)
        if not all(c['passed'] for c in checks):raise ArithmeticError('Nuisance-start spread remains unresolved')
        write(self.out/'summary.json',dict(self.metadata,status='passed',profiles=self.profiles,cases=len(checks),
            maximum_recheck_q_spread=max(r['spread'] for r in checks),new_DE_objectives=0))
        first=Path(json.loads((parent/'followup_contract.json').read_text())['parent'])
        old=json.loads((first/'summary.json').read_text())
        # This summary did not previously exist. All failed logs and partial
        # rechecks remain intact, with explicit references to the recovery.
        write(parent/'summary.json',dict(self.metadata,status='completed',rounds=1,cells=9,DE_objective_calls=144,
            nuisance_profile_starts=old_profiles+self.profiles,full_audits=12,real_API_calls=0,toys=0,
            complete_nuclear_space=False,global_optimum_certified=False,
            combined_DE_objectives=144+old['DE_objective_calls'],combined_full_audits=12+old['full_audits'],
            maximum_recheck_q_spread=max(r['spread'] for r in checks),
            original_recheck_status='stopped_on_KKT_failure_preserved',recovery_directory=str(self.out),
            additional_profile_log=str(self.out/'profiles.jsonl'),additional_profile_reservations=str(self.out/'profile_reservations.jsonl')))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();Recovery(a.output).run_checks(a.parent)

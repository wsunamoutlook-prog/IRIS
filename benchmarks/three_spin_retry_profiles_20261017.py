"""Retry only previously unscored optimizer failures, never new proposals."""
from pathlib import Path
import argparse,json
from three_spin_followup_20261017 import Followup
from three_spin_search_20261017 import Study,write,sha,match,replace_signal
from three_spin_profile_polish_20261017 import ProfilePolishMixin

class Retry(ProfilePolishMixin,Study):
    campaign_rounds=0
    round_indices=()
    objective_budget=0
    audit_budget=2
    coordinates=Followup.coordinates
    def retry(self,parent):
        parent=Path(parent);results=json.loads((parent/'results.json').read_text());requests=[]
        for f in sorted(parent.glob('round*/*/trials.jsonl')):
            info=json.loads((f.parent/'policy.json').read_text())
            for line in f.read_text().splitlines():
                trial=json.loads(line)
                if trial.get('reason')=='Unresolved nuisance profile':requests.append((info,trial))
        if len(requests)!=2:raise ValueError('Expected the two recorded numerical failures')
        write(self.out/'retry_contract.json',dict(self.metadata,parent=str(parent),original_trials=2,new_theory_proposals=0,
            new_DE_objectives=0,maximum_additional_full_audits=2,profile_tolerance=5e-5,
            method='replay saved coordinates using the same physics and repaired restart policy'))
        rows=[]
        for info,trial in requests:
            spin=info['spin'];branch=info['branch'];co=self.coordinates(spin,branch);card=co.make(trial['x'])
            m=match(card);tensor,audit,_=self.forwards[spin](card);replace_signal(self.engine,tensor)
            fit=self.alternative(self.engine,'retry_'+str(trial['global_call']),dict(self.null['evaluation']['parameters'],signal_strength=.8),self.null)
            q=max(0.,2*(self.null['evaluation']['nll']-fit['evaluation']['nll']))
            previous=next(r['best']['q'] for r in results if r['spin']==spin and r['branch']==branch)
            final=self.final_checked(card,spin,'final_'+str(trial['global_call'])) if q>previous+1e-6 else None
            rows.append(dict(original_global_call=trial['global_call'],spin=spin,branch=branch,q=q,previous_best_q=previous,
                beats_previous=bool(final and final['status']=='scored' and final['q']>previous+1e-6),
                candidate=card.model_dump(mode='json'),fit=fit,final=final))
            write(self.out/'retries.json',rows);print(trial['global_call'],q,previous,flush=True)
        write(self.out/'summary.json',dict(self.metadata,status='completed',numerical_retries=len(rows),
            new_theory_proposals=0,new_DE_objectives=0,full_audits=self.audits,nuisance_profile_starts=self.profiles,
            ranking_changed=any(r['beats_previous'] for r in rows)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--parent',type=Path,required=True)
    a=p.parse_args();Retry(a.output).retry(a.parent)

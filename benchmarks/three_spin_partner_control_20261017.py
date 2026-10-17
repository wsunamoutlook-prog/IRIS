"""One reasoned vector counterpart of the retained Dirac endothermic candidate.

Not an extra DE round and not a transferred data score. Full covariant,
matching, nuclear/detector, partial-wave and likelihood gates run anew.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['VECLIB_MAXIMUM_THREADS']='1'
from pathlib import Path
import argparse,json,numpy as np
from three_spin_search_20261017 import Study,ROOT,write,sha,replace_signal
from three_spin_profile_polish_20261017 import ProfilePolishMixin
from dm_discovery.spin_one import VectorSpace,VectorTerm,VectorContact,matching_check
from dm_discovery.fermion_space import FermionSpace
from dm_discovery.f_grammar import Expression

class Control(ProfilePolishMixin,Study):
 campaign_rounds=0;round_indices=();objective_budget=0;audit_budget=1
 def run(self):
  parent=ROOT/'benchmarks/three_spin_followup_v1_20261017/results.json'
  old=next(r for r in json.loads(parent.read_text()) if r['spin']==.5 and r['branch']=='endothermic')['best']
  f=FermionSpace.model_validate(old['candidate'])
  if len(f.blocks)!=1 or f.blocks[0].direction!=13:raise ValueError('Counterpart derivation assumes only X_A N_P')
  b=f.blocks[0];ratio=b.neutron.value/abs(b.proton.value)
  t=VectorContact(nucleon='P',momenta=('k','l'),epsilon=(0,1,2,3),component='antihermitian')
  card=VectorSpace(name='vector_P_epsilon_kl_partner',mass_GeV=f.mass_GeV,delta_keV=f.delta_keV,species='complex_transition',terms=(VectorTerm(contact=t,proton=Expression(op='constant',value=-1.),neutron=Expression(op='constant',value=ratio)),))
  write(self.out/'control_contract.json',dict(self.metadata,proposal_count=1,DE_calls=0,origin='analytical rank-one counterpart of a retained Dirac X_A N_P amplitude',parent_sha256=sha(parent),freeze='same mass, delta, p/n ratio; profile only common normalization and existing nuisances',not_an_independent_search=True,not_a_transferred_score=True,relative_shape_tolerance=1e-8,nuisance_q_spread_tolerance=.001))
  a,_,wa=self.forwards[.5](f);z,_,wz=self.forwards[1](card)
  shape_error=float(np.max(abs(a.coefficients-z.coefficients)))
  if shape_error>1e-8:raise ArithmeticError(f'Counterpart normalized detector spectrum differs: {shape_error}')
  real=VectorSpace.model_validate(dict(card.model_dump(mode='json'),species='real_transition',terms=[dict(card.terms[0].model_dump(mode='json'),contact=dict(t.model_dump(mode='json'),crossing='even'))]))
  matching_check(real);rz,_,_=self.forwards[1](real)
  real_error=float(np.max(abs(z.coefficients-rz.coefficients)))
  if real_error>1e-8:raise ArithmeticError('Real projected counterpart differs')
  write(self.out/'real_candidate.json',real.model_dump(mode='json'))
  best=self.final_checked(card,1,'candidate')
  if best['status']!='scored':raise ArithmeticError(best['reason'])
  upper=min(100.,(.5/best['reference_partial_wave'])**2*best['forward']['reference_selected_count']);replace_signal(self.engine,z,upper)
  starts=[best['fit']['evaluation']['parameters'],dict(self.null['evaluation']['parameters'],signal_strength=min(.05,upper)),dict(self.null['evaluation']['parameters'],signal_strength=min(4.,upper))]
  fits=[self.alternative(self.engine,f'recheck{i}',s,self.null) for i,s in enumerate(starts)];q=[best['q']]+[2*(self.null['evaluation']['nll']-r['evaluation']['nll']) for r in fits]
  passed=max(q)-min(q)<=.001
  write(self.out/'rechecks.json',dict(q=q,spread=max(q)-min(q),passed=passed,fits=fits))
  write(self.out/'result.json',dict(self.metadata,status='completed' if passed else 'unresolved',spin=1,branch='endothermic',kind='reasoned_covariant_counterpart',best=best,detector_shape_error=shape_error,real_projected_shape_error=real_error,physical_prediction_recomputed=True,DE_calls=0,proposal_count=1,full_audits=self.audits,nuisance_profile_starts=self.profiles))
  print(dict(q=best['q'],shape_error=shape_error,real_error=real_error,passed=passed),flush=True)
  if not passed:raise ArithmeticError('Counterpart nuisance stability unresolved')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();Control(a.output).run()

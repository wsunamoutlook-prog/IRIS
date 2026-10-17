"""Equal-budget constant single-structure controls after multi-F feedback."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
import numpy as np
from scipy.optimize import differential_evolution
from dm_discovery.f_de import CachedSignal
from dm_discovery.f_grammar import FCandidate,Expression
from dm_discovery.f_matching import compile_nr,matching_audit
from dm_discovery.f_lz_latest import LatestFEvaluator
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--candidate',type=Path,required=True);p.add_argument('--campaign',type=Path,required=True)
p.add_argument('--output',type=Path,required=True);p.add_argument('--seed',type=int,required=True);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=False)
card=FCandidate.model_validate_json(a.candidate.read_text())
assert len(card.blocks)==1 and not card.exchanges
assert card.blocks[0].proton.degree==card.blocks[0].neutron.degree==0
e=LatestFEvaluator(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',ROOT/'benchmarks/f_spin_bank_20261013')
contract=json.loads((a.campaign/'contract.json').read_text());assert contract['source_hash']==source_fingerprint(ROOT) and contract['likelihood']==e.contract
validation=json.loads((ROOT/'logs/validation_summary.json').read_text());assert validation['status']=='passed' and validation['source_hash']==source_fingerprint(ROOT)
memory=json.loads((a.campaign/'memory.json').read_text())
bounds=((float(np.log10(500)),float(np.log10(5000))),(330.,390.),(-1.2,2.))
initial=np.array([np.log10(card.mass_GeV),card.delta_keV,float(card.blocks[0].neutron.evaluate(0)/card.blocks[0].proton.evaluate(0))])
write(a.output/'protocol.json',dict(contract=contract,script_sha256=sha(Path(__file__)),parent_memory_hash=digest(memory),
                                  candidate=card.model_dump(mode='json'),parameter_names=['log10_mass_GeV','delta_keV','neutron_proton_ratio'],
                                  bounds=bounds,initial=initial.tolist(),seed=a.seed,population=12,generations=4,
                                  maximum_DE_evaluations=60,maximum_final_evaluations=2,purpose='Control for better parameter optimization; not new multi-A family'))
cached=CachedSignal(e);e.validated_null(lambda ee,f,w:ee.profile(f,warm=w),a.output);rows=[]
def point(x):
 b=card.blocks[0];n=Expression(op='constant',value=float(b.proton.evaluate(0)*x[2]))
 return card.model_copy(update={'mass_GeV':float(10**x[0]),'delta_keV':float(x[1]),'blocks':(b.model_copy(update={'neutron':n}),)})
def objective(x):
 if len(rows)>=60:raise RuntimeError('Control DE budget exhausted')
 row=dict(call=len(rows)+1,x=np.asarray(x).tolist(),reward=None)
 with (a.output/'reservations.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
 try:
  c=point(x);co,_=compile_nr(c);nr=matching_audit(c,co);signal,_=cached(c);engine=e.make(signal);attempts=[]
  for warm in (e.null['evaluation']['parameters'],None):
   fit=engine.profile(warm=warm,max_evaluations=1200);attempts.append(dict(converged=fit['converged'],kkt=fit['kkt'],optimizer_evaluations=fit['optimizer_evaluations']))
   if fit['converged']:break
  row['profiles']=attempts
  if not fit['converged']:raise ArithmeticError('Profile failed convergence gate')
  diff=2*(e.null['evaluation']['nll']-fit['evaluation']['nll'])
  if diff < -1e-6:raise ArithmeticError('Alternative worse than null')
  score=max(0.,diff)-.15*c.complexity()['score']
  row.update(status='screened_not_unitarity_certified',screening_score=score,candidate=c.model_dump(mode='json'),nr_remainder=nr['maximum_relative_error'])
 except (ValueError,ArithmeticError,NotImplementedError) as exc:
  score=None;row.update(status='unscored',screening_score=None,reason=str(exc))
 rows.append(row)
 with (a.output/'trials.jsonl').open('a') as f:f.write(json.dumps(row,allow_nan=False)+'\n')
 print(json.dumps(dict(call=len(rows),screening_score=score,status=row['status'])),flush=True)
 return -score if score is not None else 1e6
rng=np.random.default_rng(a.seed);bb=np.array(bounds);pop=rng.uniform(bb[:,0],bb[:,1],(12,3));pop[0]=initial
de=differential_evolution(objective,bounds,init=pop,rng=rng,maxiter=4,polish=False,tol=0,atol=0,workers=1)
valid=sorted((r for r in rows if r['screening_score'] is not None),key=lambda r:r['screening_score'],reverse=True)
finals=[]
for j,row in enumerate(valid[:2]):
 c=FCandidate.model_validate(row['candidate'])
 try:result=e.evaluate(c,a.output/f'final_{j+1:02d}')
 except (ValueError,ArithmeticError,NotImplementedError) as exc:result=dict(status='unresolved',reward=None,reason=str(exc))
 finals.append(dict(candidate=c.model_dump(mode='json'),x=row['x'],result=result));write(a.output/f'final_{j+1:02d}_result.json',result)
write(a.output/'summary.json',dict(contract=contract,DE_calls=len(rows),DE_success=bool(de.success),DE_message=str(de.message),
                                 global_optimum_certified=False,finalists=finals,local_pvalue=None,global_pvalue=None,
                                 profile_calls=sum(len(r.get('profiles',[])) for r in rows),optimizer_calls=sum(p['optimizer_evaluations'] for r in rows for p in r.get('profiles',[]))))

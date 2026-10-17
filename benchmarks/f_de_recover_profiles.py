"""Bounded changed-start recovery of failed screening profiles; no final rewards."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import argparse,json
from dm_discovery.f_de import Family,CachedSignal
from dm_discovery.f_lz_latest import LatestFEvaluator
from dm_discovery.f_nuclear import write
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--round',type=int,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=False)
contract=json.loads((a.run/'contract.json').read_text());assert contract['source_hash']==source_fingerprint(ROOT)
e=LatestFEvaluator(ROOT,ROOT/'benchmarks/f_signal_kernels_20261013',ROOT/'benchmarks/f_spin_bank_20261013');assert e.contract==contract['likelihood'];cached=CachedSignal(e)
rd=a.run/f'round_{a.round:02d}';e.null=json.loads((rd/'null.json').read_text());assert e.null['converged']
write(a.output/'protocol.json',dict(contract=contract,max_points=12,max_starts_per_point=3,kkt_tolerance=5e-5,final_reward=None))
rows=[]
for fd in sorted(rd.iterdir()):
 if not fd.is_dir():continue
 f=Family.model_validate_json((fd/'definition.json').read_text());trials=[json.loads(s) for s in (fd/'trials.jsonl').read_text().splitlines()]
 for trial in trials:
  if not trial.get('reason','').startswith('Nuisance profile unresolved'):continue
  if len(rows)>=12:break
  card=f.card(trial['x']);signal,_=cached(card);engine=e.make(signal)
  path=fd/'final_01/fits.json';warm=json.loads(path.read_text())[-1]['evaluation']['parameters'] if path.exists() else e.null['evaluation']['parameters']
  attempts=[];dest=a.output/f'{fd.name}_{trial["call"]}';dest.mkdir()
  for j in range(3):
   fit=engine.profile(warm=warm);attempts.append(fit);write(dest/f'profile{j}.json',fit)
   if fit['converged']:break
   warm=dict(fit['evaluation']['parameters']);warm['gain1_z']+=.01 if warm['gain1_z']<3.9 else -.01
  score=2*max(0,e.null['evaluation']['nll']-fit['evaluation']['nll'])-.15*card.complexity()['score'] if fit['converged'] else None
  row=dict(family=fd.name,trial=trial['call'],x=trial['x'],screening_score=score,final_reward=None,
           converged=fit['converged'],profile_attempts=len(attempts),optimizer_evaluations=sum(x['optimizer_evaluations'] for x in attempts))
  rows.append(row);print(json.dumps(row),flush=True)
write(a.output/'summary.json',dict(contract=contract,rows=rows,recovered=sum(r['converged'] for r in rows),still_unresolved=sum(not r['converged'] for r in rows),interpretation='Changed-start numerical recovery, not another DE generation or independent discovery; final full-amplitude certification still required'))

"""Join disjoint spin results and account for every interrupted reservation."""
from pathlib import Path
import argparse,json,shutil,os
ROOT=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def nlines(p):return len(p.read_text().splitlines()) if p.exists() else 0

def run(out):
 out.mkdir(parents=True,exist_ok=False)
 parent=ROOT/'benchmarks/three_spin_extension_v1_20261017'
 workers=[ROOT/'benchmarks/three_spin_extension_s0_v3_20261017']+[ROOT/f'benchmarks/three_spin_extension_{tag}_v2_20261017' for tag in ('s05','s1')]
 sums=[load(w/'summary.json') for w in workers]
 if any(s['status']!='completed' for s in sums):raise ValueError('Workers not all complete and verified')
 source=sums[0]['source_hash']
 partner_path=ROOT/'benchmarks/three_spin_partner_v1_20261017';partner=load(partner_path/'result.json')
 if partner['status']!='completed' or partner['source_hash']!=source:raise ValueError('Counterpart control not verified')
 if any(s['source_hash']!=source for s in sums):raise ValueError('Mixed source')
 results=[];controls=[];rechecks=[]
 for w in workers:
  for r in load(w/'results.json'):
   results.append(r);p=out/r['key'];p.parent.mkdir(parents=True,exist_ok=True);p.symlink_to((w/r['key']).resolve(),target_is_directory=True)
  controls+=load(w/'controls.json');rechecks+=load(w/'rechecks.json')
 controls.append(partner)
 (out/'partner').symlink_to(partner_path.resolve(),target_is_directory=True)
 write(out/'partner.json',partner)
 (out/'baseline').symlink_to((parent/'baseline').resolve(),target_is_directory=True)
 for name,data in (('results',results),('controls',controls),('rechecks',rechecks),('baseline',load(parent/'baseline.json'))):write(out/(name+'.json'),data)
 abandoned=[parent]+[ROOT/f'benchmarks/three_spin_extension_{tag}_20261017' for tag in ('s0','s05','s1')]
 diagnostics=[]
 for p in abandoned:
  reserved=sum(nlines(f) for f in p.glob('round*/spin*/reservations.jsonl'))
  completed_reused=16 if p==parent or p.name=='three_spin_extension_s0_20261017' else 0
  diagnostics.append(dict(path=str(p.relative_to(ROOT)),reservations=reserved,reused_or_copied_policy_reservations=completed_reused,diagnostic_only_reservations=reserved-completed_reused,profile_starts=nlines(p/'profile_reservations.jsonl')))
 prefix=ROOT/'benchmarks/three_spin_extension_s0_v2_20261017'
 diagnostics.append(dict(path=str(prefix.relative_to(ROOT)),reservations=96,reused_or_copied_policy_reservations=96,diagnostic_only_reservations=0,profile_starts=nlines(prefix/'profile_reservations.jsonl'),reason='Completed scalar DE reused after explicit S direction fixed in control constructor'))
 policy_calls=sum(s['DE_objective_calls'] for s in sums);overhead=sum(d['diagnostic_only_reservations'] for d in diagnostics)
 if policy_calls!=288 or policy_calls+overhead>320 or len(results)!=18:raise ValueError('Budget/cell accounting mismatch')
 prefix_audits=len(list(prefix.glob('round*/spin*/final*/result.json')))-1
 audits=prefix_audits+partner['full_audits']+sum(s['full_audits'] for s in sums)+len(list(parent.glob('baseline/*/result.json')))+len(list(parent.glob('round*/spin*/final*/result.json')))
 profiles=partner['nuisance_profile_starts']+sum(s['nuisance_profile_starts'] for s in sums)+sum(d['profile_starts'] for d in diagnostics)
 if audits>70 or profiles>3000:raise ValueError('Audit/profile budget exceeded')
 baseline={k:v for k,v in sums[0].items() if k in ('source_hash','evaluator_version','dataset_hash','event_hash','background_hash','kernel_hash','nuclear_hash','inference_tier','local_pvalue','global_pvalue')}
 summary=dict(baseline,status='completed',rounds=2,cells=18,DE_objective_calls=policy_calls,physical_objective_attempts=policy_calls+overhead,interrupted_diagnostic_attempts=overhead,nuisance_profile_starts=profiles,full_audits=audits,controls=len(controls),additional_reasoned_proposals=1,real_API_calls=0,toys=0,maximum_recheck_q_spread=max(r['spread'] for r in rechecks),complete_nuclear_space=False,global_optimum_certified=False,workers=[str(w.relative_to(ROOT)) for w in workers])
 write(out/'summary.json',summary);write(out/'interruption_accounting.json',diagnostics)
 contract=load(parent/'contract.json');contract.update(execution='disjoint spin workers, completed cell reused; all failed execution attempts counted separately',policy_objectives=288,physical_objective_attempts=policy_calls+overhead,physical_reservation_cap=320,worker_contracts=[str((w/'worker_contract.json').relative_to(ROOT)) for w in workers]);write(out/'contract.json',contract)
 shutil.copyfile(parent/'source_snapshot.zip',out/'source_snapshot.zip');shutil.copyfile(parent/'source_snapshot_manifest.json',out/'source_snapshot_manifest.json')
 shutil.copyfile(__file__,out/Path(__file__).name)
 print(json.dumps(summary,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)

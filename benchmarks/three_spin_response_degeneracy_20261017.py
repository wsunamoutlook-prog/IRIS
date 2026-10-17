"""NR response identity: not a constructed relativistic vector candidate."""
from pathlib import Path
import argparse,numpy as np
from dm_discovery.irreducible_response import response_tensors,labels
from dm_discovery.f_nuclear import write
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]
def run(out):
 out.mkdir(parents=True,exist_ok=False);rng=np.random.default_rng(931017);q=np.array([.03,.11,.3,.45]);rows=[]
 write(out/'protocol.json',dict(relative_norm_tolerance=1e-12,absolute_tolerance=1e-14,seed=931017,identity='rank-0 unchanged; half->one rank-1 coefficients times sqrt(3/8), rank-2 zero',scope='five-current response identity only; no claim of a new full covariant candidate or same local mass-dimension cutoff',data_used=False))
 for case in range(40):
  c={k:rng.normal(size=(4,2))+1j*rng.normal(size=(4,2)) for k in labels(.5)}
  d={k:v*(np.sqrt(3/8) if k[1]==1 else 1.) for k,v in c.items()}
  a=np.array(response_tensors(c,q,.5));b=np.array(response_tensors(d,q,1.));err=float(np.linalg.norm(a-b)/max(np.linalg.norm(a),1e-30))
  rows.append(dict(case=case,test='half_to_one_rank_rescaling',relative_norm_error=err,passed=err<1e-12))
  c0={k:v for k,v in c.items() if k[1]==0};a=np.array(response_tensors(c0,q,0.))
  for spin in (.5,1.):
   b=np.array(response_tensors(c0,q,spin));err=float(np.linalg.norm(a-b)/max(np.linalg.norm(a),1e-30));rows.append(dict(case=case,test='rank_zero_identity',spin=spin,relative_norm_error=err,passed=err<1e-12))
 write(out/'checks.json',rows)
 result=dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='synthetic_test',dataset_hash=None,status='passed' if all(x['passed'] for x in rows) else 'failed',comparisons=len(rows),maximum_relative_norm_error=max(x['relative_norm_error'] for x in rows),interpretation='Corresponding NR response families are spin-degenerate after coefficient rescaling. Does not certify a vector covariant completion inside the DE grammar; scores are not transferred.')
 write(out/'summary.json',result);print(result)
 if result['status']!='passed':raise SystemExit(1)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.output)

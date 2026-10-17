"""Explicit tree-only check supplementing the legacy scalar loop block norm."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['VECLIB_MAXIMUM_THREADS']='1'
from pathlib import Path
import argparse,json
from dm_discovery.scalar_space import ScalarSpace,unitarity_check
from dm_discovery.f_nuclear import write
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1]
def run(out,source):
 out.mkdir(parents=True,exist_ok=False);rows=[];controls=json.loads((source/'controls.json').read_text())
 write(out/'protocol.json',dict(source_hash=source_fingerprint(ROOT),reference=str(source),bound=.5,scope='tree-only finite-energy audit of the fitted scalar-loop controls; old helper norm also included loop real part'))
 for row in controls:
  if row['kind']!='scalar_pair_loop_t':continue
  b=row['best']
  if b['status']!='scored':raise ValueError('Scalar loop control unresolved')
  data=dict(b['candidate']);ex=[]
  for e in data['exchanges']:
   v={k:x for k,x in e.items() if k not in ('intermediate_GeV','kappa_GeV')};v['kind']='scalar_t';ex.append(v)
  data['exchanges']=ex;c=ScalarSpace.model_validate(data);wave=unitarity_check(c)
  factor=b['coefficient_GeV_minus2']/c.coefficient_GeV_minus2;bound=wave['largest']*factor
  rows.append(dict(branch=row['branch'],fitted_tree_bound=bound,passed=bound<=.5,audit=wave,reported_q=b['q'],refit_needed=bound>.5))
 if len(rows)!=3:raise ValueError('Three completed scalar-loop controls required')
 write(out/'checks.json',rows);write(out/'summary.json',dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',dataset_hash=controls[0]['best']['dataset_hash'],status='passed' if all(x['passed'] for x in rows) else 'failed',maximum_fitted_tree_bound=max(x['fitted_tree_bound'] for x in rows),fits_changed=False))
 print(rows,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--run',type=Path,required=True);a=p.parse_args();run(a.output,a.run)

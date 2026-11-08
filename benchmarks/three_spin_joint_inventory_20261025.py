"""Finite native matching + full-spin inverse checks for every declared entry."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import argparse,json,math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from dm_discovery.three_spin_policy import catalog,materialize_point
from dm_discovery.joint_policy import ParameterPoint
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.f_matching import matching_audit,compile_nr,point_qv
from dm_discovery.f_transitions import transition_qv
from dm_discovery.scalar_space import matching_check as scalar_matching
from dm_discovery.spin_one import matching_check as vector_matching
from dm_discovery.contact_adapter import roundtrip_audit
from dm_discovery.spin_one import reverse_point
ROOT=Path(__file__).resolve().parents[1]


def check(row):
    points=[]
    for branch,delta in [('elastic',0.),('endo',100.),('exo',-100.)]:
        f=0. if delta==0 else delta/__import__('dm_discovery.splitting_domain',fromlist=['endothermic_limit_keV']).endothermic_limit_keV(1000.,__import__('dm_discovery.schemas',fromlist=['Halo']).Halo()) if delta>0 else math.asinh(-delta)/math.asinh(200000.)
        p=ParameterPoint(label='a0',mass_GeV=1000,splitting_coordinate=f,selected=[dict(tensor_id=row['id'],degree=0,proton0=.7,neutron0=-.3,proton1=0,neutron1=0)])
        ctx=dict(policy=dict(family=row['family'],branch=branch,allowed=[row],forced_support=None))
        item=materialize_point(p,ctx,'inventory','Finite matching check');card=item.card()
        witness=dict(branch=branch,mass_GeV=1000.,delta_keV=delta)
        pp=transition_qv(1000.,.17,.0013,delta*1e-6) if delta else point_qv(1000.,.17,.0013)
        # Native reverse-point convention must hold spin by spin, never only in |M|².
        errors=[]
        for n in ('proton','neutron'):
            forward=card.matrix(pp,n)
            back=card.matrix(reverse_point(pp),n,inverse=True) if row['family']!='fermion' else card.matrix(reverse_point(pp),n)
            err=float(np.linalg.norm(forward-back.conj().T)/max(np.linalg.norm(forward),1e-30));errors.append(err)
        witness['inverse_error']=max(errors)
        witness['inverse_passed']=max(errors)<2e-8
        try:
            if row['family']=='fermion':roundtrip_audit(card);result=matching_audit(card,compile_nr(card)[0])
            else:result=(scalar_matching if row['family']=='scalar' else vector_matching)(card)
            witness.update(status='passed_finite_matching',maximum_relative_error=result['maximum_relative_error'])
        except NotImplementedError as e:witness.update(status='unsupported_physics',reason=str(e))
        except ArithmeticError as e:witness.update(status='numerical_unresolved',reason=str(e))
        points.append(witness)
    return dict(row,finite_controls=points)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=2);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);rows=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for r in pool.map(check,catalog()):rows.append(r);print(r['id'],[p['status'] for p in r['finite_controls']],flush=True)
    (a.output/'matching_inventory.json').write_text(json.dumps(rows,indent=2)+'\n')
    status='passed' if all(p['inverse_passed'] for r in rows for p in r['finite_controls']) else 'failed'
    summary=dict(status=status,source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,
        catalog_hash=digest(catalog()),inventory_hash=digest(rows),inference_tier='synthetic_test',dataset_hash=None,
        outcomes=dict(Counter(p['status'] for r in rows for p in r['finite_controls'])),
        scope='Every entry constructed and inverse relation checked at three finite controls; failed matching remains unscored. No completeness or all-mass certificate.',
        global_pvalue=None)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
    if status=='failed':raise SystemExit(1)

if __name__=='__main__':main()
